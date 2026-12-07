# Luồng dữ liệu tĩnh và luồng dữ liệu động

## 1. Cùng là dataflow, vì sao cần hai cách tổ chức thực thi?

Trong **DATAFLOW_PROGRAMMING**, một chương trình được biểu diễn bằng các tác vụ (nút/actor) và luồng dữ liệu đi qua những quan hệ phụ thuộc giữa chúng. Tác vụ được kích hoạt khi có đầu vào phù hợp, thay vì chỉ dựa vào vị trí câu lệnh trong chương trình. Mô hình này hỗ trợ pipeline, ghép luồng, thực thi song song, xử lý phân tán và các API như `CompletableFuture` hoặc Reactive Streams.

Hãy so sánh hai hệ thống:

- **Bộ xử lý ảnh theo công đoạn cố định:** mỗi ảnh lần lượt được giải mã, đổi kích thước và mã hóa. Mỗi lần chạy, số đơn vị dữ liệu mà từng công đoạn đọc/ghi là cố định và quan hệ giữa các công đoạn đã biết trước. Ta có thể lập kế hoạch chạy lặp lại.
- **Bộ xử lý đơn hàng theo sự kiện:** có đơn hàng cần xác minh bổ sung, có đơn bỏ qua bước này; giá vận chuyển đến lúc nào tùy dịch vụ ngoài; số sự kiện của từng đơn cũng khác nhau. Hệ thống phải quyết định tại thời điểm chạy tác vụ nào đã đủ dữ liệu và nhánh nào thực sự cần thực hiện.

Ví dụ thứ nhất thuận lợi cho **dataflow tĩnh (static dataflow)**; ví dụ thứ hai cần **ngữ nghĩa động (dynamic dataflow)** ở ít nhất một phần pipeline. Tuy nhiên, hai từ *tĩnh* và *động* còn được dùng với nhiều nghĩa trong tài liệu kỹ thuật. Muốn thiết kế chính xác, cần phân biệt những đặc tính nào của đồ thị và bộ thực thi đang thay đổi.

Sau bài học, bạn sẽ có thể giải thích khác biệt giữa dataflow tĩnh và động, phân tích điều kiện kích hoạt cùng vai trò của token, nhận biết khi nào có thể lập lịch trước, xây dựng ví dụ bằng Java và chọn mô hình dựa trên nhu cầu thực tế.

## 2. Làm rõ thuật ngữ: ba trục độc lập

Một hệ thống dataflow có **đồ thị có hướng** \(G=(V,E)\): nút \(V\) thực hiện tác vụ; cạnh \(E\) biểu diễn đường truyền dữ liệu hoặc quan hệ phụ thuộc. Khi nói tĩnh/động, ít nhất ba trục sau có thể được nhắc tới:

| Trục | Trường hợp tĩnh | Trường hợp động |
|---|---|---|
| **Cấu trúc đồ thị** | Tập nút và cạnh được xác định trước | Nút/cạnh có thể được tạo, thay hoặc loại bỏ lúc chạy |
| **Tốc độ token (rates)** | Mỗi lần kích hoạt đọc/ghi số token cố định, đã biết | Số token đọc/ghi phụ thuộc dữ liệu, trạng thái hoặc điều kiện |
| **Lập lịch và phiên kích hoạt** | Có thể lập kế hoạch/chuỗi kích hoạt trước trong các giả định phù hợp | Chọn nút và phiên xử lý đang sẵn sàng dựa trên token/sự kiện thực tế |

**Không nên đồng nhất ba trục này.** Đồ thị có thể hoàn toàn cố định nhưng vẫn chứa nút `filter` phát 0 hoặc 1 phần tử tùy dữ liệu; đó là tốc độ token động. Ngược lại, pipeline truyền nhiều bản ghi theo thời gian không nhất thiết là dataflow động: một đồ thị tĩnh với tốc độ token cố định có thể chạy lặp vô hạn trên dòng dữ liệu.

Trong lý thuyết và hệ thống xử lý tín hiệu, **Synchronous Dataflow (SDF)** là một mô hình tĩnh tiêu biểu với số token tiêu thụ/sinh ra cố định ở mỗi lần kích hoạt. **Dynamic Dataflow (DDF)** thường cho phép quy tắc kích hoạt hoặc số token thay đổi theo dữ liệu. Trong kiến trúc máy tính dataflow cổ điển, các thuật ngữ *static dataflow* và *dynamic dataflow* còn mô tả cách cho phép **một hay nhiều phiên thực thi đồng thời** của một nút, dùng token gắn thẻ (*tagged tokens*) để ghép đúng phiên. Hai cách dùng có liên quan nhưng không đồng nghĩa hoàn toàn.

