# Giả định tối ưu và tình huống làm giả định không còn đúng

JIT compiler tối ưu mã dựa trên cả ngữ nghĩa Java và thông tin thu thập được khi chương trình chạy. Một method thường được gọi với một kiểu object, một nhánh thường được chọn, hoặc một class hierarchy hiện chỉ có một implementation có thể giúp compiler tạo mã máy nhanh hơn. Nhưng profile runtime chỉ mô tả những gì JVM đã quan sát; nó không phải lời hứa rằng workload tương lai sẽ giữ nguyên.

Để tối ưu mạnh, HotSpot có thể đưa ra các giả định có kiểm tra (speculative assumptions), chèn guard hoặc ghi nhận dependency với class hierarchy. Khi giả định không còn đúng, JVM phải bảo đảm chương trình vẫn tuân thủ ngữ nghĩa Java. Nó có thể deoptimize mã đã biên dịch, quay về interpreter hoặc một mức biên dịch khác, cập nhật profile rồi biên dịch lại với thông tin mới.

Vì vậy, deoptimization là một cơ chế bình thường để duy trì tính đúng đắn khi các giả định tối ưu không còn phù hợp. Nó không tự động có nghĩa là bug, lỗi GC hay ứng dụng bị crash. Điều cần điều tra là giả định nào bị phá vỡ, vì sao workload thay đổi, và chi phí deoptimization/recompilation có ảnh hưởng tới latency hay throughput hay không.

Bài học thuộc chương **Tối ưu và hoàn nguyên** của module **RUNTIME_JVM_RUNTIME**. Module khám phá hoạt động bên trong JVM từ nạp lớp, thực thi bytecode, JIT, mô hình bộ nhớ, GC đến cơ chế luồng và quản lý tài nguyên; đồng thời thực hành đọc GC log, thread dump, heap dump và Java Flight Recorder để giải thích lỗi và tối ưu runtime.

Sau bài học, bạn có thể:

- Phân biệt ngữ nghĩa Java với giả định tối ưu dựa trên profile.
- Giải thích profile-guided optimization và speculative optimization.
- Nhận diện giả định monomorphic, polymorphic và megamorphic tại call site.
- Giải thích inlining, class hierarchy analysis và dependency invalidation.
- Nhận diện các thay đổi về kiểu dữ liệu, nhánh, null, exception và class loading có thể làm profile cũ không còn đại diện.
- Mô tả vai trò của guard, uncommon trap, deoptimization và recompilation.
- Hiểu mối liên hệ giữa escape analysis, scalar replacement, lock elimination và object state reconstruction.
- Phân biệt deoptimization với OSR, tier transition và lỗi runtime.
- Đọc thông tin compilation/deoptimization bằng log, JFR và công cụ chẩn đoán HotSpot.
- Thiết kế benchmark và rollout để phát hiện workload shift và chi phí tối ưu không còn phù hợp.

## 1. Ngữ nghĩa chương trình và giả định tối ưu là hai lớp khác nhau

JIT compiler phải bảo toàn hành vi mà Java quy định. Nó được phép thay đổi cách thực thi nếu kết quả quan sát được vẫn đúng theo ngữ nghĩa chương trình.

Có thể chia thông tin compiler sử dụng thành hai nhóm:

- **Sự thật theo ngữ nghĩa chương trình:** quy tắc kiểu, control flow, visibility theo Java Memory Model, exception semantics, class initialization và các ràng buộc ngôn ngữ/runtime.
- **Thông tin profile:** kiểu object thường xuất hiện, nhánh nào thường được chọn, method nào thường được gọi, vòng lặp chạy bao nhiêu lần, call site có bao nhiêu receiver type và các đặc điểm runtime đã quan sát.

Profile giúp compiler chọn chiến lược tối ưu. Tuy nhiên, nó có thể thay đổi khi input, traffic, class loading hoặc trạng thái ứng dụng thay đổi.

### Ví dụ về giả định theo profile

~~~java
interface Renderer {
    int render();
}

final class FastRenderer implements Renderer {
    public int render() {
        return 1;
    }
}

final class DetailedRenderer implements Renderer {
    public int render() {
        return 2;
    }
}

int execute(Renderer renderer) {
    return renderer.render();
}
~~~

Nếu call site trong execute() gần như luôn nhận FastRenderer, profile có thể cho thấy chỉ một receiver type. JIT có thể inline render() của FastRenderer và chèn guard để kiểm tra receiver có đúng kiểu mà mã tối ưu kỳ vọng hay không.

Nếu về sau DetailedRenderer bắt đầu xuất hiện tại cùng call site, giả định một kiểu duy nhất không còn đại diện cho workload. Guard có thể thất bại, dẫn tới uncommon trap/deoptimization hoặc khiến compiler biên dịch lại với profile đa hình.

### Profile không phải hợp đồng ứng dụng

Không nên viết code dựa trên giả định rằng:

- Một method sẽ luôn nhận cùng một implementation.
- Một nhánh sẽ luôn đúng.
- Một field sẽ luôn có giá trị giống nhau.
- Một class hierarchy sẽ không có thêm implementation.
- Một method sẽ luôn được JIT biên dịch ở một tier cụ thể.
- Một lần benchmark warm-up đại diện mọi traffic production.

Hợp đồng ứng dụng phải đến từ kiểu dữ liệu, API, validation và logic nghiệp vụ. Profile chỉ là dữ liệu runtime giúp JVM tối ưu đường chạy thường gặp.

