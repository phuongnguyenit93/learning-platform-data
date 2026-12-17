# Xác định người dùng, đầu vào đầu ra và cách phân phối ứng dụng

> **Trọng tâm bài học:** Xác định công việc của từng nhóm người dùng, hợp đồng đầu vào/đầu ra và cách đưa ứng dụng Python đến môi trường sử dụng thật. **Nguyên tắc cốt lõi:** Chốt hành vi có thể kiểm thử, cả khi thành công lẫn thất bại, trước khi chọn framework hoặc hình thức đóng gói.

## Mục tiêu học tập

- Phân biệt người chạy ứng dụng, người nhận kết quả, người tích hợp và người vận hành trong một tình huống cụ thể.
- Viết hợp đồng đầu vào với kiểu dữ liệu, miền giá trị, giới hạn và cách xử lý dữ liệu sai.
- Đặc tả đầu ra, kênh thông báo lỗi và tác động phụ bằng các tiêu chí quan sát được.
- So sánh giao diện với vật phẩm phân phối và chọn phương án theo kỹ năng, mạng, quyền cài đặt và chính sách dữ liệu.
- Chuyển yêu cầu mơ hồ thành phạm vi, tiêu chí nghiệm thu và danh sách giả định cần xác nhận.

Một ứng dụng Python không bắt đầu từ việc chọn thư viện. Nó bắt đầu từ câu trả lời cho ba câu hỏi: **ai cần hoàn thành việc gì, ứng dụng nhận và trả dữ liệu theo hợp đồng nào, và người dùng nhận được khả năng sử dụng ứng dụng bằng cách nào?**

Cùng một phép xử lý có thể trở thành lệnh trong terminal, thư viện được chương trình khác gọi, công cụ chạy theo lịch hoặc dịch vụ web. Mã tính toán có thể giống nhau nhưng yêu cầu cài đặt, xác thực, báo lỗi, vận hành và hỗ trợ sẽ khác nhau. Xác định những khác biệt này trước giúp tránh tạo ra một chương trình chạy được trên máy tác giả nhưng không dùng được trong môi trường thật.

Bài học này hướng dẫn lập một đặc tả đủ cụ thể để bắt đầu xây dựng và kiểm thử ứng dụng Python, từ công cụ dòng lệnh đến dịch vụ web. Trọng tâm là ranh giới sản phẩm và hợp đồng dữ liệu; chưa phải chọn framework, máy chủ WSGI/ASGI hay thiết kế toàn bộ cơ sở dữ liệu.

## 1. Xác định người dùng bằng công việc, không chỉ bằng chức danh

### Người sử dụng không phải lúc nào cũng là người cài đặt

Cần phân biệt các vai trò sau:

- **Người sử dụng trực tiếp:** nhập dữ liệu, gọi lệnh, thao tác giao diện hoặc đọc kết quả.
- **Người hưởng lợi:** dùng báo cáo hoặc quyết định dựa trên kết quả, dù không chạy ứng dụng.
- **Người tích hợp:** gọi thư viện hoặc API từ hệ thống khác.
- **Người triển khai và vận hành:** cài đặt, cấu hình, theo dõi và khôi phục ứng dụng.
- **Người quản lý dữ liệu:** có quyền quyết định dữ liệu nào được đọc, lưu hoặc chia sẻ.

Một vai trò có thể do cùng một người đảm nhiệm ở ứng dụng nhỏ. Tuy nhiên, không nên mặc định rằng người biết mở báo cáo cũng biết tạo môi trường Python, cài phụ thuộc hoặc đọc traceback.

Một hồ sơ người dùng hữu ích nên ghi **bối cảnh công việc có thể kiểm chứng**, không cần bịa tên tuổi hay tiểu sử:

| Khía cạnh | Câu hỏi cần trả lời | Tác động tới ứng dụng |
|---|---|---|
| Công việc | Người này đang muốn hoàn thành điều gì? | Chọn chức năng cốt lõi và kết quả cần giao |
| Tần suất | Chạy một lần, hằng ngày hay liên tục? | Cân nhắc thao tác tay, lịch chạy hoặc dịch vụ thường trực |
| Kỹ năng | Có dùng terminal, Python hoặc API không? | Chọn giao diện và cách cài đặt phù hợp |
| Thiết bị | Máy cá nhân, máy dùng chung hay máy chủ? | Xác định hệ điều hành, quyền ghi và nơi lưu dữ liệu |
| Kết nối | Có mạng ổn định không, có cần làm việc ngoại tuyến không? | Cân nhắc xử lý cục bộ hay dịch vụ tập trung |
| Dữ liệu | Dữ liệu thuộc ai, có nhạy cảm không? | Xác định quyền truy cập, lưu trữ và nhật ký |
| Hỗ trợ | Ai xử lý khi ứng dụng không chạy? | Chuẩn bị hướng dẫn, chẩn đoán và cập nhật |

### Viết công việc dưới dạng một tình huống

Có thể dùng khuôn sau:

> Khi **[bối cảnh]**, **[nhóm người dùng]** cần **[hành động]** để **[kết quả có ích]**, trong điều kiện **[ràng buộc]**.

Ví dụ xuyên suốt bài học:

> Cuối ngày, nhân viên vận hành cần tổng hợp các dòng bán hàng từ một tệp CSV thành báo cáo doanh thu theo sản phẩm để đối chiếu số liệu. Công cụ chạy trên máy nội bộ, không gửi tệp bán hàng lên dịch vụ bên ngoài. Bản đầu tiên do một nhân viên kỹ thuật chạy hộ.

Mô tả này đã gợi ý nhiều quyết định:

- Tệp là đầu vào phù hợp hơn nhập từng giao dịch trên giao diện.
- Không cần dịch vụ web chỉ để chạy một tác vụ nội bộ mỗi ngày.
- Việc người kỹ thuật chạy hộ cho phép bắt đầu bằng CLI, nhưng không có nghĩa mọi nhân viên đều dùng được CLI.
- Ràng buộc không gửi dữ liệu ra ngoài loại bỏ những cách phân phối hoặc xử lý làm trái điều kiện đó.

### Phân biệt nhu cầu với giải pháp người dùng đề xuất

“Cần một API” có thể là giải pháp, còn nhu cầu thật là “hệ thống kế toán cần nhận kết quả tự động”. Hãy tìm hiểu hệ thống đó nhận tệp theo lịch, gọi HTTP hay có thể chạy lệnh. Ngược lại, nếu hệ thống tích hợp bắt buộc gọi HTTP, đó là một ràng buộc có thật cần ghi lại, không nên thay bằng CLI vì dễ viết hơn.

Chuyển lời mô tả mơ hồ thành câu hỏi quan sát được:

- “Dễ dùng” → Người mới cần làm được thao tác nào mà không nhờ tác giả hỗ trợ?
- “Nhanh” → Với kích thước dữ liệu và môi trường nào, cần hoàn tất trong bao lâu?
- “An toàn” → Ai được đọc dữ liệu, hành động nào cần quyền, dữ liệu được giữ trong bao lâu?
- “Tự động” → Ai hoặc sự kiện nào kích hoạt, và ai nhận thông báo nếu thất bại?

## 2. Khoanh phạm vi bằng luồng công việc và tiêu chí hoàn thành

### Mô tả một luồng chính trước

Luồng chính của công cụ tổng hợp có thể là:

```mermaid
flowchart TD
    A["Người chạy chọn tệp"] --> B["Kiểm tra quyền đọc và cấu trúc CSV"]
    B --> C{"Tệp và mọi dòng hợp lệ?"}
    C -->|Không| D["Báo lỗi qua stderr và mã thoát khác 0"]
    D --> E["Sửa đầu vào rồi chạy lại"]
    E --> A
    C -->|Có| F["Tính tổng theo sản phẩm"]
    F --> G["Tạo một tài liệu JSON trên stdout"]
    G --> H["Người chạy kiểm tra mã thoát"]
    H --> I["Chuyển kết quả cho người đối chiếu"]
```