Trong bài này, ta dùng mô hình tĩnh/động theo **ngữ nghĩa thực thi và tốc độ token**, đồng thời chỉ ra khi nào sự thay đổi cấu trúc hoặc nhiều phiên chạy đồng thời ảnh hưởng đến kết luận.

## 3. Dataflow tĩnh: biết trước lượng dữ liệu và quan hệ phụ thuộc

Ở một mô hình tĩnh như SDF, ta giả định:

1. **Các actor và cạnh đã biết:** pipeline có cấu trúc xác định trước cho phiên bản chương trình đang chạy.
2. **Số token trên mỗi cạnh cho mỗi lần kích hoạt đã biết:** actor tiêu thụ \(c_e\) token và sinh \(p_e\) token theo tốc độ cố định trên từng cạnh \(e\).
3. **Quy tắc kích hoạt xác định được từ số token:** actor chỉ chạy khi đủ số token bắt buộc và có điều kiện tài nguyên phù hợp.
4. **Có thể phân tích lịch tuần hoàn nếu hệ thống nhất quán và khả thi:** xác định actor chạy bao nhiêu lần để cân bằng token; sau đó tìm lịch hợp lệ về thứ tự và bộ đệm.

Điểm mạnh là có thể phân tích **tính nhất quán, nhu cầu bộ nhớ, lịch chạy và thông lượng tiềm năng** trước khi nhận dữ liệu cụ thể. Đây là lý do SDF thường phù hợp với xử lý tín hiệu số, xử lý media và các pipeline có tỷ lệ dữ liệu ổn định.

### 3.1. Ví dụ với hai actor có tốc độ token khác nhau

Xét pipeline:

```mermaid
flowchart LR
    A["Actor A\nSinh 2 token/lượt"] -->|"Mỗi A sinh 2; mỗi B lấy 3"| B["Actor B\nNhận 3 token/lượt"]
```

Giả sử cạnh ban đầu không có token. Mỗi lần A chạy, nó đưa **2 token** vào hàng đợi. Mỗi lần B chạy, nó cần **3 token** và lấy 3 token khỏi hàng đợi. Gọi \(q_A\) và \(q_B\) là số lượt kích hoạt trong một chu kỳ lặp. Để sau chu kỳ số token trên cạnh trở về giá trị ban đầu, cần:

\[
2q_A = 3q_B.
\]

Nghiệm nguyên dương nhỏ nhất là \(q_A=3\), \(q_B=2\). Một lịch hợp lệ:

```text
Thứ tự:          A    A    B    A    B
Số token còn:    2    4    1    3    0
```

| Bước | Actor | Token trước | Biến động | Token sau |
|---|---|---:|---:|---:|
| 1 | A | 0 | +2 | 2 |
| 2 | A | 2 | +2 | 4 |
| 3 | B | 4 | −3 | 1 |
| 4 | A | 1 | +2 | 3 |
| 5 | B | 3 | −3 | 0 |

Trong mô hình đơn giản này, lịch đạt **mức đệm lớn nhất 4 token** và có thể lặp lại. Một lịch `A A A B B` cũng cân bằng nhưng cần mức đệm tối đa 6 token. Vì vậy, ngay cả khi số lượt chạy trong một chu kỳ đã biết, **thứ tự chạy vẫn ảnh hưởng nhu cầu bộ đệm**.

Lưu ý: phương trình cân bằng chỉ xác định tỷ lệ số lượt kích hoạt; nó **không tự bảo đảm** tồn tại lịch hợp lệ khi đồ thị có chu trình, không đủ token khởi tạo hoặc có ràng buộc bộ đệm. Phải xét thêm khả năng tiến triển và tài nguyên.

### 3.2. Dạng tổng quát của phương trình cân bằng

Với một cạnh \(e\) đi từ actor \(u\) sang actor \(v\), trong một chu kỳ ổn định:

\[
p_e\,q_u = c_e\,q_v.
\]

Trong đó \(p_e\) là số token \(u\) sinh trên \(e\) mỗi lần chạy; \(c_e\) là số token \(v\) lấy từ \(e\) mỗi lần chạy. Lập một hệ phương trình cho các cạnh sẽ cho biết tỷ lệ số lượt chạy nếu tìm được nghiệm dương thích hợp.

Từ nghiệm và điều kiện token ban đầu, ta có thể tìm **lịch tĩnh** (*static schedule*) hoặc **lịch tuần hoàn** (*periodic schedule*). Nếu không có lịch thực thi được, số token bị thiếu, bộ đệm hữu hạn hoặc chu trình phụ thuộc có thể làm actor chờ mãi.

