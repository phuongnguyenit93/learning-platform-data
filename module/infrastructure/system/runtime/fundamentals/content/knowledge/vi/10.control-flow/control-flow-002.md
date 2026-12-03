# Tuần tự, rẽ nhánh, vòng lặp và chuyển quyền điều khiển

Khi một chương trình thực thi, hệ thống phải xác định **bước nào được thực hiện tiếp theo**. Có lúc chương trình đi lần lượt qua các thao tác; có lúc chọn một trong nhiều đường đi; có lúc lặp lại một nhóm thao tác; và có lúc chuyển quyền điều khiển sang hàm, bộ xử lý sự kiện, luồng khác hoặc một thành phần khác.

Tập hợp các quy tắc xác định đường đi của việc thực thi được gọi là **luồng điều khiển (control flow)**. Hiểu luồng điều khiển giúp giải thích cách chương trình tiến triển, vì sao một nhánh được chọn, vòng lặp dừng lúc nào và khi nào quyền thực thi được chuyển sang nơi khác.

Bài học thuộc chương **Điều khiển thực thi** của **RUNTIME_FUNDAMENTALS**. Runtime trong bài là runtime của chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình. Các cấu trúc tuần tự, rẽ nhánh và lặp được trình bày ở mức khái niệm; chúng có thể được biểu diễn bằng mã nguồn, biểu diễn trung gian, mã máy, bộ thông dịch hoặc cơ chế điều phối của hệ thống.

## 1. Luồng điều khiển là gì?

**Luồng điều khiển** mô tả thứ tự và điều kiện mà chương trình dùng để chuyển từ một thao tác thực thi sang thao tác tiếp theo. Nó trả lời các câu hỏi:

- Sau thao tác hiện tại, bước nào sẽ chạy?
- Điều kiện nào quyết định chọn đường đi nào?
- Một nhóm thao tác lặp lại bao nhiêu lần và dừng khi nào?
- Khi gọi một thành phần khác, quyền điều khiển được chuyển đi và quay lại ra sao?
- Khi có lỗi, sự kiện hoặc yêu cầu dừng, đường thực thi thay đổi thế nào?

Ở mức máy, CPU duy trì một vị trí chỉ dẫn tiếp theo (thường được mô tả bằng **program counter/instruction pointer**). Sau mỗi chỉ dẫn, vị trí này thường tiến tới chỉ dẫn kế tiếp; lệnh nhảy, gọi hàm, trả về hoặc cơ chế ngoại lệ có thể làm thay đổi vị trí tiếp tục. Ở mức runtime, bộ thông dịch, máy ảo, event loop hoặc scheduler cũng duy trì trạng thái tương đương để xác định đơn vị công việc nào được xử lý tiếp.

Vì vậy, luồng điều khiển không chỉ là các từ khóa trong mã nguồn. Đó là **cách thực thi thực sự tiến triển qua các thao tác**.

## 2. Bốn cấu trúc cơ bản

Hầu hết chương trình có thể được mô tả bằng sự kết hợp của bốn cấu trúc:

1. **Tuần tự (sequence):** thực hiện các thao tác theo thứ tự.
2. **Rẽ nhánh (selection/branch):** chọn một đường đi dựa trên điều kiện hoặc kết quả.
3. **Vòng lặp (iteration):** lặp một nhóm thao tác cho đến khi điều kiện dừng được thỏa mãn.
4. **Chuyển quyền điều khiển (transfer):** chuyển sang hàm, thủ tục, handler, tác vụ hoặc ngữ cảnh thực thi khác, rồi có thể quay lại hoặc kết thúc.

Các cấu trúc này có thể lồng nhau. Một nhánh có thể chứa vòng lặp; một vòng lặp có thể gọi hàm; một hàm có thể phát sinh lỗi khiến quyền điều khiển chuyển sang handler.

## 3. Tuần tự: thực hiện từng bước theo thứ tự

