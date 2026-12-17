# Chọn bài luyện SDK HTTP, CLI SQLite, chẩn đoán sự cố hoặc quản lý công việc desktop theo nhu cầu

> **Trọng tâm bài học:** chọn một nhánh luyện tập từ người nhận, khoảng trống năng lực và bằng chứng cần bàn giao. **Nguyên tắc cốt lõi:** chỉ cam kết phạm vi mà dữ kiện cho phép đối chiếu, đồng thời tách rõ đặc tả đã rà soát tĩnh với ứng dụng đã được kiểm chứng bằng thực nghiệm.

## Mục tiêu học tập

Sau bài học, người học cần:

1. Chuyển một nhu cầu mơ hồ thành kết quả có thể đối chiếu.
2. Chọn một nhánh chính, nêu điều kiện loại trừ và giải thích vì sao chưa chọn các nhánh còn lại.
3. Xác định dữ liệu đầu vào, kết quả mong đợi và trường hợp không thành công thông thường.
4. Gắn tiêu chí hoàn thành với tài liệu bàn giao, không chỉ với số tính năng.
5. Phân biệt đặc tả đã rà soát với chức năng đã được kiểm chứng bằng thực nghiệm.

## Bài luyện cần chứng minh điều gì?

Một bài luyện tốt tạo ra bằng chứng cho năng lực đang thiếu. Nếu cần bàn giao một thư viện tích hợp cho lập trình viên khác, màn hình đẹp chưa chứng minh được hợp đồng của thư viện. Nếu người tiếp nhận cần quản lý công việc bằng cửa sổ, một công cụ dòng lệnh lưu dữ liệu đúng vẫn chưa đáp ứng cách sử dụng đó.

Trong module **PYTHON_APPLICATION_DEVELOPMENT**, bốn nhánh dưới đây giúp chọn trọng tâm trong quá trình xây dựng và phát hành ứng dụng Python:

- **SDK HTTP:** thiết kế thư viện Python bao bọc một hợp đồng API.
- **CLI SQLite:** thiết kế công cụ dòng lệnh có dữ liệu lưu bền cục bộ.
- **Chẩn đoán sự cố:** đọc bằng chứng để phân biệt lỗi ứng dụng, môi trường và cấu hình thông thường.
- **Quản lý công việc desktop:** thiết kế ứng dụng cửa sổ cho thao tác thêm, xem và hoàn thành công việc.

Bài này thuộc chương **Tài liệu bàn giao**. Kết quả cần có là một quyết định chọn nhánh, phạm vi vừa đủ và bộ tiêu chí để người nhận tiếp tục công việc. Không cần làm cả bốn ứng dụng. Các nhánh không phải bốn mức từ dễ đến khó và cũng không phải bốn chức danh nghề nghiệp.

### Phạm vi thực hành của bài

Toàn bộ tình huống, bản ghi, trạng thái, đường dẫn logic và kết quả bên dưới là **dữ liệu giả lập do bài học đặt ra**. Người học chỉ đọc, so sánh và lập đặc tả trên giấy hoặc trong tài liệu ngoại tuyến. Bài không yêu cầu thực thi mã, nhập lệnh, cài gói, mở kết nối mạng, khởi động máy chủ hay thao tác trên dữ liệu thật.

Nhánh SDK chỉ dùng phản hồi định trước trong bộ mô phỏng thuộc bài luyện; không có địa chỉ dịch vụ thật, tài khoản hay khóa truy cập. Nhánh chẩn đoán chỉ xét lỗi môi trường và ứng dụng thông thường trong hồ sơ giả lập, không tái hiện vấn đề bảo mật, dò tìm hay thử tác động đến hệ thống bên ngoài. “Desktop” ở đây là **ứng dụng quản lý danh sách việc**, không phải điều khiển máy tính của người khác hoặc thu thập hoạt động của họ.

## 1. Bắt đầu từ người nhận và khoảng trống năng lực

Trước khi chọn thư viện hoặc giao diện, điền sáu câu sau. Câu trả lời nên mô tả công việc cụ thể.

| Câu hỏi | Câu trả lời có ích | Câu trả lời chưa đủ |
|---|---|---|
| Ai nhận sản phẩm? | Lập trình viên Python tích hợp dữ liệu đơn hàng giả lập | “Mọi người” |
| Họ cần làm gì? | Lấy một đơn theo mã và phân biệt có đơn với không có đơn | “Học API” |
| Năng lực nào đang thiếu? | Thiết kế đối tượng kết quả và lỗi công khai ổn định | “Nâng trình” |
| Trạng thái nào phải tồn tại sau khi đóng ứng dụng? | Danh sách việc và cờ hoàn thành | “Có lưu dữ liệu” |
| Điều kiện thực hành nào có sẵn? | Hồ sơ tĩnh, không mạng, không phiên đồ họa | “Máy nào cũng được” |
| Người nhận dựa vào đâu để chấp nhận? | Bảng ca với kết quả mong đợi, giới hạn và tình trạng kiểm chứng | “Demo nhìn ổn” |

**Khoảng trống năng lực** là việc chưa làm được một cách độc lập, không phải công nghệ chưa từng sử dụng. Người đã viết nhiều chương trình vẫn có thể cần nhánh chẩn đoán nếu hay sửa cấu hình bằng phỏng đoán. Người mới dùng GUI nhưng đã thiết kế lưu trữ tốt có thể chọn desktop để tập trung vào trạng thái giao diện.

Đối với bài đọc tĩnh, “chấp nhận” nghĩa là chấp nhận **chất lượng quyết định và đặc tả**. Không dùng kết quả đọc tĩnh để tuyên bố ứng dụng đã hoạt động.

## 2. Cây quyết định chọn nhanh

Đi theo thứ tự dưới đây. Khi một câu trả lời đã xác định được trọng tâm, dừng lại để giới hạn bài.

```text
Cần hiểu vì sao một ứng dụng giả lập đang cho kết quả sai?
  Có -> Chẩn đoán sự cố.
  Không -> Người nhận chủ yếu là lập trình viên gọi thư viện Python?
    Có -> SDK HTTP.
    Không -> Người nhận cần thao tác trực tiếp bằng cửa sổ?
      Có -> Quản lý công việc desktop.
      Không -> Nhu cầu là nhập/xem/cập nhật dữ liệu cục bộ bằng dòng lệnh?
        Có -> CLI SQLite.
        Không -> Viết lại nhu cầu; chưa ép vào một trong bốn nhánh.
```

Sơ đồ dưới đây biểu diễn cùng các quyết định; nhánh “Chưa rõ” quay về làm rõ nhu cầu thay vì chọn công nghệ theo cảm tính.

```mermaid
flowchart TD
    A["Đọc nhu cầu và hồ sơ giả lập"] --> B{"Có kết quả sai cần giải thích?"}
    B -->|Có| C["Chọn chẩn đoán sự cố"]
    B -->|Không| D{"Người nhận gọi thư viện Python?"}
    D -->|Có| E["Chọn SDK HTTP"]
    D -->|Không| F{"Cần thao tác bằng cửa sổ?"}
    F -->|Có| G["Chọn quản lý công việc desktop"]
    F -->|Không| H{"Cần dữ liệu cục bộ qua dòng lệnh?"}
    H -->|Có| I["Chọn CLI SQLite"]
    H -->|Chưa rõ| J["Viết lại người nhận và kết quả ưu tiên"]
    J --> A
    C --> K["Chốt phạm vi và tiêu chí bàn giao"]
    E --> K
    G --> K
    I --> K
```

Cây này là công cụ định hướng của bài học, không phải quy tắc kiến trúc cho mọi dự án. Ví dụ, một yêu cầu vừa có lỗi lưu dữ liệu vừa có đề xuất thêm giao diện nên tách làm hai quyết định: hiểu lỗi hiện tại trước, rồi mới chọn bài xây giao diện. Không cần thêm GUI để chứng minh đã hiểu một lỗi cấu hình đường dẫn.

Nếu nhu cầu thật sự là vận hành dịch vụ web nhiều người dùng, cả bốn nhánh đều có thể chỉ là bước chuẩn bị. SDK luyện phía gọi API, không thay cho triển khai API; SQLite cục bộ không chứng minh khả năng phục vụ đồng thời của một dịch vụ. Tích hợp máy chủ WSGI/ASGI, cơ sở dữ liệu dùng chung và tác vụ nền là phạm vi tiếp theo khi nhu cầu đó được xác định, không tự đưa vào bài chọn nhánh này.