Với mỗi bước, ghi ít nhất một tình huống thất bại. Chẳng hạn: không tìm thấy tệp, không có quyền đọc, sai tên cột, số lượng không hợp lệ, không thể ghi kết quả. Đây là những phần của sản phẩm, không phải việc để dành sau khi “viết xong chức năng”.

### Tách điều phải làm và điều chưa làm

Một phạm vi ban đầu đủ hẹp cho ví dụ:

**Có trong bản đầu tiên:**

- Nhận một tệp bán hàng CSV theo đúng định dạng công bố.
- Kiểm tra toàn bộ tệp trước khi công bố kết quả thành công.
- Cộng doanh thu theo mã sản phẩm và xuất JSON.
- Báo lỗi đủ rõ để xác định dòng dữ liệu cần sửa.
- Cho biết phiên bản ứng dụng và cách xem trợ giúp.

**Chưa có trong bản đầu tiên:**

- Sửa dữ liệu gốc hoặc cập nhật cơ sở dữ liệu bán hàng.
- Quản lý tài khoản, giao diện web hoặc đồng bộ nhiều chi nhánh.
- Quy đổi tiền tệ, tính thuế, xử lý hoàn hàng hay chiết khấu.
- Tự suy đoán dấu phân cách, tên cột hoặc đơn vị tiền từ tệp bất kỳ.

Một mục ngoài phạm vi không đồng nghĩa “không bao giờ làm”. Nó giúp tránh biến một công cụ tổng hợp thành hệ thống nghiệp vụ lớn mà chưa được yêu cầu.

### Định nghĩa hoàn thành theo hành vi

Tránh tiêu chí như “đã dùng thư viện CSV” hoặc “đã tạo API”, vì đó là lựa chọn triển khai. Tiêu chí nghiệm thu nên quan sát được từ bên ngoài:

> Với tệp có hai dòng hợp lệ của cùng một sản phẩm, kết quả chứa đúng một mục cho sản phẩm đó, số lượng bằng tổng hai dòng và doanh thu bằng tổng của từng phép nhân số lượng với đơn giá.

> Khi một dòng có số lượng không hợp lệ, ứng dụng báo thất bại, chỉ ra dòng đó và không công bố một báo cáo như thể đã xử lý thành công toàn bộ tệp.

Nếu có yêu cầu hiệu năng, gắn nó với một phép đo cụ thể. Ví dụ “xử lý 10.000 dòng trong tối đa 5 giây” vẫn còn thiếu cấu hình máy và cách đo. Các con số chỉ nên trở thành cam kết sau khi người liên quan đồng ý và có dữ liệu đo trên môi trường đại diện. Trong giai đoạn định hướng, có thể ghi rõ “mục tiêu cần xác minh”, thay vì biến ước lượng thành sự thật.

## 3. Đặc tả đầu vào như một hợp đồng

### Đầu vào rộng hơn ô nhập liệu

Ứng dụng có thể nhận dữ liệu từ nhiều nơi:

| Nguồn | Ví dụ | Điều cần chốt |
|---|---|---|
| Đối số dòng lệnh | Đường dẫn tệp, khoảng thời gian | Bắt buộc hay tùy chọn, giá trị mặc định, quy tắc trích dẫn đường dẫn |
| Tệp | CSV, JSON, ảnh, tài liệu | Mã hóa, cấu trúc, kích thước, quyền đọc |
| Giao diện người dùng | Biểu mẫu, tệp tải lên | Kiểu dữ liệu, phản hồi khi sai, giới hạn tải lên |
| HTTP API | JSON trong yêu cầu | Schema, xác thực, kích thước, thời gian chờ |
| Cơ sở dữ liệu | Các bản ghi cần xử lý | Phạm vi truy vấn, quyền đọc/ghi, tính nhất quán |
| Hàng đợi hoặc lịch chạy | Thông điệp, thời điểm kích hoạt | Định dạng sự kiện, xử lý trùng lặp, thử lại |
| Cấu hình | Múi giờ, địa chỉ dịch vụ | Thứ tự ưu tiên và cách xác minh |

Phân biệt **dữ liệu nghiệp vụ**, **cấu hình** và **bí mật**. Ví dụ tệp bán hàng là dữ liệu; giới hạn số dòng là cấu hình; thông tin đăng nhập cơ sở dữ liệu là bí mật. Không đưa mật khẩu thật vào ví dụ lệnh, mã nguồn hay tệp mẫu được phát hành.

### Một trường dữ liệu cần nhiều hơn tên và kiểu

Đối với mỗi trường, hãy xác định:

1. Tên và ý nghĩa nghiệp vụ.
2. Kiểu biểu diễn khi truyền vào.
3. Bắt buộc hay được phép thiếu.
4. Miền giá trị hợp lệ và đơn vị.
5. Quy tắc với chuỗi rỗng, `null`, số 0 và khoảng trắng.
6. Việc chuẩn hóa nào được phép.
7. Cách báo lỗi nếu không đáp ứng.

Ví dụ hợp đồng đầu vào của công cụ bán hàng:

| Trường | Biểu diễn trong CSV | Quy tắc của ví dụ |
|---|---|---|
| `product_id` | Chuỗi | Bắt buộc, từ 1 đến 40 ký tự ASCII chữ, số, `_` hoặc `-`; phân biệt hoa thường |
| `quantity` | Chuỗi từ 1 đến 7 chữ số ASCII | Số nguyên dương từ 1 đến 1.000.000, không nhận số thập phân hay dấu phân cách hàng nghìn |
| `unit_price_vnd` | Chuỗi từ 1 đến 10 chữ số ASCII | Số nguyên không âm từ 0 đến 1.000.000.000; đơn vị VND |

Đây là quy tắc riêng của ví dụ học tập, không phải quy tắc chung cho mọi hệ thống bán hàng. Giới hạn nghiệp vụ thực tế cần được xác nhận với người quản lý dữ liệu.

Các quy tắc cho toàn tệp cũng phải rõ:

- CSV dùng UTF-8, dấu phẩy ngăn cột; công cụ chấp nhận dấu BOM UTF-8 ở đầu tệp.
- Dòng tiêu đề có đúng ba cột trên theo thứ tự đã công bố; không nhận cột thiếu hoặc cột thừa.
- Có ít nhất một dòng dữ liệu và tối đa 10.000 dòng dữ liệu.
- Không nhận dòng trống và không tự loại bỏ khoảng trắng trong giá trị.
- Mỗi dòng là một dòng bán hàng; các dòng có cùng mã sản phẩm được cộng dồn, không coi là bản ghi trùng cần loại bỏ.
- Toàn bộ tệp cùng dùng VND; không quy đổi tiền tệ.
- Nếu có dòng không hợp lệ, từ chối toàn bộ lần chạy.

Lựa chọn từ chối toàn bộ giúp tránh báo cáo bị thiếu mà người đọc không biết. Một hệ thống khác có thể chấp nhận một phần, nhưng khi đó cần trả riêng số dòng nhận, số dòng loại, lý do và cách nhận biết báo cáo chưa đầy đủ.

### Không nhầm kiểm tra cú pháp với kiểm tra nghiệp vụ

- **Cú pháp:** Tệp có đọc được theo CSV không? JSON có hợp lệ không? Giá trị có chuyển được sang số nguyên không?
- **Nghiệp vụ:** Số lượng có được âm không? Mã sản phẩm có tồn tại không? Ngày kết thúc có trước ngày bắt đầu không?
- **Quyền hạn:** Người gọi có quyền xem hoặc sửa các bản ghi đó không?
- **Giới hạn vận hành:** Kích thước tệp hoặc số yêu cầu có vượt sức xử lý dự kiến không?