## 2. Profile-guided optimization và speculative optimization

**Profile-guided optimization (PGO)** sử dụng thông tin thực thi đã thu thập để quyết định cách tối ưu. Trong HotSpot, interpreter và các mức biên dịch có thể thu thập thông tin về invocation, back edge, branch, receiver type và các hành vi khác.

**Speculative optimization** là tối ưu dựa trên một giả định có vẻ đúng theo profile hoặc trạng thái runtime, đồng thời có cơ chế phát hiện khi giả định không còn đúng.

Ví dụ, nếu call site chỉ thấy một implementation, compiler có thể tạo mã tương đương với lời gọi trực tiếp thay vì giữ một virtual dispatch tổng quát. Để bảo toàn correctness, mã tối ưu cần guard hoặc dependency phù hợp.

### Quy trình khái quát

~~~text
Method executes in interpreter / lower tier
                  |
                  v
       Runtime profile is collected
                  |
                  v
      Compiler selects an optimization
                  |
                  v
       Optimized machine code runs
                  |
                  v
       Guard/dependency still valid?
              /           \
            yes            no
             |              |
             v              v
       Keep optimized    Uncommon trap /
          execution      deoptimization
                            |
                            v
                    Resume with valid state
                            |
                            v
                    Update profile / recompile
~~~

Sơ đồ là mô hình khái niệm. HotSpot có nhiều tier, loại profile và đường xử lý khác nhau; không phải mọi deoptimization đều theo cùng một chuỗi hoặc luôn dẫn tới biên dịch lại ngay lập tức.

### Vì sao compiler chấp nhận rủi ro có kiểm soát?

Một đường code tổng quát phải xử lý nhiều khả năng. Nếu profile cho thấy một khả năng áp đảo, compiler có thể tối ưu đường phổ biến và chuyển trường hợp hiếm sang nhánh chậm hoặc uncommon trap.

Đổi lại, JVM phải duy trì đủ thông tin để tiếp tục thực thi đúng khi giả định thất bại. Đây là lý do mã máy được tối ưu thường đi kèm guard, dependency và metadata phục vụ deoptimization.

## 3. Monomorphic, polymorphic và megamorphic call site

Một call site là vị trí trong bytecode nơi chương trình gọi method. Profile tại call site có thể cho biết có bao nhiêu kiểu receiver đã xuất hiện.

| Dạng call site | Đặc điểm | Hướng tối ưu thường gặp |
|---|---|---|
| Monomorphic | Chủ yếu chỉ có một receiver type | Inline implementation phổ biến kèm guard/dependency |
| Bimorphic | Hai receiver type phổ biến | Có thể tạo nhánh kiểm tra hai kiểu rồi inline cả hai |
| Polymorphic | Nhiều receiver type | Có thể dùng type check/dispatch hoặc chiến lược inline có chọn lọc |
| Megamorphic | Nhiều receiver type, phân bố đa dạng | Thường khó inline sâu; có thể dùng dispatch tổng quát |

Ngưỡng và cách xử lý cụ thể phụ thuộc compiler, profile và phiên bản JDK. Không nên coi một số lượng receiver cố định là quy tắc phổ quát cho mọi call site.

### Khi call site đổi từ monomorphic sang polymorphic

Ban đầu:

~~~text
execute(renderer)
       |
       v
FastRenderer only
       |
       v
Inline FastRenderer.render()
       |
       v
Guard: receiver is FastRenderer
~~~

Sau khi workload thay đổi:

~~~text
execute(renderer)
       |
       +------> FastRenderer
       |
       +------> DetailedRenderer
~~~

Một guard cho FastRenderer có thể thất bại khi DetailedRenderer tới. JVM có thể thoát khỏi đoạn code tối ưu tại uncommon trap, tiếp tục từ trạng thái tương đương ở interpreter hoặc tier phù hợp, cập nhật profile và xem xét biên dịch lại.

### Vì sao một implementation mới xuất hiện?

- Một plugin được nạp sau startup.
- Một class loader nạp implementation khác.
- Một feature flag thay đổi implementation.
- Traffic mới đi qua cùng call site.
- Một object proxy hoặc decorator được thêm vào.
- Một framework thay đổi loại object được inject.

Nếu benchmark chỉ dùng một implementation, nó có thể đánh giá quá lạc quan so với production có nhiều receiver type.

## 4. Inlining và các giả định đi kèm

Inlining thay lời gọi method bằng phần thân method được gọi trong caller. Nó giảm overhead call và giúp compiler nhìn thấy nhiều cơ hội tối ưu hơn như constant propagation, dead code elimination hoặc escape analysis xuyên method.

Ví dụ:

~~~java
int square(int value) {
    return value * value;
}

int calculate(int input) {
    return square(input) + 1;
}
~~~

Sau inlining, compiler có thể tối ưu calculate() như một biểu thức liên tục nếu điều kiện phù hợp.

### Inlining virtual method

Một lời gọi virtual thường cần dispatch dựa trên runtime type. Nếu profile cho thấy một receiver type duy nhất, compiler có thể speculative inline implementation đó cùng guard.

Khi receiver type khác xuất hiện, guard có thể không còn đúng. JVM vẫn phải gọi đúng implementation theo dynamic dispatch semantics.

### Những yếu tố làm inlining không còn phù hợp

