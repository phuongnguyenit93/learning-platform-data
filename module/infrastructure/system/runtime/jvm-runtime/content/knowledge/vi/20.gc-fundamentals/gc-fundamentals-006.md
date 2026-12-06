# Giả thuyết thế hệ và trường hợp đối tượng được chuyển vùng

Phần lớn object trong nhiều ứng dụng Java có vòng đời ngắn: chúng được tạo để xử lý một request, tính một kết quả trung gian hoặc chuyển dữ liệu giữa các bước rồi sớm trở nên không còn reachable. Một nhóm nhỏ object sống lâu hơn, chẳng hạn cache, cấu hình, session hoặc dữ liệu được chia sẻ. **Giả thuyết thế hệ** (generational hypothesis) khai thác xu hướng này bằng cách tổ chức heap thành các vùng có vai trò khác nhau và thu gom thường xuyên hơn ở nơi chứa nhiều object mới.

Khi một object còn sống qua một lần young collection, collector có thể sao chép nó sang Survivor region và tăng tuổi của object. Nếu object tiếp tục sống, nó có thể được chuyển sang Old generation. Object cũng có thể được di chuyển giữa các region trong cùng một thế hệ khi collector evacuation hoặc compact heap. Việc chuyển vùng là chi tiết quản lý bộ nhớ của JVM; identity và semantics của object trong Java vẫn được giữ nguyên.

Bài học thuộc chương **Nền tảng GC** của module RUNTIME_JVM_RUNTIME. Module khám phá hoạt động bên trong JVM từ nạp lớp, thực thi, mô hình bộ nhớ và GC đến luồng và quản lý tài nguyên; bài này tập trung vào lý do có generational GC, vòng đời object qua Eden/Survivor/Old, điều kiện promotion, remembered sets và cách đọc bằng chứng khi object được di chuyển.

Sau bài học, bạn có thể:

- Giải thích hai quan sát đứng sau generational hypothesis và giới hạn của giả thuyết.
- Mô tả Eden, Survivor và Old generation trong mô hình generational cổ điển.
- Theo dõi đường đi của object từ allocation đến sống sót, aging và promotion.
- Phân biệt tuổi object, tenuring threshold và promotion.
- Giải thích vì sao object có thể được chuyển vùng sớm hoặc di chuyển trong cùng thế hệ.
- Hiểu vai trò của GC roots, write barriers, card tables và remembered sets.
- Phân biệt object relocation với việc object bị tạo lại hoặc thay đổi identity.
- Nhận diện survivor overflow, promotion pressure, evacuation failure và humongous allocation ở mức phù hợp với collector.
- Đọc unified GC logs và JFR để đánh giá allocation rate, survivor age, promotion và live set.

## 1. Giả thuyết thế hệ là gì?

Generational hypothesis là một quan sát thực nghiệm được dùng để thiết kế garbage collector. Nó thường được diễn đạt qua hai xu hướng:

1. **Phần lớn object chết trẻ:** sau một khoảng thời gian ngắn kể từ khi tạo, nhiều object không còn được tham chiếu.
2. **Object đã sống lâu có xu hướng tiếp tục sống:** object vượt qua nhiều chu kỳ thu gom thường có xác suất tồn tại lâu hơn object mới.

Đây là xu hướng thống kê của nhiều workload, không phải định luật bảo đảm mọi chương trình đều tuân theo. Một ứng dụng có thể tạo nhiều object sống lâu, giữ cache không giới hạn, hoặc có workload mà phần lớn object tồn tại lâu. Khi đó lợi ích và hành vi của generational collection có thể khác dự đoán.

### 1.1. Vì sao giả thuyết này hữu ích?

Nếu phần lớn object chết sớm, collector không cần quét toàn bộ heap trong mỗi lần thu gom. Nó có thể tập trung vào vùng young generation, nơi object mới được cấp phát. Khi collection xảy ra, chỉ cần sao chép các object còn sống sang vùng đích; phần còn lại của vùng nguồn có thể được tái sử dụng nhanh.

Object sống lâu được chuyển dần sang vùng Old generation. Vùng này thường được thu gom ít thường xuyên hơn vì số object còn sống cao hơn và việc xử lý chúng có thể tốn kém hơn.

### 1.2. Lợi ích và trade-off

- Young collection thường xử lý vùng nhỏ hơn heap tổng thể.
- Copying live objects có thể hiệu quả khi tỷ lệ object sống thấp.
- Allocation trong vùng young thường có thể dùng bump-pointer/TLAB rất nhanh.
- Object sống lâu phải được theo dõi và có thể bị copy nhiều lần trước khi promotion.
- Promotion làm tăng áp lực lên Old generation.
- Nếu workload không có tỷ lệ chết trẻ cao, chi phí copy, remembered-set scanning hoặc old-generation collection có thể tăng.

Generational GC tối ưu theo phân bố lifetime, không làm biến mất chi phí quản lý object.

## 2. Mô hình Eden, Survivor và Old generation

Trong mô hình generational cổ điển, heap được chia thành:

- **Young generation:** nơi object mới thường được cấp phát.
- **Eden:** vùng nhận phần lớn allocation mới.
- **Survivor spaces:** vùng giữ object còn sống sau young collection.
- **Old generation (tenured):** vùng giữ object sống lâu hoặc được promotion.

Một số collector chia young generation thành Eden và hai Survivor spaces, thường gọi From-space và To-space. Tên và cách tổ chức cụ thể phụ thuộc collector; không phải mọi JVM đều dùng đúng layout vật lý này.

```mermaid
flowchart TB
    A[Object allocation] --> E[Eden]
    E -->|Young GC: object còn sống| S1[Survivor From]
    S1 -->|Young GC tiếp theo| S2[Survivor To]
    S2 -->|Sống tiếp và đạt điều kiện| O[Old generation]
    E -->|Không còn reachable| X[Memory được tái sử dụng]
    S1 -->|Không còn reachable| X
    S2 -->|Không còn reachable| X
```

Sơ đồ mô tả một đường đi thường gặp. Object có thể được promotion sớm, allocation lớn có thể đi theo đường khác, và collector theo region có thể di chuyển object theo chính sách riêng.

### 2.1. Eden

Eden là vùng nhận phần lớn object allocation mới trong generational collectors cổ điển. Khi Eden còn chỗ, allocation có thể chỉ cần tăng con trỏ cấp phát. Khi Eden không đủ chỗ, JVM có thể kích hoạt young collection để thu hồi object chết và tạo không gian cho allocation tiếp theo.

### 2.2. Survivor spaces

Survivor spaces giữ các object còn sống sau young collection. Trong mô hình copying với hai survivor spaces, một space đóng vai trò From-space (nguồn), space còn lại là To-space (đích). Các object còn sống được copy từ Eden và From-space sang To-space. Sau collection, vai trò hai space được đổi cho chu kỳ tiếp theo.

Hai vùng giúp collector có vùng đích trống để copy object còn sống mà không phải compact tại chỗ. Kích thước survivor và tỷ lệ object sống ảnh hưởng đến số object có thể giữ ở young generation.

### 2.3. Old generation

Old generation giữ object sống lâu hơn hoặc object được collector chuyển sang vùng old theo chính sách. Nó thường được thu gom ít thường xuyên hơn young generation. Với collector theo region như G1, old generation không nhất thiết là một dải địa chỉ liên tục; nó có thể gồm nhiều heap regions được gán vai trò Old.

## 3. Allocation nhanh trong young generation

Nhiều HotSpot collectors cấp phát object trong thread-local allocation buffer (TLAB). TLAB là một đoạn Eden được dành riêng cho thread, giúp phần lớn allocation không cần tranh chấp một con trỏ cấp phát dùng chung.

Ở đường đi nhanh, allocation có thể tương đương:

1. Kiểm tra object có vừa TLAB còn trống không.
2. Lấy địa chỉ hiện tại của con trỏ allocation.
3. Tăng con trỏ theo kích thước object đã căn chỉnh.
4. Khởi tạo header/field theo quy tắc JVM.

Nếu object không vừa TLAB, JVM có thể cấp TLAB mới hoặc dùng đường allocation ngoài TLAB. Allocation ngoài TLAB không đồng nghĩa object chắc chắn được đưa thẳng vào Old generation; nơi cấp phát phụ thuộc collector, kích thước object và chính sách runtime.

### 3.1. Vì sao allocation nhanh quan trọng?

Nhiều ứng dụng tạo rất nhiều object trung gian. Nếu allocation path rẻ và young collection thu hồi object chết hiệu quả, chi phí tổng thể có thể thấp dù allocation rate cao.

Allocation rate cao tự nó không chứng minh memory leak. Cần phân biệt:

- **Allocation rate:** tốc độ tạo object mới.
- **Live set:** lượng object còn reachable sau khi collection hoàn tất.
- **Promotion rate:** tốc độ object được chuyển sang Old generation.
- **Retained growth:** lượng dữ liệu sống lâu tăng qua thời gian.

Một chương trình có allocation rate cao nhưng live set ổn định có thể hoạt động bình thường. Ngược lại, promotion và old-generation occupancy tăng liên tục có thể chỉ ra object bị giữ lâu hoặc cache tăng không giới hạn.

## 4. Một object đi qua young collections như thế nào?

Giả sử thread tạo object `OrderContext` trong Eden. Sau đó object vẫn được giữ bởi một biến cục bộ đang sống hoặc một cấu trúc khác. Khi young GC xảy ra, collector xác định object reachable từ GC roots và các reference từ vùng khác.

Nếu object còn sống, collector có thể copy nó sang Survivor To-space. Tuổi của object được tăng theo chính sách collector. Ở young collection kế tiếp, object còn sống có thể được copy sang Survivor space khác, hoặc được promotion sang Old generation khi đạt điều kiện.