### 3.3. Tĩnh không đồng nghĩa tuần tự

```mermaid
flowchart LR
    I["Input"] --> F["Filter chuẩn hóa cố định"]
    F --> X["Trích đặc trưng X"]
    F --> Y["Trích đặc trưng Y"]
    X --> J["Ghép kết quả"]
    Y --> J
    J --> O["Output"]
```

Hai nhánh `X` và `Y` có thể chạy song song nếu không phụ thuộc nhau. Bộ lập lịch có thể lập trước các nhóm actor độc lập, dùng nhiều lõi CPU hoặc nhiều thiết bị, đồng thời giữ nguyên quan hệ phụ thuộc. Vì thế, **tính tĩnh nói về khả năng phân tích trước**, không có nghĩa “mỗi lần chỉ được chạy một tác vụ”.

## 4. Dataflow động: điều kiện thực thi do dữ liệu quyết định

Trong dataflow động, bộ thực thi phải sử dụng **thông tin xuất hiện trong lúc chạy** để quyết định tác vụ nào có thể kích hoạt. Các nguồn động thường gặp gồm:

- **Nhánh điều kiện:** chỉ một phần pipeline được chọn tùy giá trị đầu vào.
- **Số lượng token thay đổi:** `filter` có thể tạo 0 hoặc 1 token; `flatMap` có thể tạo nhiều phần tử; vòng lặp có số lượt chưa biết trước.
- **Dữ liệu đến không đồng bộ:** tác vụ phụ thuộc API, mạng, thiết bị hoặc người dùng với độ trễ thay đổi.
- **Ghép theo khóa, cửa sổ hoặc sự kiện kết thúc:** actor chỉ chạy khi có bộ token phù hợp cùng `requestId`, cửa sổ đã đóng hoặc đã nhận watermark.
- **Nhiều phiên đồng thời:** cùng nút xử lý nhiều đơn hàng; token phải mang định danh phiên/lượt để không bị ghép sai.

Ví dụ, một hệ thống xử lý hồ sơ: hồ sơ bình thường chuyển thẳng tới duyệt, hồ sơ có rủi ro cần chạy thêm bước xác minh ngoài. Cấu trúc đồ thị có thể **định nghĩa trước** nhưng **đường đi của từng token phụ thuộc vào dữ liệu**.

```mermaid
flowchart LR
    I["Nhận hồ sơ"] --> C{"Cần xác minh thêm?"}
    C -->|"Có"| V["Xác minh bổ sung"]
    C -->|"Không"| P["Đi thẳng"]
    V --> M["Hợp nhất lựa chọn"]
    P --> M
    M --> R["Kết quả"]
```

Với **một hồ sơ**, chỉ một trong hai nhánh `V` và `P` thường tạo token. Nếu nút hợp nhất `M` được triển khai như **AND-join đợi token từ cả hai nhánh**, pipeline sẽ treo vì nhánh không được chọn không bao giờ phát dữ liệu. `M` ở đây cần **merge theo lựa chọn** hoặc ngữ nghĩa khác cho biết nhánh nào đã hoạt động. Đây là khác biệt cốt lõi của quy tắc kích hoạt, không phụ thuộc việc mũi tên có thay đổi hay không.

### 4.1. Token gắn thẻ cho nhiều phiên chạy

Cho hai hồ sơ `H-01` và `H-02` đi qua cùng actor `Duyệt`:

```text
token(verify, H-02) đến trước
token(base,   H-01) đến sau
token(base,   H-02) đến tiếp
token(verify, H-01) đến cuối
```

Nếu actor cần `base` và `verify` của **cùng hồ sơ**, không được ghép token đầu tiên với token thứ hai chỉ vì chúng là hai cổng còn thiếu. Trong một hệ thống dataflow động hỗ trợ nhiều phiên, token có thể mang **tag** như `(nodeId, requestId, iteration, port)` để xác định phép tính/phiên cần kích hoạt.

Một dạng điều kiện sẵn sàng của `AND-join` với khóa `k`:

\[
ready(v,k) \iff \bigwedge_{p\in required(v,k)}\mathrm{count}(v,p,k)\ge 1.
\]

Tập cổng `required(v,k)` thậm chí có thể phụ thuộc đường đi được chọn. Điều kiện này chỉ minh họa quy tắc đợi đủ cổng; một nút `merge` lại có thể chạy khi **ít nhất một cổng** chứa token hợp lệ. Bộ thực thi phải **đặt chỗ hoặc tiêu thụ nguyên tử** bộ token đã chọn để tránh hai worker cùng sử dụng một token cho hai lượt chạy ngoài ý muốn.