- Call site nhận thêm receiver type.
- Method được gọi trở nên quá lớn hoặc có quá nhiều nhánh.
- Code size tăng làm instruction cache kém hiệu quả.
- Profile không còn đại diện workload hiện tại.
- Dependency class hierarchy bị invalidated.
- Recompilation dùng profile mới đưa ra quyết định khác.

Inlining không phải lúc nào cũng làm nhanh hơn. Inlining quá mức có thể làm code phình lớn, tăng pressure lên instruction cache hoặc code cache.

## 5. Class hierarchy analysis và class loading

Class hierarchy analysis (CHA) cho phép compiler suy luận về các implementation có thể tồn tại trong hierarchy tại thời điểm biên dịch. Nếu JVM biết một virtual method chỉ có một implementation khả dụng, nó có thể tối ưu lời gọi theo giả định đó.

Nhưng Java hỗ trợ dynamic class loading. Một class mới có thể được nạp sau khi method đã biên dịch. Nếu class mới làm giả định CHA không còn đúng, JVM cần vô hiệu hóa code phụ thuộc vào giả định đó hoặc dùng guard phù hợp.

### Ví dụ khái niệm

~~~java
interface PaymentMethod {
    int fee();
}

class CardPayment implements PaymentMethod {
    public int fee() {
        return 2;
    }
}
~~~

Tại một thời điểm, CardPayment có thể là implementation duy nhất được nạp. Một method gọi PaymentMethod.fee() có thể được tối ưu dựa trên class hierarchy hiện tại.

Sau đó plugin nạp:

~~~java
class WalletPayment implements PaymentMethod {
    public int fee() {
        return 1;
    }
}
~~~

JVM không được tiếp tục trả kết quả CardPayment cho WalletPayment. Dependency invalidation hoặc guard đảm bảo dynamic dispatch vẫn đúng.

### Dependency invalidation

Một compiled method có thể ghi nhận dependency lên class hierarchy hoặc trạng thái runtime. Khi class loading làm dependency không còn hợp lệ, JVM có thể đánh dấu compiled code là not entrant hoặc yêu cầu deoptimization ở các frame đang chạy, tùy trường hợp.

Không phải mọi class load đều làm code deopt. Chỉ những dependency thực sự bị ảnh hưởng mới cần xử lý.

### Sealed class và final class

Final class, final method hoặc sealed hierarchy có thể giúp compiler suy luận giới hạn implementation theo ngữ nghĩa của Java. Nhưng vẫn cần phân biệt:

- Ràng buộc thật của ngôn ngữ.
- Thông tin hierarchy tại thời điểm biên dịch.
- Giả định speculative có dependency hoặc guard.

Không nên nhầm một quan sát profile tạm thời với bảo đảm rằng không thể có subclass.

## 6. Branch profile và phân bố input thay đổi

JIT có thể thu thập thông tin về tần suất nhánh. Nếu một nhánh được chọn gần như mọi lần, compiler có thể bố trí code hoặc tối ưu đường phổ biến.

~~~java
int classify(int value) {
    if (value >= 0) {
        return fastPath(value);
    }
    return slowPath(value);
}
~~~

Nếu benchmark chỉ cung cấp số dương, profile có thể xem nhánh value >= 0 là rất phổ biến. Production bắt đầu nhận nhiều số âm có thể làm nhánh chậm xuất hiện thường xuyên hơn.

### Profile cũ không đại diện workload mới

Các thay đổi thường gặp:

- Input distribution thay đổi theo thời gian.
- Feature mới tạo thêm loại request.
- Traffic theo mùa hoặc theo tenant thay đổi.
- Dữ liệu bất thường xuất hiện.
- Tỷ lệ cache hit/miss thay đổi.
- Error path trở thành đường chạy phổ biến khi dịch vụ phụ thuộc gặp sự cố.

Khi nhánh hiếm xuất hiện, mã tối ưu có thể đi qua uncommon trap hoặc đơn giản thực thi nhánh tổng quát nếu compiler đã giữ nhánh đó trong code. Hành vi cụ thể phụ thuộc dạng tối ưu.

### Branch prediction của CPU và branch profile của JIT

Hai khái niệm có liên quan nhưng không đồng nhất:

- JIT branch profile là thông tin runtime JVM dùng để biên dịch.
- CPU branch predictor là phần cứng dự đoán hướng branch trong machine code đang chạy.

Một workload shift có thể ảnh hưởng cả profile JIT và branch predictor. Tuy nhiên, không nên kết luận mọi branch miss đều dẫn tới deoptimization. CPU branch misprediction thường chỉ làm pipeline mất hiệu quả; deoptimization là cơ chế runtime khi giả định/guard của compiled code không còn hợp lệ.

## 7. Null, exception và đường chạy hiếm

Một method có thể thường xuyên nhận giá trị non-null, không ném exception hoặc không đi qua nhánh lỗi. JIT có thể tối ưu đường thường gặp và xử lý đường hiếm theo cách riêng.

~~~java
int length(String value) {
    return value.length();
}
~~~

Nếu profile cho thấy value gần như luôn non-null, compiler có thể tối ưu cách kiểm tra null hoặc dùng implicit null check theo khả năng của runtime. Nhưng nếu null xuất hiện, chương trình vẫn phải ném NullPointerException đúng ngữ nghĩa.

### Exception path

Exception thường là đường chạy hiếm và có chi phí cao. Compiler có thể tối ưu normal path và để exception path ít tối ưu hơn. Khi workload chuyển sang thường xuyên ném exception, throughput có thể giảm đáng kể.

Không dùng exception như điều khiển luồng bình thường trong hot path nếu chi phí và tần suất không phù hợp.

