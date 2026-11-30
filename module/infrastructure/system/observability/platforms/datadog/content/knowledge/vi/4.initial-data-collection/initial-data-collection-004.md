# Thu thập JSON log từ một tệp ứng dụng

JSON log giúp tách nội dung sự kiện thành các thuộc tính có thể tìm kiếm: dịch vụ, mức lỗi, loại sự kiện, mã tham chiếu hoặc thời gian xử lý. Tuy nhiên, một tệp chứa JSON chưa tự trở thành dữ liệu trong Datadog. Ứng dụng phải ghi đúng định dạng, Agent phải nhận diện và đọc được nguồn, rồi dữ liệu phải đi qua đường gửi và xử lý phù hợp.

Bài học này thực hiện một tuyến cụ thể: ứng dụng ghi từng sự kiện JSON vào tệp trên host, Datadog Agent đọc tệp và bạn xác minh các thuộc tính trong Logs Explorer. Phần cấu hình chính dùng Linux để minh họa; cuối bài có cách điều chỉnh đường dẫn cho nền tảng khác.

## 1. Mô hình dữ liệu và đường thu thập

```mermaid
flowchart LR
    APP[Ứng dụng tạo sự kiện] --> FILE[Tệp JSON log]
    FILE --> AG[Agent đọc nguồn]
    AG --> DD[Datadog tiếp nhận và xử lý]
    DD --> EXP[Logs Explorer]
```

Mỗi chặng có trách nhiệm riêng:

| Chặng | Điều cần đúng |
|---|---|
| Ứng dụng | JSON hợp lệ, mã hóa nhất quán, có ranh giới sự kiện |
| Tệp | Đúng đường dẫn và quyền truy cập |
| Agent | Thu logs được bật, nguồn được cấu hình và nhận diện |
| Đường gửi | Đúng site, organization và thông tin xác thực |
| Xử lý | Thuộc tính được phân tích và ánh xạ đúng |
| Tìm kiếm | Đúng thời gian, dịch vụ, môi trường và thuộc tính |

Nếu một sự kiện chưa xuất hiện, xác định chặng thiếu bằng chứng thay vì thay đồng thời mọi cấu hình.

## 2. Điều kiện thực hành

Chuẩn bị:

- Một host thực hành có Agent hoạt động.
- Quyền sửa cấu hình thu logs trong phạm vi được giao.
- Một tệp log dành riêng cho ứng dụng thử.
- Tài khoản ứng dụng có quyền ghi và tài khoản Agent có quyền đọc.
- Quyền xem logs ở đúng organization.
- Python 3 nếu dùng đoạn tạo dữ liệu mẫu trong bài.

Ví dụ dùng nguồn:

```text
/var/log/learning-platform/application.json.log
```

Thư mục cần được chuẩn bị theo quy trình của máy trước khi chạy ứng dụng mẫu. Không giả định một người dùng thông thường luôn có quyền tạo thư mục dưới /var/log.

Dùng dữ liệu giả trong môi trường thực hành. Không cần ghi nội dung request thật hoặc dữ liệu người dùng để chứng minh tuyến thu hoạt động.

## 3. Thiết kế một sự kiện JSON

Ví dụ trình bày dễ đọc:

```json
{
  "timestamp": "2026-11-29T02:10:00+00:00",
  "status": "info",
  "message": "Bắt đầu đăng ký khóa học thử",
  "event_type": "course_registration_started",
  "request_id": "demo-request-001",
  "synthetic": true
}
```

Mốc trên chỉ minh họa cấu trúc. Khi tạo sự kiện để kiểm chứng, dùng thời gian hiện tại thay vì sao chép một ngày cố định vào log mới.

### 3.1. Một dòng vật lý cho một sự kiện

Trong bài này, tệp dùng dạng JSON Lines: mỗi dòng là một JSON object hoàn chỉnh và kết thúc bằng ký tự xuống dòng.

Ví dụ trên tệp:

```text
{"status":"info","message":"Bắt đầu xử lý","event_type":"request_started"}
{"status":"error","message":"Nguồn phụ thuộc không phản hồi","event_type":"request_failed"}
```

Đừng ghi một mảng JSON lớn bao quanh toàn bộ tệp. Đừng dùng pretty print để trải một sự kiện ra nhiều dòng trong tuyến thực hành này.