**Tuần tự** là cấu trúc cơ bản nhất: thao tác sau được thực hiện sau khi thao tác trước hoàn tất theo quy tắc của chương trình.

```text
đọc dữ liệu
kiểm tra dữ liệu
tính kết quả
ghi kết quả
```

Luồng điều khiển:

```mermaid
flowchart TD
    A["Bắt đầu"] --> B["Đọc dữ liệu"]
    B --> C["Kiểm tra dữ liệu"]
    C --> D["Tính kết quả"]
    D --> E["Ghi kết quả"]
    E --> F["Tiếp tục / kết thúc"]
```

Tuần tự giúp mô tả thứ tự phụ thuộc: nếu bước tính toán cần dữ liệu đã đọc, bước đọc phải hoàn thành hoặc cung cấp dữ liệu hợp lệ trước khi tính toán.

Tuy nhiên, **thứ tự trong mã không luôn đồng nghĩa thứ tự hoàn tất của mọi hoạt động bên ngoài**. Một thao tác có thể gửi yêu cầu I/O bất đồng bộ rồi trả quyền điều khiển ngay; công việc bên ngoài hoàn tất sau đó. Khi ấy chương trình cần callback, future, promise, event hoặc cơ chế tương đương để xác định bước tiếp theo.

### 3.1. Trạng thái quyết định việc đi tiếp

Mỗi thao tác có thể tạo ra kết quả hoặc thay đổi trạng thái. Bước tiếp theo cần dùng đúng kết quả đó. Ví dụ:

| Bước | Đầu vào | Kết quả có thể có |
| --- | --- | --- |
| Đọc tệp | Đường dẫn | Dữ liệu, EOF hoặc lỗi |
| Phân tích dữ liệu | Nội dung đã đọc | Cấu trúc hợp lệ hoặc lỗi định dạng |
| Tính toán | Dữ liệu hợp lệ | Kết quả hoặc lỗi nghiệp vụ |
| Ghi kết quả | Kết quả tính toán | Thành công hoặc lỗi lưu trữ |

Một chuỗi thao tác tuần tự phải định nghĩa cách xử lý khi kết quả không như mong đợi. Nếu bỏ qua trạng thái lỗi rồi tiếp tục như thể bước trước thành công, chương trình có thể tạo ra dữ liệu sai.

## 4. Rẽ nhánh: chọn đường đi theo điều kiện

**Rẽ nhánh** xảy ra khi trạng thái hoặc điều kiện quyết định chương trình tiếp tục theo một trong nhiều đường đi.

Ví dụ:

```text
nếu số dư đủ:
    chấp nhận giao dịch
ngược lại:
    từ chối giao dịch
```

Sơ đồ:

```mermaid
flowchart TD
    A["Nhận yêu cầu"] --> B{"Số dư đủ?"}
    B -->|Có| C["Chấp nhận giao dịch"]
    B -->|Không| D["Từ chối giao dịch"]
    C --> E["Trả kết quả"]
    D --> E
```

### 4.1. Điều kiện và các nhánh loại trừ

Một quyết định có thể có hai nhánh hoặc nhiều nhánh. Điều kiện cần được đánh giá theo quy tắc xác định; nếu có nhiều điều kiện nối tiếp, thứ tự kiểm tra có thể ảnh hưởng kết quả.

Ví dụ:

```text
nếu dữ liệu không hợp lệ:
    trả lỗi đầu vào
ngược lại nếu người dùng không có quyền:
    trả lỗi quyền
ngược lại nếu tài nguyên không sẵn sàng:
    trả lỗi tạm thời
ngược lại:
    thực hiện thao tác
```

Ở đây, khi nhiều điều kiện cùng đúng, nhánh được chọn phụ thuộc thứ tự ưu tiên. Nếu muốn ưu tiên lỗi quyền hơn lỗi dữ liệu, thứ tự kiểm tra phải phản ánh chính sách đó.

### 4.2. Rẽ nhánh không chỉ là điều kiện đúng/sai

Một chương trình có thể chọn đường đi dựa trên:

- Giá trị dữ liệu hoặc trạng thái hiện tại.
- Loại thông điệp hoặc sự kiện nhận được.
- Kết quả từ thao tác I/O.
- Trạng thái lỗi hoặc ngoại lệ.
- Trạng thái của máy trạng thái hoặc bộ điều phối.
- Kết quả lựa chọn từ một bảng định tuyến hoặc quy tắc cấu hình.

Trong mã máy, rẽ nhánh có thể được thực hiện bằng lệnh nhảy có điều kiện. Trong bộ thông dịch, nó có thể là thao tác chọn nhánh trong bytecode hoặc IR. Trong một workflow engine, nó có thể là chuyển sang node tiếp theo theo kết quả của bước trước.

## 5. Vòng lặp: lặp lại đến khi có điều kiện dừng

**Vòng lặp** cho phép thực hiện lại một nhóm thao tác. Nó thường có ba thành phần:

1. **Khởi tạo:** thiết lập biến đếm, trạng thái hoặc nguồn dữ liệu.
2. **Điều kiện tiếp tục:** quyết định có thực hiện thêm một lượt không.
3. **Cập nhật:** thay đổi trạng thái để lượt sau tiến triển và cuối cùng có thể dừng.

Ví dụ lặp qua các bản ghi:

```text
đặt vị trí = bản ghi đầu tiên
trong khi còn bản ghi:
    xử lý bản ghi hiện tại
    chuyển sang bản ghi tiếp theo
```

Sơ đồ:

```mermaid
flowchart TD
    A["Khởi tạo"] --> B{"Còn bản ghi?"}
    B -->|Có| C["Xử lý bản ghi"]
    C --> D["Chuyển sang bản ghi kế tiếp"]
    D --> B
    B -->|Không| E["Kết thúc vòng lặp"]
```

### 5.1. Vòng lặp có điều kiện trước

Điều kiện được kiểm tra trước mỗi lượt. Nếu điều kiện ban đầu không thỏa, thân vòng lặp có thể không chạy lần nào.

### 5.2. Vòng lặp có điều kiện sau

Thân vòng lặp chạy ít nhất một lần rồi mới kiểm tra điều kiện tiếp tục. Kiểu này hữu ích khi chương trình cần thực hiện một thao tác trước khi quyết định có lặp nữa hay không.

### 5.3. Vòng lặp theo tập dữ liệu

Một bộ lặp hoặc cơ chế duyệt tập dữ liệu có thể tự quản lý vị trí hiện tại và điều kiện hết dữ liệu. Về bản chất, vẫn có việc lấy phần tử, xử lý và chuyển tới phần tử tiếp theo.

### 5.4. Vòng lặp vô hạn có chủ đích

Một dịch vụ hoặc event loop có thể tiếp tục hoạt động cho đến khi nhận yêu cầu dừng. Đây là vòng lặp có chủ đích, nhưng vẫn cần điều kiện thoát và cơ chế chờ:

```text
trong khi chưa có yêu cầu dừng:
    sự kiện = chờ_sự_kiện(timeout)
    nếu có sự kiện:
        xử lý(sự kiện)
    kiểm tra yêu cầu điều khiển
```

Vòng lặp vô hạn không tự động là lỗi. Nó trở thành vấn đề nếu không có đường dừng phù hợp, không chờ khi rỗi hoặc không thể phản hồi sự kiện điều khiển.

### 5.5. Những nguyên nhân khiến vòng lặp không kết thúc

- Điều kiện dừng không bao giờ đạt.
- Biến hoặc trạng thái điều khiển không được cập nhật.
- Dữ liệu đầu vào luôn lặp lại hoặc nguồn dữ liệu không thể báo hết.
- Một thao tác chờ không có timeout hoặc tín hiệu hủy.
- Nhánh lỗi quay lại đầu vòng lặp mà không giới hạn số lần thử.

Để kiểm soát vòng lặp, cần xác định rõ **điều kiện tiếp tục, điều kiện dừng, tiến triển của mỗi lượt và hành vi khi lỗi**.