### Uncommon trap

Uncommon trap là một cơ chế HotSpot để xử lý một tình huống mà compiler coi là hiếm hoặc không nằm trên đường tối ưu thông thường. Khi tình huống xảy ra, runtime có thể deoptimize frame, ghi nhận profile mới và quyết định biên dịch lại.

Uncommon trap không đồng nghĩa với exception trong mọi trường hợp và không phải lúc nào cũng là lỗi. Nó là một phần của speculative execution strategy.

## 8. Escape analysis, scalar replacement và lock elimination

Escape analysis xem xét object có thoát khỏi phạm vi mà compiler phân tích hay không. Nếu compiler chứng minh object không cần tồn tại như một allocation heap thông thường, nó có thể áp dụng scalar replacement hoặc loại bỏ một số thao tác đồng bộ.

Ví dụ:

~~~java
class Point {
    int x;
    int y;
}

int distanceSquared() {
    Point point = new Point();
    point.x = 3;
    point.y = 4;

    return point.x * point.x + point.y * point.y;
}
~~~

Nếu Point không thoát khỏi method và compiler tối ưu được, allocation có thể được loại bỏ; các field có thể được giữ như scalar values trong register hoặc stack state thay vì một object heap đầy đủ.

### Điều gì làm object escape?

- Trả object ra khỏi method.
- Lưu object vào field của object sống lâu hơn.
- Lưu vào static field hoặc collection dùng chung.
- Truyền cho method mà compiler không thể phân tích đủ.
- Đưa object vào callback hoặc task chạy sau.
- Truyền sang native code theo cách làm lộ reference.

Khi object thực sự cần được chia sẻ hoặc sống lâu hơn phạm vi phân tích, compiler không thể áp dụng cùng chiến lược scalar replacement cho đường đó.

### Lock elimination

Nếu object monitor chỉ được dùng bởi một thread và object không escape, compiler có thể loại bỏ một số thao tác lock/unlock không cần thiết.

Nếu object được chia sẻ hoặc có khả năng escape, điều kiện chứng minh có thể không còn đúng trong compilation mới. Không nên tự giả định rằng mọi synchronized block trên object local đều bị loại bỏ.

### Deoptimization và virtual object reconstruction

Khi compiled frame cần deoptimize, JVM phải tái tạo trạng thái tương đương với trạng thái bytecode. Object đã được scalar-replace có thể cần được materialize thành object heap để interpreter hoặc frame tiếp tục dùng theo ngữ nghĩa Java. Metadata của compiled code có thể mô tả virtual object và các field cần phục hồi.

Điều này giải thích vì sao deoptimization vẫn có thể giữ correctness dù một object từng không được cấp phát như object heap thông thường trong optimized code.

### Không phải mọi escape đều gây deoptimization tức thì

Escape analysis thường là kết quả phân tích tại thời điểm compile. Nếu một đường code khác làm object escape, compilation mới có thể không còn áp dụng tối ưu đó. Chỉ những guard/dependency bị vi phạm hoặc tình huống runtime cụ thể mới yêu cầu deoptimization; không nên hiểu rằng bất kỳ reference escape nào cũng lập tức deopt toàn bộ method.

## 9. Constant folding và giả định về giá trị ổn định

Constant folding thay biểu thức có thể tính trước bằng giá trị đã tính. Compiler chỉ được làm điều này khi có đủ cơ sở để bảo toàn ngữ nghĩa.

~~~java
static final int BUFFER_SIZE = 4096;

byte[] createBuffer() {
    return new byte[BUFFER_SIZE];
}
~~~

Một static final primitive hoặc String được khởi tạo bằng constant expression có thể là compile-time constant theo quy tắc Java. Consumer class có thể nhúng giá trị đó theo ngữ nghĩa constant variable.

Nhưng không phải mọi field final đều là compile-time constant.

~~~java
static final Config CONFIG = loadConfig();
~~~

CONFIG là final reference, nhưng object mà nó trỏ tới có thể mutable. Final không có nghĩa mọi field bên trong object là bất biến.

### Stable values và runtime assumptions

HotSpot có thể dùng thông tin về field hoặc class initialization trong các tối ưu nhất định. Khi một giá trị không thực sự bất biến hoặc một dependency bị invalidated, code phải có cơ chế đảm bảo correctness.

Không dựa vào việc JIT “chắc chắn sẽ constant-fold” một field chỉ vì field được khai báo final. Hãy phân biệt compile-time constant, final reference, immutable object và profile-based speculation.

## 10. Loop optimization và giả định về số vòng lặp

Compiler có thể tối ưu vòng lặp bằng:

- Loop unrolling.
- Loop peeling.
- Range check elimination.
- Hoist invariant code.
- Vectorization trong những trường hợp phù hợp.
- OSR để chuyển một vòng lặp đang chạy sang compiled code.

Ví dụ:

~~~java
int sum(int[] values) {
    int total = 0;

    for (int i = 0; i < values.length; i++) {
        total += values[i];
    }

    return total;
}
~~~

Compiler có thể chứng minh một số điều kiện biên và loại bỏ range check lặp lại trong một phần vòng lặp.

### Những thay đổi có thể làm profile vòng lặp không còn đại diện

- Array length thay đổi mạnh.
- Vòng lặp thường kết thúc sớm ở production.
- Input size lớn hơn nhiều so với benchmark.
- Nhánh bên trong vòng lặp thay đổi phân bố.
- Exception xuất hiện trong body.
- Code path có side effect hoặc synchronization mới được thêm.

