# Quản trị nền tảng và API với trải nghiệm nhà phát triển

> **Trọng tâm bài học:** Quản trị nền tảng và API bắt đầu từ công việc mà đội tích hợp cần hoàn thành, rồi nối công việc đó với hợp đồng, tài liệu và vận hành. **Nguyên tắc cốt lõi:** chỉ coi một khả năng là có giá trị khi đúng nhóm người dùng tạo được đầu ra hữu ích, phục hồi được lỗi và tiếp tục tin cậy hợp đồng khi sản phẩm thay đổi.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Xác định khách hàng, vấn đề và giá trị của một nền tảng hoặc API thay vì bắt đầu từ danh sách endpoint.
- Thiết kế hành trình tích hợp, hợp đồng API và cách hỗ trợ nhà phát triển đạt kết quả thực tế.
- So sánh lợi ích mở rộng tính năng với tác động lên độ tin cậy, tính tương thích và chi phí vận hành để chọn ưu tiên.
- Lập lộ trình, tổ chức ra mắt và đo hiệu quả bằng dữ liệu sử dụng có ý nghĩa.

Trong quản trị sản phẩm, API không chỉ là một giao diện kỹ thuật. Đó là lời hứa để một đội khác xây dựng công việc của họ trên khả năng của sản phẩm. Một thay đổi nhỏ của nhà cung cấp có thể trở thành nhiều ngày sửa tích hợp ở phía khách hàng. Vì vậy, trải nghiệm nhà phát triển, độ ổn định và cách quản trị thay đổi đều là thành phần của giá trị sản phẩm.

Các tình huống và số liệu trong bài là giả định phục vụ học tập, không phải kết quả khảo sát thị trường hay cam kết dịch vụ của một nhà cung cấp cụ thể. Ví dụ xuyên suốt là **nền tảng tạo báo cáo cho các ứng dụng quản lý công việc**.

## 1. Phân biệt nền tảng, API và công cụ quản lý API

**API** là giao diện cho phần mềm khác sử dụng một khả năng theo hợp đồng xác định. Hợp đồng bao gồm dữ liệu, hành vi, quyền truy cập, giới hạn và cách báo lỗi, không chỉ tên đường dẫn.

**Nền tảng** cung cấp những khả năng dùng chung để nhiều bên xây dựng giải pháp riêng. Nền tảng có thể gồm API, thư viện, môi trường chạy, bộ công cụ, tài liệu và quy tắc tham gia. Một hệ thống có nhiều API chưa chắc đã tạo ra một nền tảng hữu ích: các đội tiêu thụ vẫn có thể phải tự nối nhiều thành phần khó hiểu, không có người chịu trách nhiệm cho kết quả đầu cuối.

**Công cụ quản lý API** hỗ trợ các việc như định tuyến, cấp quyền, hạn mức và quan sát lưu lượng. Có công cụ này không thay thế được chiến lược sản phẩm, nghiên cứu nhu cầu hay thiết kế trải nghiệm tích hợp.

| Loại sản phẩm | Người dùng trực tiếp | Giá trị cần kiểm chứng | Cạm bẫy thường gặp |
|---|---|---|---|
| Nền tảng nội bộ | Các đội phát triển trong cùng tổ chức | Giảm công việc lặp lại, giúp giao sản phẩm an toàn hơn | Bắt buộc sử dụng nên nhầm tuân thủ với hài lòng |
| API đối tác | Một nhóm tổ chức được phê duyệt | Hoàn thành quy trình liên tổ chức với chi phí tích hợp hợp lý | Thiết kế riêng cho đối tác lớn đầu tiên rồi không thể dùng lại |
| API công khai | Nhà phát triển và tổ chức bên ngoài | Khả năng tích hợp rõ ràng, tự phục vụ, đáng tin cậy | Thu hút nhiều đăng ký nhưng ít ứng dụng chạy thực tế |

Một API tạo báo cáo có thể là sản phẩm độc lập hoặc khả năng của một nền tảng rộng hơn. Không cần xây chợ ứng dụng, hệ thống plugin hay cộng đồng lớn ngay từ đầu. Chỉ mở rộng khi có nhu cầu lặp lại và có khả năng hỗ trợ. Hiệu ứng mạng cũng không xuất hiện tự động chỉ vì sản phẩm được gọi là nền tảng.

### Chuỗi giá trị cần nhìn thấy

```mermaid
flowchart LR
    A["Công việc của phân khúc mục tiêu"] --> B["Khả năng dùng chung và hợp đồng"]
    B --> C["Nhà phát triển thử tích hợp"]
    C --> D{"Hoàn thành đầu ra hữu ích?"}
    D -->|Có| E["Ứng dụng tạo giá trị cho người dùng cuối"]
    E --> F["Duy trì sử dụng và hiệu quả kinh doanh"]
    D -->|Không| G["Quan sát trở ngại và kiểm chứng nguyên nhân"]
    G --> B
    F --> H["Đo theo tổ chức và chất lượng công việc"]
    H --> A
```

Nếu chỉ đo bước đầu, đội sản phẩm có thể xây nhiều khả năng nhưng không tạo tác động. Với nền tảng báo cáo, mục tiêu tốt hơn “có 20 endpoint” là “các đội ứng dụng tự triển khai được luồng tạo và tải báo cáo đáng tin cậy, không cần xây lại bộ xử lý”.

## 2. Chọn khách hàng và hiểu công việc tích hợp

### 2.1. Người viết mã không phải người duy nhất quyết định

Một tổ chức có thể có nhiều vai trò:

- **Nhà phát triển tích hợp:** cần mô hình dữ liệu dễ hiểu, ví dụ chạy được và phản hồi lỗi có ích.
- **Tech lead hoặc kiến trúc sư:** quan tâm khả năng tương thích, giới hạn, phụ thuộc và phương án rời nền tảng.
- **Đội vận hành:** cần quan sát được lỗi, kiểm soát hạn mức và biết liên hệ ai khi có sự cố.
- **Người mua hoặc chủ ngân sách:** cần chi phí dự đoán được và giá trị đủ lớn so với tự xây.
- **Người dùng cuối của ứng dụng:** cần báo cáo đúng, đúng quyền và hoàn thành trong thời gian chấp nhận được.

Đừng gộp tất cả thành persona “developer”. Nhà phát triển đang thử một mẫu trong nửa giờ khác với người phải duy trì tích hợp hai năm. Cùng một tài liệu có thể giúp người mới gọi được API nhưng không đủ để đội vận hành phục hồi sau lỗi.

### 2.2. Bắt đầu bằng một công việc và một phân khúc

Phát biểu vấn đề có thể là:

> Các đội ứng dụng quản lý công việc quy mô nhỏ phải tự xây luồng tạo báo cáo bất đồng bộ. Họ mất thời gian xử lý trạng thái và lỗi mạng, nên việc phát hành báo cáo cho người dùng bị chậm. Họ cần tích hợp một luồng hoàn chỉnh có thể tự vận hành, không chỉ một endpoint nhận yêu cầu.

Phát biểu này cho phép kiểm chứng ba giả thuyết riêng:

1. Công việc đang tốn đủ thời gian hoặc gây đủ gián đoạn để đáng giải quyết.
2. Một khả năng dùng chung phù hợp với nhiều đội, không chỉ một khách hàng.
3. Tích hợp nền tảng mới có tổng chi phí thấp hơn phương án hiện tại trong bối cảnh của họ.

Để tìm bằng chứng, hãy quan sát một lần tích hợp thật hoặc một buổi thử với dữ liệu giả. Yêu cầu người tham gia tự tìm tài liệu, giải thích mô hình tài nguyên, thực hiện tác vụ và xử lý một lỗi thông thường. Ghi nhận điểm dừng, thông tin còn thiếu, bước cần người hỗ trợ và cách họ xác nhận kết quả.

Các câu hỏi có ích:

- Lần gần nhất đội anh/chị tích hợp dịch vụ tương tự, bước nào mất nhiều thời gian nhất?
- Đội biết đã tích hợp đúng bằng cách nào? Ai chấp thuận đưa lên môi trường thật?
- Khi nhận timeout sau yêu cầu tạo báo cáo, đội đang xử lý thế nào?
- Điều kiện nào khiến đội không thể sử dụng dịch vụ bên ngoài hoặc nền tảng chung?
- Ai phải làm thêm công việc khi API thay đổi?

Không suy ra nhu cầu chỉ từ câu “cần SDK”. Có thể họ cần SDK thật, nhưng cũng có thể vấn đề là tài liệu thiếu ví dụ xác thực. Hãy xác định trở ngại trước khi chọn giải pháp.

## 3. Thiết kế hành trình từ tìm hiểu đến duy trì

**Trải nghiệm nhà phát triển**, thường viết tắt là DX, là trải nghiệm khi khám phá, tích hợp, sử dụng và duy trì khả năng kỹ thuật. DX tốt làm giảm sự mơ hồ và công việc không tạo giá trị; không đồng nghĩa với giao diện cổng tài liệu đẹp.