Agent cần ký tự kết thúc dòng để gửi dòng log. [Host Agent Log Collection](https://docs.datadoghq.com/agent/logs/)

### 3.2. Dùng thư viện tuần tự hóa

Để một chuỗi chứa dấu ngoặc kép hoặc xuống dòng vẫn là JSON hợp lệ, dùng thư viện JSON thay vì nối chuỗi thủ công.

Nếu thông điệp chứa một xuống dòng nội bộ, thư viện sẽ biểu diễn nó bằng escape phù hợp trong chuỗi JSON. Điều đó khác với việc tách một sự kiện thành nhiều dòng vật lý ngoài ý muốn.

### 3.3. Giữ đúng kiểu dữ liệu

Một thời gian xử lý nên được ghi bằng số nếu bạn muốn phân tích nó như số:

```json
{"duration_ms": 125.5, "retry_count": 2, "synthetic": true}
```

Các giá trị số, chuỗi và boolean có ý nghĩa khác nhau. Tính nhất quán tại nguồn giúp tránh phải sửa nhiều quy tắc xử lý về sau.

## 4. Bật thu logs trong Agent

Trong cấu hình chính của Agent, đặt:

```yaml
logs_enabled: true
```

Sau đó khai báo nguồn tệp trong một thư mục nguồn dưới conf.d, chẳng hạn trên Linux:

```text
/etc/datadog-agent/conf.d/learning_api.d/conf.yaml
```

Nội dung:

```yaml
logs:
  - type: file
    path: /var/log/learning-platform/application.json.log
    service: learning-api
    source: learning-platform
    tags:
      - env:staging
      - team:learning-platform
```

Áp dụng cấu hình rồi khởi động lại Agent theo nền tảng. Đây là mô hình thu tệp được tài liệu Agent mô tả. [Host Agent Log Collection](https://docs.datadoghq.com/agent/logs/)

Không thay toàn bộ datadog.yaml bằng một dòng logs_enabled. Chỉ cập nhật tùy chọn cần thiết trong nguồn cấu hình đang được quản lý, giữ các thiết lập kết nối hiện có.

### 4.1. Hiểu service và source

- service mô tả ứng dụng tạo sự kiện.
- source mô tả nguồn hoặc công nghệ của log.
- tags bổ sung ngữ cảnh như môi trường và chủ sở hữu.

Datadog dùng source phù hợp với integration để áp dụng nội dung xử lý liên quan. Trong ví dụ, learning-platform là tên nguồn tùy chỉnh; không giả định nó sẽ kích hoạt một pipeline công nghệ có sẵn.

Service nên thống nhất với danh tính ứng dụng trong các tín hiệu khác nếu bạn muốn liên kết dữ liệu. [Attributes and Aliasing](https://docs.datadoghq.com/logs/log_configuration/attributes_naming_convention/)

### 4.2. Giới hạn đường dẫn ban đầu

Bắt đầu bằng một tệp chính xác. Sau khi tuyến hoạt động, mới đánh giá nhu cầu wildcard và rotation.

Một mẫu quá rộng có thể thu thêm log của ứng dụng khác, bản sao hoặc tệp đã xoay vòng ngoài mục tiêu. Khi chưa hiểu phạm vi, không dùng một wildcard bao trùm cả cây thư mục để tìm cách làm xuất hiện dữ liệu.

## 5. Xác nhận quyền của tài khoản Agent

Ứng dụng và Agent có nhu cầu khác nhau:

| Đối tượng | Nhu cầu |
|---|---|
| Ứng dụng mẫu | Ghi thêm sự kiện vào tệp |
| Agent | Đọc tệp và tiếp cận đường dẫn |
| Người quản lý cấu hình | Sửa cấu hình thu theo quyền được giao |

Đối với một tệp trên Linux, cần kiểm tra quyền đọc cùng quyền đi qua các thư mục cha. Trên Windows, xem ACL và danh tính dịch vụ.

Không dùng quyền truy cập của người đang đăng nhập để suy ra Agent đọc được nguồn. Khi dùng log rotation, cần giữ quyền phù hợp cho tệp mới. [Log Collection Troubleshooting Guide](https://docs.datadoghq.com/logs/guide/log-collection-troubleshooting-guide/)

Không cần cấp quyền ghi cho Agent vào mọi tệp ứng dụng chỉ để đọc logs. Chọn nhóm hoặc ACL theo phạm vi thực tế thay vì mở quyền toàn hệ thống.

## 6. Áp dụng cấu hình rồi tạo dữ liệu mới

Trên Linux dùng systemd:

```bash
sudo systemctl restart datadog-agent
sudo datadog-agent status
```

Kiểm tra nguồn log được nhận diện và không còn lỗi chặn. Dùng lệnh tương ứng nếu nền tảng không dùng systemd. [Datadog Agent on Linux](https://docs.datadoghq.com/agent/supported_platforms/linux/)

Sau khi collector đã sẵn sàng, tạo các sự kiện mới. Đây là cách tránh phụ thuộc vào giả định rằng Agent sẽ đọc lại toàn bộ nội dung lịch sử của một tệp.

### 6.1. Chương trình mẫu tạo ba sự kiện

Đoạn Python sau là mã ứng dụng minh họa, chạy bằng tài khoản có quyền ghi nguồn đã chuẩn bị:

```python
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

log_path = Path("/var/log/learning-platform/application.json.log")
lab_run = uuid.uuid4().hex
request_id = f"demo-{lab_run}"

samples = [
    ("info", "course_registration_started", "Bắt đầu yêu cầu thử"),
    ("error", "course_registration_failed", "Lỗi phụ thuộc giả lập"),
    ("info", "log_collection_probe_completed", "Kết thúc đợt ghi thử"),
]

with log_path.open("a", encoding="utf-8") as stream:
    for sequence, (status, event_type, message) in enumerate(samples, start=1):
        event = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "status": status,
            "message": message,
            "event_type": event_type,
            "request_id": request_id,
            "lab_run": lab_run,
            "sequence": sequence,
            "synthetic": True,
        }
        stream.write(json.dumps(event, ensure_ascii=False) + "\n")

print(f"lab_run={lab_run}")
```

Đoạn mã:

- Ghi thêm vào tệp, không xóa nội dung cũ.
- Tạo một lab_run mới cho mỗi lần chạy.
- Dùng thời gian hiện tại có múi giờ.
- Ghi đúng một JSON object trên mỗi dòng.
- Đóng tệp sau khi hoàn thành để dữ liệu được chuyển ra luồng tệp.
- In mã tham chiếu của đợt thử, không in thông tin xác thực.

Ba sự kiện là dữ liệu tổng hợp cho bài học. Thông điệp lỗi không đại diện một lỗi thật của hệ thống nghiệp vụ.

### 6.2. Kiểm tra tại nguồn

Xác nhận tệp có ba dòng mới mang lab_run vừa in. Không chỉ kiểm tra tệp tồn tại hoặc kích thước khác không.

Nếu chương trình báo lỗi quyền ghi, đó là lỗi phía nguồn phát; chưa thể yêu cầu Agent thu một sự kiện chưa được tạo.

## 7. JSON được phân tích ở đâu?

Datadog tự phân tích logs có định dạng JSON. Với dữ liệu đã có cấu trúc hợp lệ, không cần viết Grok chỉ để tách lại các trường cơ bản của JSON. [Parsing](https://docs.datadoghq.com/logs/log_configuration/parsing/)

Đồng thời, phân tích JSON và ánh xạ thuộc tính có ý nghĩa chuẩn là hai bước cần phân biệt.

Ví dụ:

- message cần xuất hiện như nội dung chính.
- status cần được hiểu là mức độ sự kiện.
- timestamp cần được hiểu theo cấu hình thời gian.
- event_type và lab_run là thuộc tính nghiệp vụ hoặc thực hành.

Datadog có preprocessing cho JSON logs để ánh xạ các trường như thời gian, message, status và service. timestamp ở dạng thời gian được hỗ trợ là một tên mặc định được nhận diện; cấu hình tổ chức có thể điều chỉnh ánh xạ. [Pipelines](https://docs.datadoghq.com/logs/log_configuration/pipelines/)

Nếu một trường xuất hiện như thuộc tính nhưng chưa giữ vai trò chuẩn mong muốn, kiểm tra mapping trước khi thêm parser mới.

### 7.1. Đừng đặt giá trị mâu thuẫn

Ví dụ đang cấu hình service ở tuyến Agent nên chương trình mẫu không phát thêm một service khác.

Nếu ứng dụng tự ghi host hoặc service trong JSON, cần hiểu quy tắc ưu tiên và ánh xạ của tuyến xử lý. Một giá trị sai trong payload có thể làm log bị gắn sang ngữ cảnh khác.

Giữ một nguồn quy ước rõ ràng cho các trường nhận diện, rồi kiểm chứng trên sự kiện thực sự nhận được.

### 7.2. Phân biệt JSON với chuỗi chứa JSON

Hai dòng sau có ý nghĩa khác nhau:

```text
{"event_type":"request_started","message":"Bắt đầu"}
"{\"event_type\":\"request_started\",\"message\":\"Bắt đầu\"}"
```

Dòng thứ nhất là một object. Dòng thứ hai là một chuỗi JSON chứa nội dung nhìn giống object. Việc tuần tự hóa hai lần có thể làm thuộc tính không xuất hiện như mong đợi.

Tương tự, thêm tiền tố văn bản trước dấu mở object làm toàn dòng không còn là một JSON object thuần theo thiết kế bài thực hành.

## 8. Tìm sự kiện trong Logs Explorer

### 8.1. Bắt đầu bằng phạm vi chính

Chọn khoảng thời gian bao quanh lúc chạy chương trình, rồi tìm:

```text
service:learning-api env:staging
```

Sau đó lọc theo mã đợt thử đã in:

```text
service:learning-api env:staging @lab_run:<MA_DOT_THU>
```

Thay placeholder bằng giá trị thực. Để tìm sự kiện lỗi trong đợt đó:

```text
service:learning-api env:staging @lab_run:<MA_DOT_THU> status:error
```

Reserved attributes như service và status không cần tiền tố @; thuộc tính riêng như lab_run dùng @. Không bắt buộc tạo facet trước khi tìm theo thuộc tính. [Log Search Syntax](https://docs.datadoghq.com/logs/explorer/search_syntax/)

### 8.2. Mở một sự kiện để kiểm tra

Xác nhận:

1. Đúng lab_run và sequence.
2. Đúng service, source và môi trường.
3. message là nội dung mong đợi.
4. status phản ánh info hoặc error tương ứng.
5. timestamp và thời gian hiển thị có ý nghĩa đúng.
6. event_type là thuộc tính có thể tìm.
7. Host phù hợp nguồn đã cấu hình.

Nếu một trường không đúng, ghi sự khác biệt cụ thể. Không chỉ kết luận “JSON chưa parse” khi thực tế các thuộc tính đã có nhưng thời gian hoặc status chưa được ánh xạ đúng.

### 8.3. Đếm theo kỳ vọng

Một lần chạy mẫu phát ba sự kiện với cùng lab_run. Kiểm tra phạm vi đó có đủ các sequence dự kiến.

Nếu thiếu hoặc thừa, điều tra theo chặng:

- Chương trình có thực sự ghi đủ không?
- Có chạy lại nhiều lần nhưng dùng nhầm mã không?
- Có bộ lọc hoặc chính sách dữ liệu nào làm sự kiện không còn trong kết quả không?
- Có tuyến thu trùng hoặc cơ chế gửi lại liên quan không?
- Khoảng thời gian có bao quát đầy đủ không?

Không dùng một truy vấn rộng hơn để che việc chưa tìm được đúng sự kiện thử.

## 9. Chẩn đoán theo dấu hiệu

| Hiện tượng | Điều nên kiểm tra |
|---|---|
| Tệp chưa có dòng mới | Quyền ghi và quá trình phát log của ứng dụng |
| Có dòng mới nhưng nguồn không hiện trong Agent | Cấu hình đã được nạp, đường dẫn và nguồn quản lý |
| Agent báo lỗi đọc | Tài khoản collector, quyền đường dẫn và chính sách hệ thống |
| Agent nhận nguồn nhưng không thấy sự kiện | Đường gửi, site, organization, thời gian và bộ lọc |
| Có log nhưng không có thuộc tính | JSON hợp lệ, tiền tố văn bản, tuần tự hóa hai lần |
| Có thuộc tính nhưng status sai | Trường mức độ và mapping |
| Có timestamp nhưng sự kiện ở thời gian lạ | Múi giờ, định dạng và mapping thời gian |
| Log gắn nhầm service | Giá trị trong cấu hình, payload và pipeline |
| Sau rotation thì ngừng thu | Đường dẫn tệp mới, quyền tạo tệp và cấu hình rotation |
| Thấy nhiều bản giống nhau | Nguồn thu trùng, nhiều cấu hình hoặc đặc điểm đường gửi |

Một event không xuất hiện trong kết quả tìm kiếm chưa chứng minh Agent không đọc nó. Cần kiểm tra cả chính sách xử lý và phạm vi dữ liệu mà tài khoản được xem.

## 10. Điều chỉnh cho Windows và macOS

### Windows

Dùng vị trí cấu hình chính và thư mục conf.d của bản cài Windows. Trong YAML, đường dẫn dùng dấu nháy đơn giúp tránh hiểu nhầm escape:

```yaml
logs:
  - type: file
    path: 'C:\Apps\Learning\Logs\application.json.log'
    service: learning-api
    source: learning-platform
    tags:
      - env:staging
```

Sửa log_path của chương trình mẫu theo tệp thực. Xác nhận ACL cho tài khoản dịch vụ và dùng lệnh quản lý Agent phù hợp.

### macOS

Dùng đường dẫn nguồn mà tài khoản ứng dụng ghi được và Agent đọc được. Cấu hình integration nằm dưới cây cấu hình Agent của macOS; không sao chép nguyên đường dẫn /etc của Linux.

Các vị trí cấu hình mặc định theo nền tảng được mô tả trong tài liệu. [Agent Configuration Files](https://docs.datadoghq.com/agent/configuration/agent-configuration-files/)

Bài này chỉ thu một tệp trên host. Logs container cần thiết kế nguồn và cách truy cập riêng theo môi trường, không chỉ đổi một đường dẫn bất kỳ.

## 11. Duy trì định dạng, dữ liệu và chi phí

Khi tuyến đầu tiên đã hoạt động, cần duy trì một hợp đồng log:

- Tên trường ổn định.
- Kiểu dữ liệu nhất quán.
- Mức độ phản ánh đúng sự kiện.
- Không chứa bí mật không cần thiết.
- Thời gian có định dạng và múi giờ rõ.
- Quy tắc service và môi trường không mâu thuẫn.
- Rotation không làm mất quyền đọc.

Mã request hoặc lab_run hữu ích để tìm một sự kiện. Chúng không cần trở thành tag của một metric tổng hợp có số lượng giá trị rất lớn.

Ghi log ở mức debug liên tục hoặc lặp cùng một sự kiện ở nhiều lớp có thể tạo lượng dữ liệu lớn. Hãy xác định câu hỏi vận hành và mức chi tiết cần thiết trước khi mở rộng.

Có JSON hợp lệ không có nghĩa nội dung đã phù hợp để thu. Quyết định dữ liệu nào nên ghi phải bắt đầu từ ứng dụng và mục đích sử dụng.

## 12. Bài tập hoàn chỉnh

Thực hiện trên nguồn và host được giao:

1. Chuẩn bị tệp cùng quyền ghi, đọc phù hợp.
2. Bật thu logs và khai báo một nguồn tệp chính xác.
3. Áp dụng cấu hình rồi xác nhận nguồn trong Agent.
4. Chạy chương trình mẫu để phát ba sự kiện mới.
5. Tìm theo lab_run trong Logs Explorer.
6. Xác minh số lượng, sequence, thời gian và thuộc tính.
7. Tìm riêng sự kiện error.
8. Ghi bằng chứng và những giới hạn còn lại.

Báo cáo đề xuất:

```text
Host và môi trường:
Nguồn tệp:
Tên nguồn cấu hình:
Thời điểm phát dữ liệu:
lab_run:
Số sự kiện dự kiến / tìm thấy:
Thuộc tính đã xác minh:
Truy vấn tái hiện:
Lỗi hoặc giới hạn còn lại:
```

Không đưa khóa xác thực hoặc dữ liệu nhạy cảm vào báo cáo.

## 13. Tự kiểm tra kiến thức

1. Vì sao nên dùng một JSON object trên mỗi dòng cho bài thực hành này?
2. Dòng không có ký tự kết thúc gây vấn đề gì cho việc thu tệp?
3. Bật logs_enabled và khai báo nguồn tệp phục vụ hai trách nhiệm nào?
4. Service khác source ở ý nghĩa nào?
5. Vì sao cần phát sự kiện mới sau khi collector sẵn sàng?
6. Phân tích JSON khác ánh xạ status hoặc timestamp như thế nào?
7. JSON object khác chuỗi chứa JSON ở đâu?
8. Khi nào dùng @ trong truy vấn logs?
9. Vì sao cần kiểm tra quyền sau log rotation?
10. Những bằng chứng nào đủ để xác nhận ba sự kiện thử đã đi qua tuyến thu đúng?

Một tuyến JSON log đạt yêu cầu cần giữ được ranh giới sự kiện, cấu trúc và ngữ cảnh từ tệp đến nơi tìm kiếm. Khi bạn có thể tìm lại đúng đợt thử bằng một mã tham chiếu và kiểm tra từng thuộc tính, việc mở rộng sang log ứng dụng thực sẽ có nền tảng rõ ràng.