### 4.2. Mô hình dynamic dataflow cổ điển và nhiều lượt kích hoạt

Trong kiến trúc dataflow cổ điển, một mô hình **static dataflow** đơn giản có thể giới hạn mỗi cạnh ở một token hoặc chỉ cho phép một phiên đang hoạt động của một nút; vòng lặp và các lời gọi chồng nhau vì thế khó thực hiện đồng thời. **Dynamic dataflow** cho phép nhiều token của những phiên/lượt khác nhau tồn tại trên cùng tuyến dữ liệu và dùng thẻ để ghép đúng đối số. Đây là một **ý nghĩa kiến trúc** của “dynamic”, khác với định nghĩa “số token sinh ra thay đổi theo dữ liệu” của một số mô hình xử lý luồng.

Các khái niệm đều hướng tới cùng một câu hỏi: **có thể biết trước một lịch kích hoạt duy nhất hay phải nhận diện từng bộ token khi dữ liệu đến?** Nhiều bộ thực thi thực tế dùng một đồ thị tĩnh về cấu trúc, nhưng kích hoạt tác vụ theo dữ liệu và hỗ trợ nhiều phiên bất đồng bộ.

## 5. So sánh trực tiếp hai mô hình

| Khía cạnh | Dataflow tĩnh (ví dụ SDF) | Dataflow động (ví dụ DDF theo dữ liệu) |
|---|---|---|
| Số token mỗi lượt actor | Cố định, biết trước | Có thể biến đổi theo dữ liệu/trạng thái |
| Thời điểm actor đủ điều kiện | Dựa trên số token được mô tả cố định | Còn phụ thuộc guard, khóa, nhánh, cửa sổ, thông điệp thực tế |
| Khả năng lập lịch trước | Có thể tìm lịch tuần hoàn khi các điều kiện cho phép | Thường cần lập lịch khi chạy; một số phần vẫn lập lịch trước được |
| Phân tích bộ đệm | Có thể tính hoặc ước lượng ràng buộc rõ hơn | Phụ thuộc lượng sự kiện, nhánh và tốc độ đến thực tế |
| Số phiên đồng thời | Tùy runtime; không nhất thiết chỉ một phiên | Thường cần quản lý nhiều phiên/khóa song song |
| Phù hợp | DSP, pipeline định kỳ, chuyển đổi media ổn định | Xử lý sự kiện, nghiệp vụ có điều kiện, API bất đồng bộ |
| Đánh đổi | Dễ tối ưu nhưng kém linh hoạt khi tốc độ token thay đổi | Linh hoạt hơn nhưng cần đồng bộ, quan sát và kiểm soát tài nguyên |

**Không có mô hình nào luôn nhanh hơn.** Dataflow tĩnh giảm chi phí điều phối khi lịch có thể chuẩn bị trước. Dataflow động cho phép tránh công việc không cần thiết và phản ứng với dữ liệu thực tế, nhưng chi phí ghép token, lưu trạng thái, hàng đợi và lập lịch có thể tăng. Hiệu năng còn phụ thuộc kích thước tác vụ, song song hóa, tốc độ mạng và bộ đệm.

## 6. Cách bộ lập lịch hoạt động

### 6.1. Lịch tĩnh

Với đồ thị có tốc độ token cố định, sau khi chứng minh được chu kỳ hợp lệ, runtime có thể lặp lịch:

```text
schedule = [A, A, B, A, B]  // mô hình 2 token / 3 token
while còn yêu cầu xử lý:
    for actor in schedule:
        chờ nếu cần dữ liệu hoặc tài nguyên theo hợp đồng
        chạy actor
```

Kế hoạch có thể được triển khai thành mã vòng lặp, các bảng lịch hoặc nhóm tác vụ song song. Nếu một nguồn bên ngoài tạm chưa cung cấp dữ liệu, **lịch được xác định trước vẫn có thể phải chờ dữ liệu**; “lịch tĩnh” không có nghĩa thời gian hoàn tất luôn cố định.

### 6.2. Lịch động

Với đầu vào và nhánh thay đổi, runtime có thể duy trì inbox theo cổng/khóa, tập lượt sẵn sàng và hàng đợi worker:

```text
onToken(node, port, key, token):
    lưu token vào inbox[node, port, key]
    while firingRule(node, key, inbox) xác định được một bộ đầu vào hợp lệ:
        đặt chỗ bộ token phù hợp, không dùng lại ngoài hợp đồng
        đưa invocation(node, key, reservedTokens) vào readyQueue

onWorkerAvailable():
    chọn invocation hợp lệ theo tài nguyên/ưu tiên
    thực thi actor và xử lý thành công, lỗi hoặc hủy
    phát token đầu ra kèm khóa tương quan
    giải phóng tài nguyên và cập nhật trạng thái
```