```mermaid
sequenceDiagram
    participant E as Eden
    participant F as Survivor From
    participant T as Survivor To
    participant O as Old generation
    E->>T: Young GC 1: object còn sống, copy
    Note over T: Age tăng
    T->>F: Young GC 2: object còn sống, copy
    Note over F: Age tiếp tục tăng
    F->>O: Đạt điều kiện tenuring/promotion
    Note over O: Object tiếp tục sống trong vùng Old
```

Đây là ví dụ khái niệm. Collector có thể copy object từ nhiều vùng nguồn khác nhau, promotion sớm hơn hoặc di chuyển object theo region policy. Không phải object nào cũng đi qua đủ hai Survivor spaces.

### 4.1. Object chết trong young collection

Nếu object không còn reachable từ bất kỳ GC root nào và không được giữ bởi object reachable khác, collector không cần copy nó sang vùng đích. Không gian của nó được thu hồi khi vùng nguồn được tái sử dụng.

### 4.2. Object sống sót

Object reachable được giữ lại. Trong copying collector, object được copy sang vùng đích và các reference cần thiết được cập nhật để trỏ tới vị trí mới. Object cũ trong vùng nguồn không còn là bản authoritative sau khi relocation hoàn tất.

### 4.3. Object sống lâu

Object sống qua nhiều young collections có thể tiếp tục luân chuyển giữa Survivor spaces. Khi collector quyết định object đã đủ tuổi hoặc survivor space không phù hợp, object có thể được promotion sang Old generation.

## 5. Age, tenuring threshold và promotion

**Age** là thông tin collector dùng để ước lượng object đã sống qua bao nhiêu lần young collection hoặc số chu kỳ liên quan. Age thường được ghi trong object header/metadata theo implementation. Nó không phải trường Java mà ứng dụng đọc trực tiếp.

**Tenuring threshold** là ngưỡng tuổi được dùng trong quyết định chuyển object sang Old generation. Nếu object đạt ngưỡng, collector có thể promotion thay vì copy thêm vào Survivor.

### 5.1. Threshold có thể thay đổi

Không nên mặc định tenuring threshold luôn là một số cố định. Một số collectors, trong đó có HotSpot G1, có thể điều chỉnh threshold dựa trên lượng object sống và mục tiêu giữ Survivor occupancy trong giới hạn. `-XX:MaxTenuringThreshold` đặt mức tối đa trong những collectors/phiên bản hỗ trợ; threshold thực tế có thể thấp hơn.

Ý nghĩa của flag và mức hỗ trợ phụ thuộc collector và JDK. Hãy xác nhận flags trên runtime đang chạy thay vì áp dụng cùng một diễn giải cho mọi collector.

### 5.2. Promotion không chỉ do tuổi

Object có thể được promotion trước khi đạt tuổi tối đa nếu Survivor space không đủ chỗ hoặc chính sách collector cần tạo thêm không gian. Một số collector có cơ chế pretenuring hoặc đường allocation riêng cho object lớn; đây là chính sách implementation, không phải quy tắc chung của Java.

### 5.3. Promotion pressure

Promotion pressure tăng khi nhiều object sống sót và chuyển vào Old generation trong thời gian ngắn. Điều này có thể xảy ra khi:

- Request giữ nhiều object lâu hơn dự kiến.
- Cache hoặc session tăng nhanh.
- Survivor spaces quá nhỏ so với survivor rate.
- Workload tạo nhiều object lớn hoặc object có lifetime dài.
- Tenuring threshold thấp do adaptive policy.
- Collector không có đủ vùng đích để giữ object sống ở young generation.

Promotion rate cao có thể khiến Old generation đầy nhanh và kích hoạt concurrent/mixed/full collection thường xuyên hơn tùy collector.

## 6. Những trường hợp object được chuyển vùng

Object có thể di chuyển vì nhiều lý do khác nhau. Cần phân biệt chuyển thế hệ với relocation giữa các vùng vật lý.

| Trường hợp | Vùng nguồn | Vùng đích có thể gặp | Lý do |
|---|---|---|---|
| Young object sống qua collection đầu | Eden | Survivor | Object còn reachable sau young GC. |
| Object sống qua thêm collection | Survivor From | Survivor To | Object tiếp tục sống nhưng chưa promotion. |
| Object đạt tuổi hoặc survivor thiếu chỗ | Survivor/young | Old | Tenuring/promotion policy. |
| Object lớn | Allocation path tùy collector | Có thể Old/large-object region | Tránh copy object quá lớn nhiều lần hoặc theo chính sách collector. |
| Old object trong compacting collector | Old | Vị trí khác trong Old | Giảm fragmentation hoặc compact vùng nhớ. |
| Object trong region được evacuation | Region nguồn | Region đích khác | Collector thu hồi region nguồn hoặc cân bằng heap. |

Không phải mọi collector đều có Eden/Survivor/Old theo cùng cách. Bảng mô tả các trường hợp thường gặp trong generational hoặc region-based collectors.

### 6.1. Eden sang Survivor

Đây là trường hợp tiêu biểu sau young GC. Object còn reachable trong Eden được copy sang Survivor To-space. Sau khi collection kết thúc, Eden có thể được tái sử dụng cho allocation mới.