## 3. So sánh bốn nhánh trước khi cam kết

| Tiêu chí | SDK HTTP | CLI SQLite | Chẩn đoán sự cố | Quản lý công việc desktop |
|---|---|---|---|---|
| Người dùng chính | Lập trình viên gọi API Python công khai | Người dùng chấp nhận dòng lệnh | Người bảo trì nhận hồ sơ lỗi | Người dùng muốn biểu mẫu và danh sách |
| Trọng tâm | Hợp đồng gọi, kết quả, lỗi | Đầu vào, nghiệp vụ, lưu bền | Bằng chứng, giả thuyết, kết luận | Trạng thái màn hình và dữ liệu |
| Đầu vào bài tĩnh | Đặc tả endpoint và phản hồi giả | Đặc tả thao tác và bản ghi giả | Cấu hình, nhật ký, báo cáo giả | Bản vẽ màn hình, sự kiện và dữ liệu giả |
| Kiến thức nên có | Hàm, lớp, ngoại lệ, cấu trúc JSON | Hàm, kiểm tra dữ liệu, khóa bản ghi, giao dịch | Đọc traceback/nhật ký, phân biệt quan sát và suy đoán | Hàm gọi lại, mô hình trạng thái, lưu trữ |
| Bằng chứng bàn giao chính | Bảng ánh xạ phản hồi sang kết quả SDK | Bảng chuyển trạng thái dữ liệu và hợp đồng CLI | Chuỗi bằng chứng đến kết luận, giới hạn kết luận | Bảng sự kiện đến màn hình và dữ liệu |
| Dễ bỏ quên | Phản hồi rỗng, mã không tồn tại, quyền sở hữu client | Đường dẫn dữ liệu, cập nhật thiếu bản ghi, đóng kết nối | Giả thuyết đối nghịch, điều chưa biết | Bộ lọc làm ẩn dòng, lỗi lưu, bản nháp chưa lưu |
| Không tự chứng minh | Dịch vụ thật đáp ứng tốt | Hệ thống đa người dùng | Mọi sự cố đã được xử lý | Phần mềm đã hỗ trợ mọi hệ điều hành |

Không chọn theo số thư viện. CLI có thể dùng ít phụ thuộc nhưng đòi hỏi hợp đồng dữ liệu chặt chẽ. SDK chỉ có vài phương thức nhưng dễ tạo nghĩa lỗi mơ hồ. Desktop có giao diện trực quan nhưng phải xử lý nhất quán trạng thái chưa lưu, đang lọc và đã lưu.

### Các điều kiện cần loại trừ trước khi chấm điểm

- Chỉ có tài liệu ngoại tuyến thì không chọn mục tiêu “xác nhận kết nối dịch vụ thật”. Có thể chọn **thiết kế hợp đồng SDK với phản hồi giả**.
- Không có phiên đồ họa thì vẫn làm được bài thiết kế desktop trên giấy, nhưng không ghi “đã kiểm tra hiển thị”. Nếu mục tiêu bắt buộc là đánh giá tương tác thực tế, ghi rõ điều kiện còn thiếu.
- Chưa hiểu bản ghi và khóa định danh thì nên giảm bài CLI xuống thao tác thêm/xem trước khi bàn về cập nhật hàng loạt.
- Hồ sơ sự cố không có bằng chứng phân biệt nguyên nhân thì mục tiêu là xác định điều chưa biết, không phải ép ra một nguyên nhân chắc chắn.

Điều kiện bắt buộc có quyền ưu tiên cao hơn tổng điểm. Một nhánh rất hấp dẫn nhưng không tạo được bằng chứng cho mục tiêu không phải lựa chọn phù hợp.

## 4. Khi nhiều nhánh đều có vẻ phù hợp

Dùng bảng điểm như một cách làm rõ lý do, không coi con số là đo lường khách quan. Đây là thang đề xuất riêng cho bài học:

- **M:** mức khớp mục tiêu, trọng số 3.
- **K:** mức khớp khoảng trống năng lực, trọng số 2.
- **Đ:** mức đủ điều kiện và đầu vào, trọng số 2.
- **B:** mức dễ tạo bằng chứng bàn giao, trọng số 1.

Mỗi tiêu chí nhận 0, 1 hoặc 2: không phù hợp, phù hợp một phần, phù hợp trực tiếp. Tổng điểm là `3M + 2K + 2Đ + B`, tối đa 16. Mỗi điểm số phải đi kèm một lý do ngắn. Với bài đọc tĩnh, tiêu chí Đ đánh giá khả năng hoàn thành đặc tả, không giả định khả năng thực thi.

### Ví dụ chấm điểm

Nhu cầu giả lập: “Một lập trình viên cần thư viện Python để đọc trạng thái đơn; tôi còn yếu ở việc phân biệt kết quả nghiệp vụ với lỗi phản hồi. Tôi có bảng phản hồi giả đầy đủ và chỉ làm việc ngoại tuyến.”

| Nhánh | M | K | Đ | B | Tổng | Lý do quyết định |
|---|---:|---:|---:|---:|---:|---|
| SDK HTTP | 2 | 2 | 2 | 2 | 16 | Đúng người nhận, đúng năng lực, đủ bảng phản hồi |
| CLI SQLite | 0 | 1 | 2 | 1 | 7 | Có thể luyện kiểm tra dữ liệu nhưng không giao thư viện tích hợp |
| Chẩn đoán sự cố | 1 | 1 | 1 | 1 | 8 | Có liên quan đến lỗi, nhưng chưa có một hồ sơ lỗi cần giải thích |
| Desktop | 0 | 0 | 1 | 1 | 3 | Có thể vẽ giao diện nhưng không giải quyết mục tiêu |

Phép tính cho CLI là `3×0 + 2×1 + 2×2 + 1 = 7`. Không cộng thêm điểm chỉ vì “cũng có thể gọi API từ CLI”. Khả năng mở rộng về sau không phải bằng chứng phù hợp cho nhu cầu hiện tại.

Nếu hòa điểm, ưu tiên nhánh tạo được một lát cắt hoàn chỉnh nhỏ nhất: đầu vào rõ, kết quả rõ, ít điều chưa biết và người nhận đọc hiểu được. Nếu vẫn hòa, chọn theo công việc gần nhất người học cần bàn giao và ghi lại lý do. Không giải quyết hòa điểm bằng cách gộp cả hai dự án.

## 5. Nhánh A: SDK HTTP cho người tích hợp Python

### Khi nên chọn

Chọn nhánh này khi mục tiêu là che bớt chi tiết HTTP phía sau giao diện Python dễ dùng, đồng thời giữ ý nghĩa kết quả rõ ràng. **SDK** trong bài là một gói thư viện nhỏ có phương thức công khai, kiểu kết quả và chính sách lỗi; không chỉ là một hàm chuyển tiếp mọi đối tượng phản hồi cho người gọi.

