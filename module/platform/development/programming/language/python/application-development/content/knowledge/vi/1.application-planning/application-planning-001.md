# Các dạng ứng dụng Python: công cụ dòng lệnh, thư viện nội bộ, dịch vụ web và tiến trình nền

> **Trọng tâm bài học:** Phân biệt công cụ dòng lệnh, thư viện nội bộ, dịch vụ web và tiến trình nền theo bên gọi, giao diện và đơn vị công việc hoàn thành. **Nguyên tắc cốt lõi:** Chọn điểm vào theo nhu cầu sử dụng, tách nghiệp vụ dùng chung khỏi giao diện và xác định trách nhiệm vận hành trước khi chọn framework.

## Mục tiêu học tập

- Phân biệt bốn dạng theo người gọi, giao diện và vòng đời thực thi.
- Giải thích vì sao một sản phẩm có thể đồng thời gồm nhiều dạng ứng dụng.
- Tách phần nghiệp vụ dùng chung khỏi dòng lệnh, HTTP và cơ chế xử lý tác vụ.
- Chọn dạng khởi đầu phù hợp, đồng thời nhận diện những nghĩa vụ vận hành đi kèm.
- Kiểm chứng hợp đồng đầu vào, kết quả và lỗi của lõi nghiệp vụ bằng các ca bình thường và ca biên.

Một nhóm phát triển muốn tự động hóa việc đề xuất bổ sung hàng tồn kho. Cùng một quy tắc “thiếu bao nhiêu so với mức mục tiêu” có thể được dùng theo nhiều cách: nhân viên chạy lệnh để xem kết quả, chương trình khác gọi hàm để tính toán, giao diện web gửi yêu cầu qua API, hoặc tác vụ hằng đêm tạo báo cáo. Quy tắc nghiệp vụ không đổi, nhưng cách nhận đầu vào, trả kết quả, xử lý lỗi và vận hành lại khác nhau.

Trong phạm vi phát triển ứng dụng Python, nhận ra sự khác biệt này giúp chọn đúng cấu trúc chương trình trước khi chọn framework. Bài học tập trung vào bốn dạng: công cụ dòng lệnh, thư viện nội bộ, dịch vụ web và tiến trình nền. Các lựa chọn về môi trường, phụ thuộc, cơ sở dữ liệu, kiểm thử, đóng gói và triển khai đều xuất phát từ cách ứng dụng được sử dụng.

## 1. Phân loại theo cách sử dụng, không chỉ theo tên tệp

Một tệp có đuôi `.py` không cho biết nó là công cụ dòng lệnh, thư viện hay thành phần của dịch vụ. Để phân loại, hãy trả lời bốn câu hỏi:

1. Ai hoặc thành phần nào kích hoạt việc thực thi?
2. Đầu vào và đầu ra đi qua giao diện nào?
3. Đơn vị công việc nào được xem là đã hoàn thành?
4. Ai chịu trách nhiệm khởi động, theo dõi và dừng chương trình?

| Dạng | Bên gọi điển hình | Giao diện chính | Vòng đời và đơn vị hoàn thành |
|---|---|---|---|
| Công cụ dòng lệnh, gọi tắt là CLI | Con người, shell, công cụ tự động hóa | Tham số, đầu vào chuẩn, tệp; đầu ra chuẩn và mã thoát | Thường khởi động, hoàn thành một lệnh rồi thoát |
| Thư viện nội bộ | Mã Python trong cùng tổ chức | Hàm, lớp, đối tượng, ngoại lệ | Được nạp và sử dụng trong tiến trình của bên gọi; hoàn thành từng lời gọi |
| Dịch vụ web | Trình duyệt, ứng dụng di động, hệ thống khác | Thường là HTTP với URL, phương thức, mã trạng thái và dữ liệu phản hồi | Tiến trình thường sống lâu; mỗi yêu cầu là một đơn vị xử lý |
| Tiến trình nền | Bộ lập lịch, hàng đợi, sự kiện hoặc hệ thống giám sát | Thông điệp, bản ghi tác vụ, lịch chạy, kết quả lưu ngoài tiến trình | Có thể chạy một lần rồi thoát hoặc chạy liên tục; hoàn thành từng tác vụ |

Đây là các mô hình sử dụng phổ biến, không phải bốn hộp loại trừ nhau. Một CLI có thể chạy rất lâu. Một dịch vụ web có thể được nền tảng khởi động theo nhu cầu. Một tác vụ theo lịch có thể chỉ là một lệnh CLI được bộ lập lịch gọi. Vì vậy, cần nói rõ góc nhìn: **giao diện sử dụng** và **cách vận hành** có thể chồng lên nhau.

Ví dụ, “tạo báo cáo mỗi đêm” mô tả cách vận hành theo lịch; “chạy `python report.py --date 2025-01-15`” mô tả giao diện của chương trình được lịch đó kích hoạt.

### Bốn dạng trong cùng một sản phẩm

```mermaid
flowchart LR
    Operator["Nhân viên vận hành"] --> CLI["CLI"]
    Client["Ứng dụng khác"] --> API["API web"]
    Trigger["Bộ lập lịch hoặc hàng đợi"] --> Worker["Tác vụ nền"]
    Caller["Mã Python nội bộ"] --> Core["Thư viện nghiệp vụ dùng chung"]
    CLI --> Core
    API --> Core
    Worker --> Core
    Core --> Data["Kho dữ liệu nếu nghiệp vụ cần lưu trữ"]
```

Sơ đồ thể hiện các điểm vào khác nhau, không bắt buộc chúng phải nằm trong cùng một tiến trình hoặc cùng một gói phát hành. Một thiết kế nhỏ có thể đặt chúng trong một dự án; thiết kế lớn hơn có thể tách riêng khi xuất hiện nhu cầu thực tế.

## 2. Công cụ dòng lệnh: giao diện cho con người và tự động hóa

CLI, viết đầy đủ là *command-line interface*, cho phép sử dụng chức năng qua một lệnh trong terminal. Ví dụ:

```bash
python stock_cli.py --current 12 --target 20
```

Người gọi không phải mở trình duyệt hay viết mã Python để sử dụng. Nếu lệnh có giao diện ổn định, nó cũng có thể được shell script, hệ thống kiểm thử hoặc bộ lập lịch gọi lại.

### 2.1. Khi nào nên chọn CLI?

CLI phù hợp khi:

- Người dùng chủ yếu là lập trình viên hoặc nhân viên vận hành có quyền truy cập môi trường chạy.
- Công việc có đầu vào và điểm kết thúc rõ ràng, như kiểm tra cấu hình, chuyển đổi tệp hoặc tạo báo cáo.
- Muốn ghép chương trình với những công cụ sẵn có trong shell.
- Chưa cần phục vụ nhiều người qua mạng hay duy trì một máy chủ luôn hoạt động.

Một đoạn script dùng một lần có thể chỉ cần các giá trị ghi trực tiếp trong mã. Khi chương trình được dùng lặp lại, nên đưa những giá trị thay đổi thành tham số và bổ sung hướng dẫn sử dụng. CLI là một giao diện cần thiết kế, không chỉ là tập lệnh có thể chạy được.

### 2.2. Hợp đồng đầu vào và đầu ra

Một CLI tốt làm rõ:

- Tham số nào bắt buộc, tham số nào có mặc định.
- Kiểu dữ liệu và giới hạn hợp lệ của từng tham số.
- Kết quả bình thường được ghi ở đâu.
- Lỗi được báo như thế nào và chương trình kết thúc bằng mã nào.
- Lệnh có đọc, ghi đè hoặc xóa dữ liệu không.

Quy ước hữu ích là ghi dữ liệu kết quả ra **đầu ra chuẩn** (`stdout`), còn thông báo lỗi và chẩn đoán ra **đầu ra lỗi chuẩn** (`stderr`). Điều này cho phép chuyển kết quả sang tệp hoặc chương trình khác mà không lẫn nhật ký:

```bash
python stock_cli.py --current 12 --target 20 > quantity.txt
```

Mã thoát `0` thường biểu thị thành công; mã khác `0` biểu thị lỗi theo hợp đồng của công cụ. Cần phân biệt mã thoát của tiến trình với giá trị nghiệp vụ: kết quả cần bổ sung `0` đơn vị hàng vẫn là một lần chạy thành công.

Với công cụ phục vụ tự động hóa, có thể cung cấp định dạng máy đọc được như JSON. Không nên bắt chương trình khác phải tách số từ một câu thông báo có thể thay đổi theo ngôn ngữ hoặc phiên bản.

### 2.3. Những việc dễ bị bỏ sót

- **Chế độ không tương tác:** lệnh chạy trong lịch không thể chờ người dùng nhập câu trả lời mãi mãi.
- **Thao tác có tác động:** lệnh ghi hoặc xóa dữ liệu cần phân biệt rõ với lệnh chỉ xem trước; thao tác phá hủy có thể cần xác nhận riêng.
- **Bí mật:** không đưa mật khẩu hoặc khóa truy cập vào thông báo lỗi; tham số dòng lệnh cũng có thể bị ghi vào lịch sử shell hoặc xuất hiện trong thông tin tiến trình.
- **Phụ thuộc và môi trường:** lệnh chạy được trên máy tác giả chưa có nghĩa là chạy được trong môi trường tự động hóa. Cần môi trường cài đặt và phiên bản phụ thuộc có thể tái tạo.
- **Gián đoạn:** công việc ghi dữ liệu dài cần xác định trạng thái nếu bị dừng giữa chừng, thay vì giả định mọi lần chạy đều kết thúc bình thường.

## 3. Thư viện nội bộ: giao diện cho mã Python khác

Thư viện nội bộ đóng gói chức năng để các chương trình Python trong tổ chức tái sử dụng. “Nội bộ” mô tả phạm vi người dùng và cách phân phối; không làm giảm yêu cầu về giao diện rõ ràng, kiểm thử hay tương thích.

Ví dụ bên gọi sử dụng thư viện:

```python
from stock_core import calculate_restock

quantity = calculate_restock(current=12, target=20)
```

Ở đây, kết quả là một giá trị Python chứ không phải nội dung in ra terminal. Khi dữ liệu không hợp lệ, thư viện có thể phát sinh ngoại lệ đã được tài liệu hóa để bên gọi quyết định cách xử lý.

### 3.1. Thư viện không tự quyết định cách ứng dụng kết thúc

Thư viện thường không nên tự thực hiện những việc sau khi chỉ được nhập bằng `import`:

- Đọc tham số dòng lệnh.
- Khởi động máy chủ hoặc tiến trình chạy liên tục.
- Tự mở kết nối cơ sở dữ liệu chưa được bên gọi yêu cầu.
- Gọi `sys.exit()` để chấm dứt toàn bộ ứng dụng.
- Thực hiện tác động nghiệp vụ như gửi thông báo hay ghi dữ liệu ngoài ý muốn.

Tác động phụ khi nhập mô-đun khiến việc kiểm thử khó hơn và làm bên gọi mất quyền điều khiển vòng đời. Một thư viện có thể cung cấp hàm kết nối hoặc hàm gửi thông báo, nhưng nên để bên gọi chủ động gọi và quản lý tài nguyên đó.

### 3.2. Thiết kế hợp đồng của thư viện

Cần mô tả tối thiểu:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Đầu vào | Nhận loại đối tượng nào? Có chấp nhận `None` hay giá trị âm không? |
| Đầu ra | Trả giá trị gì? Có sửa đối tượng được truyền vào không? |
| Lỗi | Trường hợp nào phát sinh ngoại lệ? Bên gọi có thể phục hồi ra sao? |
| Tác động phụ | Có đọc/ghi tệp, gọi mạng hoặc thay đổi cơ sở dữ liệu không? |
| Tài nguyên | Ai tạo, đóng và sở hữu kết nối hoặc bộ nhớ đệm? |
| Tương thích | Thay đổi nào có thể làm chương trình đang dùng thư viện bị hỏng? |

Thư viện không có ranh giới cách ly tiến trình riêng. Nếu hàm chặn lâu, dùng nhiều bộ nhớ hoặc làm thay đổi trạng thái toàn cục, chương trình gọi nó cũng chịu ảnh hưởng. Tương tự, phiên bản thư viện và các phụ thuộc của nó phải tương thích với môi trường Python của bên gọi.

### 3.3. Khi nào nên chọn thư viện thay vì dịch vụ?

Thư viện là lựa chọn tự nhiên khi các bên gọi đều là mã Python, có thể cùng sử dụng gói phụ thuộc và không cần triển khai độc lập. Gọi hàm trong tiến trình tránh được chi phí mạng và việc duy trì API từ xa.

Dịch vụ trở nên đáng cân nhắc khi nhiều ngôn ngữ cần dùng chung chức năng, dữ liệu cần được quản lý tập trung, hoặc vòng đời triển khai của bên cung cấp phải độc lập với bên gọi. Đổi thư viện thành dịch vụ cũng mang thêm chi phí mạng, xác thực, triển khai và xử lý tình huống dịch vụ không phản hồi.

Không nên tạo dịch vụ chỉ vì muốn chia mã thành nhiều phần. Mô-đun và gói Python đã là những công cụ chia mã hữu ích.

## 4. Dịch vụ web: giao diện qua mạng và vòng đời yêu cầu

Dịch vụ web nhận yêu cầu từ bên ngoài tiến trình, thường qua HTTP, rồi trả phản hồi. Với ví dụ tồn kho, một API tính đề xuất có thể nhận:

```http
POST /v1/restock-suggestions HTTP/1.1
Content-Type: application/json

{"current": 12, "target": 20}
```

Và trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"quantity": 8}
```

Đây là hợp đồng minh họa cho phép tính không lưu kết quả thành tài nguyên mới. Việc dùng `POST` trong ví dụ không có nghĩa mọi yêu cầu `POST` đều phải trả `201 Created`. Phương thức, mã trạng thái và dữ liệu phản hồi cần phù hợp với hành vi thực tế.

### 4.1. Một yêu cầu đi qua những lớp nào?

```text
Bên gọi
  -> máy chủ HTTP và lớp ứng dụng
  -> xác thực, phân quyền nếu cần
  -> đọc và kiểm tra dữ liệu đầu vào
  -> thực hiện nghiệp vụ
  -> truy cập dữ liệu nếu cần
  -> ánh xạ kết quả hoặc lỗi sang phản hồi HTTP