Không thể dùng đơn thuần `inDegree(node) == số token đã nhận` cho streaming động: hai token trên **cùng cổng**, hoặc token thuộc **hai hồ sơ khác nhau**, không thể thay thế token thiếu ở cổng còn lại. Khi xử lý song song, kiểm tra quy tắc và đặt chỗ token phải được bảo vệ bởi đồng bộ, actor theo khóa hoặc cơ chế nguyên tử phù hợp.

Một số hệ thống dùng **lập lịch lai**: đặt lịch cố định cho các công đoạn nội bộ có tốc độ ổn định, nhưng dùng lập lịch động tại nơi phát sinh nhánh điều kiện, API bất đồng bộ hoặc đường truyền phân tán.

## 7. Java: điều kiện dữ liệu tạo nhánh xử lý bất đồng bộ

Ví dụ sau sử dụng `CompletableFuture` để minh họa **đồ thị tác vụ được mở rộng theo kết quả tại runtime**. Sau bước kiểm tra ban đầu, hệ thống chỉ tạo future xác minh thêm khi hồ sơ bị đánh dấu cần kiểm tra. Đây là một kỹ thuật thực tế của lập trình dataflow động, dù `CompletableFuture` **không phải** một máy DDF tổng quát với token có tag và hàng đợi tự quản lý.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class DynamicDataflowDemo {
    static CompletableFuture<String> process(
            String requestId, boolean needsReview, ExecutorService pool) {

        CompletableFuture<String> validated =
                CompletableFuture.supplyAsync(
                        () -> "validated:" + requestId, pool);

        return validated
                .thenCompose(result -> {
                    if (!needsReview) {
                        return CompletableFuture.completedFuture(result);
                    }
                    // Chỉ tạo tác vụ bất đồng bộ này khi nhánh được chọn.
                    return CompletableFuture.supplyAsync(
                            () -> result + ":reviewed", pool);
                })
                .thenApply(result -> "done:" + result);
    }

    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            CompletableFuture<String> a = process("H-01", false, pool);
            CompletableFuture<String> b = process("H-02", true, pool);

            CompletableFuture.allOf(a, b).join();
            System.out.println(a.join()); // done:validated:H-01
            System.out.println(b.join()); // done:validated:H-02:reviewed
        } finally {
            pool.shutdown();
        }
    }
}
```

Biên dịch và chạy với JDK 17 trở lên:

```bash
javac DynamicDataflowDemo.java
java DynamicDataflowDemo
```

Trong ví dụ:

1. `validated` là phụ thuộc chung cho mọi hồ sơ.
2. `thenCompose` chọn **future tiếp theo** theo giá trị điều kiện của từng hồ sơ; kết quả bất đồng bộ được nối phẳng thành một future thay vì thành `Future<Future<T>>`.
3. Nhánh `H-01` bỏ qua xác minh; nhánh `H-02` thực thi thêm tác vụ.
4. `allOf` dùng ở **điểm chờ cuối cùng** để đợi cả hai hồ sơ. Đây là **AND-join** của hai future ngoài cùng, khác với nút *merge* của các đường đi thay thế bên trong một hồ sơ.

Lưu ý: `thenApply` và `thenCompose` không có hậu tố `Async` không bảo đảm callback chạy trên luồng riêng. `join()` chặn thread gọi tại ranh giới kết quả. Lỗi trong future có thể lan truyền đến kết quả và tạo `CompletionException`; ứng dụng thực tế cần xử lý timeout, hủy và chính sách thất bại. Nếu xử lý hàng triệu hồ sơ, không thể tạo vô hạn `CompletableFuture` mà thiếu cơ chế giới hạn số tác vụ đang thực hiện.

### 7.1. `CompletableFuture` không tự quyết định tĩnh hay động

Chuỗi `thenApply → thenApply` có cấu trúc gần cố định; `thenCombine` tạo điểm chờ hai kết quả; `thenCompose` có thể tạo tác vụ phụ thuộc điều kiện runtime. Tuy nhiên, API là **công cụ biểu diễn phụ thuộc bất đồng bộ**: tính tĩnh/động thuộc **quy tắc token, cấu trúc tác vụ và lịch thực thi** của ứng dụng, không thuộc riêng tên thư viện.

## 8. Reactive Streams: đồ thị cố định nhưng luồng có hành vi động

Xét đường xử lý:

```mermaid
flowchart LR
    P["Publisher: events"] --> F["Filter: giữ sự kiện hợp lệ"]
    F --> M["Map: chuyển đổi"]
    M --> S["Subscriber: lưu kết quả"]