Một chuỗi chuyển được bằng `int()` chưa chắc đáp ứng hợp đồng nghiệp vụ. Tương tự, tệp có tên kết thúc bằng `.csv` không bảo đảm nội dung hợp lệ hay an toàn.

Nếu có thông tin thời gian, phải chốt đó là ngày lịch hay thời điểm; thời điểm thuộc múi giờ nào; khoảng truy vấn có bao gồm hai đầu không. Nếu có tiền, chốt đơn vị và cách làm tròn. Trong ví dụ này, giá là số nguyên VND nên có thể dùng số nguyên; với đơn vị có phần lẻ, nên có quy tắc biểu diễn và làm tròn tường minh thay vì mặc định dùng số thực nhị phân.

### Minh họa kiểm tra ở ranh giới Python

Đoạn mã sau chỉ minh họa việc chuyển một giá trị văn bản thành số lượng theo hợp đồng, không phải toàn bộ chương trình đọc CSV:

```python
import re


class InputError(ValueError):
    """Dữ liệu bên ngoài không đáp ứng hợp đồng."""


def parse_quantity(raw: str, *, line_number: int) -> int:
    # Chặn độ dài trước khi chuyển số; không tự sửa khoảng trắng hay dấu phẩy.
    if not 1 <= len(raw) <= 7 or re.fullmatch(r"[0-9]+", raw) is None:
        raise InputError(
            f"Dòng {line_number}: quantity phải là chuỗi chữ số ASCII."
        )

    value = int(raw)
    if not 1 <= value <= 1_000_000:
        raise InputError(
            f"Dòng {line_number}: quantity phải từ 1 đến 1000000."
        )
    return value
```

Sau bước chuyển đổi, phần tính toán nhận số nguyên đã hợp lệ, không cần biết giá trị đến từ CSV, HTTP hay dòng lệnh. Thiết kế ranh giới này giúp giữ một lõi nghiệp vụ chung nếu sau này bổ sung API hoặc tác vụ nền.

## 4. Đặc tả đầu ra cho đúng người hoặc hệ thống nhận

### Kết quả nghiệp vụ khác nhật ký vận hành

Ứng dụng có thể tạo ra đồng thời:

- **Kết quả nghiệp vụ:** báo cáo, tệp đã chuyển đổi, phản hồi API hoặc bản ghi mới.
- **Thông báo cho người sử dụng:** hoàn tất, lỗi cần sửa, cảnh báo.
- **Dữ liệu vận hành:** thời gian xử lý, mã yêu cầu, số lần thử lại.

Không trộn cả ba vào cùng một định dạng nếu đầu ra được chương trình khác đọc. Một dòng “Đã xử lý xong!” chen trước JSON sẽ làm hỏng hợp đồng của người tích hợp đang mong đợi đúng một tài liệu JSON.

Với CLI, một quy ước hữu ích là:

- `stdout` chứa kết quả có cấu trúc khi thành công.
- `stderr` chứa thông báo chẩn đoán hoặc lỗi.
- Mã thoát cho biết thành công hay thất bại.

Không chỉ định ý nghĩa dựa vào màu sắc: chương trình có thể chạy không có terminal hoặc được gọi trong quy trình tự động.

### Ví dụ hợp đồng JSON đầu ra

Tệp đầu vào:

```csv
product_id,quantity,unit_price_vnd
SP01,2,120000
SP01,1,120000
SP02,3,50000
```

Kết quả mong đợi:

```json
{
  "schema_version": 1,
  "currency": "VND",
  "row_count": 3,
  "items": [
    {
      "product_id": "SP01",
      "quantity": 3,
      "revenue_vnd": 360000
    },
    {
      "product_id": "SP02",
      "quantity": 3,
      "revenue_vnd": 150000
    }
  ],
  "total_revenue_vnd": 510000
}
```

Cần mô tả cả những điểm không nhìn thấy chỉ bằng mẫu:

- `row_count` đếm dòng dữ liệu đã nhận, không đếm dòng tiêu đề hay số sản phẩm.
- `items` được sắp tăng dần theo `product_id` để kết quả ổn định giữa các lần chạy.
- `quantity` là tổng số lượng của sản phẩm.
- `revenue_vnd` là tổng `quantity × unit_price_vnd` của **từng dòng**, không lấy đơn giá của một dòng rồi nhân toàn bộ số lượng nếu giá khác nhau.
- `total_revenue_vnd` bằng tổng doanh thu các mục.
- Các giá trị số trong mẫu là số nguyên. Định dạng có dấu phân cách hàng nghìn, nếu cần cho người xem, thuộc lớp trình bày khác.
- Không thêm ngày giờ hiện tại vào kết quả chỉ để trang trí; trường biến động đó làm việc đối chiếu hai lần chạy khó hơn. Nếu cần thời điểm tạo báo cáo, hãy đưa nó vào hợp đồng cùng định dạng và múi giờ.

`schema_version` mô tả cấu trúc dữ liệu, không thay thế phiên bản phần mềm. Một bản vá ứng dụng có thể giữ nguyên schema; một thay đổi cấu trúc cần cân nhắc tương thích với nơi nhận.

### Quy định nơi ghi và tác động phụ

Nếu ghi tệp, hãy trả lời trước:

- Ai chọn đường dẫn và ai có quyền đọc tệp đó?
- Có cho ghi đè không? Nếu cho, cần chỉ định rõ bằng tùy chọn nào?
- Nếu hết dung lượng hoặc chương trình dừng giữa chừng, làm sao phân biệt tệp hoàn chỉnh và tệp dở dang?
- Có cần giữ bản cũ hoặc dọn tệp tạm không?
- Người nhận cần tệp JSON, CSV, tài liệu hay giao diện xem trực tiếp?

Có thể thiết kế ghi sang tệp tạm rồi thay thế tệp đích khi hoàn tất; cách làm cụ thể phải phù hợp hệ điều hành và hệ thống tệp. Không coi một lời hứa “ghi nguyên tử” là đúng cho mọi nơi lưu trữ nếu chưa xác minh.

Với thao tác ghi cơ sở dữ liệu hoặc gọi hệ thống khác, cần định nghĩa tác động phụ riêng. “Chạy lại cùng đầu vào” có thể chỉ tạo lại báo cáo, nhưng cũng có thể tạo đơn hàng lần thứ hai nếu thiết kế không ngăn trùng. Không tự áp dụng chiến lược thử lại trước khi hiểu tác động của việc thực hiện nhiều lần.

## 5. Thiết kế cách thất bại và khả năng kiểm tra

Người dùng cần biết **sửa dữ liệu, sửa môi trường hay nhờ người vận hành**. Câu “Có lỗi xảy ra” không cung cấp đủ thông tin.

| Tình huống | Phản hồi phù hợp với ví dụ CLI | Hành động tiếp theo |
|---|---|---|
| Thiếu đối số bắt buộc | Hướng dẫn cú pháp, không chạy xử lý | Sửa lệnh |
| Không tìm thấy tệp | Nêu đường dẫn đã nhận | Chọn lại tệp hoặc đường dẫn |
| Sai tên cột | Nêu cấu trúc mong đợi | Sửa hoặc xuất lại dữ liệu |
| Số lượng sai | Nêu số dòng, tên trường và quy tắc | Sửa dữ liệu nguồn |
| Không có quyền ghi | Nêu nơi không ghi được, không nhận thành công | Chọn nơi ghi khác hoặc điều chỉnh quyền |
| Lỗi không dự kiến | Thông báo ngắn cho người dùng, thông tin kỹ thuật trong kênh chẩn đoán phù hợp | Người vận hành điều tra |