```

Phần nhận HTTP phải xử lý những thứ mà một hàm Python thuần không cần biết: dữ liệu JSON sai cấu trúc, trường bắt buộc bị thiếu, người dùng không có quyền, yêu cầu quá lớn hoặc quá nhiều yêu cầu cùng lúc.

Không trả nguyên ngoại lệ nội bộ hay thông tin kết nối cơ sở dữ liệu cho bên gọi. Thông báo lỗi của API cần đủ để người dùng sửa yêu cầu, trong khi nhật ký nội bộ cung cấp chi tiết phù hợp cho người vận hành.

### 4.2. Framework, ứng dụng và máy chủ không phải một thành phần

Có thể tách vai trò như sau:

- **Framework web** cung cấp cách định nghĩa tuyến đường, xử lý yêu cầu, xác thực dữ liệu hoặc tạo phản hồi.
- **Mã ứng dụng** chứa các điểm vào HTTP và nghiệp vụ của sản phẩm.
- **Máy chủ ứng dụng** thực thi ứng dụng theo giao diện mà ứng dụng hỗ trợ.
- **Hạ tầng triển khai** tiếp nhận lưu lượng, khởi động lại tiến trình, quản lý cấu hình, bảo vệ kết nối và theo dõi tình trạng vận hành.

Hai giao diện máy chủ thường gặp trong hệ sinh thái Python là:

| Giao diện | Ý nghĩa ở mức định hướng |
|---|---|
| WSGI | Giao diện đồng bộ giữa máy chủ và ứng dụng web Python, thường dùng cho mô hình HTTP yêu cầu/phản hồi truyền thống |
| ASGI | Giao diện hướng bất đồng bộ, hỗ trợ các kiểu tương tác như HTTP, WebSocket và sự kiện vòng đời ứng dụng |

Cần chọn máy chủ tương thích với giao diện ứng dụng. WSGI không đồng nghĩa “chỉ có một người dùng tại một thời điểm”: máy chủ có thể dùng nhiều tiến trình hoặc luồng. ASGI cũng không tự biến phép tính nặng CPU thành tác vụ nhanh hoặc không chặn.

Bất đồng bộ hữu ích khi ứng dụng chờ nhiều hoạt động vào/ra và các thành phần liên quan hỗ trợ cách thực thi đó. Nếu gọi một thư viện chặn trực tiếp trong luồng xử lý bất đồng bộ, vẫn có thể cản trở các công việc khác. Các tác vụ CPU nặng thường cần chiến lược riêng, chẳng hạn thực thi trong tiến trình khác hoặc chuyển sang hệ thống tác vụ nền phù hợp.

### 4.3. Những nghĩa vụ phát sinh khi phục vụ qua mạng

- **An toàn truy cập:** xác định ai được dùng chức năng và ai được xem hoặc sửa từng dữ liệu.
- **Đồng thời:** nhiều yêu cầu có thể cập nhật cùng một bản ghi; kiểm tra đầu vào không thay thế giao dịch và ràng buộc dữ liệu.
- **Thời gian phản hồi:** bên gọi có thể hết thời gian chờ dù máy chủ vẫn đang làm việc.
- **Trạng thái dùng chung:** không mặc định một biến trong bộ nhớ sẽ được chia sẻ giữa các tiến trình hoặc tồn tại sau khi khởi động lại.
- **Tương thích API:** thay đổi tên trường hoặc ý nghĩa kết quả có thể làm hỏng bên gọi đang hoạt động.
- **Quan sát vận hành:** cần biết yêu cầu nào thất bại, mất bao lâu và thất bại ở đâu mà không ghi lộ bí mật.

Một máy chủ chạy được trong lúc phát triển chưa phải toàn bộ phương án phát hành. Trước khi triển khai cần có cách cung cấp cấu hình, cài phụ thuộc, kiểm tra khả năng phục vụ và khôi phục khi tiến trình dừng.

## 5. Tiến trình nền: hoàn thành công việc ngoài tương tác trực tiếp

Tiến trình nền xử lý công việc không yêu cầu người dùng ngồi chờ từng bước. Một số công việc được kích hoạt theo lịch, số khác xuất hiện khi hệ thống nhận một sự kiện hoặc một yêu cầu mới.

### 5.1. Ba kiểu thường gặp

| Kiểu | Cách kích hoạt | Ví dụ | Điểm phải tính trước |
|---|---|---|---|
| Tác vụ theo lịch | Bộ lập lịch gọi vào thời điểm định trước | Tạo báo cáo tồn kho mỗi đêm | Múi giờ, lần chạy bị bỏ lỡ, hai lần chạy chồng nhau |
| Worker hàng đợi | Nhận thông điệp từ hàng đợi | Tạo tệp báo cáo sau khi người dùng yêu cầu | Giao lại thông điệp, thử lại, tác vụ hỏng kéo dài |
| Tiến trình chạy liên tục | Chờ sự kiện hoặc thực hiện vòng lặp có kiểm soát | Tiếp nhận và tổng hợp luồng sự kiện nội bộ | Tái kết nối, giới hạn tốc độ, dừng an toàn |

Bộ lập lịch, nơi lưu thông điệp và worker là các vai trò khác nhau. Bộ lập lịch quyết định **khi nào** kích hoạt; hàng đợi giữ các công việc đang chờ; worker thực hiện công việc. Một hệ thống nhỏ không nhất thiết cần cả ba.

Một lịch chạy có thể chỉ cần gọi CLI. Khi cần nhiều worker, quản lý tồn đọng và phục hồi sau lỗi, hàng đợi có thể trở nên hữu ích. Chỉ “chạy một luồng ở phía sau” trong tiến trình web không tạo ra những bảo đảm đó.

### 5.2. Khi nào đưa công việc ra nền?

Cân nhắc xử lý nền khi công việc:

- Có thể kéo dài vượt thời gian tương tác chấp nhận được.
- Không cần kết quả ngay để trả lời yêu cầu hiện tại.
- Cần thử lại khi một hệ thống phụ thuộc tạm thời không sẵn sàng.
- Cần giới hạn số công việc chạy đồng thời hoặc dàn tải theo thời gian.
- Được kích hoạt theo lịch thay vì theo hành động tức thời của người dùng.

Việc chuyển sang nền không làm công việc tự hoàn thành nhanh hơn. Nó thay đổi nơi người dùng chờ và cách hệ thống quản lý công việc. API có thể trả mã công việc cùng trạng thái đã tiếp nhận; người dùng xem kết quả ở một bước khác.

Nếu xử lý bất đồng bộ qua API, `202 Accepted` có thể biểu thị đã nhận yêu cầu để xử lý sau. Nó không khẳng định tác vụ đã thành công. Hệ thống còn cần hợp đồng tra cứu trạng thái, kết quả và lỗi.

### 5.3. Thử lại phải đi cùng khả năng chống xử lý trùng

Xét chuỗi sự kiện:

1. Worker nhận tác vụ tạo báo cáo.
2. Worker đã ghi báo cáo thành công.
3. Worker dừng trước khi xác nhận hoàn thành với hàng đợi.
4. Thông điệp được giao lại cho một worker khác.

Nếu thiết kế giả định mỗi thông điệp chỉ được xử lý đúng một lần, báo cáo có thể bị tạo trùng hoặc một tác động khác bị lặp lại. Nhiều cấu hình hàng đợi có thể giao lại thông điệp, nên cần tìm hiểu bảo đảm của hệ thống được chọn, không suy ra “đúng một lần” chỉ từ việc có hàng đợi.

Một cách tiếp cận là thiết kế tác vụ **idempotent**, nghĩa là áp dụng lại cùng một yêu cầu có định danh rõ ràng không làm tăng tác động nghiệp vụ sau lần đầu thành công. Với báo cáo, có thể dùng mã tác vụ duy nhất cùng bản ghi trạng thái và kết quả, thay vì mỗi lần thử lại tạo một báo cáo độc lập.

Chỉ kiểm tra “đã tồn tại chưa” rồi mới ghi có thể vẫn bị tranh chấp nếu hai worker cùng làm. Việc chống trùng cần dựa trên cơ chế nhất quán thích hợp, chẳng hạn khóa duy nhất và giao dịch trong cơ sở dữ liệu. Với tác động ở hệ thống ngoài, cần xem hệ thống đó có hỗ trợ khóa chống trùng hay cơ chế đối soát không.

Cũng cần phân biệt lỗi có thể thử lại và lỗi không nên thử lại:

- Mạng gián đoạn có thể là lỗi tạm thời.
- Dữ liệu đầu vào thiếu trường bắt buộc thường không tự đúng lên sau nhiều lần thử.
- Thử lại không giới hạn có thể làm tăng tải và che mất tác vụ hỏng.

Thiết kế vận hành nên có giới hạn thử lại, khoảng chờ phù hợp, nơi lưu tác vụ thất bại và cách người vận hành kiểm tra.

### 5.4. Trạng thái và dừng an toàn

Tác vụ có thể có các trạng thái như chờ, đang chạy, thành công, thất bại hoặc bị hủy. Cần định nghĩa rõ ai được chuyển trạng thái và khi nào kết quả được xem là hoàn tất. Không nên đánh dấu thành công trước khi dữ liệu cần thiết được lưu bền vững.

Khi nhận yêu cầu dừng, worker cần tránh nhận thêm việc nếu sắp kết thúc, đóng tài nguyên đúng cách và bảo đảm tác vụ chưa xong có thể được xử lý lại. Đối với công việc dài, điểm kiểm tra tiến độ có thể giúp tiếp tục mà không làm lại mọi bước.

## 6. Sản phẩm mẫu: một nghiệp vụ, nhiều điểm vào

Để hình dung ranh giới giữa các dạng, ta dùng một ví dụ nhỏ tự chứa. Mục đích của phần mã là minh họa tổ chức trách nhiệm, chưa phải triển khai một hệ thống tồn kho hoàn chỉnh.

Kịch bản đầu-cuối: nhân viên kỹ thuật chạy lệnh với `current=12`, `target=20` để lấy đề xuất `8`, còn một chương trình Python gọi trực tiếp cùng hàm để nhận số nguyên `8`. Sản phẩm hoàn chỉnh của bước này gồm ba tệp `stock_core.py`, `stock_cli.py`, `test_stock_core.py` bên dưới, chỉ dùng thư viện chuẩn Python. API và worker ở mục 6.3 là hướng mở rộng được mô tả riêng, chưa phải thành phần có thể triển khai từ bộ mã mẫu này.

Giả định của ví dụ:

- `current` là số lượng hiện có, `target` là mức mong muốn.
- Cả hai là số nguyên không âm; `True` và `False` không được xem là số lượng.
- Đề xuất bổ sung bằng `max(0, target - current)`.
- Chương trình chỉ tính đề xuất, không đặt hàng hay thay đổi dữ liệu tồn kho.

### 6.1. Lõi nghiệp vụ độc lập

Tạo tệp `stock_core.py`:

```python
def calculate_restock(current: int, target: int) -> int:
    """Trả số lượng cần bổ sung để đạt target, không làm thay đổi dữ liệu."""
    for name, value in (("current", current), ("target", target)):
        if type(value) is not int:
            raise TypeError(f"{name} phải là số nguyên")
        if value < 0:
            raise ValueError(f"{name} phải không âm")

    return max(0, target - current)