### 6.2. Survivor sang Survivor

Object tiếp tục sống qua collection tiếp theo có thể được copy sang Survivor space còn lại. Age tăng và collector đánh giá lại khả năng giữ object trong young generation.

### 6.3. Survivor sang Old: promotion

Khi object đạt tenuring threshold, hoặc survivor space không đủ chỗ, collector có thể chuyển object sang Old generation. Sau đó object có thể được thu gom trong old/mixed/full collection tùy collector.

### 6.4. Old sang Old: compaction hoặc evacuation

Di chuyển không chỉ xảy ra khi object đổi thế hệ. Collector có thể di chuyển object sống trong Old generation sang vị trí hoặc region khác để thu hồi vùng nguồn, giảm fragmentation hoặc hoàn tất evacuation.

Ví dụ, G1 chia heap thành regions. Trong mixed collection, G1 thu gom các young regions và một tập old regions được chọn theo chính sách. Object sống trong region nguồn được evacuation sang region đích; region nguồn có thể được thu hồi. Một object vốn thuộc Old generation có thể vẫn ở Old generation sau khi di chuyển.

### 6.5. Object lớn và humongous allocation

Một object lớn có thể không phù hợp với đường copy qua Survivor như object nhỏ. Với G1, object có kích thước từ khoảng một nửa region trở lên được xử lý như **humongous object**, sử dụng một hoặc nhiều contiguous humongous regions theo quy tắc G1. Ngưỡng và chi tiết phụ thuộc region size/JDK.

Humongous object không phải lúc nào cũng được đưa qua Eden/Survivor như object nhỏ. Nó có thể tạo áp lực lên region availability và dẫn đến collection sớm nếu heap thiếu vùng liên tiếp phù hợp. Không khái quát quy tắc humongous của G1 cho mọi collector.

## 7. Di chuyển object không làm thay đổi identity trong Java

Một moving collector có thể thay đổi địa chỉ vật lý của object. Tuy nhiên, chương trình Java phải quan sát được semantics của cùng một object:

- `==` giữa hai reference đến cùng object vẫn cho kết quả như trước.
- `System.identityHashCode()` phải giữ tính nhất quán theo hợp đồng của Java.
- Monitor/synchronization state vẫn gắn với object đúng cách.
- Các reference từ stack, register, heap fields và runtime structures phải được cập nhật hoặc được xử lý qua cơ chế relocation của collector.

Vì thế, ứng dụng Java không được giả định object có địa chỉ vật lý ổn định. Java reference không phải raw pointer mà ứng dụng có thể giữ rồi dùng sau khi GC di chuyển object.

### 7.1. Forwarding và cập nhật reference

Trong một số moving collectors, khi object được copy, runtime ghi nhận mối liên hệ giữa địa chỉ cũ và địa chỉ mới (ví dụ forwarding information). Collector dùng thông tin này để cập nhật references trong roots và object fields. Các collectors hiện đại có thể dùng load barriers, colored pointers hoặc cơ chế khác; không phải tất cả đều dùng cùng một forwarding-pointer implementation.

### 7.2. GC roots

GC roots là các điểm bắt đầu để xác định object reachable. Chúng thường gồm:

- References trong Java thread stacks và registers.
- Static references/class-related roots.
- JNI global references và các handle runtime.
- Một số VM-internal roots khác.

Collector phải bảo đảm references từ roots trỏ tới object đã được relocation sau khi collection hoàn tất.

### 7.3. Native code và raw address

JNI code phải tuân thủ quy tắc JNI về object references và local/global handles. Không giữ raw address của Java object qua một collection trừ khi API cụ thể cho phép và vùng đó được pin theo đúng contract. Một số JNI APIs có thể pin array hoặc cung cấp pointer trong một khoảng thời gian; phải release đúng cách và không giả định mọi collector luôn pin theo cùng cách.

## 8. Remembered sets, card tables và old-to-young references

Young GC muốn thu gom young generation mà không quét toàn bộ Old generation trong mỗi lần. Nhưng object trong Old generation có thể giữ reference tới object trẻ trong Eden hoặc Survivor.

Ví dụ:

```java
final class Session {
    RequestContext current;
}

// Session sống lâu trong Old generation.
// Mỗi request mới tạo RequestContext trong young generation.
session.current = new RequestContext();
```

Nếu collector chỉ bắt đầu từ thread stacks và các roots mà không xem xét reference từ Old sang Young, nó có thể bỏ sót `RequestContext` còn reachable qua `session.current`.

### 8.1. Write barrier

Runtime chèn write barrier quanh một số reference writes để ghi nhận vùng nhớ có thể chứa reference cần được xét trong collection sau đó. Khi old object được gán reference tới young object, barrier có thể đánh dấu card tương ứng là dirty hoặc cập nhật metadata tương tự.

### 8.2. Card table

Card table chia heap thành các vùng nhỏ gọi là cards. Khi một reference write có thể tạo old-to-young edge, card chứa vị trí ghi có thể được đánh dấu dirty. Young collector chỉ cần scan các dirty cards liên quan thay vì quét toàn bộ Old generation.