Với ví dụ này có thể công bố quy ước mã thoát:

| Mã | Ý nghĩa trong ứng dụng này |
|---|---|
| `0` | Hoàn tất và có kết quả hợp lệ |
| `2` | Lệnh hoặc dữ liệu đầu vào không hợp lệ |
| `3` | Không thể đọc/ghi tài nguyên cần thiết |
| `1` | Lỗi không dự kiến |

Đây là lựa chọn của ứng dụng, không phải bảng mã bắt buộc cho mọi CLI Python. Cần giữ nhất quán với bộ phân tích lệnh sử dụng trong triển khai và kiểm thử từng nhánh đã công bố.

Thông báo lỗi cũng là đầu ra cần thiết kế:

- Không đưa mật khẩu, khóa truy cập hay toàn bộ tệp nhạy cảm vào lỗi hoặc log.
- Khi nêu giá trị sai, chỉ hiển thị mức cần thiết để người dùng tìm được lỗi.
- Với dịch vụ, cân nhắc mã lỗi ổn định cho chương trình và thông điệp dễ hiểu cho con người.
- Không trả traceback nội bộ như giao diện lỗi bình thường cho người dùng cuối.
- Phân biệt cảnh báo có thể tiếp tục và lỗi làm kết quả không còn đáng tin cậy.

Bộ kiểm thử có thể được phác thảo ngay từ hợp đồng, trước khi có mã hoàn chỉnh:

1. Tệp mẫu hợp lệ cho ra đúng tổng 510.000 VND như ví dụ.
2. Cùng mã sản phẩm nhưng giá khác nhau vẫn cộng doanh thu từng dòng chính xác.
3. `quantity` bằng `0`, `-1`, `1.5` hoặc có khoảng trắng đều bị từ chối theo quy tắc đã chọn.
4. Giá bằng `0` được chấp nhận, giá âm bị từ chối.
5. Tệp chỉ có tiêu đề bị từ chối vì không có dòng dữ liệu.
6. Tệp có một dòng sai không tạo kết quả thành công một phần.
7. Tệp vượt giới hạn số dòng bị từ chối với lý do rõ ràng.
8. Thông báo lỗi không xuất hiện trong luồng JSON kết quả.

## 6. Chọn giao diện và cách phân phối theo môi trường sử dụng

### Phân biệt giao diện với vật phẩm phát hành

**Giao diện** là cách gọi chức năng: dòng lệnh, hàm Python, cửa sổ desktop, trang web, HTTP API hoặc thông điệp hàng đợi.

**Cách phân phối** là cách khả năng đó đến với nơi sử dụng: gói Python, bộ cài, chương trình thực thi đóng gói, image container hoặc dịch vụ được triển khai tập trung.

Ví dụ:

- Một CLI có thể được phân phối dưới dạng gói Python hoặc chương trình thực thi đóng gói.
- Một API có thể chạy trên máy chủ trực tiếp hoặc trong container; container không phải giao diện cho người dùng cuối.
- Một thư viện có thể được dùng bên trong CLI và dịch vụ web nhưng không có giao diện tương tác riêng.
- Trình duyệt không cần cài Python cho người dùng cuối, nhưng máy chủ vẫn cần môi trường chạy và người vận hành.

### Bảng lựa chọn định hướng

| Hình thức | Phù hợp khi | Điều phải cân nhắc |
|---|---|---|
| Thư viện Python | Người tích hợp đã viết Python và cần gọi hàm | API hàm, phiên bản hỗ trợ, phụ thuộc, ngoại lệ và tương thích |
| CLI | Người chạy dùng terminal hoặc cần gọi từ script | Cài đặt lệnh, đường dẫn, mã thoát, `stdout`/`stderr`, trợ giúp |
| Ứng dụng desktop | Người dùng cần thao tác trực quan hoặc xử lý cục bộ | Đóng gói cho nền tảng đích, cập nhật, quyền tệp, hỗ trợ thiết bị |
| Ứng dụng web | Nhiều người cần giao diện chung qua trình duyệt | Đăng nhập, quyền truy cập, máy chủ, sao lưu, khả năng truy cập mạng |
| HTTP API | Hệ thống khác cần gọi từ xa | Hợp đồng yêu cầu/phản hồi, xác thực, giới hạn, timeout và tương thích |
| Tác vụ theo lịch/hàng đợi | Không cần thao tác đồng bộ; công việc có lịch hoặc chạy nền | Cơ chế kích hoạt, chống trùng, thử lại, giám sát và thông báo thất bại |

Không có hình thức nào luôn tốt nhất. Chọn web vì “dễ chia sẻ” có thể kéo theo việc phải vận hành một dịch vụ thường trực. Chọn desktop để “khỏi có máy chủ” có thể làm tăng chi phí cập nhật trên nhiều máy. Chọn CLI vì tác giả thích terminal có thể chuyển công sức sang người dùng không quen kỹ thuật.

### Các câu hỏi riêng cho ứng dụng Python

Nếu phát hành **mã nguồn hoặc gói Python**, cần biết:

- Máy nhận có Python phù hợp không, ai chịu trách nhiệm cài đặt?
- Có cần môi trường cô lập để tránh xung đột phụ thuộc không?
- Phụ thuộc có thành phần ngoài Python, trình điều khiển hoặc thư viện hệ thống không?
- Máy nhận có thể tải phụ thuộc từ mạng hay cần bộ phát hành ngoại tuyến?
- Lệnh khởi chạy và cách gỡ bỏ là gì?

Nếu phát hành **chương trình thực thi đóng gói**, cần biết:

- Nhắm hệ điều hành và kiến trúc nào; đã thử trên môi trường đại diện chưa?
- Những tài nguyên nào cần đi kèm, và dữ liệu người dùng được ghi ở đâu?
- Cập nhật bằng cách thay tệp, bộ cài hay cơ chế quản lý khác?
- Làm sao xác định phiên bản và hỗ trợ khi chương trình không khởi động được?

Đóng gói thành chương trình thực thi không tự bảo đảm chạy được trên mọi hệ điều hành hoặc không cần kiểm thử tương thích.

Nếu phát hành **dịch vụ web/API**, cần biết:

- Ai vận hành máy chủ, cấp quyền và xử lý sự cố?
- Cấu hình và bí mật đi vào môi trường chạy bằng cách nào?
- Dữ liệu và tệp tải lên được giữ ở đâu, trong bao lâu?
- Nếu có cơ sở dữ liệu, ai quản lý thay đổi cấu trúc và sao lưu?
- Nếu công việc chạy lâu, phản hồi ngay hay trả mã công việc để tra cứu sau?
- Cách triển khai, kiểm tra sẵn sàng và quay về phiên bản trước là gì?

Lựa chọn máy chủ WSGI hoặc ASGI đến sau khi hiểu mô hình giao tiếp, thời gian sống của yêu cầu và framework. Không dùng một tên giao thức để thay thế các quyết định về người sử dụng, dữ liệu và vận hành.

### Áp dụng vào ví dụ

Với dữ kiện “một người kỹ thuật chạy hộ, một tệp nội bộ mỗi ngày, không gửi dữ liệu ra ngoài”, một **CLI xử lý cục bộ** là lựa chọn ban đầu hợp lý. Lý do là nó đáp ứng tác vụ mà không cần xây đăng nhập, giao diện hay máy chủ.

Nhưng nếu yêu cầu đổi thành “20 nhân viên không dùng terminal cần tự chạy trên máy riêng”, lựa chọn này phải được xem lại. Có thể cần desktop hoặc công cụ web nội bộ tùy chính sách dữ liệu, mạng và khả năng hỗ trợ. Không thể kết luận chỉ từ số lượng người dùng; kỹ năng, môi trường và người vận hành mới là dữ kiện quyết định.