```

Chú thích kiểu giúp diễn đạt hợp đồng nhưng không tự kiểm tra dữ liệu khi chương trình chạy. Ví dụ chủ động kiểm tra kiểu để thể hiện quy tắc này. `type(value) is int` ở đây là lựa chọn chặt chẽ cho dữ liệu số lượng; nó cũng loại `bool`, dù trong Python `bool` là lớp con của `int`.

Hàm không biết dữ liệu đến từ terminal, HTTP hay hàng đợi. Nó cũng không mở tệp, in kết quả hoặc thoát chương trình. Vì vậy, cùng một hàm có thể được dùng như API của thư viện nội bộ và làm lõi cho các điểm vào khác.

### 6.2. Lớp thích nghi cho dòng lệnh

Đặt tệp `stock_cli.py` cùng thư mục với `stock_core.py`:

```python
import argparse

from stock_core import calculate_restock


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Tính số lượng hàng cần bổ sung."
    )
    parser.add_argument("--current", type=int, required=True)
    parser.add_argument("--target", type=int, required=True)
    args = parser.parse_args()

    try:
        quantity = calculate_restock(args.current, args.target)
    except ValueError as exc:
        parser.error(str(exc))

    print(quantity)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Chạy trong thư mục chứa hai tệp:

```bash
python stock_cli.py --current 12 --target 20
```

Kết quả dự kiến trên `stdout`:

```text
8
```

Với `--current -1`, kiểm tra nghiệp vụ không chấp nhận giá trị. `parser.error(...)` ghi lỗi ra `stderr` và kết thúc với mã `2`. Với chuỗi không chuyển được thành số nguyên, `argparse` báo lỗi ngay khi phân tích tham số. CLI quyết định hình thức báo lỗi, còn lõi quyết định quy tắc số lượng hợp lệ.

Khối `if __name__ == "__main__"` giúp mã chỉ chạy lệnh khi tệp được thực thi trực tiếp, thay vì tự chạy khi một mô-đun khác nhập `stock_cli`.

### 6.3. Cùng hàm đó trong API và tác vụ nền

Đối với API, lớp thích nghi thực hiện các bước:

```text
Nhận JSON
  -> kiểm tra cấu trúc và kiểu trường current, target
  -> gọi calculate_restock(current, target)
  -> trả JSON chứa quantity
  -> ánh xạ lỗi đầu vào sang phản hồi lỗi đã quy định
```

Đối với tác vụ nền tạo báo cáo:

```text
Nhận mã tác vụ và phạm vi báo cáo
  -> lấy dữ liệu tồn kho theo phạm vi được yêu cầu
  -> gọi calculate_restock cho từng dòng hợp lệ
  -> lưu kết quả gắn với mã tác vụ
  -> xác nhận hoàn thành theo cơ chế xử lý tác vụ
```

Hai đoạn trên là mô tả luồng xử lý, không phải mã của một framework. Khi xây dựng thật, cần định nghĩa thêm xác thực, định dạng lỗi, giao dịch, tính nhất quán dữ liệu và cơ chế chống trùng phù hợp. Việc gọi chung hàm nghiệp vụ không tự giải quyết những yêu cầu đó.

### 6.4. Kiểm thử bắt đầu từ hợp đồng nhỏ nhất

Tạo `test_stock_core.py` cùng thư mục:

```python
import unittest

from stock_core import calculate_restock


class CalculateRestockTests(unittest.TestCase):
    def test_shortage(self):
        self.assertEqual(calculate_restock(12, 20), 8)

    def test_no_shortage(self):
        self.assertEqual(calculate_restock(20, 20), 0)
        self.assertEqual(calculate_restock(25, 20), 0)

    def test_negative_quantity_is_invalid(self):
        with self.assertRaises(ValueError):
            calculate_restock(-1, 20)

    def test_boolean_is_not_a_quantity(self):
        with self.assertRaises(TypeError):
            calculate_restock(True, 20)


if __name__ == "__main__":
    unittest.main()
```