Nếu một giả định tối ưu có guard bị phá vỡ, runtime có thể deoptimize. Nếu không có speculative assumption bị vi phạm, code có thể chỉ chạy chậm hơn do workload khác với profile.

### OSR không phải deoptimization

On-Stack Replacement (OSR) cho phép JVM chuyển một loop đang chạy từ interpreter hoặc tier thấp sang compiled code tại một điểm phù hợp. Deoptimization đi theo hướng ngược lại: rời compiled code để tiếp tục ở một representation thực thi khác.

Hai cơ chế có thể cùng xuất hiện trong vòng đời một method, nhưng mục đích khác nhau.

## 11. Những thay đổi thường làm giả định tối ưu không còn đúng

| Thay đổi | Giả định cũ có thể là | Tác động có thể thấy |
|---|---|---|
| Nạp implementation mới | Call site chỉ có một receiver type | Guard fail, dependency invalidation, deoptimization hoặc recompilation |
| Traffic đổi phân bố | Một nhánh gần như luôn đúng | Profile mới, branch path khác, performance giảm |
| Null bắt đầu xuất hiện | Input luôn non-null | Đường exception/guard hiếm xuất hiện |
| Exception tăng mạnh | Error path rất hiếm | Throughput giảm, profile và compilation strategy thay đổi |
| Object bắt đầu escape | Object chỉ sống trong method | Scalar replacement/lock elimination không còn áp dụng cho compilation mới |
| Class loader/plugin thay đổi | Hierarchy hiện tại ổn định | CHA dependency có thể bị invalidated |
| Method được mở rộng | Method nhỏ và đáng inline | Inlining bị từ chối hoặc code layout thay đổi |
| Warm-up không đại diện | Profile phản ánh production | Compilation chọn chiến lược kém phù hợp |
| CPU quota hoặc core count thay đổi | Runtime có tài nguyên tương tự lúc benchmark | Throughput và scheduling thay đổi dù code không deopt |
| JDK/flags thay đổi | Compiler và collector behavior giống cũ | Tiering, thresholds và tối ưu có thể khác |

Một workload shift không nhất thiết dẫn tới deoptimization. Nó có thể chỉ làm code hiện tại ít hiệu quả hơn. Chỉ khi một assumption/guard/dependency cụ thể không còn hợp lệ hoặc runtime gặp một tình huống cần thoát khỏi compiled code thì deoptimization mới xảy ra.

## 12. Deoptimization diễn ra như thế nào?

Compiled code thường chứa metadata để JVM có thể xác định bytecode position, local variables, operand stack và trạng thái object cần thiết nếu phải rời compiled execution.

Khi guard fail hoặc dependency bị invalidated, JVM có thể:

1. Nhận diện điểm deoptimization hoặc uncommon trap.
2. Dừng hoặc chuyển frame đang chạy theo cơ chế runtime phù hợp.
3. Dùng debug metadata để tái tạo trạng thái tương đương với bytecode.
4. Materialize virtual objects nếu cần.
5. Tiếp tục thực thi ở interpreter hoặc một tier phù hợp.
6. Cập nhật profile và có thể biên dịch lại sau đó.

~~~text
Optimized compiled frame
          |
          v
 Guard fails / dependency invalidated
          |
          v
 Deoptimization metadata
          |
          v
 Reconstruct bytecode-level state
          |
          v
 Interpreter or lower-tier execution
          |
          v
 Collect updated profile
          |
          v
 Possible recompilation
~~~

Đây là mô hình khái quát. Deoptimization có thể tác động tới một frame hoặc nhiều frame liên quan theo dependency và trạng thái stack; không phải toàn bộ JVM luôn quay về interpreter.

### Vì sao cần reconstruct state?

Java program phải tiếp tục quan sát được kết quả như thể thực thi tuân thủ ngữ nghĩa bytecode. Nếu compiler đã loại bỏ allocation hoặc inline nhiều method, JVM vẫn cần khôi phục trạng thái cần thiết để exception, stack trace, debugger và execution tiếp tục hợp lệ.

### Code đã deopt có thể được biên dịch lại không?

Có thể. Sau khi profile được cập nhật, compiler có thể tạo một phiên bản compiled code mới phù hợp hơn. Cũng có thể method không được biên dịch lại ngay nếu không còn đủ hotness, nếu compilation bị trì hoãn hoặc nếu code không còn được gọi thường xuyên.

## 13. Deoptimization, invalidation, uncommon trap và tier transition

Các thuật ngữ này liên quan nhưng không đồng nghĩa.

| Thuật ngữ | Ý nghĩa |
|---|---|
| Deoptimization | Rời compiled code và tiếp tục ở representation thực thi khác với trạng thái được tái tạo |
| Uncommon trap | Đường xử lý runtime cho một tình huống compiler coi là hiếm hoặc cần thoát khỏi optimized path |
| Dependency invalidation | Một giả định/dependency mà compiled code dựa vào không còn hợp lệ |
| Not entrant | Trạng thái code không được dùng cho lời gọi mới; frame đang chạy có thể còn cần xử lý riêng |
| Recompilation | Compiler tạo phiên bản code mới, có thể dùng profile đã cập nhật |
| Tier transition | Method chuyển giữa interpreter và các mức compiler trong tiered compilation |
| OSR | Chuyển một frame/vòng lặp đang chạy sang compiled code tại điểm phù hợp |