## 6. Chuyển quyền điều khiển bằng lời gọi và trả về

Khi một đoạn mã cần thực hiện công việc đã được đóng gói trong hàm, thủ tục hoặc đơn vị xử lý, chương trình **gọi** đơn vị đó. Quyền điều khiển chuyển tới điểm bắt đầu của đơn vị được gọi; khi đơn vị hoàn thành, nó có thể **trả về** vị trí tiếp tục của bên gọi.

```mermaid
sequenceDiagram
    participant C as Đoạn mã gọi
    participant F as Hàm xử lý
    C->>F: Gọi hàm với tham số
    F->>F: Thực hiện các bước nội bộ
    F-->>C: Trả kết quả
    C->>C: Tiếp tục sau lời gọi
```

Để hỗ trợ lời gọi, môi trường thực thi thường phải lưu một số trạng thái:

- Vị trí tiếp tục sau khi hàm trả về.
- Tham số hoặc cách truy cập tham số.
- Biến cục bộ và dữ liệu tạm.
- Thanh ghi hoặc trạng thái máy cần khôi phục theo quy ước gọi.
- Thông tin xử lý lỗi, quyền truy cập hoặc ngữ cảnh nếu cần.

Các thông tin này thường được tổ chức trong **call frame/activation record** hoặc cấu trúc tương đương. Nhiều hệ thống sử dụng stack cho lời gọi lồng nhau, nhưng không phải mọi mô hình thực thi đều phải lưu toàn bộ trạng thái trên một stack vật lý duy nhất.

### 6.1. Gọi lồng nhau

Nếu hàm A gọi B, rồi B gọi C, luồng điều khiển đi A → B → C. Khi C trả về, thực thi tiếp tục trong B; khi B trả về, tiếp tục trong A. Đây là một dạng chuyển quyền điều khiển có cấu trúc.

### 6.2. Đệ quy

Đệ quy là trường hợp một đơn vị thực thi gọi lại chính nó, trực tiếp hoặc gián tiếp. Mỗi lần gọi thường cần trạng thái riêng để giữ tham số và vị trí tiếp tục. Nếu không có điều kiện cơ sở hoặc giới hạn thích hợp, đệ quy có thể tạo quá nhiều frame và làm cạn stack/tài nguyên.

### 6.3. Tail call và tối ưu lời gọi cuối

Nếu một hàm gọi hàm khác như thao tác cuối cùng trước khi trả kết quả, một số runtime/compiler có thể tối ưu để tái sử dụng trạng thái lời gọi thay vì giữ thêm frame. Đây là **tail-call optimization** nếu nền tảng hỗ trợ. Không nên giả định mọi lời gọi ở vị trí cuối đều được tối ưu; cần dựa trên hợp đồng và công cụ của môi trường.

## 7. Chuyển quyền điều khiển do lỗi, ngoại lệ hoặc tín hiệu

Không phải mọi đường đi đều kết thúc bằng return bình thường. Một thao tác có thể phát hiện lỗi và chuyển quyền điều khiển tới nơi xử lý lỗi.

Các cơ chế thường gặp:

- **Mã trạng thái/kết quả lỗi:** thao tác trả về kết quả, caller kiểm tra và chọn nhánh.
- **Exception/exception-like mechanism:** phát sinh một đối tượng hoặc trạng thái lỗi, runtime tìm handler phù hợp và chuyển điều khiển tới handler.
- **Signal/notification:** hệ điều hành hoặc thành phần runtime thông báo một sự kiện cần xử lý.
- **Cancellation:** một tác vụ được yêu cầu dừng; runtime chuyển tới điểm kiểm tra hủy hoặc handler dọn dẹp.

Ví dụ:

```text
thử:
    đọc cấu hình
    kết nối dịch vụ
    xử lý yêu cầu
nếu có lỗi:
    ghi nhận nguyên nhân
    giải phóng tài nguyên đã mở
    trả lỗi phù hợp
```