Lệnh chạy bộ kiểm thử minh họa:

```bash
python -m unittest test_stock_core.py
```

Các kiểm thử này chỉ kiểm tra lõi. Chúng chưa chứng minh rằng CLI trả đúng mã thoát, API có phân quyền đúng hay worker phục hồi được sau khi dừng. Mỗi điểm vào cần thêm kiểm thử tương ứng:

| Lớp cần kiểm thử | Ví dụ điều phải xác nhận |
|---|---|
| Lõi nghiệp vụ | Đúng kết quả, đúng biên dữ liệu, đúng ngoại lệ |
| CLI | Phân tích tham số, `stdout`, `stderr`, mã thoát |
| API | Hợp đồng yêu cầu/phản hồi, xác thực và phân quyền nếu có, lỗi đầu vào |
| Tác vụ nền | Xử lý lặp, thử lại có giới hạn, lưu trạng thái và kết quả |
| Tích hợp dữ liệu | Ràng buộc, giao dịch và hành vi khi kết nối thất bại |

### 6.5. Phân tích thiết kế và các trường hợp biên

1. **Một hợp đồng nghiệp vụ cho nhiều bên gọi:** `calculate_restock` trả số nguyên và phát sinh ngoại lệ, không in thông báo. Nhờ vậy, chương trình Python nhận giá trị trực tiếp, còn CLI có thể chọn cách hiển thị mà không sao chép công thức.
2. **Chuyển đổi ở ranh giới, kiểm tra quy tắc ở lõi:** `argparse` chuyển chuỗi tham số thành `int`; lõi tiếp tục kiểm tra số lượng không âm và loại `bool`. Bên gọi không qua CLI vẫn được bảo vệ bởi cùng quy tắc dữ liệu.
3. **Không tạo hạ tầng chưa cần dùng:** tính đề xuất không ghi dữ liệu nên chưa cần cơ sở dữ liệu, máy chủ hay hàng đợi. Khi thêm API hoặc báo cáo nền, phần thích nghi phải nhận trách nhiệm HTTP, lưu trạng thái và chống xử lý trùng tương ứng.
4. **Kiểm thử theo từng ranh giới:** bộ `unittest` xác nhận công thức và ngoại lệ của lõi; kiểm thử CLI riêng mới xác nhận được luồng xuất và mã thoát. Giới hạn này tránh kết luận sai rằng kiểm thử hàm đã chứng minh toàn ứng dụng hoạt động.

| Đầu vào hoặc thao tác | Kết quả mong đợi | Lý do thiết kế |
|---|---|---|
| Gọi hàm với `(25, 20)` | Trả `0`, không phải `-5` | Hàng đã vượt mục tiêu thì không đề xuất số lượng âm |
| Chạy CLI với `--current 0 --target 0` | `stdout` có `0`, mã thoát `0` | Không cần bổ sung vẫn là một lần tính thành công |
| Chạy CLI với `--current -1 --target 20` | Báo lỗi ở `stderr`, mã thoát `2` | Lỗi quy tắc dữ liệu được lớp CLI chuyển thành lỗi sử dụng lệnh |
| Gọi hàm với `(True, 20)` | Phát sinh `TypeError` | Giá trị logic không đại diện cho số lượng, dù có quan hệ kế thừa với `int` |
| Nhập mô-đun `stock_cli` | Không tự tính và không thoát tiến trình | Điểm chạy trực tiếp được bảo vệ bằng điều kiện `__name__` |

## 7. Chọn dạng ứng dụng và chuẩn bị phát hành

### 7.1. Bắt đầu từ nhu cầu nhỏ nhất đáp ứng được bài toán

Có thể dùng trình tự quyết định sau:

1. **Bên dùng có phải mã Python không?** Nếu có và có thể chia sẻ môi trường phụ thuộc, cân nhắc thư viện.
2. **Người dùng có thể chạy lệnh và nhận kết quả khi lệnh kết thúc không?** Nếu có, CLI thường là điểm bắt đầu gọn.
3. **Có nhiều bên gọi cần truy cập qua mạng hoặc khác ngôn ngữ không?** Nếu có, cân nhắc API web.
4. **Công việc cần theo lịch, cần xử lý sau hoặc vượt thời gian chờ tương tác không?** Nếu có, bổ sung cách chạy nền phù hợp.
5. **Một sản phẩm có nhiều nhu cầu trên không?** Tách các điểm vào, giữ phần nghiệp vụ có thể dùng lại, nhưng chưa vội tách thành nhiều dịch vụ độc lập.

Ví dụ lựa chọn:

| Nhu cầu | Điểm khởi đầu hợp lý | Lý do |
|---|---|---|
| Một kỹ sư kiểm tra tệp trước khi nhập dữ liệu | CLI | Đầu vào rõ, chạy xong thì thoát, dễ ghép tự động hóa |
| Ba chương trình Python dùng chung quy tắc tính | Thư viện nội bộ | Gọi trực tiếp, giữ một hợp đồng nghiệp vụ chung |
| Ứng dụng di động cần tra cứu dữ liệu tập trung | API web | Bên gọi truy cập qua mạng, không cần cùng môi trường Python |
| Mỗi đêm tổng hợp báo cáo nội bộ | Tác vụ theo lịch, có thể gọi CLI | Nhu cầu chính là lịch chạy, chưa chắc cần hàng đợi |
| Người dùng yêu cầu xuất tệp lớn và xem sau | API tiếp nhận kết hợp tác vụ nền | Tách phản hồi tiếp nhận khỏi công việc dài và kết quả cuối |

### 7.2. Mỗi dạng cần được đóng gói và vận hành khác nhau

| Khía cạnh | CLI | Thư viện nội bộ | Dịch vụ web | Tác vụ nền |
|---|---|---|---|---|
| Cách khởi động | Lệnh thực thi | `import` rồi gọi API Python | Máy chủ nạp ứng dụng | Bộ lập lịch hoặc hệ thống worker |
| Phụ thuộc quan trọng | Bộ đọc dữ liệu, thư viện nghiệp vụ | Các phụ thuộc mà bên gọi phải tương thích | Framework, máy chủ và trình điều khiển dữ liệu nếu dùng | Bộ xử lý tác vụ, kết nối hàng đợi hoặc dữ liệu nếu dùng |
| Kết quả nhìn thấy ở đâu | Terminal, tệp, mã thoát | Giá trị trả về, ngoại lệ | Phản hồi HTTP | Kho kết quả, trạng thái tác vụ, nhật ký |
| Phát hành thay đổi | Cài phiên bản công cụ | Cập nhật phiên bản gói ở bên gọi | Triển khai tiến trình dịch vụ | Triển khai chương trình theo lịch hoặc worker |
| Sự cố cần theo dõi | Lệnh thất bại, đầu ra thiếu | Hỏng tương thích, ngoại lệ | Lỗi yêu cầu, độ trễ, khả năng phục vụ | Tồn đọng, thời gian chờ, lần thử lại, tác vụ thất bại |

Với mọi dạng, cần quản lý môi trường và phụ thuộc để người khác có thể tái tạo cách chạy. Môi trường ảo giúp tách phụ thuộc Python giữa các dự án; nó không thay thế mọi yêu cầu cô lập của hệ điều hành hoặc hạ tầng triển khai.