Không nên kết luận deoptimization là bug chỉ vì log có dòng uncommon trap. Cần xem tần suất, nguyên nhân, vị trí code và tác động lên latency.

## 14. Khi nào deoptimization là bình thường, khi nào cần điều tra?

### Thường là bình thường

- Một class/plugin mới làm thay đổi class hierarchy.
- Call site bắt đầu nhận receiver type mới.
- Một nhánh hiếm xuất hiện lần đầu.
- Profile thay đổi sau giai đoạn warm-up.
- Runtime cập nhật thông tin và biên dịch lại.
- Compiler thoát khỏi một speculative fast path để dùng đường tổng quát.

### Cần điều tra thêm

- Deoptimization lặp lại rất thường xuyên tại hot method.
- Cùng guard liên tục fail rồi method lại được biên dịch theo giả định cũ.
- Latency spike trùng với recompilation hoặc code invalidation.
- Workload production khác đáng kể benchmark profile.
- Class loading/plugin churn xảy ra liên tục trong request path.
- Có nhiều uncommon trap ở đường vốn không hiếm.
- Throughput giảm sau rollout dù input và traffic tương đương.

### Cần phân biệt với lỗi khác

- **Exception:** chương trình thực sự ném exception theo ngữ nghĩa Java.
- **GC pause:** collector tạm dừng application thread.
- **Safepoint:** JVM đưa thread tới trạng thái an toàn cho một thao tác runtime; safepoint có thể phục vụ nhiều công việc, không đồng nghĩa deoptimization.
- **OS context switch:** hệ điều hành chuyển CPU giữa native thread.
- **CPU branch misprediction:** phần cứng dự đoán branch sai; không tự nó là deoptimization.
- **JIT compilation:** tạo compiled code; không đồng nghĩa code cũ đã bị deopt.

## 15. Đọc compilation và deoptimization trong HotSpot

Các công cụ và flag chẩn đoán có thể thay đổi theo JDK. Hãy kiểm tra trên đúng runtime đang dùng.

### PrintCompilation

~~~bash
-XX:+PrintCompilation
~~~

Flag này in thông tin compilation của method, tier và một số trạng thái liên quan. Output giúp biết method nào được biên dịch và compilation diễn ra khi nào.

### PrintInlining

~~~bash
-XX:+UnlockDiagnosticVMOptions
-XX:+PrintInlining
~~~

PrintInlining cung cấp thông tin về quyết định inline và lý do một số lời gọi không được inline. Cần đọc cùng compilation log để hiểu context.

### Unified logging

Trên các JDK hiện đại, có thể bật logging liên quan compilation và deoptimization bằng unified logging tags được runtime hỗ trợ, ví dụ:

~~~bash
-Xlog:jit+compilation=debug
~~~

Các tag và mức log có thể khác theo JDK build. Kiểm tra output của runtime và tài liệu tương ứng; không giả định mọi tag có mặt trên mọi phiên bản.

### LogCompilation

~~~bash
-XX:+UnlockDiagnosticVMOptions
-XX:+LogCompilation
~~~

LogCompilation có thể tạo file XML chi tiết về compilation, inlining và một số sự kiện runtime. File có thể lớn; chỉ bật trong khoảng đo cần thiết và lưu cùng thông tin JDK/flags.

### jcmd

Một số lệnh hữu ích trên HotSpot:

~~~bash
jcmd <pid> Compiler.queue
jcmd <pid> Compiler.codecache
jcmd <pid> VM.flags
~~~

Các lệnh cho biết compilation queue, code cache và JVM flags tại thời điểm quan sát. Lệnh khả dụng và output có thể phụ thuộc JDK.

### Java Flight Recorder

JFR có thể ghi thông tin compilation, code cache, CPU, allocation và một số event deoptimization tùy phiên bản/runtime và cấu hình recording.

~~~bash
jcmd <pid> JFR.start name=jit-study settings=profile duration=60s filename=jit-study.jfr
~~~

Sau đó phân tích recording bằng JDK Mission Control hoặc công cụ tương thích. Không phải mọi profile mặc định đều bật mọi event; kiểm tra event settings và metadata của recording.

## 16. Đọc log: một ví dụ diễn giải

Giả sử log compilation cho thấy method execute(Renderer) được biên dịch tối ưu sau khi profile chỉ thấy FastRenderer. Sau đó log có uncommon trap tại call site và một compilation mới xuất hiện.

Có thể diễn giải theo chuỗi:

1. Call site ban đầu monomorphic.
2. Compiler inline FastRenderer.render() dựa trên profile.
3. Một receiver type khác xuất hiện.
4. Guard hoặc assumption liên quan không còn đúng.
5. Runtime rời optimized path và cập nhật profile.
6. Compiler có thể tạo code mới với dispatch tổng quát hoặc inline nhiều implementation.

Đây là một giả thuyết cần kiểm tra với log cụ thể, không phải kết luận từ một dòng log đơn lẻ. Hãy đối chiếu method, bytecode index, trap reason, tier, compilation ID và thời điểm workload đổi.

### Các câu hỏi khi đọc log

- Method nào bị deopt?
- Compilation ID/tier nào đang được dùng?
- Trap xảy ra tại bytecode position nào?
- Reason là type check, class dependency hay tình huống hiếm nào?
- Deopt có lặp lại không?
- Method có được biên dịch lại không?
- Profile sau đó thay đổi ra sao?
- Latency/CPU/throughput có biến động cùng thời điểm không?