Khi luồng điều khiển rời khỏi một đoạn xử lý do lỗi, chương trình cần bảo đảm tài nguyên được giải phóng hoặc chuyển giao đúng cách. Không nên nuốt mọi lỗi rồi tiếp tục như thể công việc đã thành công.

### 7.1. Phân biệt lỗi có thể phục hồi và lỗi không thể tiếp tục

| Loại tình huống | Hành vi điều khiển thường cân nhắc |
| --- | --- |
| Đầu vào không hợp lệ | Từ chối yêu cầu hiện tại, tiếp tục nhận yêu cầu khác |
| Timeout phụ thuộc tạm thời | Retry có giới hạn, trả lỗi tạm thời hoặc đưa vào hàng chờ |
| Tài nguyên bắt buộc không thể khởi tạo | Dừng khởi động hoặc chuyển trạng thái FAILED |
| Lỗi dữ liệu trong một bản ghi | Cách ly bản ghi lỗi, tiếp tục bản ghi khác nếu hợp đồng cho phép |
| Lỗi nghiêm trọng làm trạng thái chương trình không đáng tin | Dừng có kiểm soát hoặc để supervisor phục hồi |

Lựa chọn phụ thuộc ngữ nghĩa nghiệp vụ và khả năng phục hồi. **Không phải mọi exception đều cần kết thúc tiến trình**, và không phải mọi lỗi đều an toàn để thử lại.

## 8. Chuyển quyền điều khiển giữa các tác vụ và luồng thực thi

Trong phần mềm có nhiều tác vụ, quyền điều khiển có thể chuyển từ một đơn vị thực thi sang đơn vị khác mà không phải lời gọi hàm thông thường.

### 8.1. Yield và cooperative scheduling

Một tác vụ có thể chủ động nhường quyền tại điểm thích hợp. Scheduler của runtime chọn tác vụ khác, lưu trạng thái cần thiết và tiếp tục tác vụ được chọn sau đó.

### 8.2. Preemption và context switch

Với lập lịch preemptive, hệ điều hành có thể tạm dừng một kernel thread để cho luồng khác chạy. Việc lưu/khôi phục trạng thái CPU và chuyển đơn vị được chạy thường được gọi là **context switch**.

Context switch khác với lời gọi hàm:

- Lời gọi hàm chuyển điều khiển theo cấu trúc chương trình và thường quay về caller.
- Context switch chuyển CPU từ một luồng thực thi sang luồng khác theo quyết định scheduler; luồng bị tạm dừng có thể tiếp tục sau này.
- Một user-level scheduler có thể chuyển giữa các user thread ở user space mà không cần context switch kernel thread, tùy mô hình.

### 8.3. Event loop và callback

Một event loop nhận sự kiện, gọi handler tương ứng rồi quay lại chờ sự kiện tiếp theo. Handler có thể kết thúc nhanh hoặc khởi tạo một thao tác bất đồng bộ. Khi kết quả hoàn tất, một callback hoặc continuation được đưa vào hàng đợi để chạy sau.

Điều này có nghĩa đường điều khiển không nhất thiết đi theo một chuỗi lời gọi lồng nhau từ đầu tới cuối. Nó có thể được chia thành nhiều đoạn thực thi, nối với nhau bằng sự kiện và trạng thái.

### 8.4. Handoff tới tiến trình khác

Một tiến trình có thể gửi thông điệp qua IPC rồi tiếp tục công việc khác; tiến trình nhận xử lý độc lập. Đây là chuyển giao công việc giữa các thành phần, không phải một context switch đơn giản bên trong cùng tiến trình. Hệ điều hành lập lịch mỗi tiến trình/luồng riêng, còn giao thức IPC quy định dữ liệu và kết quả được trao đổi.

## 9. Control flow graph: nhìn đường đi như một đồ thị

Trong phân tích chương trình, có thể mô tả luồng điều khiển bằng **control flow graph (CFG)**:

- **Node/basic block:** một nhóm thao tác chạy tuần tự, không có điểm nhảy vào/ra ở giữa theo mô hình CFG.
- **Edge:** một khả năng chuyển từ block này sang block khác.
- **Branch node:** điểm có nhiều cạnh đi ra dựa trên điều kiện.
- **Merge/join:** nơi nhiều đường đi có thể gặp lại.
- **Loop edge:** cạnh quay về một block trước đó để tạo vòng lặp.

Ví dụ:

```mermaid
flowchart TD
    A["Entry"] --> B["Đọc yêu cầu"]
    B --> C{"Hợp lệ?"}
    C -->|Không| D["Tạo lỗi đầu vào"]
    C -->|Có| E["Kiểm tra quyền"]
    E --> F{"Được phép?"}
    F -->|Không| G["Tạo lỗi quyền"]
    F -->|Có| H["Thực hiện giao dịch"]
    H --> I["Ghi kết quả"]
    D --> J["Trả phản hồi"]
    G --> J
    I --> J
    J --> K["Exit"]
```

CFG hữu ích để:

- Xác định nhánh nào có thể hoặc không thể được thực thi.
- Phát hiện đường đi không có lối ra hoặc vòng lặp bất thường.
- Phân tích biến có được gán trước khi dùng hay không.
- Tối ưu mã bằng cách loại bỏ thao tác không thể ảnh hưởng kết quả.
- Xây dựng test bao phủ câu lệnh, nhánh hoặc đường đi.

Một CFG thường mô tả điều khiển trong một đơn vị chương trình. Đối với hệ thống bất đồng bộ, nhiều tiến trình hoặc event-driven, cần mở rộng mô hình để biểu diễn callback, sự kiện và chuyển giao giữa các thành phần.

## 10. Ví dụ xuyên suốt: xử lý một yêu cầu thanh toán

Giả sử một phần mềm nhận yêu cầu thanh toán. Luồng điều khiển tổng quát:

1. Nhận yêu cầu.
2. Kiểm tra cấu trúc dữ liệu.
3. Kiểm tra danh tính và quyền.
4. Kiểm tra điều kiện nghiệp vụ.
5. Gọi thành phần xử lý giao dịch.
6. Nếu thành công, ghi nhận kết quả và gửi phản hồi.
7. Nếu lỗi tạm thời, quyết định retry theo giới hạn.
8. Nếu lỗi không thể phục hồi, trả lỗi và giải phóng tài nguyên.

### 10.1. Sơ đồ rẽ nhánh

```mermaid
flowchart TD
    A["Nhận yêu cầu"] --> B{"Dữ liệu hợp lệ?"}
    B -->|Không| X["Trả lỗi đầu vào"]
    B -->|Có| C{"Đủ quyền?"}
    C -->|Không| Y["Trả lỗi quyền"]
    C -->|Có| D["Kiểm tra điều kiện thanh toán"]
    D --> E{"Điều kiện đạt?"}
    E -->|Không| Z["Từ chối nghiệp vụ"]
    E -->|Có| F["Gọi bộ xử lý giao dịch"]
    F --> G{"Kết quả"}
    G -->|Thành công| H["Ghi nhận và trả kết quả"]
    G -->|Lỗi tạm thời| I{"Còn lượt retry?"}
    I -->|Có| F
    I -->|Không| J["Trả lỗi tạm thời"]
    G -->|Lỗi nghiêm trọng| K["Dọn dẹp và chuyển trạng thái lỗi"]
```

### 10.2. Vì sao cần giới hạn retry?

Nếu lỗi tạm thời cứ khiến chương trình quay lại bước gọi giao dịch mà không giới hạn, một yêu cầu có thể chiếm tài nguyên vô thời hạn. Retry cần số lần tối đa, timeout, backoff và quy tắc idempotency nếu thao tác có thể đã thành công ở phía dịch vụ nhưng phản hồi bị mất.

### 10.3. Tách luồng điều khiển đồng bộ và bất đồng bộ