Một gói phân phối có thể cung cấp cả thư viện và lệnh CLI. Một bản triển khai web có thể dùng chính thư viện nghiệp vụ đó. Khi mở rộng, nên tránh bắt người chỉ dùng hàm tính toán phải cài toàn bộ phụ thuộc của máy chủ web hay hàng đợi nếu không cần thiết.

### 7.3. Cơ sở dữ liệu và trạng thái phải có chủ sở hữu rõ ràng

Không phải ứng dụng nào cũng cần cơ sở dữ liệu. CLI chuyển đổi một tệp có thể chỉ dùng hệ thống tệp; thư viện tính toán có thể không lưu gì. Khi có lưu trữ dùng chung, cần xác định:

- Thành phần nào có quyền đọc hoặc ghi từng dữ liệu.
- Đơn vị giao dịch và điều kiện được xem là hoàn thành.
- Cách quản lý thay đổi cấu trúc dữ liệu khi phát hành.
- Cách tránh hai lần thực thi cập nhật mâu thuẫn.
- Cách khôi phục khi kết nối mất hoặc tiến trình dừng.

Lõi nghiệp vụ có thể nhận dữ liệu hoặc một giao diện truy cập dữ liệu do bên ngoài cung cấp, thay vì tự đọc mật khẩu và mở kết nối ngay khi được nhập. Với ứng dụng nhỏ, không cần tạo nhiều tầng trừu tượng chỉ để có kiến trúc phức tạp; điều quan trọng là ranh giới trách nhiệm có thể hiểu và kiểm thử được.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Dùng framework web cho mọi chương trình, kể cả một phép tính chạy trong terminal | Chọn công nghệ trước giao diện sử dụng; phải vận hành máy chủ dù chưa có bên gọi qua mạng | Viết bảng bên gọi, đầu vào/ra và điểm hoàn thành; với nhu cầu chạy một lệnh rồi nhận số, bắt đầu bằng CLI cùng hàm lõi |
| Đổi kiểu trả về của thư viện nội bộ mà không quản lý phiên bản | Cho rằng người dùng nội bộ tự thích nghi; các bên gọi đang chờ `int` có thể hỏng khi nhận đối tượng khác | Ghi rõ hợp đồng, kiểm thử bên gọi và lập kế hoạch cập nhật phiên bản; nếu cần thay hợp đồng, cung cấp lộ trình chuyển đổi thay vì đổi âm thầm |
| Lệnh chạy tốt thủ công nhưng bị treo hoặc không tìm thấy tệp khi chạy theo lịch | Bộ lập lịch có thể dùng môi trường, quyền và thư mục làm việc khác, không có người trả lời lời nhắc | Chỉ định môi trường chạy, đường dẫn dữ liệu và chế độ không tương tác; thử với đúng tài khoản chạy lịch, thu `stderr` và kiểm tra mã thoát |
| API trả `202` rồi không lưu mã hoặc trạng thái tác vụ | Nhầm tiếp nhận với hoàn thành; người dùng không biết báo cáo đã xong hay thất bại và có thể gửi lại nhiều lần | Tiếp nhận bền vững theo thiết kế rồi trả mã tác vụ; cung cấp trạng thái chờ, đang chạy, thành công, thất bại cùng nơi lấy kết quả |
| Mỗi lần giao lại thông điệp đều tạo một báo cáo mới | Mặc định hàng đợi bảo đảm không trùng; worker có thể dừng sau khi ghi nhưng trước khi xác nhận | Dùng mã yêu cầu ổn định, ràng buộc duy nhất và cập nhật nhất quán; kiểm thử giao lại sau khi đã lưu kết quả, tái sử dụng kết quả thay vì tạo mới |
| Chuyển sang ASGI và gọi phép tính CPU nặng trực tiếp trong hàm xử lý bất đồng bộ | Nhầm hỗ trợ bất đồng bộ với tự động song song hóa mọi công việc; đường xử lý có thể chặn các yêu cầu khác | Chọn máy chủ tương thích và đo tải thực; đưa phần CPU nặng sang tiến trình hoặc tác vụ nền phù hợp, không chỉ thêm `async` |
| Tách bốn điểm vào thành bốn kho mã và sao chép công thức | Nhầm ranh giới giao diện với ranh giới kho mã; quy tắc sửa ở một nơi nhưng còn sai ở nơi khác | Giữ một thư viện nghiệp vụ có kiểm thử và các lớp thích nghi riêng trong cùng dự án khi đủ dùng; chỉ tách triển khai/kho mã khi có nhu cầu độc lập cụ thể |

## Bài thực hành

### Bài 1. Phân loại điểm vào

Một nhóm có bốn nhu cầu độc lập: (a) kỹ sư chạy lệnh nhận đường dẫn tệp CSV và muốn lấy tệp đã chuẩn hóa; (b) hai chương trình Python cần gọi chung hàm kiểm tra mã hàng; (c) ứng dụng di động gửi JSON qua mạng để tra cứu tồn kho; (d) mỗi đêm hệ thống tổng hợp báo cáo không cần người dùng ngồi chờ. Không nhu cầu nào yêu cầu đặt hàng.

**Đầu ra yêu cầu:** lập bảng bốn dòng, mỗi dòng ghi dạng ứng dụng, bên kích hoạt, giao diện đầu vào/ra và điều kiện hoàn thành. Chỉ rõ dạng nào có thể kết hợp với CLI thay vì phải dùng hàng đợi.

<details>
<summary>Đáp án gợi ý bài 1</summary>

| Nhu cầu | Dạng và bên kích hoạt | Giao diện đầu vào/ra | Điều kiện hoàn thành |
|---|---|---|---|
| a | CLI do kỹ sư hoặc shell gọi | Tham số đường dẫn CSV; tệp kết quả, mã thoát và chẩn đoán | Tệp đầu ra đã ghi xong và lệnh thoát thành công |
| b | Thư viện nội bộ do mã Python gọi | Hàm nhận mã hàng, trả kết quả kiểm tra hoặc ngoại lệ | Hàm trả giá trị hoặc phát sinh ngoại lệ theo hợp đồng |
| c | Dịch vụ web do ứng dụng di động gọi | HTTP với JSON, mã trạng thái và phản hồi | Yêu cầu đã được xử lý và có phản hồi theo hợp đồng API |
| d | Tác vụ theo lịch do bộ lập lịch gọi | Ngày/phạm vi báo cáo; tệp hoặc bản ghi kết quả và trạng thái | Báo cáo đã lưu bền vững, lần chạy được ghi nhận thành công |

Nhu cầu d có thể là một CLI được bộ lập lịch gọi. Lịch chạy không tự tạo nhu cầu hàng đợi; chỉ bổ sung hàng đợi khi cần các khả năng như phân phối nhiều worker hoặc quản lý công việc tồn đọng. Phân loại dựa trên giao diện và vòng đời nên một chương trình có thể đồng thời là CLI và tác vụ theo lịch.

</details>

### Bài 2. Kiểm tra biên và phân biệt kết quả với lỗi

Dùng hợp đồng `calculate_restock` ở sản phẩm mẫu. Sáu lời gọi trực tiếp lần lượt là `(12, 20)`, `(25, 20)`, `(0, 0)`, `(-1, 20)`, `(True, 20)`, `(12.0, 20)`. Ngoài ra, có hai lần chạy CLI độc lập: `python stock_cli.py --current 0 --target 0` và `python stock_cli.py --current abc --target 20`.