## 17. Thiết kế benchmark để tránh giả định profile sai

Một benchmark có thể đo sai nếu warm-up không đại diện workload đo hoặc profile bị nhiễm bởi giai đoạn setup.

### Tách warm-up và measurement

Warm-up cho JVM cơ hội nạp class, thu thập profile và biên dịch hot method. Measurement nên phản ánh workload mà bạn muốn đánh giá.

Nhưng nếu warm-up chỉ gọi một implementation, còn measurement dùng nhiều implementation, profile có thể lệch. Ngược lại, nếu benchmark dùng input phân bố khác production, kết quả không đại diện.

### Dùng JMH

JMH hỗ trợ:

- Warm-up iterations.
- Measurement iterations.
- Fork JVM riêng.
- State và parameter hóa input.
- Blackhole để tránh dead code elimination.
- Phân tích kết quả qua nhiều lần chạy.

Không viết microbenchmark chỉ bằng một vòng lặp nanoTime rồi kết luận về hiệu năng JIT. Compiler có thể inline, constant-fold hoặc loại bỏ code benchmark theo cách làm phép đo không còn đại diện.

### Kiểm tra nhiều profile

Với call site đa hình, hãy benchmark các trường hợp:

- Một receiver type.
- Hai receiver type.
- Nhiều receiver type.
- Tỷ lệ receiver thay đổi.
- Warm-up và measurement có cùng phân bố.
- Warm-up khác measurement để quan sát profile shift.

Mục tiêu là hiểu hiệu năng theo workload, không chỉ tìm con số tốt nhất trong trường hợp dễ nhất.

### Đo nhiều chỉ số

- Throughput.
- Average latency và percentile latency.
- CPU utilization.
- Compilation/deoptimization events.
- Allocation rate và GC activity.
- Code cache usage.
- Warm-up duration và startup time.

Một thay đổi làm throughput trung bình tăng nhưng p99 tăng mạnh có thể không phù hợp với service latency-sensitive.

## 18. Giảm deoptimization không cần thiết

Không nên cố loại bỏ mọi deoptimization. Mục tiêu là tránh workload churn hoặc thiết kế khiến compiler liên tục tối ưu theo một profile rồi bị phá vỡ.

Các cách tiếp cận:

- Giữ input type ổn định khi nghiệp vụ cho phép, nhưng không bóp méo model chỉ để chiều JIT.
- Tránh dùng cùng một hot call site cho quá nhiều implementation không cần thiết nếu có thể tách trách nhiệm hợp lý.
- Nạp plugin/class theo lifecycle rõ ràng, tránh churn class hierarchy không cần thiết.
- Warm-up bằng workload gần production.
- Theo dõi thay đổi traffic và tỷ lệ receiver type.
- Tránh microbenchmark chỉ đại diện một trường hợp hiếm.
- Kiểm tra method quá lớn hoặc inlining không phù hợp.
- Đo trước khi thay đổi code hoặc JVM flags.

Không nên ép compiler bằng hàng loạt flags nội bộ khi chưa có bằng chứng. Những flag diagnostic hoặc experimental có thể thay đổi giữa JDK và gây thêm chi phí vận hành.

## 19. Quy trình điều tra khi performance giảm sau workload shift

Khi một ứng dụng chạy nhanh lúc khởi động nhưng chậm sau khi traffic thay đổi:

1. **Xác định thời điểm:** performance giảm ngay sau deploy, sau class loading, sau warm-up hay khi traffic đổi?
2. **So sánh workload:** input distribution, receiver types, branch frequency, exception rate và cache hit ratio có đổi không?
3. **Xác định hot method:** dùng JFR, profiler hoặc compilation log để tìm method chiếm CPU.
4. **Kiểm tra tier và compilation:** method đang ở interpreter, C1 hay C2? Có recompilation hoặc deoptimization không?
5. **Tìm trap/dependency:** xem uncommon trap reason, class loading và call site profile.
6. **Đo tác động:** latency percentiles, throughput, CPU, code cache và GC có thay đổi không?
7. **Tạo benchmark đại diện:** warm-up và measurement dùng profile gần production.
8. **Kiểm tra nhiều JDK:** nếu runtime version thay đổi, so sánh compiler behavior và flags.
9. **Điều chỉnh thiết kế:** giảm profile churn hoặc thay đổi call structure khi có bằng chứng.
10. **Đo lại:** chạy workload tương đương và xác nhận hiệu năng ổn định qua nhiều giai đoạn.

Nếu không thấy deoptimization nhưng performance giảm, nguyên nhân có thể là CPU cache, memory bandwidth, lock contention, GC, I/O hoặc workload đơn giản đã nặng hơn. Đừng mặc định mọi slowdown đều do JIT.