Về cơ chế mô phỏng, HTTPX có `MockTransport` nhận một hàm xử lý để tạo phản hồi định trước mà không gửi yêu cầu mạng. Đây là một lựa chọn cho người triển khai bài ngoại tuyến sau này; trong bài này chỉ mô tả bảng hành vi, không tạo client hay thực thi yêu cầu. Xem [HTTPX: Mock transports](https://www.python-httpx.org/advanced/transports/#mock-transports).

### Tình huống và đầu vào cố định

Thư viện giả lập **OrderReader** chỉ có một thao tác công khai: tìm đơn theo mã. Dữ liệu hợp đồng được đặt ra như sau:

| Ca | Đầu vào | Phản hồi mô phỏng | Kết quả SDK cần đặc tả |
|---|---|---|---|
| A1 | Mã `DH-101` | HTTP 200, nội dung ở khối dữ liệu dưới đây | Đối tượng đơn với đúng mã, trạng thái và số lượng |
| A2 | Mã `DH-999` | HTTP 404, mã nghiệp vụ `ORDER_NOT_FOUND` | Kết quả “không tìm thấy”, không phải danh sách rỗng |
| A3 | Chuỗi rỗng | Không sử dụng phản hồi mô phỏng | Lỗi đầu vào trước ranh giới transport |
| A4 | Mã `DH-102` | HTTP 200, có mã đơn nhưng thiếu `status` | Lỗi hợp đồng phản hồi, không mặc định thành `ready` |

```json
{
  "order_id": "DH-101",
  "status": "ready",
  "item_count": 3
}
```

Khối JSON là bản ghi giả tĩnh. `ready` là trạng thái nghiệp vụ do đề đặt, không phải trạng thái của kết nối HTTP. `ORDER_NOT_FOUND` ở A2 được SDK ánh xạ theo hợp đồng giả này; không suy rộng rằng mọi HTTP 404 trong mọi API đều có nghĩa đó.

### Công việc cần làm trên đặc tả

1. Định nghĩa đầu vào hợp lệ: chuỗi mã khác rỗng; không tự thay đổi mã của người gọi.
2. Chọn một cách biểu diễn “không tìm thấy”, chẳng hạn giá trị kết quả riêng; ghi rõ để không trộn với lỗi hợp đồng.
3. Định nghĩa dữ liệu bắt buộc của đối tượng đơn. Ở A4, ghi chính xác trường còn thiếu.
4. Vẽ ranh giới: người gọi → phương thức SDK → transport mô phỏng → bộ chuyển đổi kết quả.
5. Nêu quyền sở hữu tài nguyên trong thiết kế: ai cung cấp client, ai chịu trách nhiệm kết thúc vòng đời của nó. Nếu chưa thiết kế phần này, ghi là việc còn mở.
6. Ghi phiên bản hợp đồng giả và phiên bản phân phối dự kiến như hai khái niệm khác nhau.

**Ngoài phạm vi:** xác thực thật, thanh toán, gửi thông báo, khám phá endpoint, kiểm tra dịch vụ đang hoạt động, tự động thử lại thao tác ghi. Không cần thêm các phần đó để chứng minh năng lực chọn và đặc tả SDK.

### Bàn giao đủ dùng

Người nhận cần bảng A1–A4, tên và nghĩa phương thức công khai, cách biểu diễn từng kết quả, giới hạn mô phỏng và danh sách phụ thuộc dự kiến. Một tệp ví dụ chỉ có ca thành công là chưa đủ. Tài liệu phải nói được người gọi xử lý A2 khác A4 ở đâu.

Tiêu chí đạt của **bài thiết kế**: cả bốn ca ánh xạ đơn nghĩa; không ca nào cần mạng thật; không biến thiếu dữ liệu thành giá trị mặc định tùy tiện. Việc bảng ca đạt yêu cầu chưa chứng minh gói thư viện đã được kiểm thử hoặc phát hành.

## 6. Nhánh B: CLI SQLite cho dữ liệu cục bộ

### Khi nên chọn

Chọn nhánh này khi người dùng chấp nhận dòng lệnh và trọng tâm là dữ liệu: nhập đúng, truy xuất đúng, cập nhật đúng bản ghi và còn nguyên sau khi ứng dụng kết thúc. **CLI** là giao diện dòng lệnh; **SQLite** là lựa chọn lưu trữ trong bài, không phải tên của giao diện.

Trong thư viện chuẩn Python, `argparse` hỗ trợ phân tích đối số và tạo thông tin trợ giúp. Với cách dùng mặc định, danh sách đối số không hợp lệ thường dẫn đến thông báo ở stderr và mã thoát 2. Hợp đồng lỗi nghiệp vụ của ứng dụng vẫn cần được định nghĩa riêng. Xem [Python 3.13: argparse](https://docs.python.org/3.13/library/argparse.html#exit-on-error).

### Tình huống và dữ liệu giả

Công cụ giả lập **ViecNho** quản lý công việc cục bộ. Có ba thao tác ở mức đặc tả: thêm việc, xem danh sách, đánh dấu hoàn thành. Đây là tên hành vi, không phải câu lệnh để nhập vào terminal.

| Mã việc | Tiêu đề | Trạng thái ban đầu |
|---|---|---|
| 1 | Soạn nhãn hộp mẫu | `open` |
| 2 | Kiểm đếm sổ mẫu | `done` |

Đề quy ước `id` là số nguyên định danh, `title` là chuỗi sau khi bỏ khoảng trắng ở hai đầu, `status` chỉ nhận `open` hoặc `done`. Tiêu đề trống sau chuẩn hóa là không hợp lệ. Dữ liệu khởi tạo thuộc một bộ giả riêng; không suy luận về dữ liệu cá nhân trên máy người học.

### Bảng chuyển trạng thái cần hoàn thành

Mỗi hàng dưới đây là **ca độc lập**, bắt đầu lại từ đúng hai bản ghi ban đầu. Không cộng dồn các hàng.

| Ca | Yêu cầu giả định | Kết quả dữ liệu mong đợi | Phản hồi cho người dùng |
|---|---|---|---|
| B1 | Thêm “Gấp tờ hướng dẫn mẫu” | Thêm mã 3 ở trạng thái `open`, tổng 3 bản ghi | Xác nhận mã mới |
| B2 | Thêm tiêu đề chỉ có khoảng trắng | Không đổi, vẫn 2 bản ghi | Nêu tiêu đề không hợp lệ |
| B3 | Hoàn thành mã 1 | Mã 1 thành `done`, mã 2 không đổi | Xác nhận mã 1 đã hoàn thành |
| B4 | Hoàn thành mã 9 | Không đổi, vẫn 2 bản ghi | Nêu không có mã 9 |
| B5 | Hoàn thành mã 2 lần nữa | Không đổi, vẫn 2 bản ghi | Nêu việc đã hoàn thành, theo chính sách của đề |

Mã 3 ở B1 là kết quả theo quy ước cấp mã của bộ dữ liệu giả này, không phải lời hứa rằng SQLite luôn cấp mã liên tục trong mọi trường hợp.

### Những quyết định phải ghi trong bản thiết kế

- Thứ tự hiển thị: tăng dần theo mã để người nhận đối chiếu dễ dàng.
- Đường dẫn lưu trữ: dùng một vị trí dữ liệu giả xác định trong đặc tả, không phụ thuộc ngầm vào nơi người dùng đứng khi mở ứng dụng.
- Ranh giới ghi: một thao tác nghiệp vụ được mô tả như một đơn vị thay đổi; thất bại thì không ghi một phần.
- Kênh đầu ra: kết quả thông thường tách khỏi chẩn đoán; mã thoát cho từng nhóm kết quả cần có bảng riêng.
- Tình huống mở lại: bảng mong đợi sau mở lại phải bằng bảng đã được lưu thành công trước đó.
- Tài nguyên: kết nối có chủ sở hữu và thời điểm đóng rõ ràng.

Về cơ chế, `sqlite3` cung cấp giao diện Python cho cơ sở dữ liệu SQLite không cần tiến trình máy chủ riêng. Khi thiết kế thao tác dữ liệu, dùng tham số ràng buộc cho giá trị thay vì ghép chuỗi SQL. Context manager của connection xử lý commit/rollback của giao dịch đang mở theo điều kiện sử dụng, **không tự đóng kết nối**. Chính sách giao dịch phải phù hợp phiên bản Python được ghi trong hồ sơ. Xem [Python 3.13: sqlite3](https://docs.python.org/3.13/library/sqlite3.html), đặc biệt [connection context manager](https://docs.python.org/3.13/library/sqlite3.html#how-to-use-the-connection-context-manager).

### Bàn giao đủ dùng

Bộ bàn giao gồm hợp đồng đầu vào/đầu ra CLI, từ điển dữ liệu, bảng B1–B5, chính sách giao dịch, vị trí dữ liệu giả và quy trình khôi phục bộ giả ở mức mô tả. Không dùng cơ sở dữ liệu thật để minh họa khôi phục.

Tiêu chí đạt của bài thiết kế: xác định được chính xác bản ghi nào thay đổi; B2, B4, B5 không tạo bản ghi mới; có tiêu chí lưu bền độc lập với việc chương trình in thông báo thành công. Không lấy dòng “đã lưu” làm bằng chứng duy nhất rằng dữ liệu sẽ còn sau khi kết thúc tiến trình.

## 7. Nhánh C: Chẩn đoán sự cố ứng dụng và cấu hình

### Khi nên chọn

Chọn nhánh này khi ứng dụng đã có đặc tả nhưng kết quả quan sát được không khớp. Mục tiêu là thu hẹp nguyên nhân bằng bằng chứng, đề xuất thay đổi nhỏ và nói rõ cách xác nhận, thay vì xây thêm tính năng.

Nhật ký giúp ghi lại sự kiện và mức độ quan trọng; đầu ra phục vụ sử dụng CLI thông thường khác với thông tin phục vụ điều tra lỗi. Tài liệu Logging HOWTO cũng phân biệt các mục đích này. Xem [Python 3.13: Logging HOWTO](https://docs.python.org/3.13/howto/logging.html#when-to-use-logging). Một dòng nhật ký vẫn chỉ là một quan sát, không tự chứng minh mọi bước phía sau đã thành công.

### Hồ sơ giả lập C: mở nhầm vị trí dữ liệu

Toàn bộ nội dung sau là dữ kiện đã được đề bài giả lập cung cấp, không phải kết quả kiểm tra một máy thật:

```text
Ứng dụng: ViecNho, bản bài tập 0.1
Quy ước cần đạt: dữ liệu luôn thuộc vùng viec-nho-mau/data
Cấu hình hiện tại: database_path = data/viec.db
Quy tắc hiện tại: đường dẫn tương đối được ghép với thư mục làm việc
Lượt A: thư mục làm việc = viec-nho-mau
         đường dẫn hiệu lực = viec-nho-mau/data/viec.db
         nguồn dữ liệu giả này có 2 bản ghi
Lượt B: thư mục làm việc = noi-mo-khac
         đường dẫn hiệu lực = noi-mo-khac/data/viec.db
         nguồn dữ liệu giả này có 0 bản ghi
Quan sát giả định: A hiển thị 2 việc, B hiển thị 0 việc
Nhật ký giả định: cả hai lượt đều ghi "database opened"
```

Các tên đường dẫn ở đây chỉ là nhãn logic của hồ sơ. Không dùng chúng để tìm tệp hoặc thay đổi dữ liệu trên máy.

### Quy trình suy luận

1. **Phát biểu chênh lệch:** cùng ứng dụng và cùng kỳ vọng vị trí dữ liệu, nhưng hai lượt hiển thị khác nhau.
2. **Tách quan sát khỏi diễn giải:** “B có 0 bản ghi” là quan sát được đề cho; “các việc đã bị xóa” chưa được chứng minh.
3. **Đặt giả thuyết:** H1, vị trí dữ liệu thay đổi theo thư mục làm việc; H2, thao tác hoàn thành việc làm mất bản ghi.
4. **Đối chiếu với hồ sơ:** hai đường dẫn hiệu lực khác nhau hỗ trợ H1. Hồ sơ không nêu thao tác hoàn thành giữa hai lượt nên chưa có bằng chứng hỗ trợ H2.
5. **Đề xuất thay đổi nhỏ:** đặc tả một gốc dữ liệu rõ ràng và cách giải quyết đường dẫn nhất quán, không thay đổi dữ liệu nguồn để che triệu chứng.
6. **Đề xuất tiêu chí xác nhận:** với hai bối cảnh A/B giả lập, đường dẫn hiệu lực đều phải trỏ về nguồn dữ liệu đã quy định; kết quả mong đợi là cùng hai bản ghi ban đầu.
7. **Ghi giới hạn:** kết luận chỉ giải thích hồ sơ này. Chưa có bằng chứng về mọi lỗi có thể xảy ra trong chức năng lưu.

Kết luận mẫu phù hợp: “Theo quy tắc giải quyết đường dẫn và hai đường dẫn hiệu lực đã cho, hai lượt đang đọc hai nguồn dữ liệu khác nhau. Hồ sơ hỗ trợ nguyên nhân cấu hình đường dẫn phụ thuộc thư mục làm việc, chưa hỗ trợ kết luận dữ liệu bị xóa.”

### Những ca thông thường có thể dùng thay thế

Nếu không chọn hồ sơ C, có thể thiết kế một hồ sơ độc lập về thiếu trường cấu hình, nhầm môi trường phụ thuộc hoặc bộ lọc danh sách chưa được bỏ. Mỗi hồ sơ phải tự đủ dữ kiện. Không gộp nhiều lỗi vào một chuỗi để làm bài có vẻ khó hơn, và không yêu cầu truy cập máy hoặc dịch vụ thật để điền chỗ trống.

### Bàn giao đủ dùng

Người tiếp nhận cần: mô tả triệu chứng, bối cảnh giả lập, bảng giả thuyết/bằng chứng, thay đổi đề xuất, tiêu chí xác nhận và điều còn chưa biết. Không ghi “đã sửa” khi chỉ mới đề xuất sửa. Một báo cáo đáng tin có thể kết thúc bằng “chưa đủ dữ kiện” nếu chỉ rõ dữ kiện nào còn thiếu và nó phân biệt những giả thuyết nào.

## 8. Nhánh D: Ứng dụng quản lý công việc desktop

### Khi nên chọn

Chọn nhánh này khi người nhận cần thao tác trực tiếp với cửa sổ và khó khăn chính là luồng tương tác. Bài tập nên nhỏ: một danh sách, một vùng nhập tiêu đề, một thao tác hoàn thành và một bộ lọc. Không thêm lịch, đồng bộ tài khoản hay thông báo nền trước khi giải thích được luồng cơ bản.

Tkinter là giao diện Python với Tcl/Tk. Trong mô hình sự kiện thông thường, trình xử lý sự kiện kéo dài có thể ngăn sự kiện khác được xử lý. Vì vậy, bản thiết kế cần tránh đặt công việc dài trong hàm xử lý tương tác. Đây là cơ sở kỹ thuật, không phải xác nhận giao diện đã phản hồi tốt trên máy nào. Xem [Python 3.13: Tkinter threading model](https://docs.python.org/3.13/library/tkinter.html#threading-model).

### Bản vẽ và dữ liệu giả

Ứng dụng giả lập **BanViec** dùng đúng hai bản ghi sau cho các ca D độc lập:

| Mã việc | Tiêu đề | Trạng thái |
|---|---|---|
| 1 | Soạn nhãn hộp mẫu | `open` |
| 2 | Kiểm đếm sổ mẫu | `done` |

```text
BanViec
[ Tiêu đề việc mới                         ] [Thêm]
Bộ lọc: [Tất cả | Chưa hoàn thành | Đã hoàn thành]
Danh sách: mã - tiêu đề - trạng thái
[Đánh dấu hoàn thành]
Vùng thông báo: kết quả thao tác gần nhất
```

Bản vẽ này không phải ảnh chụp phần mềm đang hoạt động. Thứ tự bộ lọc chỉ là đề xuất của bài học.

### Bảng sự kiện và kết quả

Mỗi ca bắt đầu lại từ hai bản ghi ban đầu; khi đề không nói khác, bộ lọc đang là “Tất cả”.

| Ca | Sự kiện giả định | Trạng thái màn hình mong đợi | Dữ liệu mong đợi |
|---|---|---|---|
| D1 | Nhập “Gấp tờ hướng dẫn mẫu”, chọn Thêm, lưu thành công theo kịch bản | Hiện việc mới mã 3, xóa vùng nhập, thông báo thành công | 3 bản ghi, mã 3 là `open` |
| D2 | Nhập toàn khoảng trắng rồi chọn Thêm | Hiện giải thích tại vùng nhập, không tạo dòng | Không đổi, 2 bản ghi |
| D3 | Chọn mã 1 rồi đánh dấu hoàn thành, lưu thành công theo kịch bản | Mã 1 mang trạng thái `done` | 2 bản ghi, cả hai là `done` |
| D4 | Chọn bộ lọc “Chưa hoàn thành” | Chỉ hiện mã 1, thông tin bộ lọc rõ ràng | Vẫn đủ 2 bản ghi |
| D5 | Thêm tiêu đề hợp lệ nhưng kịch bản lưu trả lỗi ghi tệp thông thường | Không báo đã lưu; giữ nội dung nhập để sửa hoặc thử lại có chủ đích | Không thêm bản ghi đã lưu |

D4 minh họa khác biệt giữa **không hiển thị** và **không tồn tại**. D5 buộc người thiết kế xác định rõ đâu là bản nháp giao diện, đâu là dữ liệu đã lưu. Đề chọn chính sách đơn giản: chỉ đưa việc mới vào danh sách đã lưu sau khi nhận kết quả lưu thành công của kịch bản.

### Phân tách trách nhiệm trong thiết kế

```text
Sự kiện giao diện
    -> kiểm tra đầu vào
    -> thao tác nghiệp vụ
    -> lớp lưu trữ giả
    -> kết quả thành công/không thành công
    -> cập nhật trạng thái màn hình
```

Nghiệp vụ không nên phụ thuộc vào việc người dùng bấm nút hay dùng phím tắt. Danh sách hiển thị là kết quả của dữ liệu và bộ lọc, không phải nguồn dữ liệu độc lập. Nếu thêm công việc dài trong thiết kế mở rộng, phải nêu trạng thái đang xử lý và quyền sở hữu việc cập nhật giao diện; không mặc nhiên coi việc thêm luồng nền là giải pháp hoàn chỉnh.

### Bàn giao đủ dùng

Người nhận cần bản vẽ, từ điển trạng thái, bảng D1–D5, quy tắc lưu và mô tả môi trường đồ họa dự kiến. Mức hỗ trợ hệ điều hành là một tuyên bố cần bằng chứng riêng. Bài vẽ tĩnh không đủ để ghi đã kiểm tra độ rõ nét, khả năng sử dụng bàn phím, tương tác hoặc đóng gói desktop.

## 9. Giữ phần chung, không gộp bốn dự án

Một số năng lực dùng lại được giữa các nhánh, nhưng bằng chứng cần bàn giao khác nhau:

| Phần dùng chung | Giữ thế nào cho gọn | Không nên suy rộng |
|---|---|---|
| Kiểm tra đầu vào | Một bộ quy tắc nghiệp vụ được mô tả rõ | Có quy tắc không có nghĩa mọi giao diện đã áp dụng đúng |
| Lưu trữ | Hợp đồng lưu/đọc và ý nghĩa thành công | Có SQLite không có nghĩa đã giải quyết đồng bộ nhiều máy |
| Phân phối | Danh sách thành phần và phụ thuộc dự kiến | Có thư mục mã nguồn không đồng nghĩa đã có bản phân phối dùng được |
| Quan sát | Sự kiện cần ghi, kết quả cần trình bày | Có nhật ký không đồng nghĩa xác định được nguyên nhân |
| Kiểm chứng | Ca, kết quả mong đợi, trạng thái bằng chứng | Có bảng ca không đồng nghĩa đã thực hiện các ca |

Ví dụ, có thể chọn CLI SQLite làm nhánh chính rồi dự kiến tái dùng nghiệp vụ cho desktop ở một vòng sau. Trong vòng hiện tại, không cần dựng cả hai giao diện. Ngược lại, nếu chọn desktop và lớp lưu trữ chỉ là mô phỏng, phải ghi rõ chưa chứng minh lưu bền, không mượn tên SQLite để tạo cảm giác phần đó đã hoàn tất.

Môi trường và phụ thuộc cũng là phần bàn giao. Python Packaging User Guide phân biệt gói phân phối được cài đặt với package được import trong mã nguồn. Vì vậy, hồ sơ nên ghi rõ đang bàn về thành phần nào, thay vì dùng một tên mơ hồ cho cả hai. Xem [Python Packaging User Guide: Installing Packages](https://packaging.python.org/en/latest/tutorials/installing-packages/).

Trong bài ngoại tuyến, người học chỉ lập danh sách phiên bản Python, phụ thuộc và loại hiện vật **dự kiến**. Nếu không có hiện vật hoặc chưa kiểm chứng tương thích, đánh dấu chưa có; không tải gói hay tạo lời khẳng định phát hành để lấp chỗ trống.

## 10. Sản phẩm mẫu: biến lựa chọn thành phiếu bàn giao

Phiếu dưới đây là mẫu điền bằng văn bản, không phải cấu hình để thực thi:

```text
Tên bài và mã phiên bản đặc tả:
Người nhận / việc họ cần làm:
Khoảng trống năng lực:
Nhánh chính:
Lý do chọn / lý do chưa chọn ba nhánh còn lại:
Đầu vào giả lập và quy tắc bắt đầu lại từng ca:
Trong phạm vi:
Ngoài phạm vi:
Kết quả mong đợi và tiêu chí chấp nhận:
Thành phần, môi trường và phụ thuộc dự kiến:
Hiện vật đã có:
Tình trạng bằng chứng: đã rà soát tĩnh / chưa thực thi
Giới hạn, điều chưa biết và người tiếp nhận cần quyết định:
Điều kiện chuyển sang bài tiếp theo:
```

### Ví dụ điền ngắn cho nhánh CLI SQLite

- **Người nhận:** người dùng nội bộ giả lập, chấp nhận dòng lệnh, cần lưu danh sách việc cục bộ.
- **Khoảng trống:** chưa mô tả được cập nhật bản ghi không tồn tại và dữ liệu sau mở lại.
- **Nhánh chọn:** CLI SQLite. Chưa chọn SDK vì không có người tích hợp API; chưa chọn desktop vì không cần cửa sổ; chưa chọn chẩn đoán vì không có sự cố cần giải thích.
- **Đầu vào:** hai bản ghi B; từng ca B1–B5 bắt đầu lại từ bộ này.
- **Phạm vi:** hợp đồng thêm/xem/hoàn thành, quy tắc dữ liệu và chính sách lưu.
- **Chấp nhận thiết kế:** kết quả từng ca xác định được; lỗi đầu vào không thay dữ liệu; có bảng mã thoát, chính sách giao dịch và tiêu chí lưu bền.
- **Hiện vật:** đặc tả và bảng ca. Chưa có ứng dụng, cơ sở dữ liệu hay bản phân phối được kiểm chứng.
- **Tiếp theo:** chỉ bổ sung giao diện khác khi nghiệp vụ và hợp đồng lưu được chấp nhận; kiểm chứng thực nghiệm là công việc riêng, chưa được thực hiện trong bài này.

### Phiếu VN-01 hoàn chỉnh ở mức thiết kế

**Bối cảnh và đầu vào:** một người dùng nội bộ giả lập cần quản lý việc cục bộ, chấp nhận dòng lệnh, không cần cửa sổ hoặc API. Khoảng trống cần luyện là hợp đồng cập nhật và lưu bền. Dùng đúng hai bản ghi B của ViecNho; từng ca dưới đây khởi đầu lại độc lập. Đây là sản phẩm tài liệu đầu-cuối: từ quyết định chọn nhánh đến tiêu chí người nhận có thể đối chiếu, không phải ứng dụng đã chạy.

| Trường bàn giao | Nội dung đã chốt trong phiếu |
|---|---|
| Tên và phiên bản đặc tả | VN-01, phiên bản tài liệu 1; phiên bản ứng dụng chưa có |
| Nhánh chính và lý do | CLI SQLite vì người nhận chấp nhận dòng lệnh và cần lưu dữ liệu cục bộ; chưa chọn SDK vì không có hợp đồng tích hợp, desktop vì không cần cửa sổ, chẩn đoán vì chưa có sự cố |
| Đầu vào và quy tắc dữ liệu | Bản ghi 1 “Soạn nhãn hộp mẫu”, `open`; bản ghi 2 “Kiểm đếm sổ mẫu”, `done`; mã nguyên, tiêu đề bỏ khoảng trắng hai đầu và không rỗng, trạng thái chỉ `open` hoặc `done` |
| Trong phạm vi | Đặc tả thêm, xem tăng dần theo mã, hoàn thành; bảng kết quả, chính sách lưu và đóng tài nguyên |
| Ngoài phạm vi | Giao diện đồ họa, mạng, nhiều người dùng, đồng bộ, đóng gói hoặc thực thi ứng dụng |
| Thành phần dự kiến | Python 3.13, thư viện chuẩn `argparse` và `sqlite3`; chưa xác nhận tương thích bằng thực nghiệm, không có phụ thuộc bên thứ ba dự kiến |
| Vị trí dữ liệu logic | `viec-nho-mau/data/viec.db`, xác định từ gốc dữ liệu giả đã chốt, không lấy thư mục làm việc làm gốc ngầm |
| Chính sách lưu | Mỗi thay đổi là một đơn vị; thất bại thì giữ nguyên trạng thái đã lưu trước thao tác. Kết nối thuộc lớp lưu trữ, phải kết thúc vòng đời sau thao tác theo thiết kế |
| Hợp đồng phản hồi dự kiến | Kết quả nghiệp vụ ở kênh đầu ra thông thường; lỗi ở kênh chẩn đoán. Mã thoát do bài này chọn: 0 thành công hoặc đã hoàn thành, 2 đầu vào sai, 3 thiếu bản ghi, 1 không lưu được |
| Hiện vật có thể bàn giao ngay | Phiếu VN-01 này, từ điển dữ liệu, bảng B1–B5 và bảng chấp nhận bên dưới; không có tệp cơ sở dữ liệu hay bản phân phối |
| Tình trạng bằng chứng | Đặc tả để đối chiếu tĩnh; toàn bộ kết quả là mong đợi, chưa thực thi và chưa xác nhận lưu bền |
| Điều chưa biết và bước tiếp | Khả năng tương thích, lưu bền thực tế và chất lượng đóng gói chưa được kiểm chứng. Người tiếp nhận chỉ duyệt độ đầy đủ của đặc tả ở vòng này |

**Bảng chấp nhận thiết kế hoàn chỉnh:** “Khi” là yêu cầu giả định trên giấy, không phải lời mời thực hiện thao tác. Mỗi hàng dùng lại trạng thái ban đầu hai bản ghi; riêng hàng mở lại mô tả trạng thái sau thành công B1 theo giả định đã nêu.

| Mã | Cho trước | Khi | Thì kết quả mong đợi |
|---|---|---|---|
| VN1 | Hai bản ghi B, tiêu đề hợp lệ “Gấp tờ hướng dẫn mẫu” | Yêu cầu thêm và kịch bản lưu thành công | Có mã 3, `open`, tổng 3 bản ghi; phản hồi mã 3, mã thoát 0 |
| VN2 | Hai bản ghi B, tiêu đề toàn khoảng trắng | Yêu cầu thêm | Vẫn 2 bản ghi; nêu tiêu đề không hợp lệ, mã thoát 2 |
| VN3 | Hai bản ghi B | Yêu cầu hoàn thành mã 1, lưu thành công | Chỉ mã 1 đổi thành `done`, tổng vẫn 2; xác nhận mã 1, mã thoát 0 |
| VN4 | Hai bản ghi B | Yêu cầu hoàn thành mã 9 | Dữ liệu không đổi; nêu không có mã 9, mã thoát 3 |
| VN5 | Hai bản ghi B | Yêu cầu hoàn thành mã 2 | Dữ liệu không đổi; nêu đã hoàn thành, mã thoát 0 theo chính sách không đổi trạng thái |
| VN6 | Hai bản ghi B, yêu cầu thêm hợp lệ, hồ sơ giả định báo không lưu được | Đánh giá hợp đồng lỗi lưu | Vẫn đúng 2 bản ghi ban đầu, không báo tạo thành công; thông tin lỗi ở kênh chẩn đoán, mã thoát 1 |
| VN7 | Giả định VN1 đã lưu thành công, có các mã 1, 2, 3 | Mô tả lần mở lại từ cùng nguồn dữ liệu logic | Danh sách mong đợi là mã 1 `open`, mã 2 `done`, mã 3 `open`, tăng dần theo mã; chưa coi đây là kết quả thực nghiệm |

**Vì sao thiết kế như vậy?**

1. Chỉ chọn một giao diện để bằng chứng bám đúng khoảng trống cập nhật/lưu bền; thêm GUI sẽ làm tăng phạm vi mà không giải quyết nhu cầu mới nào.
2. Tách lỗi đầu vào, thiếu bản ghi và lỗi lưu để người nhận biết loại kết quả nào giữ nguyên dữ liệu và vì sao; không gộp tất cả thành một thông báo “không thành công”.
3. Chốt gốc dữ liệu logic và tiêu chí mở lại để tránh lấy dòng xác nhận làm bằng chứng lưu bền; tiêu chí VN7 vẫn phải mang nhãn mong đợi.
4. Đặt lại dữ liệu từng ca để VN4 và VN5 có thể đối chiếu độc lập, không phụ thuộc vào việc người đọc xét VN1 trước hay sau.

**Nhánh ngoại lệ:** nếu nhu cầu mới bắt buộc cửa sổ, phiếu phải mở lại quyết định chọn nhánh và bổ sung hợp đồng trạng thái màn hình trước khi nhận phạm vi desktop. Nếu chỉ có lỗi lưu VN6, giữ CLI và quy tắc không ghi một phần; không chuyển sang GUI để che lỗi. Cả hai quyết định đều chỉ được lập trên hồ sơ giả, không cần thao tác với máy hay dịch vụ thật.

Một phiếu có giá trị khi người khác biết **đã có gì, chưa biết gì và không nên tin điều gì quá mức**. Các nhãn “dự kiến”, “mong đợi”, “đã rà soát tĩnh” phải nhất quán trong cả phần tóm tắt lẫn các bảng chi tiết.

## 11. Các lựa chọn thường gặp và cách xử lý

| Nhu cầu giả lập | Chọn trước | Chi tiết làm thay đổi quyết định |
|---|---|---|
| Thư viện để đồng nghiệp Python đọc đơn từ hợp đồng API mẫu | SDK HTTP | Người nhận gọi phương thức, không thao tác màn hình |
| Công cụ cục bộ cho người quen dòng lệnh, cần danh sách việc còn sau khi đóng | CLI SQLite | Trọng tâm là lưu bền và hợp đồng đầu vào/đầu ra |
| Cùng chương trình nhưng hai bối cảnh mở cho hai danh sách khác nhau | Chẩn đoán sự cố | Có chênh lệch cần giải thích trước khi thêm chức năng |
| Người dùng cần thêm và lọc việc bằng biểu mẫu | Desktop | Trọng tâm là trạng thái và phản hồi của giao diện |
| Muốn “học cả API, DB, GUI và triển khai trong một bài” | Chưa chốt | Thiếu một kết quả ưu tiên và tiêu chí chấp nhận |
| Muốn dịch vụ web nhiều người dùng, có hàng đợi tác vụ nền | Chưa coi bốn nhánh là đủ | Cần tách bài nền tảng với bài kiến trúc/vận hành dịch vụ |

Trường hợp “muốn làm hồ sơ năng lực” cũng cần chọn đối tượng xem hồ sơ. Nếu muốn chứng minh khả năng thiết kế thư viện, ưu tiên bảng hợp đồng SDK rõ. Nếu muốn chứng minh năng lực hỗ trợ vận hành, một báo cáo nguyên nhân có bằng chứng thường phù hợp hơn việc thêm một màn hình không liên quan.

## Lỗi thường gặp và cách sửa

Các lỗi dưới đây xuất hiện ngay ở bản chọn bài, trước cả khi có mã nguồn. Cột giữa nêu nguyên nhân hoặc hệ quả để người rà soát biết vì sao phải sửa.

| Sai lầm / biểu hiện | Vì sao gây khó khi bàn giao | Cách sửa phạm vi |
|---|---|---|
| Chọn công nghệ trước mục tiêu | Không biết tiêu chí nào chứng minh đã học được | Viết một câu về người nhận và kết quả cần có, chẳng hạn “lập trình viên Python cần phân biệt có đơn với không có đơn” thay cho “học API” |
| Gộp bốn nhánh | Không đủ chú ý cho hợp đồng và bằng chứng | Chọn nhánh chính, ghi phần mở rộng riêng; ví dụ chốt CLI với B1–B5, để desktop sang vòng có nhu cầu cửa sổ |
| Chỉ mô tả ca thành công | Người tiếp nhận không biết kết quả rỗng/lỗi có nghĩa gì | Thêm ca không thành công thông thường, có kết quả rõ; tách A2 “không tìm thấy” với A4 “thiếu trường status”, không trả cùng một đơn rỗng |
| Dùng dữ liệu thật để bài có vẻ thực tế | Vượt phạm vi và khó chia sẻ bộ luyện | Giữ bản ghi giả tối thiểu, đủ tái lập suy luận; dùng đúng hai bản ghi B, không chép danh sách việc cá nhân vào phiếu |
| Coi thiết kế là đã thực thi | Người nhận dựa vào một bảo đảm chưa có | Ghi mức bằng chứng ở từng kết luận; đổi “đã xác nhận lưu bền” thành “tiêu chí mở lại mong đợi, chưa thực thi” khi chỉ có bảng ca |
| Thêm GUI để chữa lỗi lưu chưa hiểu | Đổi hình thức nhưng giữ nguyên nguyên nhân | Chẩn đoán trước, thiết kế giao diện sau; với hồ sơ C, bàn giao kết luận khác nguồn dữ liệu và đề xuất gốc nhất quán trước khi xét cửa sổ |

## Bài thực hành

Không cần viết mã hay thao tác với ứng dụng. Với mỗi tình huống độc lập dưới đây, trả lời bốn ý: nhánh chính, lý do quyết định, hiện vật bàn giao và một điều chưa được phép khẳng định.

Các bài tăng từ nhận diện nhu cầu đến xử lý thiếu bằng chứng và tổng hợp quyết định. Chỉ dùng dữ kiện giả được nêu; không đi tìm thêm dữ liệu trên máy hoặc dịch vụ thật. Ngoài bốn ý chung, mỗi bài có đầu ra riêng dưới đây.

**Bài 1.** Một nhóm giả lập đã có bảng phản hồi cho mã đơn `DH-101` và `DH-999`. Người nhận chỉ muốn dùng thư viện Python để phân biệt đơn tồn tại và không tồn tại. Người học chưa biết nên trả đối tượng rỗng hay kết quả riêng khi không có đơn.

Đầu ra riêng: bảng hai hàng ánh xạ A1/A2 sang kết quả công khai và một câu loại trừ desktop.

**Bài 2.** Một người dùng giả lập chấp nhận dòng lệnh. Họ cần ba hành vi thêm, xem và hoàn thành việc; điều họ quan tâm nhất là cập nhật đúng bản ghi và dữ liệu không biến mất sau khi đóng. Chưa có yêu cầu cửa sổ hay API.

Đầu ra riêng: dùng hai bản ghi B làm đầu vào, ghi trạng thái cuối cho ba ca độc lập: hoàn thành mã 1, hoàn thành mã 9, hoàn thành mã 2 lần nữa; thêm một tiêu chí lưu bền ở mức mong đợi.

**Bài 3.** Hồ sơ giả lập chỉ có hai dòng: “lượt A thấy hai việc” và “lượt B thấy không có việc”. Không có đường dẫn hiệu lực, cấu hình hay thông tin bộ lọc. Người giao bài yêu cầu kết luận dữ liệu đã bị xóa.

Đầu ra riêng: bảng ít nhất hai giả thuyết chưa phân biệt được, mỗi giả thuyết kèm loại dữ kiện còn thiếu; viết kết luận không vượt bằng chứng. Chỉ nêu dữ kiện cần có trong hồ sơ, không thực hiện thu thập.

**Bài 4.** Người dùng giả lập cần biểu mẫu nhập, bộ lọc và thông báo lưu lỗi dễ hiểu. Lớp lưu trữ được thay bằng kịch bản thành công/không thành công cố định. Hiện chỉ có bản vẽ, chưa có môi trường kiểm tra giao diện.

Đầu ra riêng: dùng hai bản ghi D và ba ca độc lập D1, D4, D5 để viết bảng hai cột “màn hình mong đợi / dữ liệu đã lưu mong đợi”; thêm nhãn mức bằng chứng cho bản thiết kế.

**Bài 5.** Có đúng hồ sơ C với hai đường dẫn hiệu lực khác nhau. Người học muốn chuyển ngay sang xây desktop để giải quyết hiện tượng danh sách khác nhau.

Đầu ra riêng: một phiếu bàn giao rút gọn gồm nhánh ưu tiên, lý do chưa chọn ba nhánh khác, kết luận từ hồ sơ C, thay đổi đề xuất, tiêu chí xác nhận mong đợi cho A/B và điều kiện xem xét desktop ở vòng sau. Không được tuyên bố đã sửa.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **SDK HTTP.** Bàn giao bảng ánh xạ phản hồi và hợp đồng kết quả công khai. Cần quyết định biểu diễn “không tìm thấy”, không tự điền một đơn rỗng. Không được khẳng định API thật đã được tích hợp hoặc kiểm chứng.

   | Ca | Kết quả công khai đã chọn cho bản đặc tả |
   |---|---|
   | A1: `DH-101` | Đơn `DH-101`, `status=ready`, `item_count=3` |
   | A2: `DH-999` | Kết quả riêng “không tìm thấy”, không có đối tượng đơn |

   Chưa chọn desktop vì người nhận gọi thư viện, không cần thao tác bằng cửa sổ; giao diện không bổ sung bằng chứng cho hợp đồng này.

2. **CLI SQLite.** Bàn giao mô hình bản ghi, ca cập nhật, chính sách giao dịch và tiêu chí lưu bền. Không được khẳng định dữ liệu thật đã an toàn chỉ vì đặc tả có mục lưu trữ.

   | Ca độc lập | Trạng thái cuối mong đợi |
   |---|---|
   | Hoàn thành mã 1 | Mã 1 `done`, mã 2 `done`, tổng 2 bản ghi |
   | Hoàn thành mã 9 | Mã 1 `open`, mã 2 `done`, tổng 2; phản hồi không có mã 9 |
   | Hoàn thành lại mã 2 | Mã 1 `open`, mã 2 `done`, tổng 2; phản hồi đã hoàn thành |

   Tiêu chí lưu bền: sau giả định ca hoàn thành mã 1 đã lưu thành công, lần mở lại từ cùng vị trí dữ liệu phải cho đúng hai mã đều `done`. Đây là kết quả mong đợi, chưa quan sát thực nghiệm; việc tách các ca tránh lấy trạng thái ca trước làm đầu vào ngầm cho ca sau.

3. **Chẩn đoán sự cố, với kết luận chưa đủ dữ kiện.** Bàn giao bảng giả thuyết và thông tin còn thiếu: vị trí dữ liệu, cấu hình, bộ lọc, chuỗi thao tác. Không chấp nhận kết luận xóa dữ liệu vì quan sát danh sách rỗng có nhiều cách giải thích. Bài chỉ lập danh sách bằng chứng cần có, không đi thu thập từ máy thật.

   | Giả thuyết | Dữ kiện cần có trong hồ sơ để phân biệt |
   |---|---|
   | Hai lượt đọc hai nguồn dữ liệu khác nhau | Đường dẫn hiệu lực, cấu hình và quy tắc giải quyết đường dẫn của A/B |
   | Cùng dữ liệu nhưng bộ lọc B ẩn mọi dòng | Nguồn dữ liệu của A/B, bộ lọc đang áp dụng và danh sách trước lọc |
   | Đã có thao tác làm thay đổi dữ liệu | Chuỗi thao tác và trạng thái bản ghi trước/sau trong hồ sơ giả |

   Kết luận: “Hai lượt hiển thị khác nhau; dữ kiện hiện có chưa phân biệt được khác nguồn, khác bộ lọc hay thay đổi dữ liệu.” Mỗi giả thuyết cần bằng chứng riêng nên yêu cầu kết luận chắc chắn của người giao bài không làm tăng độ chắc chắn của hồ sơ.

4. **Desktop ở mức thiết kế tĩnh.** Bàn giao bản vẽ và bảng trạng thái cho cả thành công lẫn lỗi lưu. Không được khẳng định giao diện đã sử dụng tốt hoặc lưu bền đã được xác nhận.

   | Ca độc lập | Màn hình mong đợi | Dữ liệu đã lưu mong đợi |
   |---|---|---|
   | D1 | Thấy mã 3, vùng nhập rỗng, thông báo thành công | Mã 1 `open`, mã 2 `done`, mã 3 `open` |
   | D4 | Chỉ thấy mã 1 và bộ lọc “Chưa hoàn thành” | Vẫn mã 1 `open`, mã 2 `done` |
   | D5 | Giữ nội dung nhập, báo không lưu được, không thêm dòng đã lưu | Vẫn mã 1 `open`, mã 2 `done` |

   Nhãn: “Bản thiết kế tĩnh, phản hồi lưu theo kịch bản, chưa thực thi.” D4 không xóa bản ghi; D5 không biến bản nháp thành dữ liệu đã lưu. Đó là lý do cần ghi riêng hai loại trạng thái.

5. **Chẩn đoán sự cố trước.** Hai nguồn dữ liệu khác nhau giải thích được chênh lệch trong hồ sơ. Xây desktop không tự làm đường dẫn nhất quán. Bàn giao kết luận có giới hạn và tiêu chí sửa cấu hình; chưa tuyên bố đã sửa ứng dụng.

   Phiếu rút gọn: ưu tiên chẩn đoán; chưa chọn SDK vì không có nhu cầu gọi API, CLI xây mới vì cần giải thích lệch dữ liệu hiện hữu trước, desktop vì cửa sổ không xử lý nguyên nhân đường dẫn. Kết luận là A/B đọc hai nguồn theo quy tắc đã cho, không phải bằng chứng việc bị xóa. Đề xuất chốt một gốc dữ liệu logic. Tiêu chí mong đợi: cả A/B giải quyết về `viec-nho-mau/data/viec.db` và cùng hai bản ghi ban đầu. Chỉ xem xét desktop khi có nhu cầu tương tác cửa sổ riêng sau khi hợp đồng dữ liệu đã được chấp nhận; hiện mới có báo cáo tĩnh và đề xuất.

</details>

## Câu hỏi tự kiểm tra

1. SDK HTTP và một dịch vụ web do nhóm tự triển khai khác nhau ở vai trò nào? Vì sao không dùng bằng chứng của nhánh này để chứng nhận nhánh kia?
2. “Không tìm thấy đơn” và “phản hồi thành công nhưng thiếu trường bắt buộc” khác nhau ở đâu trong hợp đồng SDK?
3. Vì sao nhánh có tổng điểm cao nhất vẫn có thể bị loại trước khi chốt bài?
4. Danh sách đang lọc có thể dùng làm bằng chứng bản ghi không tồn tại không? Vì sao?
5. Vì sao phiếu bàn giao cần phân biệt package được import với gói phân phối?
6. Một dòng nhật ký hoặc thông báo “đã lưu” chứng minh được điều gì, và còn thiếu gì để khẳng định lưu bền?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. SDK cung cấp giao diện thư viện cho phía gọi; dịch vụ web thực hiện hợp đồng ở phía phục vụ. Bảng phản hồi giả chỉ cho phép rà soát cách SDK diễn giải kết quả, không chứng minh máy chủ, cơ sở dữ liệu dùng chung hoặc tác vụ nền đã hoạt động.
2. Không tìm thấy là kết quả nghiệp vụ được hợp đồng giả quy định riêng; thiếu trường bắt buộc là phản hồi không đáp ứng hợp đồng. Tách hai loại giúp người gọi tránh sử dụng một đối tượng thiếu dữ liệu như thể đó là đơn hợp lệ.
3. Điều kiện bắt buộc được xét trước tổng điểm. Ví dụ, tài liệu ngoại tuyến không đáp ứng mục tiêu xác nhận tương tác thực tế, dù nhánh đó dễ tạo một bản thiết kế; phải thu hẹp mục tiêu hoặc ghi điều kiện chưa đủ, không dùng điểm số để xóa giới hạn.
4. Không. Bộ lọc chỉ quyết định phần được hiển thị, nên danh sách rỗng vẫn có thể đi cùng dữ liệu còn nguyên; cần phân biệt tập dữ liệu nguồn với tập hiển thị trước khi kết luận.
5. Hai khái niệm phục vụ hai việc khác nhau: thành phần được import và hiện vật được cài đặt/phân phối. Ghi riêng giúp người nhận biết tài liệu đang mô tả mã nguồn hay bản phát hành dự kiến, tránh coi có mã import được là đã có bản phân phối được kiểm chứng.
6. Trong hồ sơ thật, dòng đó chỉ cho biết sự kiện được phần mềm báo tại điểm ghi; trong bài này nó còn chỉ là dữ kiện giả. Lưu bền cần bằng chứng đối chiếu trạng thái đã lưu và sau mở lại từ cùng nguồn dữ liệu; bảng mô tả việc đối chiếu ấy vẫn chỉ là tiêu chí mong đợi khi chưa thực hiện.

</details>

## Checklist nghiệm thu

Trước khi bàn giao bản chọn bài và đặc tả, chỉ đánh dấu khi tìm được nội dung tương ứng trong tài liệu:

- [ ] Nêu đúng một người nhận chính và một kết quả ưu tiên có thể đối chiếu.
- [ ] Gắn nhánh chọn với khoảng trống năng lực cụ thể, không chỉ với tên công nghệ.
- [ ] Ghi lý do chưa chọn từng nhánh còn lại, thay vì chỉ nói “khó hơn”.
- [ ] Ghi rõ dữ liệu giả, trạng thái khởi đầu và quy tắc độc lập giữa các ca.
- [ ] Có ít nhất một ca thành công và một ca không thành công thông thường với kết quả riêng.
- [ ] Xác định chính xác đầu ra hoặc trạng thái cuối của từng ca, không bắt người nhận đoán.
- [ ] Nêu điều kiện môi trường còn thiếu và giới hạn ngoại tuyến; không có yêu cầu mạng, lệnh thực thi hoặc dữ liệu thật.
- [ ] Tách dữ liệu hiển thị, dữ liệu lưu và thông tin chẩn đoán ở những phần có liên quan.
- [ ] Phân biệt hiện vật đã có với hiện vật, phụ thuộc và phiên bản mới dự kiến.
- [ ] Không dùng “đã kiểm thử”, “đã sửa”, “đã phát hành” cho việc mới chỉ được mô tả; mọi kết quả giả đều mang nhãn phù hợp.

## Tổng kết

**Kết luận:** chọn bài theo bằng chứng cần tạo ra. SDK HTTP tập trung vào hợp đồng cho người tích hợp; CLI SQLite tập trung vào thao tác dữ liệu cục bộ; chẩn đoán sự cố tập trung vào suy luận từ bằng chứng; desktop tập trung vào trạng thái và phản hồi tương tác. Phạm vi nhỏ, dữ liệu giả rõ và nhãn bằng chứng trung thực sẽ tạo ra tài liệu bàn giao hữu ích hơn một dự án lớn nhưng không xác định được điều gì đã được kiểm chứng.

## Tài liệu tham khảo

- [HTTPX: Mock transports](https://www.python-httpx.org/advanced/transports/#mock-transports)
  Tra cứu ranh giới transport mô phỏng để phân biệt đặc tả SDK ngoại tuyến với tích hợp dịch vụ thật.
- [Python 3.13: argparse](https://docs.python.org/3.13/library/argparse.html)
  Tra cứu phân tích đối số, trợ giúp và hành vi lỗi đầu vào khi lập hợp đồng CLI; mã lỗi nghiệp vụ vẫn do bài thiết kế quyết định.
- [Python 3.13: sqlite3](https://docs.python.org/3.13/library/sqlite3.html)
  Tra cứu giao dịch, tham số ràng buộc và vòng đời connection khi mô tả dữ liệu cục bộ cùng tiêu chí lưu bền.
- [Python 3.13: Logging HOWTO](https://docs.python.org/3.13/howto/logging.html)
  Tra cứu mục đích ghi nhật ký và phân biệt nhật ký chẩn đoán với đầu ra sử dụng thông thường trong hồ sơ sự cố.
- [Python 3.13: Tkinter threading model](https://docs.python.org/3.13/library/tkinter.html#threading-model)
  Tra cứu mô hình xử lý sự kiện để ghi giới hạn phản hồi và trách nhiệm cập nhật giao diện ở nhánh desktop.
- [Python Packaging User Guide: Installing Packages](https://packaging.python.org/en/latest/tutorials/installing-packages/)
  Tra cứu phân biệt distribution package với import package để ghi chính xác thành phần và hiện vật dự kiến trong tài liệu bàn giao.
