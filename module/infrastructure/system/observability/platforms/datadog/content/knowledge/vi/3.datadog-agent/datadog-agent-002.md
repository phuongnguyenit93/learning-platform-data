# Cài đặt Agent trên Linux, Windows và macOS

Cài Datadog Agent gồm ba kết quả cần đạt: phần mềm được cài đúng nền tảng, dịch vụ Agent chạy được và telemetry xuất hiện trong đúng organization. Một thông báo cài đặt thành công mới xác nhận một phần của hành trình này.

Bài học hướng dẫn cài Agent trực tiếp trên host Linux, Windows và macOS, sau đó kiểm chứng từ máy đến Datadog. Các lệnh quản lý bên dưới dành cho mô hình cài trên host, không áp dụng nguyên xi cho Agent chạy trong Docker hoặc Kubernetes.

## 1. Chuẩn bị trước khi cài

Ghi lại một bảng triển khai nhỏ:

| Thông tin | Ví dụ minh họa | Mục đích |
|---|---|---|
| Máy được giao | máy thực hành của nhóm | Xác định đúng đích cài |
| Hệ điều hành và phiên bản | phiên bản Linux, Windows hoặc macOS thực tế | Chọn gói tương thích |
| Kiến trúc CPU | x86-64 hoặc ARM64 theo máy | Tránh chọn sai bản cài |
| Organization nhận dữ liệu | organization thực hành | Tránh gửi nhầm phạm vi |
| Site | site mà organization sử dụng | Chọn đúng đích tiếp nhận |
| Môi trường | staging hoặc môi trường học | Phân biệt với production |
| Chủ sở hữu | nhóm vận hành liên quan | Có người chịu trách nhiệm |
| Phiên bản Agent dự định | phiên bản đã được chọn | Có cơ sở tái hiện và quản lý nâng cấp |