## 7. Ghép các quyết định thành một đặc tả nhỏ có thể bàn giao

Trước khi viết nhiều mã, nên có một trang mô tả đủ để người xây dựng, kiểm thử và triển khai hiểu cùng một sản phẩm. Dưới đây là bản tóm tắt cho ví dụ, không phải yêu cầu áp dụng nguyên xi cho mọi ứng dụng.

### Mục tiêu và đối tượng

- **Mục tiêu:** tổng hợp doanh thu theo sản phẩm từ một tệp bán hàng để đối chiếu cuối ngày.
- **Người chạy:** nhân viên kỹ thuật nội bộ; người đọc kết quả là nhân viên vận hành.
- **Ràng buộc:** xử lý trên máy nội bộ, không truyền dữ liệu sang dịch vụ bên ngoài.
- **Phạm vi bản đầu:** chỉ đọc tệp và tạo báo cáo; không sửa hệ thống bán hàng.

### Hợp đồng sử dụng

Cú pháp dự kiến:

```text
sales-summary INPUT.csv
sales-summary --help
sales-summary --version
```

Lệnh tên `sales-summary` là giao diện dự kiến của sản phẩm, chưa khẳng định đã tồn tại trên máy. Sau khi cài đặt, lệnh đọc tệp đầu vào và in đúng một tài liệu JSON ra `stdout` nếu thành công. Người dùng có thể dùng cơ chế chuyển hướng của shell để lưu kết quả, nhưng cần biết shell có thể tạo hoặc làm rỗng tệp đích trước khi ứng dụng chạy. Vì thế **không dùng sự tồn tại của tệp để suy ra thành công**; phải kiểm tra mã thoát.

Nếu bổ sung tùy chọn ghi tệp trực tiếp trong ứng dụng, cần quy định chống ghi đè và cách công bố tệp hoàn chỉnh riêng, thay vì mặc định rằng chuyển hướng shell đã đáp ứng những quy định đó.

### Dữ liệu và lỗi

- Dùng hợp đồng CSV và các giới hạn ở mục 3.
- Xuất JSON theo mục 4, theo thứ tự sản phẩm ổn định.
- Kiểm tra toàn tệp trước khi tạo kết quả thành công.
- Các lỗi đã biết dùng thông điệp ngắn và mã thoát đã công bố ở mục 5.
- Không ghi dữ liệu bán hàng đầy đủ vào log; không có chức năng gửi báo cáo tự động trong bản đầu.

### Phân phối và vận hành

- Hình thức ban đầu: gói Python nội bộ cung cấp lệnh CLI.
- Trước khi chốt phát hành: xác minh phiên bản Python, hệ điều hành đích và quyền cài đặt của máy chạy.
- Hướng dẫn đi kèm: cách cài, ví dụ tệp hợp lệ, lệnh chạy, ý nghĩa lỗi, cách xem phiên bản và gỡ bỏ.
- Mỗi bản phát hành có phiên bản phần mềm; thay đổi schema đầu ra phải được thông báo cho nơi nhận.
- Người phụ trách hỗ trợ cần được xác định trước khi bàn giao. Nếu chưa có người phụ trách, đó là việc còn mở, không phải một chi tiết có thể bỏ qua.

### Những giả định còn phải xác nhận

Ví dụ hiện giả định rằng tệp nằm trên đĩa cục bộ, người chạy có quyền đọc và JSON là định dạng người nhận chấp nhận được. Nếu người nhận thật sự cần bảng tính, phải xác nhận đầu ra phù hợp thay vì bắt họ tự chuyển đổi mỗi ngày.

Ghi giả định theo cấu trúc:

| Giả định | Nếu sai thì ảnh hưởng gì? | Cách xác nhận |
|---|---|---|
| Người chạy dùng được terminal | CLI không dùng độc lập được | Quan sát người đại diện chạy thử hướng dẫn |
| Máy đích cài được gói Python | Không thể bàn giao theo cách đã chọn | Kiểm tra quyền cài và chính sách môi trường |
| Dữ liệu vừa giới hạn đã chọn | Tệp thật bị từ chối hoặc xử lý quá lâu | Đo một tập dữ liệu đại diện được phép dùng |
| JSON đáp ứng nơi nhận | Tạo thêm thao tác chuyển đổi thủ công | Cho nơi nhận dùng thử tệp mẫu |

Việc xác nhận giả định không nhất thiết cần viết toàn bộ ứng dụng. Có thể dùng bản mẫu giao diện, tệp mẫu, lệnh giả lập hoặc một luồng thử nhỏ, miễn người tham gia hiểu rõ đó chưa phải bản phát hành hoàn chỉnh.

## 8. Sản phẩm mẫu: từ đặc tả đến CLI tổng hợp doanh thu

### Kịch bản đầu-cuối và vật phẩm bàn giao

Một nhân viên kỹ thuật nội bộ chạy công cụ cuối ngày cho nhân viên vận hành. Đầu vào là tệp `sales.csv` ba dòng ở mục 4; máy đích có Python 3.10 trở lên và được phép chạy mã nội bộ. Đây là giả định cho bản mẫu học tập, không thay thế việc xác nhận môi trường trước phát hành.

Vật phẩm bên dưới là tệp `sales_summary.py` hoàn chỉnh, chỉ dùng thư viện chuẩn. Nó thực hiện hợp đồng CSV ở mục 3 và JSON ở mục 4, cung cấp trợ giúp, phiên bản và mã thoát ở mục 5. Bản mẫu chạy bằng Python; bước biến nó thành gói nội bộ có lệnh `sales-summary` thuộc giai đoạn đóng gói, chưa được coi là đã thực hiện.