**Đầu ra yêu cầu:** ghi giá trị trả về hoặc loại ngoại lệ của cả sáu lời gọi; với hai lệnh CLI, ghi luồng chứa kết quả/lỗi và mã thoát. Giải thích tại sao số lượng cần bổ sung bằng `0` khác với một lần chạy lỗi.

<details>
<summary>Đáp án gợi ý bài 2</summary>

| Lời gọi trực tiếp | Kết quả | Giải thích |
|---|---|---|
| `(12, 20)` | `8` | Thiếu tám đơn vị so với mục tiêu |
| `(25, 20)` | `0` | Công thức chặn kết quả âm, không cần bổ sung |
| `(0, 0)` | `0` | Hai số không đều hợp lệ và không có thiếu hụt |
| `(-1, 20)` | `ValueError` | Kiểu là `int` nhưng vi phạm điều kiện không âm |
| `(True, 20)` | `TypeError` | Kiểm tra kiểu chặt chẽ loại giá trị logic |
| `(12.0, 20)` | `TypeError` | Số thực không thỏa hợp đồng số nguyên dù có cùng giá trị số học |

Lệnh với hai số `0` ghi `0` ra `stdout` và thoát mã `0`. Lệnh với `abc` bị `argparse` từ chối khi đổi kiểu, ghi lỗi ra `stderr` và thoát mã `2`, không có kết quả nghiệp vụ trên `stdout`. Mã thoát biểu thị sự thành công của lần chạy; giá trị `0` biểu thị một kết quả nghiệp vụ hợp lệ, không phải dấu hiệu lỗi.

</details>

### Bài 3. Thiết kế nhánh thử lại cho báo cáo nền

Worker nhận tác vụ `REPORT-042`. Báo cáo đã được lưu với mã này nhưng worker dừng trước khi xác nhận với hàng đợi. Khi khởi động lại, hàng đợi giao lại chính tác vụ đó. Hai tác vụ khác độc lập gặp (a) gián đoạn mạng tạm thời trước khi đọc được dữ liệu và (b) một bản ghi có `current=-3`, vi phạm hợp đồng của bài.

**Đầu ra yêu cầu:** mô tả luồng xử lý lần giao lại `REPORT-042` và cách chống hai worker cùng tạo kết quả; chọn chính sách thử lại cho hai lỗi a, b; nêu ít nhất ba thông tin cần lưu để người vận hành tra cứu. Không giả định biến trong bộ nhớ được chia sẻ giữa các worker.

<details>
<summary>Đáp án gợi ý bài 3</summary>

Với `REPORT-042`, worker đối chiếu trạng thái/kết quả trong nơi lưu bền vững. Nếu kết quả đã hoàn chỉnh theo hợp đồng, nó dùng lại kết quả, hoàn tất trạng thái nhất quán nếu cần rồi xác nhận công việc; không tạo báo cáo mới chỉ vì nhận lại thông điệp. Khóa duy nhất trên mã tác vụ/kết quả cùng giao dịch hoặc cơ chế cập nhật nhất quán bảo vệ trước hai worker đồng thời. Chỉ kiểm tra tồn tại rồi ghi mà không có bảo đảm nhất quán vẫn có thể tạo tranh chấp.

Lỗi a có thể thử lại với số lần và khoảng chờ giới hạn vì kết nối có thể phục hồi. Lỗi b phải chuyển sang lỗi dữ liệu để người có trách nhiệm sửa hoặc xử lý theo chính sách đã định, không thử lại vô hạn cùng dữ liệu sai. Lưu mã tác vụ, trạng thái, số lần thử, thời điểm cập nhật và lỗi đã lọc bí mật; với tác vụ thành công, lưu tham chiếu kết quả. Các thông tin này giúp phân biệt công việc đang chờ, bị kẹt và đã hoàn thành mà không dựa vào bộ nhớ của một tiến trình.

</details>

### Bài 4. Tổng hợp lựa chọn cho nhóm quản lý kho

Một nhóm quản lý kho có ba nhu cầu:

1. Nhân viên kỹ thuật muốn nhập hai số trong terminal để xem lượng cần bổ sung, không thay đổi dữ liệu.
2. Hai chương trình Python khác muốn sử dụng cùng quy tắc tính.
3. Trong một giai đoạn tiếp theo, giao diện quản trị sẽ yêu cầu tạo báo cáo tồn kho lớn; người dùng không cần chờ báo cáo hoàn thành trong cùng một yêu cầu HTTP.

Dữ liệu nhỏ dùng để tự tính, độc lập với mọi hệ thống thực:

| Mã hàng | Hiện có | Mục tiêu |
|---|---:|---:|
| A | 12 | 20 |
| B | 25 | 20 |
| C | 0 | 5 |

Yêu cầu:

- Chọn dạng phù hợp cho mỗi nhu cầu và giải thích phần nào có thể dùng chung.
- Tính đề xuất bổ sung cho ba mã hàng theo quy tắc trong bài.
- Với nhu cầu thứ ba, phân biệt “đã tiếp nhận yêu cầu” và “đã tạo báo cáo”.
- Nêu cách phát hiện tác vụ bị lỗi và một biện pháp chống tạo báo cáo trùng.
- Chỉ ra một thành phần chưa cần đưa vào nếu hiện tại nhóm mới thực hiện hai nhu cầu đầu.

<details>
<summary>Đáp án gợi ý bài 4</summary>

Nhu cầu thứ nhất phù hợp với CLI. Nhu cầu thứ hai phù hợp với một thư viện nội bộ cung cấp hàm có hợp đồng ổn định. Hai dạng này có thể nằm trong một gói Python: CLI chỉ chuyển tham số thành dữ liệu gọi hàm và trình bày kết quả.

Đề xuất lần lượt là A: `8`, B: `0`, C: `5`; tổng cộng `13` đơn vị. Tổng này chỉ là kết quả cộng các đề xuất của dữ liệu minh họa, chưa phải một đơn đặt hàng hay quyết định mua hàng tự động.

Nhu cầu thứ ba có thể dùng API để tiếp nhận yêu cầu, trả mã tác vụ, rồi để worker tạo báo cáo và lưu kết quả. Người dùng tra cứu trạng thái hoặc nhận liên kết kết quả ở bước sau. Chỉ trả lời đã tiếp nhận sau khi cơ chế tiếp nhận công việc có mức lưu bền vững cần thiết theo thiết kế; không báo thành công toàn bộ chỉ vì đã bắt đầu xử lý.

Để phát hiện lỗi, hệ thống cần bản ghi trạng thái cùng thông tin lần thử và nhật ký có mã tác vụ để đối chiếu. Để hạn chế tạo trùng, có thể dùng mã yêu cầu ổn định và ràng buộc duy nhất cho kết quả, kết hợp cơ chế cập nhật nhất quán. Cần kiểm thử cả tình huống đã lưu kết quả nhưng worker dừng trước khi xác nhận công việc.

Nếu chỉ phục vụ hai nhu cầu đầu, nhóm chưa cần triển khai máy chủ web, hàng đợi hay worker chạy liên tục. Chọn chúng sớm sẽ tạo thêm việc vận hành mà chưa đáp ứng một nhu cầu hiện hữu.

</details>

## Câu hỏi tự kiểm tra