Nếu bộ xử lý giao dịch trả kết quả ngay, caller có thể tiếp tục theo nhánh thành công/lỗi. Nếu bộ xử lý nhận yêu cầu và trả về một mã theo dõi, đường điều khiển có thể kết thúc tạm thời; kết quả sẽ tới sau qua callback, event hoặc message. Khi đó chương trình cần lưu trạng thái yêu cầu và nối sự kiện hoàn tất về đúng giao dịch ban đầu.

## 11. Các vấn đề thường gặp trong luồng điều khiển

| Triệu chứng | Nguyên nhân có thể | Hướng phân tích |
| --- | --- | --- |
| Nhánh không bao giờ được chạy | Điều kiện không thể đạt hoặc trạng thái cập nhật sai | Kiểm tra dữ liệu, thứ tự điều kiện và log nhánh |
| Vòng lặp không dừng | Điều kiện dừng sai, biến không cập nhật, nguồn không báo EOF | Theo dõi trạng thái qua từng lượt và xác định điểm thoát |
| Vòng lặp tiêu tốn CPU khi rỗi | Busy waiting hoặc polling quá dày | Dùng cơ chế chờ, event notification hoặc backoff |
| Gọi hàm lồng nhau quá sâu | Đệ quy không có điều kiện cơ sở, dữ liệu bất thường | Xem call stack, giới hạn đầu vào và cách chuyển sang lặp |
| Tác vụ khác không được chạy | Handler quá dài, thiếu yield hoặc scheduler không công bằng | Đo thời gian handler, chia nhỏ tác vụ, kiểm tra lịch chạy |
| Lỗi bị che giấu | Handler bắt lỗi nhưng bỏ qua hoặc trả kết quả giả | Theo dõi lỗi gốc và định nghĩa nhánh phục hồi |
| Kết quả bất đồng bộ gắn nhầm yêu cầu | Không giữ correlation ID hoặc trạng thái yêu cầu | Theo dõi ID, vòng đời callback và thứ tự sự kiện |
| Chương trình không dừng | Không có điểm kiểm tra cancellation hoặc đang chờ vô hạn | Thêm tín hiệu dừng, timeout và quy trình cleanup |

### Quy trình chẩn đoán

1. Xác định điểm bắt đầu và kết thúc mong đợi của thao tác.
2. Vẽ hoặc ghi lại các node, nhánh và vòng lặp đã đi qua.
3. Ghi nhận điều kiện tại mỗi điểm rẽ nhánh, không chỉ giá trị kết quả cuối.
4. Kiểm tra biến/trạng thái điều khiển có được cập nhật ở mọi đường đi không.
5. Với tác vụ bất đồng bộ, nối sự kiện gửi đi với callback/kết quả bằng định danh.
6. Với nhiều luồng, kiểm tra context switch, blocking, khóa và scheduler.
7. Xác minh đường lỗi, hủy và dọn dẹp có thể hoàn tất mà không để lại tài nguyên.

## 12. Kiểm thử luồng điều khiển

Kiểm thử cần xác nhận không chỉ kết quả đầu ra mà còn đường đi quan trọng:

- **Statement coverage:** các câu lệnh có được thực thi ít nhất một lần không?
- **Branch coverage:** mỗi kết quả của điểm rẽ nhánh có được kiểm tra không?
- **Condition coverage:** từng điều kiện con có thể nhận giá trị đúng và sai không?
- **Path coverage:** các đường đi có thể có được kiểm tra đến mức nào? Với vòng lặp và tổ hợp điều kiện lớn, số đường có thể tăng rất nhanh.
- **Boundary tests:** kiểm tra trường hợp 0 lần lặp, 1 lần, đúng ngưỡng, vượt ngưỡng và nguồn rỗng.
- **Failure-path tests:** timeout, lỗi I/O, cancellation, lỗi phụ thuộc và dọn dẹp.

Không phải mọi đường đi đều có thể kiểm thử đầy đủ trong một hệ thống phức tạp. Nên ưu tiên nhánh có ảnh hưởng tới dữ liệu, quyền, tiền, bảo mật, tài nguyên và khả năng kết thúc chương trình.