```python
import argparse
import csv
import json
import re
import sys
from pathlib import Path

HEADER = ["product_id", "quantity", "unit_price_vnd"]
VERSION = "0.1.0"


class InputError(ValueError):
    """Đầu vào không đáp ứng hợp đồng."""


def read_report(path):
    totals = {}
    row_count = 0
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        try:
            if next(reader, None) != HEADER:
                raise InputError("Tiêu đề phải đúng: " + ",".join(HEADER))
            for row in reader:
                line = reader.line_num
                row_count += 1
                if row_count > 10_000:
                    raise InputError("Tệp vượt 10000 dòng dữ liệu.")
                if len(row) != 3:
                    raise InputError(
                        f"Dòng {line}: cần đúng 3 cột, không nhận dòng trống."
                    )
                product_id, raw_quantity, raw_price = row
                if re.fullmatch(r"[A-Za-z0-9_-]{1,40}", product_id) is None:
                    raise InputError(f"Dòng {line}: product_id không hợp lệ.")
                if re.fullmatch(r"[0-9]{1,7}", raw_quantity) is None:
                    raise InputError(f"Dòng {line}: quantity phải là chữ số ASCII.")
                quantity = int(raw_quantity)
                if not 1 <= quantity <= 1_000_000:
                    raise InputError(
                        f"Dòng {line}: quantity phải từ 1 đến 1000000."
                    )
                if re.fullmatch(r"[0-9]{1,10}", raw_price) is None:
                    raise InputError(
                        f"Dòng {line}: unit_price_vnd phải là chữ số ASCII."
                    )
                price = int(raw_price)
                if price > 1_000_000_000:
                    raise InputError(
                        f"Dòng {line}: unit_price_vnd vượt 1000000000."
                    )
                item = totals.setdefault(
                    product_id,
                    {"product_id": product_id, "quantity": 0, "revenue_vnd": 0},
                )
                item["quantity"] += quantity
                item["revenue_vnd"] += quantity * price
        except csv.Error as exc:
            raise InputError(
                f"CSV không hợp lệ gần dòng {reader.line_num}."
            ) from exc

    if row_count == 0:
        raise InputError("Tệp phải có ít nhất một dòng dữ liệu.")
    items = [totals[key] for key in sorted(totals)]
    return {
        "schema_version": 1,
        "currency": "VND",
        "row_count": row_count,
        "items": items,
        "total_revenue_vnd": sum(item["revenue_vnd"] for item in items),
    }


def main():
    parser = argparse.ArgumentParser(
        description="Tổng hợp doanh thu từ CSV nội bộ; không sửa tệp nguồn."
    )
    parser.add_argument("input_csv", type=Path, help="Tệp CSV theo hợp đồng")
    parser.add_argument("--version", action="version", version=VERSION)
    args = parser.parse_args()

    try:
        report = read_report(args.input_csv)
        # Chỉ công bố kết quả sau khi toàn bộ tệp đã được kiểm tra.
        print(json.dumps(report, ensure_ascii=False, indent=2))
    except (InputError, UnicodeError) as exc:
        print(f"Dữ liệu không hợp lệ: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        resource = exc.filename or "luồng stdout"
        print(f"Không thể đọc/ghi tài nguyên: {resource}; kiểm tra quyền và nơi lưu.",
              file=sys.stderr)
        return 3
    except Exception:
        print("Lỗi không dự kiến; liên hệ người phụ trách hỗ trợ.",
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Đặt mã trên và tệp CSV mẫu vào cùng thư mục rồi gọi:

```text
python sales_summary.py --help
python sales_summary.py --version
python sales_summary.py sales.csv
```

Kết quả của lệnh cuối là tài liệu JSON đầy đủ ở mục 4: `row_count=3`, SP01 có doanh thu 360000, SP02 có doanh thu 150000, tổng 510000 VND và mã thoát `0`. Tệp gốc không bị sửa, không có yêu cầu mạng và không có bước gửi báo cáo cho người khác. Sau khi xác nhận mã thoát, người chạy mới giao kết quả cho người đối chiếu theo quy trình được phép.

### Phân tích lựa chọn thiết kế

1. **Tách ranh giới và lõi:** `read_report()` nhận đường dẫn và trả cấu trúc dữ liệu; `main()` quản lý cú pháp lệnh, JSON và mã thoát. Một lớp API tương lai có thể tái sử dụng quy tắc tính tổng, nhưng vẫn phải thiết kế quyền truy cập riêng.
2. **Từ chối toàn bộ thay vì âm thầm bỏ dòng:** tổng đang tích lũy chỉ ở bộ nhớ. Nếu dòng sau sai, hàm không trả báo cáo, nên `stdout` không nhận JSON thành công một phần do lỗi dữ liệu.
3. **Số nguyên và cộng theo từng dòng:** không dùng số thực cho VND; hai dòng cùng sản phẩm nhưng khác giá vẫn cho doanh thu đúng. Sắp xếp mã sản phẩm giúp so sánh kết quả ổn định.
4. **Chọn CLI nội bộ cho đúng người chạy:** người chạy có kỹ năng và Python; người đọc báo cáo không phải cài ứng dụng. Bản mẫu chưa giải quyết cài đặt gói, cập nhật hay quyền hỗ trợ, nên không được gọi là bộ phát hành hoàn chỉnh.

Để giữ biểu diễn gọn và chặn chuỗi số quá dài trước khi chuyển đổi, bản mẫu giới hạn `quantity` tối đa 7 chữ số, `unit_price_vnd` tối đa 10 chữ số. Số 0 ở đầu vẫn được nhận trong giới hạn này; ví dụ `0001` thành 1. Chi tiết này đã được ghi trong hợp đồng ở mục 3 và phải được giữ đồng bộ khi phát hành để người xuất tệp không phải đoán.

### Nhánh ngoại lệ và giới hạn kiểm chứng

Nếu dòng dữ liệu thứ hai chứa `quantity=0`, công cụ trả mã `2`, nêu số dòng vật lý trong tệp qua `stderr` và không in báo cáo JSON. Nếu không có tệp, mã thoát là `3`. Tệp chỉ có tiêu đề cũng trả `2`; ngược lại giá `0` là hợp lệ và vẫn cộng số lượng.

Bản mẫu không có bộ tra mã sản phẩm nghiệp vụ, không chứng minh hiệu năng trên máy đích và không cung cấp ghi tệp nguyên tử. Thư viện CSV còn có giới hạn kích thước trường; trường quá lớn bị xem là lỗi CSV, không được cắt ngắn rồi tiếp tục. Khi phát hành phải kiểm thử các hành vi này cùng tệp BOM, dòng trống, dòng thừa cột và giá khác nhau; ví dụ trên không phải tuyên bố đã chạy kiểm thử trong môi trường của người học.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Ghi đối tượng là “nhân viên” rồi mặc định ai cũng cài Python được | Nhầm người sử dụng với người triển khai; bàn giao xong vẫn cần tác giả chạy hộ | Ghi riêng người chạy, người nhận và người cài; cho một người đại diện làm thử hướng dẫn trên máy đích |
| Chỉ ghi “nhận CSV”, không ghi cột, mã hóa hay đơn vị | Hai bên tạo tệp khác nhau nhưng đều cho là đúng; tiền hoặc số lượng bị diễn giải sai | Thay bằng bảng hợp đồng như mục 3, kèm một tệp hợp lệ và các mẫu bị từ chối |
| Dùng `int(raw)` như toàn bộ phép kiểm tra số lượng | Giá trị âm, số 0 hoặc khoảng trắng có thể được chuyển đổi dù trái quy tắc | Kiểm tra biểu diễn ASCII, độ dài rồi kiểm tra miền; `" 2"` bị từ chối, `"2"` được nhận |
| In “Đã xong” vào `stdout` trước JSON | Trộn kết quả máy đọc với thông báo; chương trình tích hợp không phân tích được JSON | Chỉ in một JSON khi thành công; chuyển lỗi/chẩn đoán sang `stderr` và kiểm tra mã thoát |
| Bỏ dòng sai rồi vẫn báo thành công | Báo cáo thiếu doanh thu nhưng người đọc không nhận ra | Từ chối toàn bộ theo hợp đồng hiện tại; nếu đổi sang xử lý một phần phải công bố số dòng loại và trạng thái chưa đầy đủ |
| Thấy tệp đầu ra tồn tại thì kết luận chạy thành công | Shell có thể tạo tệp rỗng trước khi chương trình chạy; tệp tồn tại không chứng minh nội dung đúng | Kiểm tra mã thoát trước, rồi xác minh JSON và tổng; không giao tệp khi lệnh thất bại |
| Chọn container như thể đó là giao diện cho cán bộ không kỹ thuật | Container là vật phẩm triển khai, không tự tạo biểu mẫu nhập liệu hay người vận hành | Quyết định giao diện riêng; nếu chọn web nội bộ, xác nhận thêm chủ máy chủ, quyền dữ liệu và quy trình cập nhật |

## Bài thực hành

Các tình huống dưới đây độc lập. Với quyết định nghiệp vụ chưa được cung cấp, ghi rõ đó là đề xuất hoặc câu hỏi mở, không coi là chính sách đã được duyệt.

### Bài 1 — Tách vai trò và chọn cách bàn giao

Một nhóm đối chiếu tồn kho có ba người: một kỹ thuật viên chạy script được, hai người còn lại chỉ đọc bảng kết quả. Mỗi tuần có một tệp CSV trên máy nội bộ; tổ chức cho phép cài gói Python nội bộ trên máy kỹ thuật viên nhưng cấm tải tệp lên Internet. Đầu ra đã được thống nhất là CSV tổng hợp.

**Yêu cầu đầu ra:** viết một bảng gồm người chạy, người nhận, người cài/vận hành, giao diện, vật phẩm phân phối và hai việc cần kiểm chứng trước bàn giao. Chưa cần xây ứng dụng.

### Bài 2 — Chốt hợp đồng và kết quả ở trường hợp biên

Dùng hợp đồng bán hàng trong bài. Tệp hợp lệ có hai dòng `SP01,2,120000` và `SP01,1,100000`, cùng tiêu đề chuẩn. Ba tệp độc lập khác lần lượt chứa duy nhất dòng `SP01,0,120000`, `SP01,1,0` hoặc `SP01, 2,120000`.

**Yêu cầu đầu ra:** nêu `row_count`, số lượng SP01 và tổng doanh thu của tệp hai dòng; với từng tệp còn lại, ghi được nhận hay từ chối, mã thoát và lý do. Không cộng các tệp độc lập vào cùng một kết quả.

### Bài 3 — Thiết kế hợp đồng lỗi cho tích hợp tự động

Một lịch chạy gọi CLI tổng hợp bán hàng. Bên nhận yêu cầu một JSON trên `stdout`; lỗi dữ liệu trả `2`, lỗi tài nguyên trả `3`, lỗi không dự kiến trả `1`. Một lần chạy gặp sai tiêu đề CSV; lần khác không đọc được tệp do quyền truy cập. Lịch chạy có thể lưu log nhưng không được lưu toàn bộ dữ liệu bán hàng.

**Yêu cầu đầu ra:** lập bảng cho hai lần thất bại gồm nội dung từng kênh, mã thoát, hành động tiếp theo và một tiêu chí nghiệm thu bảo đảm báo cáo lỗi không bị giao nhầm như kết quả thành công. Nêu dữ liệu nào không được đưa vào log.

### Bài 4 — Biến một yêu cầu mơ hồ thành hợp đồng kiểm thử được

Một nhóm nội bộ nói: “Cần ứng dụng Python nhận danh sách học viên và tạo danh sách những người đủ điều kiện nhận chứng nhận. Muốn dễ dùng và chia sẻ được.”

Dữ kiện đã biết của tình huống học tập:

- Người sử dụng là hai cán bộ đào tạo không quen terminal.
- Họ dùng máy tính có trình duyệt và cùng truy cập được mạng nội bộ.
- Tệp đầu vào CSV có các cột `learner_id`, `attendance_percent`, `final_score`.
- Tỷ lệ tham dự và điểm cuối khóa đều từ 0 đến 100.
- Đủ điều kiện khi tỷ lệ tham dự ít nhất 80 và điểm cuối khóa ít nhất 60.
- Chưa có xác nhận cho phép đưa dữ liệu học viên lên dịch vụ Internet công cộng.
- Chưa xác định ai sẽ vận hành ứng dụng và cách xử lý mã học viên trùng.

Hãy tạo một đặc tả ngắn gồm:

1. Công việc người dùng cần hoàn thành và điều chưa nằm trong phạm vi.
2. Hợp đồng cho từng cột, gồm định dạng số, giá trị thiếu và mã trùng.
3. Cấu trúc đầu ra, cách biểu thị đủ/không đủ điều kiện và nơi nhận kết quả.
4. Cách phản hồi khi tệp có một dòng sai.
5. Hai phương án giao diện/phân phối khả thi và điều kiện để chọn từng phương án.
6. Ít nhất bốn tiêu chí nghiệm thu, có trường hợp nằm đúng ngưỡng.
7. Các câu hỏi còn mở cần xác nhận trước khi phát hành.

Không cần viết ứng dụng hoặc tự quyết chính sách dữ liệu thay cho tổ chức.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.**

| Thành phần | Đề xuất |
|---|---|
| Người chạy | Kỹ thuật viên, vì đã có kỹ năng chạy script |
| Người nhận | Hai nhân viên đối chiếu, nhận CSV tổng hợp, không phải chạy Python |
| Người cài/vận hành | Kỹ thuật viên theo quyền cài đã được cho phép; vẫn cần xác nhận người hỗ trợ khi vắng mặt |
| Giao diện | CLI xử lý cục bộ, vì tác vụ theo tuần và có người chạy phù hợp |
| Vật phẩm phân phối | Gói Python nội bộ kèm ví dụ đầu vào, cú pháp, mã lỗi và hướng dẫn cập nhật |
| Hai việc kiểm chứng | Cài thử trên môi trường đích; cho người nhận mở và đối chiếu một CSV mẫu |

Không chọn web công cộng vì trái ràng buộc dữ liệu. Không cần buộc hai người chỉ đọc kết quả học terminal khi công việc của họ không yêu cầu điều đó.

**Bài 2.**

- Tệp hai dòng: `row_count=2`, SP01 có `quantity=3`, `revenue_vnd=340000`, `total_revenue_vnd=340000`, mã thoát `0`. Phải tính `2 × 120000 + 1 × 100000`, không lấy một đơn giá nhân tổng số lượng.
- Tệp có `quantity=0`: từ chối, mã `2`, vì số lượng phải dương; `stdout` không có JSON thành công.
- Tệp có giá `0`: nhận, mã `0`; số lượng 1, doanh thu 0, vì miền giá cho phép số nguyên không âm.
- Tệp có `quantity=" 2"`: từ chối, mã `2`, vì hợp đồng không tự cắt khoảng trắng. Chuyển đổi được bằng một hàm số không làm giá trị trở thành hợp lệ theo hợp đồng.

**Bài 3.**

| Tình huống | stdout | stderr | Mã thoát | Hành động tiếp |
|---|---|---|---|---|
| Sai tiêu đề | Không có JSON kết quả | Nêu ba cột mong đợi, không chép toàn tệp | 2 | Sửa bước xuất tệp hoặc sửa đầu vào theo hợp đồng rồi chạy lại |
| Không có quyền đọc | Không có JSON kết quả | Báo không đọc được tài nguyên | 3 | Người vận hành kiểm tra đường dẫn và quyền; không tự mở rộng quyền cho mọi người |

Tiêu chí nghiệm thu: với mỗi tình huống, lịch chạy quan sát mã khác `0`, đánh dấu thất bại và không chuyển tệp đầu ra sang nơi nhận. Có thể log mã thoát và loại lỗi; không log toàn bộ giao dịch, khóa truy cập hoặc mật khẩu. Phân loại lỗi giúp xử lý đúng nguyên nhân thay vì thử lại liên tục một tệp sai.

**Bài 4.**

- Công việc chính là xác định và xuất kết quả xét điều kiện, không phải phát hành chứng nhận có giá trị chính thức hay tự gửi email cho học viên.
- Không nên chọn CLI làm giao diện trực tiếp mặc định khi dữ kiện đã nêu người dùng không quen terminal.
- Một web nội bộ có thể phù hợp nếu có người vận hành và quyền triển khai; một ứng dụng desktop xử lý cục bộ có thể phù hợp nếu không có hạ tầng dịch vụ và có cách cài/cập nhật trên các máy đích. Cả hai đều cần được xác minh, không tự chọn dịch vụ Internet công cộng.
- Cần hỏi điểm và tỷ lệ có cho phần thập phân không, dùng dấu chấm hay dấu phẩy, và mã học viên có phân biệt hoa thường không. Không âm thầm suy đoán các quy tắc này từ ba tên cột.
- Khi chưa có chính sách mã trùng, hãy ghi là câu hỏi mở. Không tự giữ dòng cuối hoặc cộng điểm hai dòng.
- Nếu đề xuất từ chối cả tệp khi có lỗi, ghi rõ đó là quyết định đề xuất cần được thống nhất; nếu chấp nhận một phần, phải cho người nhận biết phần bị loại.
- Các ca ngưỡng cơ bản là: `(80, 60)` đủ điều kiện; `(79, 60)` không đủ; `(80, 59)` không đủ. Một giá trị ngoài miền như tỷ lệ `101` là lỗi dữ liệu, không đơn thuần là “không đủ điều kiện”.

Bảng hợp đồng đề xuất để thảo luận, chưa phải chính sách được phê duyệt:

| Cột | Phần đã biết | Đề xuất và điều cần xác nhận |
|---|---|---|
| `learner_id` | Định danh học viên dạng văn bản | Đề xuất bắt buộc và không rỗng; chốt chuẩn mã, phân biệt hoa thường và xử lý trùng trước triển khai |
| `attendance_percent` | Giá trị từ 0 đến 100; ngưỡng đạt là 80 | Đề xuất thiếu giá trị là lỗi; cần chốt có nhận thập phân không và dấu thập phân nào |
| `final_score` | Giá trị từ 0 đến 100; ngưỡng đạt là 60 | Đề xuất thiếu giá trị là lỗi; cần chốt độ chính xác và quy tắc làm tròn nếu có |

Với một dòng thiếu giá trị hoặc ngoài miền, đề xuất trả danh sách lỗi theo dòng và chưa công bố kết quả cả tệp; cán bộ phụ trách phải duyệt chính sách này. Không tự chuyển giá trị thiếu thành 0 vì việc đó biến lỗi dữ liệu thành kết luận học viên không đạt.

Một cấu trúc đầu ra đề xuất là CSV gồm `learner_id`, `eligible` và `reason`; mỗi học viên có một dòng, `eligible` là `true/false`, lý do phân biệt thiếu tham dự và thiếu điểm. Người nhận là cán bộ đào tạo trong phạm vi nội bộ được phép; không tự gửi dữ liệu ra ngoài. Định dạng và nơi lưu cần được xác nhận trước khi trở thành hợp đồng chính thức.

Bốn tiêu chí nghiệm thu tối thiểu có thể dùng ba ca ngưỡng vừa nêu cùng ca tỷ lệ `101`: ba ca đầu cho kết quả đúng quy tắc `AND`, ca cuối báo lỗi theo chính sách đã được duyệt. Thêm ca mã trùng sau khi có quyết định nghiệp vụ. Các câu hỏi mở cần chốt gồm định dạng số, chuẩn mã học viên, chính sách trùng/dòng sai, quyền lưu dữ liệu, nơi nhận kết quả và người vận hành. Đây là cách tách điều đã biết khỏi quyết định chưa được cho phép.

</details>

## Câu hỏi tự kiểm tra

1. Giao diện CLI và gói Python khác nhau ở điểm nào? Một gói có thể cung cấp CLI không?
2. Vì sao người đọc báo cáo không nhất thiết phải là người cài hoặc chạy ứng dụng?
3. Một chuỗi chuyển được bằng `int()` có luôn hợp lệ theo hợp đồng số lượng trong bài không? Vì sao?
4. Điều gì xảy ra với nơi tích hợp nếu `stdout` chứa lời chào trước tài liệu JSON?
5. Khi nào nên phân biệt `schema_version` với phiên bản ứng dụng?
6. Vì sao chuyển hướng ra tệp và sự tồn tại của tệp đó chưa chứng minh xử lý thành công?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. CLI là giao diện gọi chức năng; gói Python là một cách phân phối mã và phụ thuộc. Một gói có thể cài kèm lệnh CLI, vì hai quyết định giải quyết hai vấn đề khác nhau.
2. Vai trò được xác định theo công việc: người đọc chỉ cần dùng kết quả, còn cài đặt đòi quyền và kỹ năng khác. Tách vai trò tránh yêu cầu mọi người đều quản lý môi trường Python.
3. Không. Chẳng hạn chuỗi có khoảng trắng có thể chuyển được nhưng bị hợp đồng từ chối; số 0 hoặc âm còn vi phạm miền giá trị. Phải kiểm tra cả biểu diễn và quy tắc nghiệp vụ.
4. Một trình phân tích mong đợi đúng một JSON có thể thất bại ngay trước ký tự mở đầu JSON. Lời chào phải bỏ khỏi kênh kết quả hoặc chuyển sang kênh chẩn đoán phù hợp.
5. Khi người nhận cần theo dõi tương thích cấu trúc dữ liệu độc lập với các bản vá phần mềm. Sửa lỗi nội bộ có thể tăng phiên bản phần mềm nhưng không đổi schema; đổi trường hoặc ý nghĩa dữ liệu cần đánh giá tương thích riêng.
6. Shell có thể tạo hay làm rỗng tệp trước khi chạy ứng dụng, và lỗi ghi có thể để lại dữ liệu dở dang. Cần kiểm tra mã thoát rồi xác minh nội dung theo hợp đồng; không giao một tệp chỉ vì thấy nó tồn tại.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ ai chạy, ai nhận kết quả, ai cài đặt và ai hỗ trợ khi thất bại.
- [ ] Mô tả luồng chính và các chức năng cố ý nằm ngoài phiên bản đầu.
- [ ] Chốt tên, thứ tự cột, mã hóa, đơn vị, miền giá trị và giới hạn số dòng của đầu vào.
- [ ] Chốt cách xử lý chuỗi rỗng, khoảng trắng, số 0, mã trùng và toàn tệp có một dòng sai.
- [ ] Có mẫu đầu vào hợp lệ cùng đầu ra đối chiếu, gồm trường hợp một sản phẩm có hai đơn giá.
- [ ] Quy định riêng JSON kết quả, thông báo lỗi, mã thoát và ý nghĩa của từng trường đầu ra.
- [ ] Kiểm chứng không giao kết quả thành công một phần khi gặp lỗi dữ liệu; lịch chạy kiểm tra mã thoát.
- [ ] Xác nhận nơi đọc/ghi, quyền dữ liệu, chống ghi đè nếu có và các thông tin không được đưa vào log.
- [ ] Phân biệt giao diện với vật phẩm phát hành; thử cài và chạy trên hệ điều hành, phiên bản Python và quyền của máy đích.
- [ ] Giao hướng dẫn trợ giúp, phiên bản, cách cập nhật/gỡ bỏ và người chịu trách nhiệm vận hành.
- [ ] Kiểm thử ca đúng ngưỡng, vượt giới hạn, CSV sai cấu trúc và lỗi tài nguyên trước khi xác nhận nghiệm thu.
- [ ] Ghi riêng các giả định chưa xác minh, người phụ trách xác nhận và ảnh hưởng nếu giả định sai.

## Kết luận

Một kế hoạch ứng dụng đủ tốt giúp người khác trả lời được: **ai dùng, đưa gì vào, nhận gì ra, thất bại ra sao, và sử dụng bằng cách nào sau khi bàn giao**. Hãy chốt những hợp đồng đó bằng ví dụ dữ liệu, quy tắc rõ ràng và tiêu chí quan sát được. Sau đó, các lựa chọn môi trường Python, phụ thuộc, cơ sở dữ liệu, API, tác vụ nền, máy chủ, kiểm thử và đóng gói mới có cơ sở để phục vụ đúng công việc thay vì trở thành mục tiêu tự thân.

## Tài liệu tham khảo

- [Python — csv](https://docs.python.org/3/library/csv.html): Tra cứu cách đọc CSV, tham số `newline`, chế độ `strict`, số dòng và lỗi phân tích để xây ranh giới nhập tệp.
- [Python — argparse](https://docs.python.org/3/library/argparse.html): Tra cứu đối số bắt buộc, trợ giúp, phiên bản và hành vi báo lỗi của giao diện dòng lệnh.
- [Python — json](https://docs.python.org/3/library/json.html): Tra cứu chuyển đổi cấu trúc Python thành JSON và các tùy chọn xuất dữ liệu cho bên tích hợp.
- [Python Packaging User Guide](https://packaging.python.org/): Tra cứu hướng dẫn đóng gói, cài đặt và phân phối dự án Python sau khi đã xác định người dùng và môi trường đích.