Kiểm tra bảng hỗ trợ hiện hành thay vì suy ra rằng mọi phiên bản của ba hệ điều hành đều chạy được cùng một bản Agent. Hỗ trợ còn phụ thuộc kiến trúc CPU và phiên bản Agent. [Supported Platforms](https://docs.datadoghq.com/agent/supported_platforms/)

Trước khi cài vào một máy đang được quản lý, xác nhận máy đã có Agent hay chưa và cấu hình hiện tại do ai duy trì. Không tạo một phương thức quản lý thứ hai khiến cấu hình thủ công bị công cụ tự động ghi đè.

## 2. Xác định API key và site

Agent sử dụng API key để gắn dữ liệu với organization. Cấu hình kết nối cũng cần site phù hợp. Datadog cung cấp luồng cài đặt trong Fleet Automation để tạo hướng dẫn theo nền tảng. [Getting Started with the Agent](https://docs.datadoghq.com/getting_started/agent/)

Chuẩn bị API key qua cơ chế bí mật được tổ chức cho phép. Trong tài liệu và ghi chú, dùng tham chiếu bí mật thay vì ghi giá trị thực.

Cần phân biệt:

- Tên dịch vụ và tag môi trường mô tả dữ liệu.
- Site cùng thông tin xác thực quyết định đích và phạm vi tiếp nhận.
- Việc chọn một organization trong trình duyệt không tự sửa Agent đã cài trên máy.

Một máy gửi dữ liệu thành công nhưng vào organization khác vẫn chưa đạt yêu cầu triển khai.

## 3. Quy trình chung cho ba hệ điều hành

Quy trình thực hành đề xuất:

1. Mở đúng site và organization trong Datadog.
2. Vào luồng cài Agent, chọn đúng hệ điều hành và mô hình host.
3. Chọn các chức năng đúng với phạm vi bài thực hành.
4. Kiểm tra đích gửi, cách cung cấp bí mật và yêu cầu quyền.
5. Chạy trình cài hoặc lệnh được sinh trên máy được giao.
6. Kiểm tra dịch vụ và trạng thái nội bộ Agent.
7. Xác nhận dữ liệu mới trong Datadog.
8. Ghi bằng chứng đã cài và cấu hình cần bàn giao.

Đối với lần cài đầu tiên, nên giữ phạm vi đủ rõ để kiểm chứng. Chẳng hạn, hoàn tất metrics host trước, rồi mới cấu hình thêm nguồn logs hoặc instrumentation ứng dụng theo mục tiêu tiếp theo.

Không coi việc chọn thêm mọi chức năng là một phần bắt buộc của cài Agent cơ bản. Mỗi chức năng có thể cần cấu hình, quyền và tài nguyên riêng.

## 4. Cài đặt trên Linux

### 4.1. Chọn phương thức theo bản phân phối

Trong Fleet Automation, chọn Linux và làm theo script được sinh cho môi trường. Trên Linux dùng systemd, có thể kiểm tra và khởi động lại bằng:

```bash
sudo systemctl status datadog-agent
sudo datadog-agent status

# Sau khi sửa cấu hình, khi cần áp dụng lại:
sudo systemctl restart datadog-agent
```

Không dùng systemctl cho hệ thống không có systemd; chọn lệnh quản lý dịch vụ phù hợp với nền tảng đó. [Datadog Agent on Linux](https://docs.datadoghq.com/agent/supported_platforms/linux/)

### 4.2. Cách thực hiện trên máy thực hành

1. Đăng nhập đúng máy đích.
2. Kiểm tra hệ điều hành và kiến trúc CPU.
3. Chuẩn bị quyền cài gói và quản lý dịch vụ theo quy trình máy.
4. Lấy hướng dẫn cài từ organization đích.
5. Xem lệnh trước khi chạy, đặc biệt phần đích gửi và thông tin xác thực.
6. Thực hiện cài đặt và giữ lại kết quả không chứa bí mật.
7. Kiểm tra trạng thái dịch vụ.
8. Kiểm tra trạng thái Agent rồi mới chuyển sang giao diện Datadog.

Không dùng lệnh cài dành cho một họ bản phân phối chỉ vì tên “Linux” giống nhau. Nếu chọn phương án quản lý bằng repository hoặc công cụ cấu hình, cần hoàn tất các điều kiện của phương án đó; một lệnh cài gói đơn lẻ không tự tạo toàn bộ cấu hình kết nối.

### 4.3. Phân biệt hai tầng trạng thái

Dịch vụ đang chạy cho biết tiến trình được hệ điều hành quản lý và chưa dừng tại thời điểm kiểm tra. Trạng thái Agent giúp xem những thành phần bên trong, các kiểm tra đang chạy và lỗi liên quan.

Một tiến trình có thể chạy nhưng không gửi được dữ liệu. Vì vậy, không dừng kiểm chứng ở trạng thái dịch vụ.

## 5. Cài đặt trên Windows

Fleet Automation cung cấp luồng cài cho Windows. Có thể dùng MSI chính thức, mở trình cài với quyền Administrator, nhập thông tin được yêu cầu rồi hoàn tất. Thư mục chương trình mặc định là `%ProgramFiles%\Datadog\Datadog Agent`. Agent thường chạy dưới `ddagentuser`.

Mở PowerShell với quyền Administrator để xem trạng thái:

```powershell
& "$env:ProgramFiles\Datadog\Datadog Agent\bin\agent.exe" status
```

Có thể kiểm tra dịch vụ `DatadogAgent` trong Services. Nếu đã có `datadog.yaml` hợp lệ, cấu hình đó được ưu tiên hơn các tùy chọn dòng lệnh của trình cài. [Datadog Agent on Windows](https://docs.datadoghq.com/agent/supported_platforms/windows/)

### 5.1. Quy trình kiểm chứng trên Windows

1. Ghi nhận bản cài đã chọn và máy đích.
2. Hoàn tất trình cài bằng phương thức được giao.
3. Kiểm tra dịch vụ có hoạt động không.
4. Chạy lệnh trạng thái bằng đường dẫn thực tế.
5. Đối chiếu organization, site và tag trong cấu hình được quản lý.
6. Xác nhận host và dữ liệu mới trong Datadog.

Nếu chọn thư mục khác mặc định, cần điều chỉnh đường dẫn lệnh theo nơi thực sự cài. Một lỗi “không tìm thấy agent.exe” chưa chứng minh phần mềm chưa được cài; có thể chỉ là đường dẫn không khớp.

### 5.2. Lưu ý khi cài lại hoặc sửa bản cài

Đọc cấu hình đang được sử dụng trước khi quyết định cài lại. Nếu thông tin kết nối cũ vẫn được giữ, chạy lại trình cài có thể không tạo ra cấu hình mới như kỳ vọng.

Cần phân biệt:

- Lỗi trình cài.
- Lỗi dịch vụ.
- Lỗi quyền đọc nguồn dữ liệu.
- Lỗi kết nối hoặc xác thực.
- Lỗi bộ lọc khi xem dữ liệu.

Mỗi nhóm có bằng chứng và cách xử lý khác nhau; cài lại không phải phép kiểm tra chung cho tất cả.

## 6. Cài đặt trên macOS

Chọn macOS trong Fleet Automation và chạy script được sinh. Agent được cài dưới `/opt/datadog-agent`; tài khoản `_dd-agent` cần quyền đọc những nguồn bổ sung mà bạn muốn giám sát.

Vòng đời dịch vụ được quản lý bằng launchctl:

```bash
sudo launchctl print system/com.datadoghq.agent
sudo datadog-agent status

# Khi cần khởi động lại sau thay đổi:
sudo launchctl kickstart -k system/com.datadoghq.agent
```

Không thay lệnh launchctl bằng systemctl của Linux. [Datadog Agent on macOS](https://docs.datadoghq.com/agent/supported_platforms/osx/)

### 6.1. Chọn đúng kiến trúc

Máy Mac có thể dùng những kiến trúc CPU khác nhau. Hãy chọn bản cài được hỗ trợ cho máy thực tế, không suy ra từ tên hệ điều hành.

Với máy dùng để phát triển, cần ghi nhận việc ngủ máy hoặc ngắt mạng có thể làm hoạt động gửi dữ liệu không liên tục. Khoảng trống dữ liệu cần được đánh giá theo trạng thái của máy, không mặc định là lỗi SaaS.

### 6.2. Kiểm chứng quyền nguồn bổ sung

Khi bắt đầu thu logs hoặc giám sát một nguồn ngoài phạm vi cài cơ bản, cần xác định tài khoản chạy Agent có đọc được nguồn đó không.

Việc người đang đăng nhập mở được một tệp không chứng minh Agent có cùng quyền. Kiểm chứng phải theo danh tính và cơ chế mà dịch vụ thực sự sử dụng.

## 7. Các vị trí cấu hình quan trọng

| Nền tảng | Cấu hình chính | Thư mục integration |
|---|---|---|
| Linux | `/etc/datadog-agent/datadog.yaml` | `/etc/datadog-agent/conf.d/` |
| Windows | `%ProgramData%\Datadog\datadog.yaml` | `%ProgramData%\Datadog\conf.d` |
| macOS | `/opt/datadog-agent/etc/datadog.yaml` | `/opt/datadog-agent/etc/conf.d/` |

Cấu hình chính phục vụ thiết lập cấp host. Mỗi integration có cấu hình riêng trong thư mục tương ứng, thường kèm tệp ví dụ để tham khảo. [Agent Configuration Files](https://docs.datadoghq.com/agent/configuration/agent-configuration-files/)

### 7.1. Ví dụ cấu hình để đọc hiểu

Đoạn sau minh họa cấu trúc thường cần xác định:

```yaml
api_key: "<API_KEY_DO_CO_CHE_BI_MAT_CUNG_CAP>"
site: "<SITE_CUA_ORGANIZATION>"
tags:
  - env:staging
  - team:learning-platform
```

Đây là mẫu để đọc hiểu, có placeholder nên không chạy được nguyên trạng. Tham chiếu cách cấu hình hiện hành của nền tảng trước khi áp dụng; không đặt thêm một khóa trùng lặp vào tệp đã có cấu hình.

Các tag được chọn nên giúp xác định môi trường và trách nhiệm. Không đưa mật khẩu, token, địa chỉ cá nhân hoặc định danh có quá nhiều giá trị vào tag host.

### 7.2. Quản lý thay đổi

Trước khi chỉnh cấu hình:

1. Xác định nguồn quản lý cấu hình thực sự.
2. Ghi nhận thay đổi dự định.
3. Chỉ sửa những tùy chọn cần thiết.
4. Kiểm tra định dạng và áp dụng theo cơ chế nền tảng.
5. Kiểm chứng cấu hình đang chạy và dữ liệu đầu ra.

Nếu một công cụ cấu hình đang quản lý máy, hãy thay ở nguồn quản lý được giao. Sửa trực tiếp trên host có thể chỉ tồn tại đến lần đồng bộ tiếp theo.

## 8. Kiểm chứng cài đặt từ đầu đến cuối

Cần ba lớp bằng chứng:

```mermaid
flowchart LR
    A[Gói hoặc chương trình đã cài] --> B[Dịch vụ và Agent hoạt động]
    B --> C[Dữ liệu mới đến đúng Datadog]
    C --> D[Host, tag và phạm vi đúng]
```

### 8.1. Kiểm chứng tại máy

CLI có các lệnh như `status`, `version` và `hostname`. Lệnh status cho biết thông tin Agent và các kiểm tra; hãy đọc phần lỗi thay vì chỉ xác nhận lệnh trả ra văn bản. Các lệnh có thể xem thêm qua `--help`. [Agent Commands](https://docs.datadoghq.com/agent/configuration/agent-commands/)

Ghi lại phiên bản và danh tính host mà Agent sử dụng. Điều này giúp tránh tìm nhầm tên máy ở phía Datadog.

Không mặc định hostname do người dùng đoán sẽ giống hệt danh tính cuối cùng mà Agent báo.

### 8.2. Kiểm chứng tại Datadog

Trong đúng site và organization:

1. Chọn khoảng thời gian gần hiện tại.
2. Tìm host bằng danh tính đã xác nhận.
3. Kiểm tra có dữ liệu mới, không chỉ dữ liệu lịch sử.
4. Kiểm tra tag môi trường và nhóm.
5. Mở một góc nhìn tài nguyên để xác nhận tín hiệu có ý nghĩa.

Một host xuất hiện trong danh sách nhưng không có điểm dữ liệu mới chưa đủ để xác nhận đường gửi hiện tại hoạt động.

### 8.3. Phân biệt cài Agent với quan sát ứng dụng

Sau bước này, bạn mới xác nhận một tuyến thu thập host hoạt động. Logs và traces còn cần nguồn phát và cấu hình tương ứng.

Ví dụ:

- Muốn có log ứng dụng, cần xác định nguồn log và tuyến thu.
- Muốn có traces, cần instrumentation phù hợp với ứng dụng và đường xuất dữ liệu.
- Muốn có tín hiệu của một dịch vụ cụ thể, cần cấu hình integration phù hợp.

Không kết luận toàn bộ ứng dụng đã được quan sát chỉ vì biểu đồ CPU có dữ liệu.

## 9. Kết nối mạng và môi trường hạn chế Internet

Tải và cài gói là một đường kết nối; gửi telemetry sau khi cài là một đường khác. Một máy có thể tải được trình cài nhưng không gửi được dữ liệu.

Hướng dẫn chính thức cho môi trường hạn chế Internet nêu các đích repository và khóa ký phục vụ cài đặt, cùng lựa chọn proxy khi phù hợp. Danh sách cần thiết phụ thuộc nền tảng và phương thức cài. [Installing on a Server with Limited Internet Connectivity](https://docs.datadoghq.com/agent/guide/installing-the-agent-on-a-server-with-limited-internet-connectivity/)

Quy trình chẩn đoán đề xuất:

- Xác định lỗi đang ở giai đoạn tải gói, cài gói, khởi động hay xuất dữ liệu.
- Kiểm tra DNS, proxy, xác thực và chính sách mạng ở giai đoạn đó.
- Đối chiếu đích cần truy cập với site và chức năng thực sự sử dụng.
- Chỉ thay đổi cấu hình cần thiết theo phạm vi mạng được giao.

Không xử lý một lỗi kết nối bằng cách tắt toàn bộ kiểm soát mạng hoặc bỏ qua kiểm tra TLS mà chưa xác định nguyên nhân.

## 10. Những lỗi thường gặp

| Hiện tượng | Giả thuyết cần kiểm tra | Bằng chứng hữu ích |
|---|---|---|
| Trình cài không hoàn tất | Thiếu quyền, gói không phù hợp, đường tải bị chặn | Thông báo và log cài đặt |
| Dịch vụ không chạy | Cấu hình lỗi hoặc lỗi khởi động | Trạng thái dịch vụ và log Agent |
| Dịch vụ chạy nhưng không có dữ liệu | Sai site, xác thực, mạng hoặc phạm vi xem | Agent status và cấu hình đích |
| Có host nhưng thiếu log ứng dụng | Chưa cấu hình nguồn hoặc thiếu quyền đọc | Cấu hình tuyến log và lỗi đọc |
| Có metrics nhưng chưa có traces | Chưa instrument hoặc chưa có đường xuất traces phù hợp | Cấu hình và trạng thái instrumentation |
| Host mang môi trường sai | Tag tại nguồn hoặc cấu hình quản lý chưa đúng | Giá trị thực trên dữ liệu mới |
| Cấu hình tự quay về giá trị cũ | Có hệ thống khác quản lý cấu hình | Nguồn cấu hình và lịch đồng bộ |
| Không tìm thấy lệnh Agent | Đường dẫn hoặc cách cài khác dự kiến | Nơi cài thực tế và tài liệu nền tảng |

Hãy thay đổi một giả thuyết có bằng chứng mỗi lần. Nếu cài lại, cần ghi lý do cài lại và cấu hình nào được kỳ vọng thay đổi, tránh làm mất dấu nguyên nhân ban đầu.

## 11. Thực hành trên một nền tảng được giao

Không cần có đủ ba hệ điều hành để hoàn thành phần thực hành. Chọn nền tảng được cấp; hai nền tảng còn lại dùng để so sánh cách quản lý.

### Bước 1: Ghi đầu vào

Ghi hệ điều hành, kiến trúc CPU, phiên bản Agent dự định, site, organization, môi trường và chủ sở hữu. Với bí mật, chỉ ghi tham chiếu.

### Bước 2: Cài theo hướng dẫn đúng nền tảng

Lấy lệnh hoặc trình cài từ nguồn chính thức phù hợp organization. Đọc các tùy chọn trước khi chạy trên máy thực hành.

### Bước 3: Kiểm tra cục bộ

Ghi trạng thái dịch vụ, phiên bản, hostname và những lỗi còn tồn tại. Không đưa giá trị bí mật hoặc toàn bộ đầu ra chưa kiểm tra vào báo cáo.

### Bước 4: Kiểm tra từ Datadog

Xác nhận dữ liệu mới trong một khoảng thời gian đã ghi rõ. Kiểm tra organization và tag, rồi lưu thông tin có thể tái hiện.

### Bước 5: Đánh giá kết quả

Một báo cáo đạt yêu cầu nên có:

| Mục | Kết quả mong đợi |
|---|---|
| Phần mềm | Cài đúng nền tảng và bản đã chọn |
| Dịch vụ | Hoạt động tại thời điểm kiểm tra |
| Trạng thái Agent | Không còn lỗi chặn tuyến thu cơ bản |
| Đích nhận | Đúng site và organization |
| Dữ liệu | Có telemetry mới từ đúng host |
| Ngữ cảnh | Môi trường và chủ sở hữu đúng |
| Bàn giao | Có nguồn quản lý cấu hình và người phụ trách |
| Giới hạn | Nêu rõ logs, APM hoặc integration nào chưa được triển khai |

### Bước 6: Ghi kế hoạch duy trì

Xác định ai quản lý nâng cấp, thay khóa và xử lý khi host ngừng hoạt động. Nếu máy thực hành sẽ bị loại bỏ, ghi cách bàn giao hoặc kết thúc thu thập theo quy trình được giao.

Không để một bản cài thử tồn tại vô thời hạn chỉ vì bài thực hành đã kết thúc.

## 12. Tự kiểm tra kiến thức

1. Ba bằng chứng nào cần có để xác nhận cài Agent thành công?
2. Vì sao cần kiểm tra cả hệ điều hành và kiến trúc CPU?
3. API key và site phục vụ vai trò gì trong cấu hình?
4. Trạng thái dịch vụ khác trạng thái nội bộ Agent ở đâu?
5. Linux dùng systemd và macOS dùng cơ chế quản lý dịch vụ khác nhau như thế nào?
6. Nếu Windows dùng đường cài khác mặc định, cần điều chỉnh thao tác gì?
7. Vì sao dữ liệu lịch sử không chứng minh nguồn hiện tại đang gửi thành công?
8. Cài Agent xong có tự bảo đảm logs và APM của ứng dụng đã hoạt động không?
9. Khi cấu hình bị ghi đè, cần xác định điều gì trước khi sửa tiếp?
10. Một báo cáo cài đặt nên chứa những bằng chứng nào và tránh chứa thông tin gì?

Kết quả của bài học là một host có đường telemetry được kiểm chứng, cùng hiểu biết về cách quản lý Agent trên từng nền tảng. Từ nền tảng đó, bạn có thể bổ sung integrations, logs và traces theo mục tiêu quan sát tiếp theo.