```

Sơ đồ có thể **hoàn toàn cố định** trong thời gian chạy. Tuy nhiên, `filter` sinh **0 hoặc 1 token** cho mỗi token vào, tùy nội dung sự kiện; với một toán tử như `flatMap`, một sự kiện đầu vào còn có thể dẫn tới nhiều đầu ra. Vì vậy lịch phát phần tử và tổng số phần tử ở từng cạnh **không nhất thiết biết trước**, dù đồ thị không thay nút/cạnh.

Trong Reactive Streams, `Subscriber` yêu cầu nhu cầu nhận bằng `Subscription.request(n)`. `Publisher` phải tôn trọng lượng demand đã cấp theo hợp đồng; cơ chế này hỗ trợ **backpressure** khi hạ nguồn chậm. Tốc độ dữ liệu thay đổi không tự động khiến tất cả pipeline trở thành một mô hình DDF lý thuyết; nhưng nó cho thấy runtime phải xử lý trạng thái và nhu cầu tại thời điểm chạy.

| Tình huống | Điều cần xác định trong runtime |
|---|---|
| `filter` loại phần tử | Không được đợi một token đầu ra vốn không tồn tại |
| Hai nguồn gộp (`merge`) | Nhận token hợp lệ từ nguồn nào đến trước, tôn trọng demand |
| Ghép cặp (`zip`) | Chờ token kế tiếp từ mỗi bên, xử lý khi một nguồn kết thúc sớm |
| Ghép theo khóa (`join`) | Chỉ kết hợp phần tử cùng khóa và chính sách cửa sổ/độ trễ |
| Nguồn nhanh hơn hạ nguồn | Giới hạn bộ đệm, số tác vụ đang chạy và phát tín hiệu backpressure |

**Phân biệt điều kiện chạy và điều kiện phát:** actor có thể đủ token đầu vào, nhưng chưa có dung lượng bộ đệm hoặc demand ở hạ nguồn. Tùy thiết kế, actor phải tạm dừng, giữ kết quả, hoặc không được tiêu thụ thêm đầu vào cho tới khi có sức chứa. Đó là phần quan trọng của ngữ nghĩa thực thi động trong pipeline liên tục.

## 9. Vòng lặp và trạng thái trong hai mô hình

Một đồ thị dataflow có chu trình không mặc nhiên sai. Xét tổng tích lũy:

\[
s_{t+1}=s_t+x_t,\qquad s_0=0.
\]

```mermaid
flowchart LR
    X["x(t)"] --> A["Cộng"]
    D["Delay: khởi tạo s(0) = 0"] -->|"s(t)"| A
    A -->|"s(t+1)"| D
    A --> O["Tổng tại bước t+1"]