### 8.3. Remembered set

Remembered set lưu thông tin về các references đi vào một vùng/region từ những vùng khác. G1 dùng remembered sets ở mức region để biết vùng nào có thể trỏ vào region đang được thu gom. Cấu trúc và cách cập nhật khác nhau giữa collectors.

Write barrier và remembered set là một phần quan trọng giúp generational/region-based collection hoạt động chính xác mà không phải scan toàn heap ở mỗi young collection.

## 9. Young collection, old collection, mixed collection và full GC

Tên gọi và pha GC phụ thuộc collector; cần đọc log đúng JDK. Ở mức khái niệm:

| Loại collection | Phạm vi thường gặp | Ý nghĩa |
|---|---|---|
| Young/minor collection | Young generation hoặc young regions | Thu hồi object chết trẻ và copy object sống sót. |
| Old collection | Old generation/old regions | Thu gom object sống lâu; thuật toán tùy collector. |
| Mixed collection | Young cùng một tập old regions | Thu hồi young và chọn một phần old regions, thường thấy ở G1. |
| Full GC | Phạm vi heap rộng/toàn heap theo collector | Có thể gồm mark/compact hoặc xử lý toàn heap; thường có chi phí lớn. |

Không phải mọi collector dùng cùng thuật ngữ. Ví dụ, G1 có young-only và mixed collections; ZGC/Shenandoah có cơ chế concurrent relocation riêng. Tránh suy ra phạm vi collection chỉ từ một tên gọi nếu chưa xem log và tài liệu collector.

## 10. Khi Survivor space không đủ chỗ

Survivor space có dung lượng hữu hạn. Nếu nhiều object còn sống hơn dự kiến, collector có thể phải promotion sớm để tạo chỗ, điều chỉnh threshold hoặc dùng cơ chế xử lý khác theo collector.

Các dấu hiệu có thể gặp:

- Survivor occupancy cao sau young GC.
- Tenuring threshold giảm.
- Promotion bytes tăng.
- Old generation occupancy tăng nhanh.
- Young GC pause hoặc evacuation cost tăng.

Trong G1, nếu không đủ vùng đích để evacuation object sống, có thể xảy ra evacuation failure/to-space exhaustion. Khi đó một số object/region có thể phải được xử lý bằng đường chậm hơn hoặc dẫn tới full GC tùy tình trạng và phiên bản.

Không nên chỉ tăng Survivor size hoặc tenuring threshold khi chưa biết lifetime distribution. Thay đổi có thể giữ thêm object ở young generation nhưng cũng tăng copy work và ảnh hưởng pause.

## 11. Generational hypothesis có giới hạn

Một số workload không phù hợp với kỳ vọng “đa số object chết trẻ”:

- Cache giữ object trong thời gian dài hoặc không giới hạn.
- Object graph lớn được giữ bởi static reference.
- Session/request context bị giữ lâu hơn dự kiến.
- Batch processing tạo object sống đến cuối batch.
- Large buffers hoặc arrays có lifetime dài.
- Workload streaming giữ một tập object ổn định lớn.

Trong các trường hợp này, object có thể được promotion nhiều, Old generation tăng và collector phải làm việc nhiều hơn ở vùng old. Điều đó không nhất thiết là bug GC; có thể là đặc tính workload hoặc memory retention trong ứng dụng.

### 11.1. Allocation rate cao không đồng nghĩa leak

Nếu allocation rate cao nhưng live set sau GC ổn định và promotion rate thấp, workload có thể chỉ tạo nhiều object ngắn hạn. Nếu old occupancy tăng sau các chu kỳ collection và không giảm về mức ổn định, cần điều tra retained objects, cache, queue và references dài hạn.

### 11.2. Object sống lâu không luôn là vấn đề

Cache hoặc dữ liệu cấu hình có thể cần tồn tại lâu. Câu hỏi là kích thước và lifecycle có được kiểm soát không, có giới hạn capacity/TTL không, và có phù hợp với heap budget không.

## 12. Ví dụ: tạo object ngắn hạn và giữ lại một phần

Chương trình sau tạo nhiều byte arrays ngắn hạn và giữ lại một tỷ lệ nhỏ để mô phỏng object có lifetime dài hơn. Mục tiêu là tạo workload có phân bố lifetime khác nhau để quan sát GC logs.

```java
import java.util.ArrayList;
import java.util.List;

public class GenerationalWorkload {
    private static final List<byte[]> RETAINED = new ArrayList<>();
    private static volatile byte[] transientSink;

    public static void main(String[] args) throws InterruptedException {
        for (int batch = 0; batch < 200; batch++) {
            for (int i = 0; i < 1_000; i++) {
                byte[] payload = new byte[8 * 1024];
                payload[0] = (byte) i;

                if (i % 100 == 0) {
                    RETAINED.add(payload);
                } else {
                    transientSink = payload;
                }
            }

            Thread.sleep(50);
            System.out.println("batch=" + batch
                    + ", retained=" + RETAINED.size());
        }
    }
}
```