1. Một chương trình nhận tham số rồi chạy theo lịch mỗi đêm có nhất thiết chỉ thuộc một trong hai dạng CLI và tiến trình nền không? Vì sao?
2. Chú thích `current: int` có tự chặn `True` hoặc số âm khi gọi hàm không? Hai kiểm tra nào trong sản phẩm mẫu thực hiện việc đó?
3. Khi các bên gọi đều viết bằng Python, điều gì có thể khiến thư viện thích hợp hơn API web? Khi nào sự độc lập triển khai làm lựa chọn thay đổi?
4. Vì sao phản hồi `202 Accepted` không đủ chứng minh báo cáo đã được tạo thành công? Bên gọi cần thêm thông tin gì?
5. WSGI có đồng nghĩa chỉ phục vụ được một người dùng, còn ASGI có tự làm phép tính CPU nặng chạy nhanh hơn không?
6. Nếu lưu trạng thái tác vụ trong một biến toàn cục của tiến trình web, điều gì xảy ra khi chạy nhiều tiến trình hoặc khởi động lại?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Không. CLI mô tả giao diện gọi bằng lệnh, còn tác vụ theo lịch mô tả cách kích hoạt và vận hành. Bộ lập lịch có thể gọi chính CLI đó mà không làm thay đổi hợp đồng tham số hay mã thoát.
2. Không. Chú thích kiểu chỉ diễn đạt hợp đồng; `type(value) is not int` từ chối `bool` và các kiểu khác, còn `value < 0` từ chối số nguyên âm. Hai điều kiện kiểm tra hai khía cạnh khác nhau của tính hợp lệ.
3. Thư viện cho phép gọi trực tiếp, trả đối tượng Python và tránh vận hành một dịch vụ mạng nếu các bên gọi dùng được cùng gói phụ thuộc. API đáng cân nhắc khi bên cung cấp cần triển khai độc lập, dữ liệu tập trung hoặc có bên gọi khác ngôn ngữ; đổi lại phải xử lý mạng, truy cập và lỗi dịch vụ.
4. `202` chỉ biểu thị đã tiếp nhận để xử lý sau, không phải kết quả cuối cùng. Bên gọi cần mã tác vụ, cách tra cứu trạng thái, kết quả hoặc lỗi, vì worker vẫn có thể thất bại sau khi API đã phản hồi.
5. Cả hai suy luận đều sai. Máy chủ WSGI có thể phục vụ đồng thời qua nhiều luồng/tiến trình; ASGI cung cấp mô hình tương tác bất đồng bộ chứ không tự song song hóa phép tính nặng. Hiệu quả phải được đánh giá theo công việc, thành phần và cấu hình thực tế.
6. Mỗi tiến trình có bộ nhớ riêng nên bên gọi có thể thấy trạng thái khác nhau; khởi động lại có thể mất toàn bộ trạng thái đó. Khi cần theo dõi bền vững qua nhiều tiến trình, phải dùng nơi lưu trạng thái chung với quy tắc cập nhật nhất quán.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ bên gọi, giao diện đầu vào/ra và điều kiện hoàn thành cho từng điểm vào thực sự cần phát hành.
- [ ] Chọn dạng nhỏ nhất đáp ứng nhu cầu hiện tại; mỗi thành phần web, lịch hoặc hàng đợi được thêm đều có lý do cụ thể.
- [ ] Lõi nghiệp vụ trả giá trị hoặc ngoại lệ theo hợp đồng, không tự in, thoát tiến trình hay khởi động máy chủ khi `import`.
- [ ] Hợp đồng số lượng quy định kiểu, giá trị âm và cách xử lý `bool`; kiểm thử có dữ liệu bằng, vượt và dưới mục tiêu.
- [ ] CLI phân biệt `stdout`, `stderr`, mã thoát và giá trị nghiệp vụ `0`; có kiểm tra cả tham số sai và lần chạy không tương tác.
- [ ] Môi trường, phụ thuộc, thư mục làm việc và lệnh khởi động được ghi đủ để chạy trong môi trường phát hành dự kiến.
- [ ] Nếu có API, hợp đồng phương thức, mã trạng thái, dữ liệu lỗi và quyền truy cập được xác định; không trả bí mật nội bộ.
- [ ] Nếu có tác vụ nền, xác định nơi lưu trạng thái/kết quả bền vững và thời điểm được phép báo hoàn thành.
- [ ] Nếu có thử lại, có giới hạn thử, phân biệt lỗi tạm thời với lỗi dữ liệu và kiểm tra tình huống giao lại sau khi đã ghi kết quả.
- [ ] Nếu có nhiều tiến trình, không dùng biến bộ nhớ riêng để giả lập trạng thái dùng chung; cập nhật dữ liệu có cơ chế nhất quán.
- [ ] Nếu triển khai web, máy chủ tương thích WSGI/ASGI của ứng dụng và có cách kiểm tra phục vụ, dừng và khởi động lại.
- [ ] Kiểm thử riêng lõi và từng lớp thích nghi được dùng; không coi kiểm thử hàm là bằng chứng đủ cho CLI, API hoặc worker.

## Kết luận

CLI phục vụ cách gọi bằng lệnh; thư viện nội bộ phục vụ mã Python; dịch vụ web phục vụ tương tác qua mạng; tiến trình nền phục vụ công việc theo lịch hoặc ngoài tương tác trực tiếp. Chúng có thể kết hợp trong một sản phẩm và tái sử dụng cùng nghiệp vụ.

Quyết định đầu tiên nên là ai gọi, gọi qua đâu, khi nào công việc được xem là hoàn thành và ai vận hành nó. Sau đó mới chọn môi trường phụ thuộc, cơ chế lưu dữ liệu, API, hệ thống tác vụ, máy chủ WSGI hoặc ASGI, cách kiểm thử và đóng gói phù hợp. Cách đi này giữ thiết kế sát nhu cầu và tránh biến một bài toán nhỏ thành một hệ thống khó phát hành, khó theo dõi và khó sửa.

## Tài liệu tham khảo

- [Python Standard Library: argparse](https://docs.python.org/3/library/argparse.html): tra cứu thiết kế tham số CLI, chuyển đổi kiểu, hướng dẫn sử dụng và hành vi báo lỗi của `ArgumentParser`.
- [Python Tutorial: Modules](https://docs.python.org/3/tutorial/modules.html): tra cứu cách tổ chức mô-đun, gói và việc dùng `__name__` để tách chạy trực tiếp khỏi nhập mô-đun.
- [Python Packaging User Guide: Overview of Python Packaging](https://packaging.python.org/en/latest/overview/): đối chiếu mục tiêu đóng gói, phân phối thư viện và ứng dụng trước khi chọn cách phát hành.
- [PEP 3333: Python Web Server Gateway Interface](https://peps.python.org/pep-3333/): tra cứu vai trò và hợp đồng WSGI giữa ứng dụng web Python với máy chủ.
- [ASGI: Main Specification](https://asgi.readthedocs.io/en/stable/specs/main.html): tra cứu mô hình ứng dụng, scope, sự kiện và giao tiếp với máy chủ ASGI.
- [Celery User Guide: Tasks](https://docs.celeryq.dev/en/stable/userguide/tasks.html): tra cứu tính idempotent, xác nhận thông điệp và thử lại khi thiết kế tác vụ nền; các lựa chọn cấu hình phải được đối chiếu với hệ thống hàng đợi thực tế.