| Chặng | Câu hỏi của nhà phát triển | Sản phẩm cần cung cấp | Tín hiệu để quan sát |
|---|---|---|---|
| Khám phá | API này có giải quyết việc của tôi không? | Use case, điều kiện phù hợp, giới hạn, mô hình chi phí | Người phù hợp tìm được hướng dẫn đúng |
| Đánh giá | Có phù hợp kiến trúc và yêu cầu của đội không? | Mô hình tài nguyên, quyền, chính sách dữ liệu và độ tin cậy | Số câu hỏi chưa trả lời trước khi thử |
| Bắt đầu | Làm sao có môi trường và quyền truy cập? | Sandbox, hướng dẫn cấp quyền và cấu hình rõ ràng | Tỷ lệ hoàn thành thiết lập |
| Thành công đầu tiên | Tôi đã tạo được kết quả hữu ích chưa? | Quickstart đi đến đầu ra hoàn chỉnh | Thời gian đến kết quả hữu ích đầu tiên |
| Tích hợp thật | Làm sao xử lý lỗi và trường hợp biên? | Hướng dẫn retry, hạn mức, trạng thái, kiểm thử | Tỷ lệ hoàn tất các tiêu chí sẵn sàng |
| Vận hành | Tôi có phát hiện và xử lý sự cố được không? | Request ID, số liệu, thông báo trạng thái, hỗ trợ | Thời gian chẩn đoán và số lần bị chặn |
| Duy trì hoặc rời đi | Làm sao nâng cấp hoặc xuất dữ liệu? | Changelog, migration guide, quy trình thu hồi quyền | Tỷ lệ nâng cấp, tích hợp cũ còn phụ thuộc |

### Thành công đầu tiên phải gắn với giá trị

Một phản hồi `200` hoặc `202` chỉ cho thấy một bước giao tiếp thành công. Trong ví dụ báo cáo, sự kiện thành công hữu ích là:

> Trong sandbox, nhà phát triển gửi yêu cầu hợp lệ, theo dõi được trạng thái, tải được một báo cáo đúng định dạng từ dữ liệu mẫu và hiểu cách xử lý ít nhất một lỗi phổ biến.

Mốc này sâu hơn “đã có API key” nhưng vẫn đủ sớm để kiểm chứng onboarding. Thành công trên môi trường thật là mốc khác, cần quyền đúng, xử lý lỗi, quan sát và quy trình vận hành.

Không đặt mục tiêu rút ngắn thời gian bằng cách bỏ qua việc hiểu quyền hay kiểm thử lỗi. Một quickstart cực ngắn nhưng che giấu những điều kiện quan trọng có thể làm tổng thời gian tích hợp tăng lên.

## 4. Hợp đồng API là một quyết định sản phẩm

PM không phải tự chọn mọi chi tiết giao thức. Tuy nhiên, PM cần cùng kỹ thuật xác định điều mà người tiêu thụ được quyền kỳ vọng, lý do của từng giới hạn và cách kiểm chứng hợp đồng.