Trong mỗi batch, phần lớn payload bị thay thế khỏi `transientSink` và có thể trở thành unreachable; một phần nhỏ được giữ trong `RETAINED`. Static list làm các payload retained tiếp tục reachable cho đến khi chương trình kết thúc.

Chương trình có thể tạo vài GB allocation tổng cộng trong suốt vòng chạy nhưng live set phụ thuộc phần retained và runtime overhead. Hãy giảm số batch hoặc kích thước payload nếu máy thử nghiệm có heap nhỏ. Không dùng kết quả từ một lần chạy làm con số cố định cho mọi JDK/collector.

### 12.1. Biên dịch và chạy với G1

```bash
javac GenerationalWorkload.java
java -XX:+UseG1GC -Xms256m -Xmx256m \
  -Xlog:gc*,gc+age=trace:file=gc.log:time,uptime,level,tags \
  GenerationalWorkload
```

G1 là region-based generational collector. Log có thể cho biết young/mixed collection, heap region usage, age distribution và các thông tin khác tùy JDK. Các tag/level có thể khác giữa build; xác nhận bằng:

```bash
java -Xlog:help
```

### 12.2. Quan sát điều gì?

- Số lần young collection và thời gian pause.
- Eden/Survivor/Old region occupancy trước và sau collection.
- Age table và tenuring threshold nếu log cung cấp.
- Promotion/old-region growth.
- Heap occupancy sau collection và xu hướng live set.
- Có mixed collection hoặc full GC hay không.

Đừng giả định mọi payload được giữ lại sẽ được promotion sau đúng N collections. Tenuring threshold có thể thích nghi; workload, survivor capacity và collector policy quyết định kết quả thực tế.

## 13. Đọc GC log để theo dõi tuổi và promotion

HotSpot unified logging cho phép chọn tag cụ thể. Một điểm bắt đầu hữu ích là:

```bash
-Xlog:gc*,gc+age=trace
```

Có thể ghi ra file:

```bash
-Xlog:gc*,gc+age=trace:file=gc.log:time,uptime,level,tags
```

Trước khi diễn giải, hãy xác nhận collector, JDK version, heap size và flags thực tế:

```bash
jcmd <pid> VM.version
jcmd <pid> VM.flags -all
jcmd <pid> GC.heap_info
```

### 13.1. Age table

Một số HotSpot collectors có thể ghi age table cho object sống sót ở young collection. Age table cho biết lượng bytes được thống kê theo tuổi, giúp đánh giá object đang ở lại young generation bao lâu.

Nếu nhiều bytes tập trung ở age thấp rồi biến mất, workload có thể có nhiều object chết trẻ. Nếu lượng bytes ở các age cao lớn và threshold giảm, survivor pressure hoặc adaptive tenuring policy có thể đang tác động.

Không phải mọi collector hoặc JDK đều ghi cùng format. Hãy đọc tag và thông tin đúng phiên bản.

### 13.2. Promotion và Old generation

Theo dõi old occupancy sau collection, số bytes được promotion nếu log cung cấp, và tần suất old/mixed/full collections. Promotion rate cao kéo dài có thể làm old generation đầy nhanh hơn tốc độ collector thu hồi object chết.

### 13.3. Log minh họa (không phải output cố định)

```text
[gc] Pause Young (Normal) ...
[gc,age] Desired survivor size ... new threshold ...
[gc,heap] Eden regions: ... -> ...
[gc,heap] Survivor regions: ... -> ...
[gc,heap] Old regions: ... -> ...
```

Các dòng trên chỉ minh họa nhóm thông tin cần tìm, không phải output nguyên văn được bảo đảm của mọi JDK. Trong log thật, hãy xem thời điểm, cause, heap before/after, age table và pause duration cùng nhau.

## 14. Quan sát bằng Java Flight Recorder

JFR có thể ghi event về GC, heap summary, allocation và GC phases. Event names, fields và cấu hình mặc định thay đổi theo JDK/profile.

Khởi động recording:

```bash
jcmd <pid> JFR.start name=gc-study settings=profile duration=120s filename=gc-study.jfr
```

Đọc tổng quan:

```bash
jfr summary gc-study.jfr
jfr metadata gc-study.jfr
```

Tùy runtime, các event hữu ích có thể gồm:

- `jdk.GarbageCollection`: collection start/end và loại/cause theo metadata.
- `jdk.GCHeapSummary`: heap usage tại các mốc liên quan GC.
- `jdk.GCPhasePause`: các pha pause nếu profile ghi.
- `jdk.ObjectAllocationInNewTLAB` và `jdk.ObjectAllocationOutsideTLAB`: allocation samples/events nếu được bật.
- `jdk.GCConfiguration`: cấu hình GC khi recording hỗ trợ.

Kiểm tra metadata trước khi in event:

```bash
jfr print --events jdk.GarbageCollection,jdk.GCHeapSummary,jdk.GCPhasePause gc-study.jfr
```