## 20. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| JIT tối ưu một lần rồi giữ nguyên mãi. | Method có thể được biên dịch nhiều lần và code có thể bị invalidated/deopt. |
| Profile đã quan sát là bảo đảm cho tương lai. | Profile chỉ phản ánh workload đã thấy. |
| Deoptimization là bug của JVM. | Đây là cơ chế correctness bình thường khi assumption không còn hợp lệ. |
| Mọi workload shift đều gây deoptimization. | Có thay đổi chỉ làm code kém hiệu quả; deopt cần tình huống runtime cụ thể. |
| Một call site monomorphic sẽ luôn monomorphic. | Receiver type mới có thể xuất hiện qua traffic hoặc class loading. |
| Mọi virtual call đều không thể inline. | JIT có thể inline dựa trên profile và guard/dependency. |
| Class loading luôn làm deopt toàn bộ ứng dụng. | Chỉ code có dependency bị ảnh hưởng cần invalidation/deoptimization. |
| CPU branch misprediction là deoptimization. | Đây là hai cơ chế khác tầng. |
| OSR và deoptimization là cùng một việc. | OSR chuyển frame sang compiled code; deopt rời optimized code. |
| Escape analysis luôn cấp phát object trên stack. | Scalar replacement có thể loại bỏ allocation; không phải một quy tắc stack allocation tổng quát. |
| Mọi object escape đều lập tức deopt method. | Escape analysis là phân tích compile-time; chỉ guard/dependency hoặc tình huống cụ thể mới yêu cầu deopt. |
| Field final luôn là compile-time constant. | Chỉ constant variable theo quy tắc Java mới có ngữ nghĩa constant expression; final reference có thể trỏ object mutable. |
| PrintCompilation một mình giải thích mọi trap. | Cần kết hợp inlining, deoptimization reason, JFR và workload timeline. |
| Tắt deoptimization sẽ làm chương trình nhanh hơn. | Deoptimization bảo vệ correctness; cố vô hiệu hóa có thể phá ngữ nghĩa hoặc không được hỗ trợ. |
| Warm-up càng dài thì benchmark càng đúng. | Warm-up phải đại diện workload và không làm nhiễm profile measurement. |

## 21. Bài tập tự kiểm tra

### Bài 1: Call site đổi receiver type

Một method ban đầu chỉ nhận FastRenderer. Sau khi plugin được nạp, DetailedRenderer bắt đầu xuất hiện tại cùng call site.

**Câu hỏi:** Vì sao inlining dựa trên monomorphic profile có thể không còn phù hợp? JVM bảo toàn dynamic dispatch bằng cơ chế nào?

**Gợi ý:** Guard, uncommon trap, profile update và recompilation.

### Bài 2: Class hierarchy thay đổi

Một virtual method được tối ưu dựa trên implementation duy nhất đã nạp. Sau đó class loader nạp implementation mới.

**Câu hỏi:** CHA dependency có thể bị ảnh hưởng thế nào? Vì sao không phải mọi class load đều deopt toàn JVM?

**Gợi ý:** Chỉ compiled code phụ thuộc giả định bị invalidated.

### Bài 3: Branch distribution đổi

Benchmark chỉ dùng input hợp lệ; production bắt đầu nhận nhiều input lỗi và exception.

**Câu hỏi:** Branch/exception profile có thể thay đổi ra sao? Làm thế nào phân biệt slowdown do đường lỗi thường xuyên với deoptimization?

**Gợi ý:** Kết hợp JFR, compilation log và tỷ lệ exception.

### Bài 4: Escape analysis

Một object local ban đầu không thoát method. Sau refactor, object được lưu vào một collection dùng chung.

**Câu hỏi:** Scalar replacement/lock elimination có thể thay đổi thế nào trong compilation mới? Vì sao deoptimization cần reconstruct virtual object?

**Gợi ý:** Object graph và trạng thái bytecode phải được khôi phục khi rời compiled code.

### Bài 5: Deoptimization có phải lỗi?

Log ghi uncommon trap ở một hot method sau khi một receiver type hiếm xuất hiện.

**Câu hỏi:** Những thông tin nào cần xem trước khi kết luận đây là vấn đề hiệu năng?

**Gợi ý:** Trap reason, tần suất, recompilation, latency và profile sau trap.

### Bài 6: Benchmark profile không đại diện

Warm-up chỉ dùng một implementation, measurement dùng nhiều implementation.

**Câu hỏi:** Kết quả có thể sai lệch ra sao? Hãy thiết kế lại benchmark bằng JMH với nhiều profile và fork.

**Gợi ý:** Warm-up và measurement phải phản ánh workload mà bạn muốn hiểu.

### Bài 7: Performance giảm nhưng không có deoptimization

Sau deploy, throughput giảm; log không cho thấy deopt tăng.

**Câu hỏi:** Những nguyên nhân khác nào cần kiểm tra? Vì sao không nên mặc định JIT là nguyên nhân?

**Gợi ý:** GC, contention, allocation, CPU, I/O, cache locality và workload complexity.

## 22. Ghi nhớ khi phân tích giả định tối ưu

Khi performance thay đổi, hãy tách ba câu hỏi:

1. **Compiler đã giả định điều gì?** Xem profile về receiver type, branch, null, exception, class hierarchy và escape.
2. **Điều gì đã thay đổi?** So sánh workload, class loading, input distribution, code version và runtime configuration.
3. **Runtime phản ứng thế nào?** Tìm guard failure, uncommon trap, dependency invalidation, deoptimization và recompilation; sau đó đo tác động lên latency/throughput.

JIT tối ưu dựa trên profile để tăng tốc đường chạy phổ biến, nhưng profile không phải hợp đồng bất biến. Guard và dependency giúp phát hiện khi giả định không còn đúng; deoptimization tái tạo trạng thái hợp lệ để chương trình tiếp tục theo ngữ nghĩa Java, còn recompilation có thể tạo code phù hợp với profile mới. Hãy dùng compilation log, JFR, benchmark đại diện và phân tích workload để xác định giả định nào đã thay đổi, thay vì coi mọi deoptimization là lỗi hoặc cố tắt cơ chế hoàn nguyên của JVM.