```

Nếu actor `Delay` cung cấp token ban đầu `0`, mỗi lượt có thể lấy `x(t)` và `s(t)` để tạo `s(t+1)`. Khi mỗi vòng tiêu thụ/sinh số token cố định, có thể mô hình hóa bằng một **đồ thị tĩnh có trạng thái và token khởi tạo**. Nếu số vòng lặp phụ thuộc điều kiện `while (value < threshold)` hoặc actor có số token phát thay đổi, cần ngữ nghĩa động phù hợp.

Không có token khởi tạo hoặc nguồn có thể phát dữ liệu, một chu trình toàn các actor đợi đầu vào có nguy cơ **deadlock**. Việc tìm nghiệm số lượt kích hoạt không đủ để bảo đảm hệ thống tiến triển; cần xét token ban đầu, luật kích hoạt và ràng buộc bộ đệm. Đối với nhiều phiên chạy đồng thời, trạng thái phải được tách theo khóa hoặc có quy tắc đồng bộ rõ ràng.

## 10. Hệ thống phân tán: token đến trễ, trùng và mất

Khi đặt actor lên nhiều máy, việc truyền token qua mạng làm tăng độ trễ và có thể thay đổi thứ tự đến. Nhìn chung, những vấn đề sau quan trọng hơn việc đồ thị có cố định hay không:

- **Tương quan:** gắn `requestId`, khóa phiên, chỉ số lặp hoặc `eventTime` để ghép đúng token và phát hiện bản ghi cũ.
- **Phân phối lại thông điệp:** retry có thể tạo token trùng; actor có tác dụng phụ cần idempotency hoặc cơ chế chống trùng phù hợp.
- **Thời gian chờ:** thiếu token từ một nhánh phải có quy định timeout, lỗi, giá trị mặc định hoặc hủy.
- **Sức chứa:** giới hạn inbox, bộ đệm cạnh, số tác vụ in-flight; cấu hình backpressure giữa các tiến trình khi có thể.
- **Phục hồi:** lưu trạng thái, checkpoint và tính nhất quán dữ liệu nếu muốn tiếp tục sau khi worker hoặc máy lỗi.

Điều kiện `ready` chỉ xác nhận đủ **đầu vào logic**, không bảo đảm các đầu vào được giao **chính xác một lần** và cũng không bảo đảm tài nguyên tồn tại. Trong dataflow động, bộ lập lịch thường phải kiểm tra cả điều kiện dữ liệu, bộ nhớ, khả năng thực thi và chính sách lỗi.

## 11. Chọn mô hình cho bài toán thực tế

Nên bắt đầu bằng câu hỏi **tốc độ token và quy tắc kích hoạt có biết trước không?** rồi xem sự thay đổi có thật sự cần đến mọi công đoạn hay chỉ một vài nút.

| Bài toán | Gợi ý tiếp cận | Lý do |
|---|---|---|
| Pipeline DSP: mỗi actor đọc/ghi số mẫu cố định | SDF/lịch tĩnh | Có thể giải phương trình cân bằng và tối ưu bộ đệm |
| Xử lý khung hình với số công đoạn cố định | Pipeline cấu trúc tĩnh; cân nhắc lịch chuẩn bị trước | Quan hệ phụ thuộc ổn định, dễ song song hóa theo khung |
| Lọc sự kiện và chuyển đổi `flatMap` | Runtime kích hoạt theo luồng | Số đầu ra phụ thuộc nội dung từng sự kiện |
| Duyệt đơn hàng tùy điều kiện, gọi API bất đồng bộ | Đồ thị/lịch tác vụ động hoặc lai | Nhánh chạy và thời điểm hoàn tất không biết trước |
| Ghép nhiều nguồn theo `orderId` trong cửa sổ | Dynamic join có trạng thái | Phải đợi đúng cặp token và xử lý timeout |
| ETL có phần định kỳ và phần tương tác | Lập lịch lai | Giữ tính dự đoán được ở công đoạn cố định và linh hoạt ở phần sự kiện |

Khi thiết kế, hãy ghi rõ:

1. **Đầu vào/đầu ra của actor:** kiểu dữ liệu và số token tiêu thụ/sinh trên từng cạnh mỗi lượt chạy.
2. **Quy tắc kích hoạt:** đợi tất cả, đợi bất kỳ, ghép theo vị trí, theo khóa, điều kiện guard hoặc đóng cửa sổ.
3. **Danh tính một lượt xử lý:** cần tag `requestId` hay chỉ một lượt đang chạy trong toàn pipeline?
4. **Ràng buộc thực thi:** số worker, bộ đệm tối đa, tài nguyên, độ trễ và backpressure.
5. **Kết thúc và lỗi:** khi nào nguồn hoàn tất, nhánh được bỏ qua, timeout, retry và hủy tác vụ.

Mô hình **lai** thường có lợi: ví dụ nội bộ một công đoạn giải mã audio chạy bằng lịch SDF theo khối mẫu; bên ngoài, nguồn/kênh phân phối và chính sách điều phối người dùng được tổ chức động theo sự kiện. Không cần áp một mô hình duy nhất cho toàn hệ thống khi yêu cầu ở các phần khác nhau.

## 12. Các sai lầm thường gặp

| Nhận định sai | Cách hiểu đúng |
|---|---|
| “Đồ thị không đổi thì chắc chắn là dataflow tĩnh.” | Đồ thị cố định vẫn có thể có `filter`, nhánh điều kiện, số token thay đổi hoặc nhiều phiên đồng thời. |
| “Có streaming thì chắc chắn là dataflow động.” | SDF cũng có thể xử lý stream lặp liên tục với tỷ lệ token cố định. |
| “Lịch tĩnh luôn chạy đúng thời gian cố định.” | Nguồn ngoài, tải CPU hoặc bộ đệm vẫn có thể khiến lịch phải chờ. |
| “Tìm được nghiệm cân bằng nghĩa là chạy không deadlock.” | Còn phải kiểm tra token khởi tạo và một thứ tự kích hoạt thực thi được. |
| “Đến đủ số token là có thể ghép ngay.” | Token phải đúng cổng, đúng khóa/phiên và thỏa quy tắc nút. |
| “Mọi nút nhiều đầu vào đều là AND-join.” | `merge`, `zip`, `combineLatest` và nhánh điều kiện có ngữ nghĩa kích hoạt khác nhau. |
| “`CompletableFuture` tự quản lý backpressure.” | Future biểu diễn kết quả bất đồng bộ; phải giới hạn số future/tác vụ; Reactive Streams có giao thức demand riêng. |

## 13. Bài tập tự thực hành

**Bài 1 — Cân bằng token.** Actor A sinh 3 token/lượt, actor B lấy 2 token/lượt trên cùng cạnh ban đầu rỗng. Tìm nghiệm dương nhỏ nhất \((q_A,q_B)\). Viết một lịch hợp lệ và tính mức bộ đệm tối đa của lịch đó.

**Bài 2 — Nhận diện ba trục.** Một pipeline có đồ thị `source → filter → map → sink` cố định. `filter` loại bỏ 60% bản ghi tùy dữ liệu, còn hạ nguồn giới hạn demand. Hãy cho biết cấu trúc đồ thị là tĩnh hay động, tốc độ token có tĩnh hay không, và lập lịch phát token phụ thuộc yếu tố nào.

**Bài 3 — Chọn luật hợp nhất.** Một bản ghi được gửi đến nút phân loại. Chỉ khi đánh dấu rủi ro cao mới chạy bước kiểm tra bổ sung; sau đó cả hai trường hợp đều tới nút `publish`. Nếu `publish` đợi cả đầu ra từ nhánh “kiểm tra” và nhánh “bỏ qua”, điều gì xảy ra? Nên thay bằng quy tắc nào?

**Bài 4 — Ghép theo phiên.** Hai đơn hàng `O-1`, `O-2` cùng chờ kết quả `tax` và `shipping`; token đến xen kẽ. Vì sao không được ghép theo thứ tự đến? Hãy đề xuất tag tối thiểu và cách tránh cùng một token kích hoạt hai lần.

**Bài 5 — So sánh Java.** Với `CompletableFuture`, giải thích vì sao `thenCombine` thích hợp khi một lượt tính cần đủ hai kết quả độc lập, còn `thenCompose` phù hợp khi bước tiếp theo chỉ được tạo sau khi biết kết quả đầu tiên. Hai toán tử này có tự định nghĩa giới hạn bộ đệm giữa Publisher và Subscriber không?

### Gợi ý đáp án

- **Bài 1:** Phương trình \(3q_A=2q_B\), nghiệm nhỏ nhất \((2,3)\). Lịch `A B A B B` hợp lệ: số token lần lượt `3,1,4,2,0`; mức đệm tối đa là **4 token**.
- **Bài 2:** Đồ thị tĩnh về cấu trúc; số token đầu ra của `filter` theo từng lượt **động** (`0` hoặc `1`); việc phát và xử lý phụ thuộc phần tử thực tế, demand và khả năng tiếp nhận hạ nguồn.
- **Bài 3:** Nút `publish` bị chờ một nhánh không bao giờ phát token cho lượt đó. Nên dùng hợp nhất theo nhánh đã chọn (`merge`/phiên bản tương đương), hoặc biểu diễn rõ trạng thái nhánh được bỏ qua.
- **Bài 4:** Phải ghép `tax(O-1)` với `shipping(O-1)` và tương tự cho `O-2`; có thể dùng tag `(orderId, iteration, inputPort)` khi cần nhiều lượt. Cần cơ chế giữ/tiêu thụ token và chuyển trạng thái nguyên tử.
- **Bài 5:** `thenCombine` có ngữ nghĩa đợi cả hai future thành công; `thenCompose` xây dựng nối tiếp future phụ thuộc kết quả trước. Cả hai không tự tạo giao thức `request(n)` hay backpressure cho một luồng Reactive Streams.

## 14. Tổng kết

**Dataflow tĩnh** hữu ích khi tốc độ tiêu thụ/sinh token và quan hệ phụ thuộc có thể phân tích trước; các mô hình như SDF cho phép tìm số lần kích hoạt, lịch chạy và nhu cầu bộ đệm. **Dataflow động** xử lý những trường hợp quy tắc hoặc số token phụ thuộc dữ liệu, nhánh được chọn lúc chạy và nhiều phiên bất đồng bộ cần ghép đúng token. Cấu trúc đồ thị tĩnh hay động là **một chiều phân loại riêng**, không đủ để xác định hoàn toàn ngữ nghĩa thực thi.

Khi triển khai DATAFLOW_PROGRAMMING, hãy bắt đầu từ hợp đồng đầu vào/đầu ra của actor, xác định luật kích hoạt, cách nhận diện từng lượt xử lý, sau đó mới chọn lịch tĩnh, lịch động hoặc phương án lai. Sự tách bạch này giúp tạo pipeline vừa đúng phụ thuộc dữ liệu, vừa kiểm soát được bộ đệm, backpressure và khả năng tiến triển khi mở rộng sang hệ thống phân tán.