JFR allocation events thường là sampling hoặc phụ thuộc recording settings; không phải mọi allocation đều được ghi. Dùng chúng để tìm allocation hot spots, không cộng trực tiếp event count thành tổng allocation tuyệt đối nếu event semantics không cho phép.

## 15. Đọc dấu hiệu và đặt giả thuyết

| Quan sát | Giả thuyết cần kiểm tra |
|---|---|
| Young GC thường xuyên nhưng pause ngắn, old occupancy ổn định | Allocation rate cao nhưng object chết trẻ; có thể là workload bình thường. |
| Survivor occupancy cao và tenuring threshold giảm | Nhiều object sống sót hoặc survivor capacity bị áp lực. |
| Promotion bytes tăng qua nhiều chu kỳ | Object sống lâu hơn hoặc bị promotion sớm; kiểm tra retention và lifetime. |
| Old occupancy tăng sau mỗi chu kỳ và không ổn định | Có thể có retained growth, cache/queue tăng hoặc workload tạo object sống lâu. |
| Mixed/full collection tăng | Old generation có thể chịu áp lực; xem live set, fragmentation và collector policy. |
| Evacuation failure/to-space exhaustion | Không đủ vùng đích cho object sống; cần xem heap headroom, fragmentation và allocation pressure. |
| Humongous regions tăng trong G1 | Nhiều object lớn hoặc array lớn; kiểm tra kích thước allocation và lifetime. |
| Allocation rate cao nhưng post-GC live set ổn định | Có thể chỉ là temporary allocation; không kết luận memory leak. |

Một dấu hiệu đơn lẻ không đủ kết luận. Đối chiếu GC logs, JFR, heap histogram/dump khi cần và metrics ứng dụng theo cùng khoảng thời gian.

## 16. Quy trình điều tra promotion pressure

Khi Old generation tăng nhanh hoặc mixed/full GC xảy ra thường xuyên:

1. **Ghi baseline:** JDK, collector, heap size, flags, request rate và workload.
2. **Thu GC logs:** dùng `gc*` và `gc+age` tags nếu runtime hỗ trợ.
3. **Đo allocation rate:** xác định ứng dụng tạo bao nhiêu dữ liệu mới mỗi giây.
4. **Đo live set:** so sánh heap occupancy sau collection, không chỉ heap usage trước GC.
5. **Xem age distribution:** object sống qua bao nhiêu young collections và threshold thay đổi ra sao.
6. **Theo dõi promotion:** bytes/regions chuyển sang Old generation qua từng chu kỳ.
7. **Tìm retention paths:** cache, static collections, queues, listeners, ThreadLocal, session hoặc request backlog.
8. **Kiểm tra object lớn:** arrays, buffers và G1 humongous allocations.
9. **Đối chiếu JFR/heap analysis:** tìm class allocation nhiều và object retained lớn.
10. **Thay đổi một yếu tố:** giới hạn cache/queue, rút ngắn lifetime, điều chỉnh allocation pattern hoặc GC configuration có kiểm soát.
11. **Đo lại:** so promotion rate, old occupancy, GC pause, throughput và p95/p99 latency.

Không nên bắt đầu bằng cách tăng heap hoặc chỉnh tenuring threshold khi chưa hiểu object lifetime. Heap lớn hơn có thể trì hoãn triệu chứng mà không giải quyết retention.

## 17. Các collector không di chuyển object theo cùng một cách

Generational hypothesis là ý tưởng thiết kế, không phải layout bắt buộc của JVM specification. Các collectors có thuật toán khác nhau:

- **Serial GC:** dùng các pha stop-the-world; young collection có thể dùng copying và old collection có thể compact.
- **Parallel GC:** tối ưu throughput bằng nhiều worker; generational layout cổ điển với young/old generation.
- **G1:** chia heap thành regions, dùng young-only và mixed collections; evacuation di chuyển live objects khỏi các region được thu gom.
- **ZGC/Shenandoah:** dùng các kỹ thuật concurrent relocation và barrier khác nhau; generational modes/capabilities phụ thuộc JDK và cấu hình.

Vì vậy, Eden/Survivor/Old là mô hình hữu ích nhưng không nên áp đặt chi tiết của một collector lên collector khác. Với region-based collector, “chuyển vùng” có thể chỉ là di chuyển từ region này sang region khác mà không đổi thế hệ.