OpenAPI là một cách mô tả giao diện HTTP có cấu trúc, để cả con người và công cụ hiểu các khả năng của dịch vụ. Nhóm có thể dùng đặc tả này làm đầu vào cho tài liệu, kiểm tra hợp đồng và công cụ hỗ trợ, nhưng đặc tả không tự bảo đảm hành vi thực tế đúng hoặc trải nghiệm tốt. [Đặc tả OpenAPI](https://spec.openapis.org/oas/latest.html)

### 4.1. Những phần cần thống nhất trước khi mở rộng

| Thành phần | Câu hỏi sản phẩm | Ví dụ cho nền tảng báo cáo |
|---|---|---|
| Mô hình tài nguyên | Khái niệm có khớp với công việc của khách hàng không? | Báo cáo, công việc tạo báo cáo, tệp kết quả là các khái niệm phân biệt |
| Ngữ nghĩa | “Đã nhận” khác “đã hoàn tất” thế nào? | Yêu cầu được nhận chưa có nghĩa tệp đã sẵn sàng |
| Dữ liệu | Đơn vị, múi giờ, định dạng và trường tùy chọn là gì? | Thời gian có quy ước rõ; trạng thái thiếu dữ liệu được mô tả |
| Giới hạn | Điều gì bảo vệ dịch vụ và làm chi phí dự đoán được? | Giới hạn kích thước đầu vào, số tác vụ đồng thời, thời gian lưu kết quả |
| Lỗi | Người gọi biết sửa gì hoặc chờ gì không? | Mã lỗi ổn định, thông tin trường sai, request ID |
| Phục hồi | Mất kết nối có tạo báo cáo trùng không? | Có hợp đồng chống tạo trùng và cách tra cứu trạng thái |
| Phân trang | Có xử lý được khi dữ liệu lớn lên không? | Danh sách công việc có giới hạn và cơ chế lấy trang kế tiếp |
| Quyền truy cập | Ai được thao tác với tài nguyên nào? | Chỉ thành viên có quyền trong đúng tổ chức được tải báo cáo |

Mỗi giới hạn cần có hành vi quan sát được, tài liệu và cách yêu cầu thay đổi nếu phù hợp. “Có thể bị giới hạn khi cần” không giúp đội tích hợp dự đoán hành vi.

### 4.2. Luồng bất đồng bộ: đừng hứa kết quả ngay khi mới nhận việc

Báo cáo có thể mất thời gian xử lý. Một hợp đồng minh họa:

```text
Gửi yêu cầu tạo báo cáo
    → nhận mã công việc và trạng thái queued
    → tra cứu trạng thái queued / processing / succeeded / failed
    → khi succeeded, lấy thông tin tải tệp còn hiệu lực
```

Nhóm phải mô tả trạng thái kết thúc, thời hạn lưu kết quả, lỗi có thể phục hồi và điều gì xảy ra khi khách hàng kiểm tra quá thường xuyên. Nếu dùng webhook thay cho hoặc bổ sung polling, cần nêu rõ cách xác thực thông báo, khả năng trùng lặp, thứ tự, chính sách gửi lại và tra cứu bù. Không hứa “gửi đúng một lần” nếu chưa có bảo đảm tương ứng từ đầu đến cuối.

Ở giai đoạn đầu, polling có giới hạn có thể đủ cho nhu cầu. Webhook chỉ đáng bổ sung khi lợi ích về độ trễ hoặc lượng truy vấn xứng với chi phí vận hành cho cả hai phía.

### 4.3. Lỗi phải giúp tiếp tục công việc

Google AIP-193 nhấn mạnh lỗi có cấu trúc và thông điệp giúp người phát triển hiểu, xử lý vấn đề mà không cần biết nội bộ hệ thống. Đây là nguyên tắc tham khảo; không phải mọi API đều phải dùng định dạng lỗi riêng của Google. [Google AIP-193: Errors](https://google.aip.dev/193)

Ví dụ dưới đây là **định dạng tự đặt cho bài học**, không phải một tiêu chuẩn bắt buộc:

```json
{
  "error": {
    "code": "REPORT_RANGE_TOO_LARGE",
    "message": "Khoảng thời gian vượt giới hạn của loại báo cáo này.",
    "field": "date_range",
    "request_id": "req_demo_001"
  }
}
```

Tài liệu đi kèm cần giải thích giới hạn cụ thể và cách chia nhỏ yêu cầu. Client nên phân nhánh theo mã lỗi ổn định, không so khớp câu thông báo có thể được sửa hoặc dịch. Không đưa token, dữ liệu báo cáo, câu lệnh nội bộ hay stack trace nhạy cảm vào thông báo.

Phân biệt ba hướng xử lý:

- **Đầu vào hoặc quyền không phù hợp:** sửa yêu cầu hoặc quyền trước, không gửi lại liên tục.
- **Giới hạn tốc độ hoặc lỗi tạm thời:** thực hiện theo chính sách chờ và retry đã công bố, có giới hạn số lần và tổng thời gian.
- **Kết quả chưa rõ sau timeout:** tra cứu hoặc dùng cơ chế chống tạo trùng theo hợp đồng, không mặc định lần đầu chưa chạy.

### 4.4. Thiết kế phòng vệ khi retry và khi tải tăng

**Idempotency** giúp một thao tác nghiệp vụ không bị thực hiện thêm chỉ vì cùng yêu cầu được gửi lại theo hợp đồng. Nó đặc biệt hữu ích khi phản hồi bị mất sau khi máy chủ đã nhận việc. Stripe là ví dụ về API có cơ chế idempotency key được tài liệu hóa; quy tắc của mỗi API có thể khác, không nên sao chép ngầm các bảo đảm giữa các dịch vụ. [Stripe: Idempotent requests](https://docs.stripe.com/api/idempotent_requests)

Với API báo cáo giả định, một quyết định thiết kế cần ghi rõ:

- Key đại diện cho một ý định tạo báo cáo, được giữ nguyên khi retry ý định đó.
- Key có phạm vi theo tổ chức và thao tác, với thời hạn lưu được công bố.
- Cùng key nhưng nội dung khác phải có cách báo xung đột rõ ràng.
- Hai yêu cầu đồng thời cùng key phải có hành vi xác định.
- Hết thời hạn lưu, key có thể không còn ngăn tạo trùng; client cần biết cách đối chiếu công việc.

Không tuyên bố cơ chế này bảo đảm “exactly once” cho mọi hệ thống liên quan. Nếu quá trình sinh tệp và gửi thông báo là các bước khác nhau, mỗi bước vẫn cần quy tắc phục hồi riêng.

Ngoài ra, hợp đồng cần tách **rate limit** là giới hạn tốc độ trong khoảng thời gian, **quota** là tổng lượng sử dụng theo kỳ hoặc gói, và giới hạn số công việc đang xử lý đồng thời. SDK không được retry vô hạn: điều đó có thể làm tải tăng đúng lúc dịch vụ đang yếu. Chính sách retry cần chờ tăng dần, có độ lệch ngẫu nhiên khi phù hợp, và tôn trọng hướng dẫn của dịch vụ.

### 4.5. An toàn là một phần của khả năng sử dụng

Những yêu cầu phòng vệ tối thiểu cho ví dụ này gồm:

- Tách sandbox với môi trường thật, dùng dữ liệu mẫu không nhạy cảm.
- Cấp quyền tối thiểu theo tác vụ; xác minh quyền với từng tài nguyên và tổ chức, không chỉ kiểm tra rằng token tồn tại.
- Có cách thu hồi và thay thông tin xác thực; không hướng dẫn nhúng bí mật phía máy chủ vào ứng dụng công khai.
- Giới hạn đầu vào và công việc tiêu tốn tài nguyên để một tích hợp lỗi không ảnh hưởng toàn bộ khách hàng.
- Chỉ ghi thông tin vận hành cần thiết, che bí mật và áp dụng chính sách lưu giữ phù hợp.

PM cần yêu cầu các tình huống “đúng quyền”, “sai quyền”, “token đã thu hồi” và “vượt giới hạn” có hành vi được mô tả. Bài học này không thay thế thiết kế bảo mật chi tiết hoặc rà soát của người phụ trách an toàn.

## 5. Độ tin cậy: quản trị theo kết quả người dùng

### 5.1. Phân biệt SLI, SLO và SLA

- **SLI** là chỉ báo đo chất lượng dịch vụ, chẳng hạn tỷ lệ yêu cầu hợp lệ nhận phản hồi thành công.
- **SLO** là mục tiêu nội bộ hoặc mục tiêu dịch vụ được xác định cho chỉ báo đó trong một cửa sổ thời gian.
- **SLA** là thỏa thuận dịch vụ với điều kiện, cách đo và hệ quả đã được thống nhất. Không phải mọi SLO đều là cam kết hợp đồng.

Google SRE trình bày SLO như công cụ quyết định ưu tiên giữa tính năng và độ tin cậy, có sự đồng thuận của các bên và chính sách dùng ngân sách lỗi. Với PM, giá trị chính là biến “cần ổn định hơn” thành một tiêu chí quyết định có thể kiểm tra. [Google SRE: Implementing SLOs](https://sre.google/workbook/implementing-slos/)

### 5.2. Một yêu cầu thành công không đồng nghĩa toàn bộ luồng tốt

Với nền tảng báo cáo, nên xem riêng:

1. **Khả năng tiếp nhận:** yêu cầu tạo công việc hợp lệ có được dịch vụ nhận đúng không?
2. **Khả năng hoàn thành:** công việc đã nhận có sinh ra báo cáo đúng trong thời gian kỳ vọng không?
3. **Khả năng truy cập:** người có quyền có tải được tệp còn hiệu lực không?
4. **Khả năng chẩn đoán:** khi thất bại, đội tích hợp có xác định được trạng thái và bước tiếp theo không?

Một dịch vụ có thể phản hồi nhanh nhưng mọi công việc đều bị kẹt trong hàng đợi. Khi đó chỉ số độ trễ HTTP vẫn đẹp nhưng sản phẩm thất bại.

Mỗi chỉ báo cần nêu rõ điểm đo, mẫu số, trạng thái tốt, cửa sổ và các loại trừ. Phải thống nhất cách xử lý yêu cầu bị từ chối do hạn mức; không loại bỏ mọi phản hồi bất lợi để làm đẹp tỷ lệ. Theo dõi cả trải nghiệm bị chặn bởi quota ở cấp hành trình, dù một số từ chối có thể nằm ngoài chỉ báo khả dụng máy chủ.

### 5.3. Ví dụ ngân sách lỗi theo số yêu cầu

Giả sử một chỉ báo có **1.000.000 yêu cầu đủ điều kiện** trong 30 ngày và SLO thành công là **99,9%**:

```text
Ngân sách yêu cầu không đạt = 1.000.000 × (1 − 0,999)
                           = 1.000 yêu cầu
```

Nếu đã có 700 yêu cầu không đạt, ngân sách còn 300 yêu cầu trên tổng lưu lượng giả định đó. Tổng lưu lượng thực tế có thể thay đổi trong cửa sổ, nên khi vận hành phải tính lại theo định nghĩa đã thống nhất. Đây là ngân sách theo yêu cầu, không thể tự chuyển thành số phút downtime nếu chưa biết phân bố lưu lượng và cách đo.

PM và kỹ thuật cần thỏa thuận trước hành động khi chất lượng suy giảm: giảm nhịp thay đổi có rủi ro, ưu tiên xử lý nguyên nhân, hoặc hoãn mở thêm lưu lượng. Không dùng ngân sách lỗi như giấy phép cố ý gây lỗi và không chờ hết ngân sách mới phản ứng với sự cố nghiêm trọng.

### 5.4. Đừng chỉ nhìn trung bình

Độ trễ trung bình có thể che các công việc rất chậm. Phân vị p95 là ngưỡng mà khoảng 95% quan sát không vượt quá, nhưng vẫn cần xem nhóm tải, kích thước báo cáo và khách hàng. Không lấy trung bình các p95 của từng tổ chức để coi đó là p95 toàn hệ thống.

Tương tự, một tổ chức tạo rất nhiều báo cáo có thể chi phối tỷ lệ toàn cục. Hãy xem cả phân bố theo tổ chức, loại tác vụ và phiên bản. Bảo đảm độ tin cậy phải đi cùng giới hạn công bằng để khách hàng nhỏ không bị che khuất bởi số liệu tổng.

## 6. Tài liệu, sandbox và SDK là bề mặt sản phẩm

### 6.1. Bộ tài liệu tối thiểu để tự phục vụ

Một bộ tài liệu có thể gọn nhưng cần phục vụ các câu hỏi khác nhau:

| Thành phần | Mục đích | Kiểm chứng bằng cách nào? |
|---|---|---|
| Trang bắt đầu | Giải thích phù hợp với ai, làm được gì và không làm được gì | Người mới chọn đúng use case |
| Quickstart | Đi đến một kết quả hữu ích với dữ liệu mẫu | Người ngoài đội hoàn thành không được nhắc bước |
| Hướng dẫn theo tác vụ | Hỗ trợ luồng hoàn chỉnh và trường hợp lỗi | Có thể xử lý timeout và báo cáo thất bại |
| Tham chiếu API | Tra cứu trường, trạng thái, giới hạn và quyền | Hành vi thực khớp ví dụ và đặc tả |
| Hướng dẫn vận hành | Theo dõi, chẩn đoán, retry và yêu cầu hỗ trợ | Người tích hợp tìm được request ID và biết gửi thông tin gì |
| Changelog và nâng cấp | Biết thay đổi ảnh hưởng gì và cần làm gì | Đội đang dùng xác định được việc phải sửa |

Tài liệu cần sống cùng phiên bản sản phẩm. Một ví dụ chạy được khi viết nhưng không còn chạy sau ba lần phát hành là một lỗi trải nghiệm, không chỉ một khoản nợ nội dung.

### 6.2. Sandbox phải có phạm vi trung thực

Sandbox nên cho phép tạo kết quả mẫu, gặp lỗi xác thực, đầu vào sai và một số lỗi trạng thái có thể dự đoán. Cần ghi rõ khác biệt với môi trường thật về dữ liệu, độ trễ, hạn mức, lưu giữ và tính năng.

Không quảng bá sandbox như bằng chứng rằng tải sản xuất sẽ chạy tốt. Cũng không nên để sandbox quá khác khiến người dùng chỉ phát hiện hợp đồng quan trọng sau khi chuyển môi trường. Có bước kiểm tra sẵn sàng trước production, nhưng bước này cần tương xứng rủi ro và không biến thành phê duyệt thủ công không có lý do.

### 6.3. SDK có lợi khi giảm công việc đúng chỗ

SDK là thư viện giúp gọi API theo ngôn ngữ hoặc môi trường cụ thể. Nó có thể chuẩn hóa xác thực, kiểu dữ liệu, phân trang và xử lý lỗi. Nhưng mỗi ngôn ngữ được hỗ trợ tạo thêm trách nhiệm phát hành, tương thích, bảo trì và sửa lỗi.

Nên chọn theo dữ liệu về ngôn ngữ và công việc của phân khúc ưu tiên. Một SDK được duy trì tốt có thể có giá trị hơn năm SDK thiếu hướng dẫn nâng cấp. Mã sinh tự động từ đặc tả vẫn cần kiểm tra cách dùng; sinh được mã không chứng minh nhà phát triển hiểu được mã đó.

SDK cần bộc lộ request ID, timeout và lỗi đủ rõ. Việc tự động retry phải có giới hạn, phù hợp với tính an toàn của thao tác, và được giải thích. Không giấu mọi lỗi dưới một thông báo “thử lại sau”.

## 7. Quản trị nền tảng mà không tạo nút thắt

Quản trị là cách nhiều đội cùng tạo ra một trải nghiệm nhất quán và có người chịu trách nhiệm. Nó không nên chỉ là một hội đồng phê duyệt trước khi ra mắt.

### 7.1. Phân vai theo quyết định

| Chủ thể | Trách nhiệm điển hình |
|---|---|
| PM nền tảng | Phân khúc, giá trị, ưu tiên, chính sách trải nghiệm và chỉ số kết quả |
| Tech lead/API owner | Tính khả thi, hợp đồng kỹ thuật, tương thích và trách nhiệm vận hành |
| Nhóm phát triển năng lực | Hành vi nghiệp vụ, triển khai và sửa lỗi của API do mình sở hữu |
| Đội hạ tầng hoặc SRE | Cùng thống nhất SLO, quan sát và thực hành vận hành |
| Người phụ trách bảo mật | Thẩm định rủi ro quyền, dữ liệu và cơ chế bảo vệ |
| Developer relations/hỗ trợ | Hướng dẫn, thu nhận trở ngại và giúp nhà phát triển sử dụng thành công |
| Đội tiêu thụ đại diện | Phản hồi nhu cầu và kiểm chứng ảnh hưởng thay đổi |

Một tổ chức nhỏ có thể để một người kiêm nhiều vai trò, nhưng không nên để trách nhiệm vô chủ. Đặc biệt cần biết ai nhận sự cố khi một luồng đi qua nhiều API.

### 7.2. Chuẩn hóa phần gây chi phí phối hợp

Những phần đáng có chuẩn chung gồm đặt tên, xác thực, cấu trúc lỗi, phân trang, giới hạn, phiên bản, request ID, tài liệu và quy trình ngừng hỗ trợ. Những quyết định đặc thù nghiệp vụ có thể do đội sở hữu năng lực quyết định trong ranh giới đó.

Mỗi API được công bố nên có chủ sở hữu, đối tượng sử dụng, mức ổn định, phiên bản, phạm vi dữ liệu, giới hạn và kênh hỗ trợ rõ ràng. Một danh mục như vậy hữu ích hơn một danh sách endpoint không có thông tin vận hành.

Cơ chế ngoại lệ cần ghi lý do, người chịu trách nhiệm, ảnh hưởng lên người tiêu thụ và thời điểm xem lại. Không bắt mọi trường hợp vào cùng một khuôn nếu điều đó làm sai công việc khách hàng; cũng không để ngoại lệ tạm thời thành nhiều hợp đồng mâu thuẫn vĩnh viễn.

### 7.3. Nền tảng nội bộ vẫn cần chứng minh giá trị

Nếu tổ chức bắt buộc mọi đội dùng nền tảng, mức sử dụng tăng không đủ chứng minh thành công. Hãy đo thời gian hoàn thành công việc, công sức hỗ trợ, chất lượng vận hành và lý do các đội tìm cách đi vòng.

Một nền tảng tốt nên cung cấp “đường đi mặc định được hỗ trợ tốt”: mẫu tích hợp, tài liệu và cấu hình giúp làm đúng dễ hơn. Việc bắt buộc dùng chỉ hợp lý khi có lý do tổ chức rõ và có cơ chế phản hồi, không thay thế cho chất lượng.

## 8. Phiên bản và ngừng hỗ trợ là quản trị niềm tin

Tính tương thích không chỉ là giữ nguyên cấu trúc JSON. Client còn phụ thuộc vào kiểu dữ liệu, hành vi, cách sắp xếp, thông điệp trạng thái và thư viện được dùng. Google AIP-180 phân biệt tương thích mã nguồn, truyền nhận dữ liệu và ngữ nghĩa; nhóm cần đánh giá tác động trên client hiện có thay vì chỉ nhìn thay đổi ở máy chủ. [Google AIP-180: Backwards compatibility](https://google.aip.dev/180)

| Thay đổi minh họa | Đánh giá ban đầu | Việc cần làm |
|---|---|---|
| Thêm trường tùy chọn trong phản hồi | Có thể tương thích nếu client chấp nhận trường mới | Kiểm tra SDK và bộ giải mã thực tế |
| Thêm trường bắt buộc vào yêu cầu đang có | Làm client cũ thiếu dữ liệu | Tránh áp vào hợp đồng cũ; lập kế hoạch chuyển đổi |
| Đổi đơn vị thời gian của cùng một trường | Có thể phá ngữ nghĩa dù vẫn là số | Tạo cách biểu diễn mới, hướng dẫn chuyển đổi |
| Thêm giá trị trạng thái trong phản hồi | Có thể làm client xử lý enum đóng thất bại | Công bố quy tắc giá trị chưa biết và kiểm chứng client |
| Thêm phân trang vào danh sách từng trả toàn bộ | Có thể khiến client bỏ sót dữ liệu | Đánh giá lại hợp đồng, không coi là thay đổi vô hại |

Không có một vị trí đặt version phù hợp cho mọi API. Quan trọng là có chính sách nhất quán, biết thay đổi nào cần phiên bản mới và có khả năng vận hành giai đoạn chuyển tiếp.

### Vòng đời gợi ý

- **Thử nghiệm có giới hạn:** dùng để học với nhóm được chọn; nêu rõ phạm vi hỗ trợ và khả năng thay đổi.
- **Phát hành ổn định:** có hợp đồng, tài liệu, vận hành và chính sách tương thích phù hợp.
- **Thông báo ngừng hỗ trợ:** bản cũ vẫn có điều kiện hoạt động đã công bố; không nhận tích hợp mới nếu chính sách quy định như vậy.
- **Chuyển đổi:** có bảng thay đổi, hướng dẫn, môi trường kiểm chứng, số liệu client còn phụ thuộc và hỗ trợ theo mức ảnh hưởng.
- **Kết thúc:** chỉ thực hiện theo điều kiện và trách nhiệm đã thống nhất; có phương án cho dữ liệu còn lưu và quyền còn tồn tại.

Thời hạn chuyển đổi phải phù hợp mức rủi ro, chu kỳ phát hành và cam kết với khách hàng; không tự chọn một số ngày rồi coi là chuẩn ngành. Thông báo phải tới đúng đầu mối đang vận hành tích hợp, không chỉ đăng một dòng trong changelog.

Đo số tổ chức còn phụ thuộc, lưu lượng theo phiên bản, tỷ lệ chuyển đổi thành công và lỗi sau nâng cấp. “Đã gửi email” không phải tiêu chí hoàn thành migration.

## 9. Ưu tiên lộ trình theo trở ngại và mức lan tỏa

Các yêu cầu nền tảng thường có vẻ quan trọng vì nhiều đội cùng sử dụng. Tuy nhiên, không phải mọi việc dùng chung đều có lợi ích dùng chung lớn hơn chi phí.

Trước mỗi khoản đầu tư, hãy hỏi:

1. Công việc của phân khúc ưu tiên đang bị chặn ở đâu?
2. Có bao nhiêu đội độc lập gặp cùng vấn đề, với bằng chứng nào?
3. Giải pháp có giảm tổng công việc hay chỉ chuyển công việc sang đội nền tảng?
4. Có cách nhỏ hơn để kiểm chứng nhu cầu không?
5. Ngoài xây ban đầu, phải duy trì hợp đồng và hỗ trợ trong bao lâu?
6. Khả năng mới làm tăng rủi ro độ tin cậy hoặc phá tương thích thế nào?

### Ví dụ chọn giữa các hạng mục

Giả sử quan sát tích hợp cho thấy người mới gọi được yêu cầu tạo báo cáo nhưng thường không hiểu cách xử lý trạng thái thất bại. Khi đó, ưu tiên thêm mẫu luồng hoàn chỉnh, mã lỗi rõ và hướng dẫn vận hành có cơ sở hơn việc thêm một ngôn ngữ SDK chưa có nhu cầu xác nhận.

Một lộ trình giả định có thể theo chuỗi:

| Mục tiêu | Hạng mục nhỏ để kiểm chứng | Bằng chứng xem lại quyết định |
|---|---|---|
| Giảm hiểu sai luồng bất đồng bộ | Tài liệu và mẫu theo dõi đến trạng thái cuối | Người mới tự hoàn thành và giải thích được trạng thái |
| Giảm tạo trùng khi mạng lỗi | Hợp đồng idempotency, hướng dẫn timeout | Kịch bản gửi lại không tạo thêm công việc ngoài ý định |
| Tăng sẵn sàng production | Quan sát theo request ID và hướng dẫn hạn mức | Đội thí điểm chẩn đoán được lỗi, giảm hỗ trợ thủ công |
| Mở rộng nhóm sử dụng | SDK cho ngôn ngữ có nhu cầu lặp lại | Tăng kết quả tích hợp trong nhóm mục tiêu, không tăng lỗi |

Các mục này không phải thứ tự bắt buộc. Nếu đang có sự cố ảnh hưởng nặng, độ tin cậy có thể phải đi trước onboarding. Nếu chưa ai thấy giá trị của báo cáo, tối ưu SDK chưa giải quyết vấn đề nền tảng.

Cũng cần so sánh tự xây, tận dụng công cụ sẵn có và không làm. Có thể mua lớp quản lý lưu lượng nhưng vẫn phải tự sở hữu hợp đồng nghiệp vụ và trải nghiệm. Đừng biến quyết định công cụ thành quyết định chiến lược sản phẩm thay cho khách hàng.

## 10. Đo thành công theo tổ chức và công việc, không chỉ lưu lượng

### 10.1. Bộ chỉ số có quan hệ nhân quả hợp lý

| Nhóm chỉ số | Cách định nghĩa minh họa | Cách dễ diễn giải sai |
|---|---|---|
| Kích hoạt | Tổ chức hoàn thành luồng mẫu hữu ích trong 7 ngày từ khi tạo sandbox | Lấy một HTTP thành công làm giá trị |
| Thời gian đến giá trị | Thời gian từ mốc bắt đầu xác định đến đầu ra hữu ích | Chỉ đo người hoàn thành, bỏ người bị kẹt |
| Đưa vào sử dụng thật | Tổ chức mới đạt tiêu chí production trong 28 ngày | Coi có production key là đã chạy thật |
| Duy trì | Tổ chức trong cohort còn tạo công việc hữu ích ở kỳ tiếp theo | Gộp khách hàng mới với khách hàng quay lại |
| Độ tin cậy | Tỷ lệ công việc đủ điều kiện hoàn tất đúng yêu cầu và thời hạn | Chỉ nhìn tốc độ phản hồi lúc nhận việc |
| Tự phục vụ | Tỷ lệ tích hợp hoàn thành không cần can thiệp trực tiếp | Giảm hỗ trợ bằng cách làm khó việc liên hệ |
| Hiệu quả | Chi phí vận hành và hỗ trợ trên công việc hữu ích hoặc tích hợp hoạt động | Chỉ tính chi phí xử lý request |

Không có một north-star metric chung cho mọi nền tảng. Với ví dụ này, có thể thử “số tổ chức mục tiêu có báo cáo hữu ích được hoàn thành trong kỳ”, kèm ngưỡng chất lượng. Chỉ số cần phù hợp nhịp làm việc: khách hàng tạo báo cáo hàng tháng không nhất thiết thất bại vì không hoạt động hàng tuần.

### 10.2. Ví dụ đọc phễu đúng mẫu số

Một cohort giả định gồm **120 tổ chức mới tạo sandbox** đã được theo dõi đủ 56 ngày:

| Mốc trong cohort | Số tổ chức |
|---|---:|
| Tạo sandbox | 120 |
| Có phản hồi API thành công đầu tiên trong 7 ngày | 90 |
| Hoàn thành luồng báo cáo mẫu hữu ích trong 7 ngày | 48 |
| Đạt tiêu chí hoạt động production trong 28 ngày đầu | 30 |
| Trong 30 tổ chức trên, có công việc production hữu ích ở ngày 29–56 | 21 |

Các phép tính:

```text
Tỷ lệ gọi thành công đầu tiên = 90 / 120 = 75%
Tỷ lệ kích hoạt hữu ích        = 48 / 120 = 40%
Tỷ lệ production của cohort    = 30 / 120 = 25%
Duy trì ở kỳ sau của nhóm
đã vào production             = 21 / 30  = 70%
```

Không gọi `21 / 120 = 17,5%` là tỷ lệ duy trì của nhóm production; đó là tỷ lệ toàn cohort ban đầu vừa vào production vừa có hoạt động ở kỳ sau. Cũng không kết luận có đúng 42 tổ chức “bỏ giữa hai bước” nếu chưa xác minh 48 tổ chức kích hoạt là tập con của 90 tổ chức theo cùng định nghĩa sự kiện và cửa sổ đo.

Mốc hoạt động production trong ví dụ phải được định nghĩa trước: chẳng hạn có công việc từ ứng dụng thật hoàn thành và chủ sở hữu xác nhận tích hợp đã được triển khai, không phải một yêu cầu thử bằng tay. Không cần thu nội dung báo cáo để đo mốc này.

Phễu cho thấy nơi cần tìm hiểu, chưa chứng minh nguyên nhân. Tỷ lệ kích hoạt thấp có thể do tài liệu, giá trị chưa phù hợp, quyền truy cập hoặc người dùng chưa có thời gian. Hãy kết hợp quan sát phiên tích hợp và phản hồi hỗ trợ trước khi chọn giải pháp.

### 10.3. Thử nghiệm DX không được làm hỏng hợp đồng

Một thử nghiệm hợp lý là so sánh quickstart theo endpoint với quickstart theo tác vụ hoàn chỉnh. Xác định trước:

- Đơn vị phân nhóm là tổ chức hoặc đội, tránh các thành viên cùng một đội nhận hướng dẫn mâu thuẫn.
- Chỉ số chính là hoàn thành luồng hữu ích trong cửa sổ đã chọn.
- Chỉ số bảo vệ gồm hiểu đúng quyền, mức hỗ trợ cần thiết, lỗi tích hợp và khả năng đưa vào production.
- Các tổ chức đã tích hợp không bị thay đổi hợp đồng API ngoài ý muốn.
- Không quyết định từ một vài phiên thành công; xem độ bất định, cơ cấu nhóm và bằng chứng định tính.

Nếu lượng người dùng ít, thử nghiệm có điều phối và quan sát theo lượt thường hữu ích hơn một A/B test không đủ dữ liệu. Kết luận cần nói rõ mức chắc chắn, không biến phản hồi của vài đội thành tỷ lệ đại diện cho toàn thị trường.

## 11. Chi phí và mô hình cung cấp phải khớp với giá trị

API có thể tạo nhiều request nhưng ít kết quả hữu ích. Polling quá dày hoặc retry sai còn làm lưu lượng tăng khi trải nghiệm xấu đi. Vì vậy, số request không tự động là thước đo giá trị hoặc đơn vị tính phí tốt nhất.

Những câu hỏi cần làm rõ khi thiết kế gói cung cấp:

- Đơn vị tính phí hoặc phân bổ chi phí là request, tác vụ, thời gian xử lý, dung lượng hay một gói năng lực?
- Khách hàng có ước lượng được chi phí trước khi tích hợp không?
- Tác vụ lỗi, yêu cầu trùng do retry và việc kiểm tra trạng thái được tính thế nào?
- Có cảnh báo, giới hạn ngân sách hoặc cách kiểm soát sử dụng không?
- Mức hỗ trợ và thời gian duy trì phiên bản cũ tạo thêm chi phí gì?

Không nhất thiết tối ưu doanh thu trực tiếp với nền tảng nội bộ. Có thể đo tổng công sức được tiết kiệm sau khi trừ chi phí tích hợp, nền tảng, hỗ trợ và chuyển đổi. Tránh cộng mọi giờ “có thể tiết kiệm” thành lợi ích thực tế nếu đội chưa thay đổi cách làm hoặc còn phải duy trì giải pháp cũ.

Khi thử một mô hình mới, giải thích rõ đơn vị, giới hạn và trường hợp tính phí, thay vì dùng một giá đơn giản nhưng che phần chi phí lớn. Mọi con số chi phí cần dựa trên dữ liệu của bối cảnh quyết định, không lấy ví dụ trong bài làm mức thị trường.

## 12. Tổ chức ra mắt theo mức sẵn sàng

Một đợt ra mắt API ổn định không chỉ là triển khai mã. Cần người tiêu thụ thử được khả năng, người vận hành nhận được tín hiệu và người sở hữu biết điều kiện dừng mở rộng.

### Trước thí điểm

- Chọn một công việc và nhóm tổ chức mục tiêu rõ ràng.
- Có hợp đồng, tài liệu tối thiểu, sandbox và đầu mối chịu trách nhiệm.
- Có dữ liệu đo các mốc giá trị nhưng không thu bí mật hoặc nội dung không cần thiết.
- Thống nhất tiêu chí thành công, lỗi không chấp nhận được và cách hỗ trợ.

### Trước mở rộng

- Nhà phát triển ngoài đội xây có thể hoàn thành luồng cốt lõi.
- Các tình huống lỗi thông thường, retry và quyền đã được kiểm chứng trong phạm vi phù hợp.
- Các mục tiêu chất lượng có điểm đo, người theo dõi và hành động khi vi phạm.
- Tài liệu ghi rõ giới hạn, điều kiện production, mức ổn định và chính sách thay đổi.
- Đội hỗ trợ biết cách phân loại vấn đề mà không yêu cầu khách gửi token hoặc toàn bộ dữ liệu.
- Có phương án giảm mở rộng hoặc quay lại thay đổi trước, xét cả tác động lên công việc và dữ liệu đã tạo.

### Sau ra mắt

Theo dõi cohort đầu, lỗi tập trung và lượng hỗ trợ trên mỗi tích hợp. Phân biệt một lỗi tài liệu có thể sửa nhanh với một thiếu sót trong mô hình sản phẩm cần thay đổi hợp đồng. Không dùng ra mắt truyền thông thay cho bằng chứng sẵn sàng, và không tiếp tục thu hút tích hợp mới khi đội chưa thể vận hành an toàn nhóm hiện tại.

## 13. Sản phẩm mẫu: phiếu quyết định thí điểm API báo cáo

### Bối cảnh và đầu vào

Đây là một thiết kế giả định, không phải hợp đồng của dịch vụ thật. Đội sản phẩm phục vụ các ứng dụng quản lý công việc nhỏ; nhu cầu cần kiểm chứng là tự tạo được báo cáo CSV mà không phải xây hệ thống xử lý bất đồng bộ. Phạm vi thí điểm chỉ có một loại báo cáo, một sandbox với dữ liệu tổng hợp và hướng dẫn theo tác vụ; chưa xây webhook hoặc SDK mới.

Đội ứng dụng mẫu thuộc `org_demo_01`, đã được cấp quyền tạo, xem trạng thái và tải báo cáo trong đúng tổ chức. Sandbox có **10 công việc mẫu** đủ điều kiện xuất. Một ý định xuất được gắn key `demo_intent_01`; không dùng email hoặc dữ liệu cá nhân làm key. Các con số và giới hạn bên dưới là lựa chọn riêng của ca này để người học có thể nghiệm thu, không phải khuyến nghị áp dụng nguyên trạng.

### Đầu ra PM: bản chốt phạm vi và tiêu chí chấp nhận

| Quyết định | Nội dung chốt cho thí điểm | Người chịu trách nhiệm và bằng chứng nghiệm thu |
|---|---|---|
| Giá trị đầu tiên | Đội mới tự tạo, theo dõi và tải được CSV đúng 10 dòng dữ liệu mẫu, không tính dòng tiêu đề | PM và đội tiêu thụ đối chiếu tệp với dữ liệu tổng hợp đã biết |
| Luồng cốt lõi | `POST /v1/report-jobs` nhận yêu cầu hợp lệ, trả `202` với `job_id`; `GET /v1/report-jobs/{job_id}` trả trạng thái; tải khi đã `succeeded` | API owner đối chiếu mô tả hợp đồng với luồng thử; `202` không hiển thị là đã hoàn tất |
| Trạng thái | `queued` → `processing` → `succeeded` hoặc `failed`; lỗi kết thúc có mã ổn định và bước tiếp theo | API owner cung cấp mẫu thành công và thất bại; tài liệu không bỏ nhánh lỗi |
| Gửi lại cùng ý định | Trong 24 giờ từ lần tiếp nhận đầu, cùng tổ chức, thao tác, key và nội dung trả về cùng `job_id`; xử lý đồng thời cũng không tạo job thứ hai | Kỹ thuật chịu trách nhiệm ánh xạ nguyên tử và kiểm chứng; sửa nội dung với cùng key trả `409` và mã `IDEMPOTENCY_CONFLICT` |
| Lưu giữ và quyền | Tệp tải được trong 24 giờ sau khi thành công; metadata job giữ 7 ngày từ khi tiếp nhận. Mọi lần xem hoặc tải đều kiểm tra quyền theo tổ chức | Người phụ trách dữ liệu và API owner nghiệm thu thời hạn; token hợp lệ của tổ chức khác vẫn không được truy cập |
| Hết hiệu lực | Job đã thành công không bị đổi thành thất bại chỉ vì tệp hết hạn; giao diện giải thích tệp không còn tải được | Hỗ trợ và đội tiêu thụ kiểm tra thông báo, không hướng dẫn retry vô hạn |
| Đo và quyết định | Thử với 12 tổ chức mới, mỗi tổ chức được theo dõi đủ 7 ngày. Mốc tiếp tục thí điểm: ít nhất 9/12 tự hoàn thành, không có lần cấp quyền sai tổ chức và không quá 3/12 cần hỗ trợ trực tiếp | PM ghi kết quả từng tổ chức, mức can thiệp và lý do không hoàn thành; đây chỉ là ngưỡng học tiếp, chưa chứng minh hiệu quả toàn thị trường |

Kênh hỗ trợ của ca này nhận `request_id`, `job_id`, mốc thời gian và mã lỗi đã lọc bí mật; không nhận token hay toàn bộ báo cáo. Nếu có lỗi phân quyền, dừng mở rộng thí điểm và chuyển người phụ trách xử lý ngay, kể cả đã đạt 9 tổ chức hoàn thành.

| Given — điều kiện | When — hành động | Then — kết quả phải quan sát được |
|---|---|---|
| Đội mẫu có đúng quyền, dữ liệu hợp lệ và key mới | Gửi yêu cầu tạo và xem trạng thái đến khi hoàn tất | Nhận một `job_id`, quan sát được trạng thái kết thúc và tải CSV đúng 10 dòng dữ liệu trong thời hạn |
| Máy chủ đã nhận việc nhưng phản hồi bị mất; key còn trong 24 giờ | Đội gửi lại cùng nội dung và key, kể cả hai lần đến đồng thời | Các phản hồi thành công cùng trỏ về một job; số job nghiệp vụ không tăng vì gửi lại |
| Key đã dùng trong cùng phạm vi và còn hiệu lực | Đội thay bộ lọc nhưng giữ nguyên key | Trả xung đột rõ ràng, không âm thầm tạo hoặc thay nội dung job cũ |
| Job chuyển sang `failed` | Đội đọc trạng thái | Nhận mã lỗi và hướng xử lý; không hiện nút tải tệp chưa tồn tại |
| Token thuộc tổ chức khác hoặc quyền đã bị thu hồi | Gửi yêu cầu xem hay tải | Bị từ chối theo chính sách, không trả dữ liệu báo cáo; hợp đồng cũng không tiết lộ sự tồn tại của tài nguyên ngoài quyền |
| Tệp đã hết 24 giờ nhưng metadata còn được giữ | Đội truy vấn lại job | Vẫn biết job từng thành công và tệp đã hết hiệu lực; muốn tạo bản mới phải xác nhận một ý định mới |

### Diễn tiến đầu-cuối và nhánh ngoại lệ

1. Đội mẫu tìm quickstart theo tác vụ, kiểm tra phạm vi quyền và dùng dữ liệu sandbox 10 công việc.
2. Đội gửi yêu cầu CSV với key `demo_intent_01`. Dịch vụ tiếp nhận, tạo `job_demo_01`, nhưng giả lập mất phản hồi ở đường về.
3. Sau khi chờ theo hướng dẫn, đội gửi lại cùng key và nội dung trong thời hạn. Nhờ hợp đồng chống tạo trùng, họ nhận lại `job_demo_01`, không tạo thêm báo cáo.
4. Đội tra cứu theo nhịp chờ đã công bố, đi qua `processing` đến `succeeded`, rồi tải tệp bằng luồng có kiểm tra quyền. Họ xác nhận định dạng CSV và đủ 10 dòng dữ liệu; đây mới là mốc giá trị, không phải lúc gửi POST.
5. Sự kiện đo lưu mã tổ chức thí điểm, các mốc thời gian, phiên bản tài liệu và việc có cần hỗ trợ hay không. PM tổng hợp sau khi đủ cửa sổ, so với ngưỡng và xem lại các phiên thất bại trước khi quyết định mở thêm đội.

**Ngoại lệ ngoài thời hạn chống tạo trùng:** nếu client mất phản hồi rồi quay lại sau 24 giờ, không hứa gửi lại key sẽ tìm đúng job cũ. Hướng dẫn phải yêu cầu đối chiếu danh sách job còn trong thời hạn lưu và công việc của ứng dụng; nếu chưa xác định được ý định trước đã chạy hay chưa, dừng tạo tự động và chuyển người vận hành xác minh. Không đổi key chỉ để “thử cho chạy”, vì có thể tạo việc trùng. Nếu metadata cũng đã hết 7 ngày, nói rõ không còn đủ dữ liệu để suy ra trạng thái từ API này và theo quy trình đối chiếu đã thống nhất.

### Vì sao chọn thiết kế này?

1. **Một luồng hoàn chỉnh trước nhiều khả năng:** CSV và dữ liệu mẫu cố định giúp phân biệt lỗi onboarding với nhu cầu kiểu báo cáo mới; tiêu chí đầu ra có thể được đội ngoài tự kiểm tra.
2. **Tách tiếp nhận, hoàn thành và tải:** người tích hợp biết đang chờ xử lý hay cần sửa lỗi, còn PM đo được từng trở ngại thay vì tối ưu phản hồi HTTP ban đầu.
3. **Ghi rõ phạm vi và thời hạn của key:** chính sách này biến lời hứa “retry an toàn” thành hành vi nghiệm thu được, kể cả nội dung xung đột và gián đoạn dài.
4. **Ngưỡng giá trị đi kèm quyền và hỗ trợ:** đạt tỷ lệ hoàn thành nhưng lộ dữ liệu hoặc chỉ thành công nhờ hướng dẫn viên vẫn chưa đủ điều kiện mở rộng. Mẫu nhỏ dùng để học và sửa thiết kế, không để công bố một tỷ lệ thị trường.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Báo cáo thành công vì số API key hoặc request tăng | Đo hoạt động dễ có thay vì giá trị; polling và retry lỗi cũng làm lưu lượng tăng | Sai: coi 100 key là 100 khách hàng kích hoạt. Đúng: đếm tổ chức mục tiêu hoàn thành đầu ra hữu ích trong cửa sổ xác định |
| Quickstart dừng ở `202 Accepted` | Nhầm tiếp nhận với hoàn tất; người dùng không biết báo cáo còn đang chờ hoặc đã thất bại | Thêm toàn bộ bước đọc trạng thái, tải, kiểm tra đầu ra và một lỗi có hướng phục hồi; quan sát người ngoài đội tự làm |
| Timeout là tạo key mới và gửi lại ngay | Không biết lần đầu đã chạy hay chưa, gây công việc và chi phí trùng | Giữ key cho cùng ý định trong thời hạn hợp đồng; khi hết hạn phải đối chiếu job trước khi xác nhận tạo mới |
| “Chỉ thêm trường” nên không cần xem client | Bỏ qua enum đóng, bộ giải mã và ngữ nghĩa; client cũ có thể lỗi hoặc đọc thiếu kết quả | Lập bảng ảnh hưởng mã nguồn, truyền nhận và hành vi; kiểm chứng client đại diện, công bố quy tắc giá trị chưa biết và kế hoạch chuyển đổi |
| SDK retry mọi lỗi không giới hạn | Che nguyên nhân thật, làm tăng tải lúc dịch vụ yếu; lỗi quyền không tự hết nhờ retry | Phân loại lỗi đầu vào/quyền, tạm thời và kết quả chưa rõ; đặt giới hạn lần thử, tổng thời gian và cách tra cứu theo hợp đồng |
| Ngừng API cũ vì “đã gửi thông báo” | Thông điệp có thể chưa đến người vận hành; tích hợp còn phụ thuộc bị gián đoạn | Có chủ sở hữu chuyển đổi, danh sách tổ chức còn dùng, tiêu chí hoàn thành và kênh hỗ trợ; xác minh thay đổi hoạt động trước khi kết thúc |

## Bài thực hành

Bốn bài dưới đây là **bốn ca độc lập**, không cộng số liệu với nhau hoặc với các ví dụ trước. Làm theo thứ tự từ đọc chỉ số, xử lý biên, quyết định chất lượng đến tổng hợp đề xuất sản phẩm.

### Bài 1 — Định nghĩa kích hoạt có giá trị

Một cohort gồm 50 tổ chức mới đã đủ 7 ngày theo dõi: 35 tổ chức nhận được phản hồi tạo job hợp lệ, 20 tổ chức tự tải được báo cáo mẫu đúng định dạng và đủ dòng; cả 20 đều nằm trong nhóm 35. Đầu ra cần nộp: tính hai tỷ lệ trên toàn cohort và tỷ lệ hoàn thành trong nhóm đã tạo job; chọn một chỉ số kích hoạt, nêu một điều dữ liệu này chưa chứng minh.

### Bài 2 — Xử lý kết quả không rõ và key hết hạn

API giả định quy định key theo tổ chức và thao tác, lưu 24 giờ từ lần tiếp nhận; cùng key khác nội dung trả xung đột; metadata job lưu 7 ngày. Tổ chức A gửi bộ lọc X rồi mất phản hồi. Có ba tình huống độc lập: gửi lại X sau 20 phút; đổi sang bộ lọc Y sau 20 phút; quay lại X sau 30 giờ mà chưa biết job đầu tồn tại hay chưa. Đầu ra cần nộp: bảng ba hàng ghi hành động client, kỳ vọng dịch vụ và điều không được mặc định trong từng tình huống.

### Bài 3 — Đặt chất lượng trước mở rộng

Trong một cửa sổ đã kết thúc có 200.000 job đủ điều kiện, SLO là ít nhất 99,5% job hoàn thành đúng kết quả trong thời hạn đã thống nhất. Có 1.200 job không đạt; số job và loại trừ đã được xác minh. Đội định mở thêm 20 tổ chức tuần tới, nhưng chính sách đã thống nhất là tạm dừng mở rộng khi vượt ngân sách lỗi và chỉ xem xét lại sau khi nguyên nhân được xử lý, chỉ báo phục hồi đạt SLO trong một cửa sổ 7 ngày mới. Đầu ra cần nộp: tỷ lệ thực tế, ngân sách không đạt, mức vượt, quyết định mở rộng và người chịu trách nhiệm xác nhận điều kiện xem lại. Không chuyển số job lỗi thành phút downtime.

### Bài 4 — Đề xuất ưu tiên và kế hoạch kiểm chứng

Bạn là PM của API tạo báo cáo. Nhóm mục tiêu ban đầu là các đội ứng dụng quản lý công việc nhỏ. Tất cả dữ liệu sau là giả định cho bài tập, độc lập với cohort ở mục 10.

Trong một đợt thử kéo dài đủ 14 ngày với **40 tổ chức mới**:

- 32 tổ chức gọi được yêu cầu tạo báo cáo.
- 18 tổ chức đi đến bước tải được báo cáo mẫu đúng định dạng; 18 tổ chức này nằm trong nhóm 32 ở trên.
- Trong 8 phiên quan sát được chọn theo khả năng tham gia, 5 phiên có người dùng hiểu `202 Accepted` là báo cáo đã xong.
- Có 12 yêu cầu hỗ trợ: 6 liên quan trạng thái, 4 liên quan xác thực và 2 liên quan định dạng. Đây là số yêu cầu hỗ trợ, không phải 12 tổ chức khác nhau.
- Đội có nguồn lực cho một hạng mục trong đợt tới: viết quickstart theo luồng hoàn chỉnh, thêm SDK ngôn ngữ thứ ba, hoặc thêm một kiểu báo cáo chưa được kiểm chứng nhu cầu.

Hãy tạo một đề xuất ngắn gồm:

1. Phát biểu vấn đề, phân khúc và giả thuyết nguyên nhân. Phân biệt điều đã biết với điều cần kiểm chứng.
2. Lựa chọn hạng mục tiếp theo và giải thích vì sao chưa chọn hai hạng mục còn lại.
3. Một mốc kích hoạt hữu ích, công thức chỉ số và hai chỉ số bảo vệ.
4. Ba điều khoản hợp đồng cần rõ cho timeout, trạng thái và thử lại.
5. Một kế hoạch kiểm chứng với nhóm mới, có điều kiện để quyết định tiếp tục hoặc sửa hướng.

Dừng ở đây để tự làm trước khi mở phần đối chiếu.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

### Bài 1 — Chọn đúng sự kiện và mẫu số

Tỷ lệ nhận phản hồi tạo job hợp lệ là `35 / 50 = 70%`; tỷ lệ tự hoàn thành đầu ra là `20 / 50 = 40%`; trong nhóm đã tạo job, tỷ lệ hoàn thành là `20 / 35 ≈ 57,14%`. Chọn `20 / 50` làm chỉ số kích hoạt của cohort này vì nó phản ánh công việc hữu ích trong cùng cửa sổ 7 ngày, không chỉ bước giao tiếp ban đầu. Dữ liệu chưa chứng minh nguyên nhân khiến 30 tổ chức còn lại chưa hoàn thành hoặc chứng minh việc đưa vào production; cần quan sát và theo dõi mốc production riêng.

### Bài 2 — Không biến điều chưa biết thành yêu cầu mới

| Tình huống | Hành động client và kỳ vọng hợp đồng | Điều không được mặc định và lý do |
|---|---|---|
| Gửi X sau 20 phút | Gửi lại cùng key, cùng phạm vi; nếu lần đầu đã được tiếp nhận thì quay về cùng job. Nếu lần đầu chưa được nhận thì đây là lần tiếp nhận hợp lệ đầu tiên | Không tạo key mới, vì mất phản hồi không chứng minh chưa tạo job |
| Đổi Y sau 20 phút | Nếu key đã gắn với X, kỳ vọng xung đột. Xác minh ý định cũ; chỉ dùng key mới khi người dùng thực sự quyết định tạo một báo cáo khác | Không dùng key cũ để cập nhật ngầm job, vì hợp đồng gắn key với nội dung và ý định cụ thể |
| Quay lại X sau 30 giờ | Key đã ngoài thời hạn bảo đảm; đối chiếu metadata job còn trong 7 ngày và dấu vết của ứng dụng, chuyển người vận hành nếu chưa xác định được. Chỉ tạo lại sau khi đã quyết định rõ | Không coi cùng key sau hết hạn là an toàn như trong 24 giờ; máy chủ có thể coi là ý định mới |

Nếu lần đầu hoàn toàn chưa được tiếp nhận, máy chủ không có ánh xạ key để phát hiện xung đột với X. Vì vậy, client phải quản lý ý định của mình, không dựa vào lỗi xung đột như bằng chứng duy nhất rằng lần đầu đã chạy.

### Bài 3 — Ngân sách lỗi phải dẫn đến hành động

Số job đạt là `200.000 − 1.200 = 198.800`; tỷ lệ thực tế là `198.800 / 200.000 = 99,4%`. Ngân sách không đạt bằng `200.000 × (1 − 0,995) = 1.000 job`, nên đã vượt **200 job**. Theo chính sách trong đề, tạm dừng mở thêm 20 tổ chức, ưu tiên khắc phục và thông báo nội bộ cho bên phụ trách ra mắt. API owner cùng SRE xác nhận nguyên nhân đã xử lý và chỉ báo đạt SLO trong cửa sổ 7 ngày mới; PM căn cứ bằng chứng đó để xem lại mở rộng. Đây là quyết định chất lượng theo chính sách giả định, không phải mặc định vi phạm SLA hoặc quyền được làm lỗi thêm; số job không xác định được số phút gián đoạn.

### Bài 4 — Đối chiếu đề xuất tổng hợp

**Vấn đề:** nhiều tổ chức bắt đầu gọi được API nhưng chưa hoàn tất công việc mẫu. Tỷ lệ gọi được yêu cầu là `32 / 40 = 80%`; tỷ lệ tải được báo cáo mẫu là `18 / 40 = 45%`. Trong nhóm gọi được, tỷ lệ đi đến đầu ra là `18 / 32 = 56,25%`. Chênh lệch mô tả trở ngại cần điều tra, chưa chứng minh mọi trường hợp đều do trạng thái.

**Giả thuyết:** cách hướng dẫn hiện tại khiến một phần người mới nhầm “đã nhận” với “đã hoàn tất”. Năm trong tám phiên là tín hiệu đáng chú ý nhưng mẫu được chọn không đại diện; không được nói 62,5% toàn bộ khách hàng mắc lỗi này. Sáu phiếu hỗ trợ về trạng thái cũng không đồng nghĩa sáu khách hàng duy nhất.

**Ưu tiên:** quickstart theo luồng hoàn chỉnh có liên hệ trực tiếp nhất với trở ngại quan sát được và có thể kiểm chứng bằng một thay đổi tương đối nhỏ. Chưa có bằng chứng rằng SDK thứ ba hay kiểu báo cáo mới là nguyên nhân khiến nhóm hiện tại không hoàn thành. Nếu thử lại vẫn vướng, cần xem lại hợp đồng trạng thái hoặc quyền chứ không chỉ viết thêm tài liệu.

**Kích hoạt:** tổ chức mới tự tạo, theo dõi đến trạng thái kết thúc và tải được báo cáo mẫu đúng định dạng trong 7 ngày từ mốc tạo sandbox. Chỉ số là số tổ chức đạt mốc chia số tổ chức mới đủ 7 ngày theo dõi. Hai chỉ số bảo vệ có thể là tỷ lệ cần hỗ trợ trực tiếp và tỷ lệ hiểu sai trạng thái khi kiểm tra ngắn. Không giảm hỗ trợ bằng cách giấu kênh liên hệ.

**Hợp đồng:** mô tả `202` chỉ xác nhận tiếp nhận; có cách tra cứu trạng thái cuối và lỗi; sau timeout có hướng dẫn tra cứu hoặc retry cùng ý định với cơ chế chống tạo trùng đã xác định. Phải nêu phạm vi và thời hạn của cơ chế, không chỉ viết “retry an toàn”.

**Kiểm chứng:** quan sát nhóm tổ chức mới dùng tài liệu đã sửa, ghi cả thành công, bỏ dở và thời gian chờ. Giữ điều kiện dữ liệu mẫu và quyền tương đương để so sánh. Trước khi chạy, thống nhất mức cải thiện đáng theo đuổi và giới hạn không được xấu đi phù hợp với dữ liệu nền, nguồn lực và quy mô mẫu. Nếu cải thiện chỉ xuất hiện khi người hướng dẫn can thiệp, chưa thể kết luận tự phục vụ đã tốt hơn.

Một đáp án tốt không nhất thiết có cùng giải pháp. Nó phải nối được quyết định với bằng chứng, nhận ra giới hạn của dữ liệu và có cách học tiếp mà không phá hợp đồng đang dùng.

</details>

## Câu hỏi tự kiểm tra

1. Một API gateway đã có cấp quyền và giới hạn tốc độ có đủ chứng minh doanh nghiệp sở hữu một nền tảng hữu ích không? Vì sao?
2. Vì sao thêm SDK chưa chắc giải quyết được việc nhà phát triển mất nhiều ngày để tích hợp, dù họ yêu cầu SDK?
3. SLI, SLO và SLA khác nhau thế nào? Vượt SLO có tự động đồng nghĩa vi phạm một SLA không?
4. Trường `duration` vẫn là số nguyên nhưng đổi từ giây sang mili giây: vì sao đó có thể là thay đổi phá tương thích?
5. Rate limit, quota và giới hạn đồng thời khác nhau ở điểm nào? Vì sao chỉ có một giới hạn request mỗi phút chưa chắc bảo vệ hàng đợi?
6. Nếu mọi đội nội bộ bắt buộc dùng nền tảng, cần bằng chứng gì ngoài số đội sử dụng để đánh giá giá trị?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. **Chưa đủ.** Gateway là công cụ hỗ trợ vận hành giao diện; giá trị nền tảng còn phụ thuộc các đội có hoàn thành được công việc, tích hợp và duy trì với tổng công sức hợp lý hay không. Cần bằng chứng đầu ra và trải nghiệm, không chỉ danh sách khả năng của gateway.
2. **Yêu cầu SDK có thể là cách người dùng diễn đạt một trở ngại khác.** Thiếu ví dụ quyền, mô hình trạng thái khó hiểu hoặc tài liệu cũ vẫn gây kẹt dù có thư viện. Quan sát lần tích hợp giúp phân biệt nhu cầu thư viện thật với vấn đề cần sửa ở hợp đồng hoặc hướng dẫn.
3. **SLI là chỉ báo, SLO là mục tiêu của chỉ báo, SLA là thỏa thuận có điều kiện và hệ quả.** Không thể suy ra vi phạm SLA chỉ từ vượt SLO nếu chưa đối chiếu phạm vi, cách tính và điều khoản thỏa thuận. Dù không có SLA, vượt SLO vẫn phải kích hoạt hành động chất lượng đã thống nhất.
4. **Kiểu dữ liệu không thay đổi nhưng ý nghĩa thay đổi.** Client cũ có thể tiếp tục đọc được số mà tính sai thời gian gấp 1.000 lần; đây là phá tương thích ngữ nghĩa. Cần cách biểu diễn mới hoặc kế hoạch phiên bản/chuyển đổi rõ, không âm thầm đổi đơn vị.
5. **Rate limit giới hạn nhịp yêu cầu theo thời gian; quota giới hạn tổng mức sử dụng theo kỳ hoặc gói; đồng thời giới hạn số việc đang xử lý.** Một request có thể tạo job dài, nên request đến chậm vẫn tích lũy rất nhiều việc chưa xong. Phải chọn các giới hạn theo tải và công việc thực tế, kèm hành vi khi vượt ngưỡng.
6. **Cần kết quả và công sức thực tế:** thời gian đưa công việc vào vận hành, mức hỗ trợ, độ tin cậy, tổng chi phí và lý do các đội đi vòng. Sử dụng bắt buộc phản ánh sự tuân thủ, chưa chứng minh tiết kiệm hay hài lòng; so sánh cần tính cả chi phí chuyển đổi và công việc cũ chưa loại bỏ.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ phân khúc, công việc cần hoàn thành và phương án hiện tại của đội tiêu thụ, không chỉ tên persona “developer”.
- [ ] Quickstart đưa người mới tới đầu ra hữu ích có thể đối chiếu; thử với người ngoài đội xây và ghi mức hỗ trợ.
- [ ] Hợp đồng phân biệt tiếp nhận, xử lý, thành công, thất bại và hết hiệu lực; mỗi trạng thái có bước tiếp theo.
- [ ] Chính sách retry nêu lỗi nào được thử lại, giới hạn chờ/thời gian, phạm vi và thời hạn chống tạo trùng; có trường hợp mất phản hồi và key hết hạn.
- [ ] Quyền theo tổ chức/tài nguyên được kiểm tra cả lúc tải; tình huống token bị thu hồi và sai tổ chức không trả dữ liệu ngoài quyền.
- [ ] Có giới hạn đầu vào, tốc độ, quota hoặc đồng thời phù hợp; hành vi vượt ngưỡng và cách khôi phục được mô tả.
- [ ] SLI/SLO nêu điểm đo, mẫu số, cửa sổ, loại trừ và người hành động khi vượt ngân sách lỗi; đo cả kết quả job chứ không chỉ HTTP.
- [ ] Chỉ số kích hoạt và duy trì có định nghĩa cohort, cửa sổ đủ trưởng thành; không nhầm request, phiếu hỗ trợ và số tổ chức.
- [ ] Thay đổi hợp đồng đã được rà tác động mã nguồn, truyền nhận và ngữ nghĩa; có chủ sở hữu, hướng dẫn chuyển đổi và kiểm tra client đại diện.
- [ ] Trước mở rộng, đã chốt ngưỡng học tiếp, điều kiện dừng, đầu mối hỗ trợ và phương án giảm thay đổi; telemetry không lưu token hoặc nội dung báo cáo không cần thiết.

## Kết luận

Quản trị nền tảng và API là quản trị khả năng để người khác xây dựng thành công. Bắt đầu từ công việc và phân khúc cụ thể; đi hết hành trình từ đánh giá đến vận hành; coi hợp đồng, tài liệu, độ tin cậy và nâng cấp là một phần của sản phẩm.

Đừng tối ưu số endpoint, API key hay request riêng lẻ. Hãy kiểm chứng rằng các đội phù hợp hoàn thành được công việc hữu ích, duy trì tích hợp với công sức hợp lý và có thể tin vào lời hứa của nền tảng khi sản phẩm tiếp tục thay đổi.

## Tài liệu tham khảo

- [OpenAPI Initiative — OpenAPI Specification](https://spec.openapis.org/oas/latest.html): tra cấu trúc mô tả giao diện HTTP, tham số, phản hồi và mô hình dữ liệu. Dùng cùng kiểm chứng hành vi thực; đặc tả không thay thế thử nghiệm trải nghiệm.
- [Google — AIP-180: Backwards compatibility](https://google.aip.dev/180): tra tương thích mã nguồn, truyền nhận và ngữ nghĩa, cùng rủi ro khi thêm trường bắt buộc, enum hoặc phân trang.
- [Google — AIP-193: Errors](https://google.aip.dev/193): tham khảo lỗi có cấu trúc và thông tin giúp nhà phát triển khắc phục; quy định cụ thể của AIP không mặc nhiên bắt buộc cho mọi API.
- [Google SRE Workbook — Implementing SLOs](https://sre.google/workbook/implementing-slos/): tra cách chọn chỉ báo, thống nhất mục tiêu và dùng ngân sách lỗi để quyết định công việc độ tin cậy.
- [Stripe API — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): xem một hợp đồng thực về key, yêu cầu gửi lại và giới hạn cơ chế. Không suy rộng chính sách của Stripe sang API giả định trong bài hoặc sang mọi API khác.