## 13. Những nhầm lẫn thường gặp

**“Luồng điều khiển là thứ tự dòng trong mã nguồn.”** Không hoàn toàn. Nhánh, vòng lặp, lời gọi, ngoại lệ và sự kiện có thể làm thứ tự thực thi khác với thứ tự văn bản.

**“Mỗi lần gọi hàm là một luồng mới.”** Không đúng. Lời gọi hàm thường chuyển quyền điều khiển trong cùng luồng thực thi; tạo luồng là một hoạt động riêng.

**“Context switch và function call giống nhau.”** Không đúng. Function call chuyển điều khiển theo cấu trúc caller/callee; context switch chuyển CPU sang một luồng khác do scheduler quyết định.

**“Vòng lặp vô hạn luôn là lỗi.”** Không đúng. Dịch vụ, event loop hoặc firmware có thể cần vòng lặp tồn tại lâu dài, miễn có cơ chế chờ, tiến triển và dừng phù hợp.

**“Async nghĩa là chạy song song.”** Không đúng. Async có thể chỉ là tạm dừng một tác vụ và tiếp tục khi có sự kiện; song song cần nhiều đơn vị thực thi thực sự chạy cùng lúc.

**“Bắt được lỗi là đã xử lý lỗi.”** Không đúng. Handler phải quyết định tiếp tục, thử lại, từ chối, khôi phục hoặc kết thúc; bỏ qua lỗi có thể làm trạng thái sai lan rộng.

## 14. Tự kiểm tra

**Câu 1.** Một chuỗi thao tác đọc → kiểm tra → ghi kết quả thuộc cấu trúc nào?

**Trả lời:** Tuần tự, vì các bước được thực hiện theo thứ tự và bước sau phụ thuộc kết quả bước trước.

**Câu 2.** Chương trình chọn một trong hai đường đi dựa trên việc người dùng có quyền hay không. Đây là cấu trúc nào?

**Trả lời:** Rẽ nhánh, vì điều kiện quyền quyết định đường thực thi tiếp theo.

**Câu 3.** Vì sao vòng lặp cần cập nhật trạng thái điều khiển?

**Trả lời:** Để mỗi lượt tiến triển và điều kiện dừng có thể đạt được. Nếu trạng thái không thay đổi phù hợp, vòng lặp có thể chạy vô hạn.

**Câu 4.** Khi hàm B trả về cho hàm A, điều gì cho biết vị trí A cần tiếp tục?

**Trả lời:** Thông tin vị trí tiếp tục và trạng thái lời gọi được lưu trong call frame hoặc cơ chế tương đương theo quy ước thực thi.

**Câu 5.** Một event loop gọi handler rồi quay lại chờ sự kiện. Đây có phải context switch kernel thread mỗi lần không?

**Trả lời:** Không nhất thiết. Event loop có thể chuyển giữa handler trong cùng luồng; context switch kernel chỉ xảy ra khi scheduler chuyển sang kernel thread khác.

**Câu 6.** Một thao tác bất đồng bộ hoàn tất sau khi hàm khởi tạo đã trả về. Làm sao chương trình biết cần chạy bước tiếp theo?

**Trả lời:** Thông qua callback, event, future/promise hoặc cơ chế continuation tương đương; trạng thái và định danh công việc phải được giữ để nối kết quả về đúng luồng nghiệp vụ.

**Ghi nhớ:** **Tuần tự** xác định thứ tự; **rẽ nhánh** chọn đường đi; **vòng lặp** lặp lại cho tới điều kiện dừng; **chuyển quyền điều khiển** đưa thực thi sang hàm, handler, tác vụ hoặc luồng khác. Phân tích luồng điều khiển cần theo dõi trạng thái, điều kiện, vị trí tiếp tục và đường xử lý lỗi để hiểu chương trình thực sự tiến triển ra sao trong runtime của phần mềm nói chung.