## 18. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Mọi object đều bắt đầu ở Eden. | Đây là đường allocation phổ biến trong nhiều generational collectors; object lớn và collector-specific paths có thể khác. |
| Mọi object sống qua một young GC đều vào Survivor. | Collector có thể promotion sớm hoặc dùng đường riêng cho object lớn. |
| Object phải qua đủ N lần Survivor mới được promotion. | Threshold có thể thích nghi; survivor space và policy có thể khiến promotion sớm. |
| Tenuring threshold luôn cố định. | Một số collectors điều chỉnh threshold theo survivor occupancy và workload. |
| Promotion là object được tạo lại. | Promotion là di chuyển object sống sang vùng quản lý khác; identity Java được giữ nguyên. |
| Object chỉ di chuyển khi đổi thế hệ. | Compaction/evacuation có thể di chuyển object trong cùng thế hệ hoặc giữa regions. |
| Young GC không cần quan tâm Old generation. | Old-to-young references phải được tìm qua remembered sets/card tables hoặc cơ chế tương đương. |
| `-Xmx` cho biết toàn bộ memory JVM. | Nó giới hạn heap; native memory, stacks, direct buffers và kernel resources nằm ngoài heap. |
| Allocation rate cao nghĩa là memory leak. | Cần xem live set và retained growth sau GC. |
| Mọi GC log có cùng format. | Unified logging tags, fields và event details phụ thuộc JDK/collector. |
| G1 humongous threshold áp dụng cho mọi collector. | Đây là chính sách riêng của G1 dựa trên region size. |
| Java object address luôn ổn định. | Moving GC có thể đổi địa chỉ; JVM cập nhật references và giữ semantics Java. |

## 19. Checklist đọc log và đánh giá object lifetime

Khi đánh giá generational behavior, hãy kiểm tra:

1. Collector và JDK version là gì?
2. Heap có generational layout cổ điển hay region-based layout?
3. Allocation rate và TLAB refill/allocation ngoài TLAB thay đổi thế nào?
4. Young collection frequency và pause duration ra sao?
5. Survivor occupancy sau collection có ổn định không?
6. Age distribution và tenuring threshold thay đổi thế nào?
7. Promotion rate và Old occupancy có tăng liên tục không?
8. Có evacuation failure, to-space exhaustion hoặc humongous allocation pressure không?
9. Post-GC live set ổn định hay tăng dần?
10. Object được giữ bởi cache, static field, queue, listener, ThreadLocal hoặc session nào?
11. Có object lớn hoặc array lớn sống lâu không?
12. JFR/heap evidence có hỗ trợ giả thuyết về allocation/retention không?
13. Sau thay đổi, throughput, pause, promotion và tail latency có cải thiện không?

## 20. Tự kiểm tra

**Tình huống 1:** Một object được tạo trong Eden và không còn reference nào khi young GC xảy ra. Collector cần làm gì với object đó?

**Gợi ý:** Không cần copy object sang vùng đích; vùng nguồn có thể được tái sử dụng sau collection.

**Tình huống 2:** Một object sống qua hai young collections. Nó có chắc chắn được promotion ở lần thứ ba không?

**Gợi ý:** Không. Quyết định phụ thuộc age, tenuring threshold, survivor capacity và policy của collector.

**Tình huống 3:** Survivor occupancy cao và threshold giảm. Điều gì có thể xảy ra?

**Gợi ý:** Nhiều object có thể được promotion sớm hơn để giảm áp lực Survivor space.

**Tình huống 4:** Một object trong Old generation được G1 evacuation sang region khác nhưng vẫn là object sống lâu. Đây có phải promotion không?

**Gợi ý:** Không nhất thiết. Nó có thể chỉ là relocation giữa các Old regions; promotion là chuyển từ young sang old.

**Tình huống 5:** Old object giữ reference đến young object. Vì sao young GC cần remembered set/card table?

**Gợi ý:** Nếu không xét old-to-young edge, collector có thể bỏ sót young object còn reachable qua Old generation.

**Tình huống 6:** Allocation rate cao nhưng post-GC live set không tăng. Có thể kết luận leak không?

**Gợi ý:** Không. Nhiều object có thể chỉ sống ngắn và được thu hồi hiệu quả.

**Tình huống 7:** Một array lớn tạo nhiều G1 humongous regions. Nên kiểm tra gì?

**Gợi ý:** Kích thước array, tần suất allocation, lifetime, region size và khả năng phân mảnh/thiếu vùng liên tiếp.

**Tình huống 8:** Object chuyển địa chỉ sau GC. Vì sao `==` giữa hai reference đến object đó vẫn đúng?

**Gợi ý:** JVM cập nhật references/relocation metadata và giữ object identity theo semantics Java; ứng dụng không quan sát raw address.

## Kết luận

Generational hypothesis khai thác xu hướng nhiều object chết trẻ và một nhóm nhỏ sống lâu. Trong mô hình cổ điển, object mới thường được cấp phát ở Eden; object còn reachable sau young GC được copy sang Survivor, tăng tuổi và có thể được promotion sang Old generation khi đạt threshold hoặc khi Survivor thiếu chỗ. Object cũng có thể được di chuyển giữa các regions trong cùng thế hệ do evacuation hoặc compaction; object lớn có thể theo đường allocation riêng, chẳng hạn humongous regions của G1. Moving GC thay đổi vị trí vật lý nhưng phải giữ nguyên identity và cập nhật references, đồng thời dùng write barriers/remembered sets để phát hiện old-to-young edges. Muốn hiểu promotion pressure, hãy kết hợp allocation rate, age distribution, survivor occupancy, promotion, post-GC live set, GC logs và JFR thay vì suy luận từ một con số heap usage đơn lẻ.
