# Quản lý dịch vụ Agent và quyền truy cập tài nguyên

Datadog Agent cần hai điều kiện độc lập để thu dữ liệu: dịch vụ phải hoạt động và tài khoản chạy dịch vụ phải tiếp cận được nguồn dữ liệu. Agent có thể chạy nhưng không đọc được log; ngược lại, quyền đọc đúng cũng không giúp thu dữ liệu nếu dịch vụ đã dừng hoặc cấu hình chưa được áp dụng.

Bài học này hướng dẫn quản lý vòng đời Agent trên host, xác định danh tính chạy dịch vụ và xử lý quyền truy cập theo tài nguyên thực tế. Mục tiêu là duy trì đường metrics, logs và traces đáng tin cậy mà không cấp quyền rộng hơn nhu cầu.

## 1. Phân biệt người quản trị và tài khoản chạy Agent

Khi bạn dùng sudo hoặc mở PowerShell với quyền Administrator để khởi động Agent, đó là quyền thực hiện thao tác quản trị dịch vụ. Nó không có nghĩa mọi thành phần Agent chạy bằng danh tính của bạn.

Cần phân biệt:

| Định danh hoặc thành phần | Trách nhiệm |
|---|---|
| Người quản trị | Cài đặt, sửa cấu hình và quản lý dịch vụ theo quyền được giao |
| Trình quản lý dịch vụ | Khởi động, dừng và giám sát tiến trình theo cấu hình của hệ điều hành |
| Tài khoản chạy Agent | Đọc cấu hình, truy cập nguồn và thực hiện tác vụ thu thập |
| Thành phần bổ sung | Có thể có yêu cầu quyền riêng theo chức năng |
| Nguồn dữ liệu | Tệp, socket, endpoint, dịch vụ hoặc tài nguyên cần quan sát |

Ví dụ, một quản trị viên đọc được tệp log trong terminal nhưng Agent báo lỗi quyền. Không có mâu thuẫn: hai tiến trình có thể dùng hai danh tính và chính sách truy cập khác nhau.

Không nên đổi toàn bộ Agent sang chạy bằng tài khoản quản trị chỉ để làm một tệp log trở nên đọc được.

## 2. Ba lớp trạng thái cần kiểm tra

### 2.1. Trạng thái dịch vụ

Cho biết trình quản lý dịch vụ đang xem tiến trình là hoạt động, dừng hay khởi động lỗi. Đây là điểm bắt đầu khi Agent không chạy.

### 2.2. Trạng thái nội bộ Agent

Cho biết Agent và các chức năng thu thập đang hoạt động ra sao. Một số checks có thể lỗi trong khi tiến trình chính vẫn chạy.

### 2.3. Dữ liệu ở Datadog

Cho biết dữ liệu mới có thực sự đến đúng site và organization, với ngữ cảnh đúng hay không.

```mermaid
flowchart LR
    S[Dịch vụ hoạt động] --> A[Agent và checks hoạt động]
    A --> P[Đọc hoặc nhận được nguồn]
    P --> O[Xuất dữ liệu thành công]
    O --> D[Dữ liệu mới trong Datadog]
```

Sơ đồ là chuỗi điều kiện để điều tra. Mỗi chặng cần bằng chứng riêng; trạng thái tốt ở chặng trước chưa bảo đảm chặng sau đã thành công.

## 3. Quản lý dịch vụ trên Linux

Với Linux dùng systemd:

```bash
sudo systemctl status datadog-agent
sudo systemctl start datadog-agent
sudo systemctl stop datadog-agent
sudo systemctl restart datadog-agent
```

Để xem trạng thái Agent:

```bash
sudo datadog-agent status
```

Chọn một thao tác phù hợp, không chạy liên tiếp mọi lệnh như một kịch bản bảo trì. Hệ thống không dùng systemd cần lệnh quản lý dịch vụ tương ứng. [Datadog Agent on Linux](https://docs.datadoghq.com/agent/supported_platforms/linux/)

### 3.1. Dùng từng thao tác đúng mục đích

- **Start:** yêu cầu khởi động dịch vụ.
- **Stop:** yêu cầu dừng dịch vụ; telemetry từ tuyến đó có thể gián đoạn.
- **Restart:** dừng và khởi động lại để áp dụng hoặc phục hồi theo tình huống.
- **Status:** quan sát trạng thái mà không chủ động thay đổi vòng đời.

Trạng thái đang chạy và cấu hình tự khởi động khi máy khởi động lại là hai câu hỏi khác nhau. Khi bàn giao, cần xác nhận cả hai theo cơ chế quản lý của máy.

### 3.2. Kiểm tra danh tính thực tế

Trong môi trường systemd, có thể đọc thông tin dịch vụ:

```bash
systemctl show datadog-agent   --property=User,Group,MainPID,ActiveState,SubState
```

Thông tin này là đầu mối để xác định tài khoản và tiến trình liên quan. Một thuộc tính không có giá trị chưa đủ để suy ra mọi tiến trình con dùng cùng danh tính; cần kiểm tra cấu hình và tiến trình thực tế khi cần.

Không dựa hoàn toàn vào tên tài khoản ghi nhớ từ một môi trường khác. Bản cài, cấu hình tùy chỉnh và thành phần bổ sung có thể ảnh hưởng cách chạy.

## 4. Quản lý dịch vụ trên Windows

Mở PowerShell với quyền Administrator khi thực hiện thao tác quản lý:

```powershell
$agentBinary = Join-Path $env:ProgramFiles 'Datadog\Datadog Agent\bin\agent.exe'

& $agentBinary status
& $agentBinary start-service
& $agentBinary restart-service
& $agentBinary stopservice
```

Chạy lệnh phù hợp với nhu cầu; điều chỉnh đường dẫn nếu cài ở vị trí khác. Agent được quản lý qua Windows Service Control Manager. [Datadog Agent on Windows](https://docs.datadoghq.com/agent/supported_platforms/windows/)

### 4.1. Xem dịch vụ và danh tính chạy

Có thể dùng công cụ Services hoặc đọc thông tin dịch vụ bằng PowerShell:

```powershell
Get-CimInstance Win32_Service -Filter "Name='datadogagent'" |
    Select-Object Name, State, StartMode, StartName
```

`State` mô tả trạng thái hiện tại; `StartMode` mô tả cách khởi động; `StartName` là đầu mối về tài khoản chạy dịch vụ.

Một người có quyền chạy lệnh này không đồng nghĩa tài khoản dịch vụ có cùng quyền truy cập tài nguyên.

### 4.2. Tài khoản dịch vụ Windows

Theo cấu hình mặc định, trình cài tạo `ddagentuser` và áp dụng các nhóm, chính sách cần thiết cho việc chạy Agent. Nếu dùng tài khoản tùy chỉnh, nên dành riêng cho Agent thay vì dùng tài khoản cá nhân. Chính sách domain có thể ảnh hưởng quyền chạy dịch vụ. [Datadog Windows Agent User](https://docs.datadoghq.com/agent/guide/windows-agent-ddagent-user/)

Khi gặp lỗi đăng nhập dịch vụ, hãy kiểm tra danh tính, trạng thái thông tin xác thực và chính sách áp dụng. Không chỉ thử đổi mật khẩu hoặc mở rộng nhóm quyền mà chưa biết nguyên nhân.

## 5. Quản lý dịch vụ trên macOS

Agent dùng launchctl cho vòng đời dịch vụ:

```bash
sudo launchctl print system/com.datadoghq.agent
sudo launchctl kickstart system/com.datadoghq.agent
sudo launchctl kickstart -k system/com.datadoghq.agent
sudo launchctl kill SIGTERM system/com.datadoghq.agent
```

Xem trạng thái Agent:

```bash
sudo datadog-agent status
```

Tài khoản `_dd-agent` cần quyền truy cập các nguồn bổ sung được giám sát. [Datadog Agent on macOS](https://docs.datadoghq.com/agent/supported_platforms/osx/)

Chọn lệnh theo mục đích. Việc gửi tín hiệu kết thúc tiến trình và việc vô hiệu hóa cấu hình khởi động là các thao tác khác nhau; trình quản lý dịch vụ có thể có chính sách khởi động lại. Nếu cần ngừng thu thập dài hạn, phải xử lý theo cấu hình quản lý của môi trường.

## 6. Quyền cần thiết phụ thuộc tài nguyên

Không có một quyền duy nhất mang tên “đọc được mọi telemetry”. Mỗi nguồn có cách kiểm soát riêng.

| Tài nguyên | Nhu cầu truy cập thường gặp | Điều cần kiểm tra |
|---|---|---|
| Tệp log | Đọc nội dung và đi qua các thư mục cha | Quyền tệp, quyền thư mục, ACL và chính sách hệ thống |
| Tệp cấu hình | Đọc cấu hình; quyền sửa thuộc người hoặc công cụ quản lý | Tránh cho tiến trình không liên quan sửa cấu hình |
| Socket cục bộ | Kết nối hoặc sử dụng socket theo cơ chế nguồn | Chủ sở hữu, nhóm, ACL và phạm vi chức năng của socket |
| Endpoint metrics | Kết nối mạng và xác thực khi có yêu cầu | Địa chỉ, chính sách mạng và thông tin xác thực |
| Cơ sở dữ liệu | Thực hiện các truy vấn giám sát được phép | Tài khoản và quyền phía cơ sở dữ liệu |
| Dịch vụ hoặc sự kiện Windows | Truy cập giao diện hệ thống tương ứng | Nhóm, quyền dịch vụ và chính sách áp dụng |
| Tài nguyên container | Có đường nhìn thấy nguồn cùng quyền phù hợp | Mount, namespace và danh tính thực tế |

Quyền hệ điều hành và quyền của dịch vụ nguồn là hai lớp khác nhau. Chạy Agent bằng một tài khoản có nhiều quyền trên host không tự tạo ra quyền đọc cơ sở dữ liệu.

Tương tự, nhìn thấy đường dẫn trong container không có nghĩa tài khoản bên trong đọc được nội dung ở host.

## 7. Ví dụ Linux: Agent không đọc được log

Giả sử nguồn log được cấu hình tại:

```text
/var/log/learning-platform/application.log
```

Agent báo “permission denied” hoặc không tìm được nguồn theo mẫu cấu hình.

### 7.1. Xác nhận nguồn và quyền theo từng chặng

Trước hết, xác nhận:

1. Tệp thực sự tồn tại ở đúng đường dẫn.
2. Agent đang chạy trên đúng máy hoặc có đúng mount.
3. Tài khoản chạy collector đã được xác định.
4. Tài khoản đó có quyền đi qua các thư mục cha.
5. Tài khoản đó có quyền đọc tệp.
6. Chính sách hệ thống khác không chặn truy cập.

Có thể đọc quyền từng thành phần đường dẫn:

```bash
namei -l /var/log/learning-platform/application.log
```

Với tài khoản đã xác minh là `dd-agent`, phép kiểm tra đọc minh họa:

```bash
sudo -u dd-agent -- test -r /var/log/learning-platform/application.log
printf 'readable_exit_code=%s\n' "$?"
```

Mã 0 cho biết phép kiểm tra quyền đọc thành công trong ngữ cảnh đó. Thay tên tài khoản theo bản cài thực tế. Phép kiểm tra chưa mô phỏng đầy đủ mọi hạn chế mà dịch vụ có thể chịu, nên vẫn phải xem kết quả collector sau cùng.

### 7.2. Chọn cách cấp quyền hẹp

Những phương án cần đánh giá gồm nhóm dùng riêng cho nguồn log hoặc ACL dành cho tài khoản Agent. Lựa chọn phụ thuộc cách ứng dụng tạo tệp và chính sách của máy.

Không cần làm toàn bộ cây thư mục công khai hoặc cho mọi người quyền ghi chỉ để Agent đọc một tệp.

Với thư mục, quyền đi qua đường dẫn và quyền liệt kê nội dung có ý nghĩa khác nhau. Với tệp log thông thường, nhu cầu chính là đọc; không tự cấp quyền thực thi cho tệp log.

### 7.3. Kiểm tra sau log rotation

Một tệp mới được tạo có thể có quyền khác tệp cũ. Cần xem cả cấu hình tạo và xoay vòng log, rồi kiểm chứng với dữ liệu mới. Hướng dẫn xử lý log của Datadog cũng nhấn mạnh quyền đường dẫn và việc giữ quyền sau rotation. [Log Collection Troubleshooting Guide](https://docs.datadoghq.com/logs/guide/log-collection-troubleshooting-guide/)

Không chỉ sửa quyền tệp hiện tại rồi coi vấn đề đã được giải quyết lâu dài.

## 8. Ví dụ Windows: quyền đọc thư mục log

Giả sử logs nằm trong `C:\Apps\Learning\Logs`. Trước khi thay quyền, đọc ACL:

```powershell
Get-Acl -LiteralPath 'C:\Apps\Learning\Logs' |
    Format-List Owner, AccessToString
```

Hoặc dùng công cụ ACL:

```powershell
icacls 'C:\Apps\Learning\Logs'
```

Quy trình đề xuất:

1. Xác định đúng tài khoản chạy Agent.
2. Kiểm tra ACL của thư mục và tệp thực tế.
3. Phân biệt quyền được kế thừa với quyền được đặt riêng.
4. Cấp đúng quyền đọc và truy cập cần thiết trên nguồn được giao.
5. Xác nhận tệp mới cũng nhận quyền mong đợi.
6. Kiểm tra collector bằng log mới có kiểm soát.

Không cấp Full Control cho mọi người như một cách chẩn đoán. Nếu cần thay ACL, ghi rõ đối tượng được cấp, đường dẫn và khả năng kế thừa; chỉ thay trên phạm vi đã được giao.

Quyền trên một thư mục cha không bảo đảm mọi tệp con có cùng quyền nếu kế thừa bị tắt hoặc có quy tắc khác.

## 9. Cấu hình đúng nhưng vẫn bị từ chối

Mode hoặc ACL của tệp không phải lớp kiểm soát duy nhất.

Một số tình huống cần xem xét:

- Chính sách bắt buộc như SELinux hoặc AppArmor trên hệ thống có sử dụng.
- Hạn chế hoặc sandbox của dịch vụ.
- Nguồn nằm ngoài filesystem mà tiến trình thấy được.
- Mount chỉ cho thấy một phần đường dẫn.
- Chính sách domain ảnh hưởng tài khoản Windows.
- Nhóm mới chưa được phản ánh vào tiến trình đang chạy.
- Địa chỉ mạng đúng nhưng thông tin xác thực của nguồn đã hết hiệu lực.

Hãy xác định lớp chặn bằng thông báo và bằng chứng tương ứng. Không tắt toàn bộ chính sách hệ thống chỉ để thử một quyền đọc chưa được hiểu rõ.

Nếu việc thêm nhóm hoặc thay cấu hình yêu cầu khởi động lại để áp dụng, cần quản lý lần khởi động lại như một thay đổi vận hành, rồi kiểm chứng quyền thực tế sau đó.

## 10. Quản lý khởi động lại có bằng chứng

Restart có thể cần thiết để áp dụng thay đổi, nhưng không nên trở thành thao tác thay cho chẩn đoán.

Một quy trình thay đổi đề xuất:

### Trước thao tác

- Ghi lỗi hoặc lý do cần restart.
- Xác nhận host và dịch vụ đích.
- Xác định nguồn cấu hình cần áp dụng.
- Ghi thời điểm bắt đầu.
- Đánh giá khoảng gián đoạn telemetry trong phạm vi vận hành.

### Sau thao tác

1. Xác nhận dịch vụ trở lại hoạt động.
2. Đọc trạng thái nội bộ.
3. Xác nhận nguồn đã được đọc hoặc nhận.
4. Tạo dữ liệu thử mới trong phạm vi được phép.
5. Tìm dữ liệu mới ở đúng organization và môi trường.
6. Ghi kết quả và lỗi còn tồn tại.

Nếu restart chỉ làm lỗi biến mất tạm thời, cần tiếp tục tìm nguyên nhân như quyền tệp mới, cấu hình bị ghi đè hoặc nguồn ngắt kết nối.

Không mặc định toàn bộ dữ liệu trong thời gian Agent dừng sẽ được gửi bù. Hành vi phụ thuộc loại tín hiệu, nguồn và cơ chế đệm của tuyến thực tế.

## 11. Tài nguyên và đặc quyền của thành phần bổ sung

Một số chức năng có thể cần truy cập sâu hơn vào hệ điều hành, tiến trình, mạng hoặc tài nguyên container. Khi kích hoạt, cần đọc yêu cầu của đúng chức năng và phiên bản.

Bản thiết kế nên ghi:

| Nội dung | Câu hỏi phải trả lời |
|---|---|
| Mục tiêu | Tín hiệu nào cần thu và phục vụ câu hỏi nào? |
| Thành phần | Thành phần nào thực sự sử dụng quyền bổ sung? |
| Phạm vi | Chỉ nguồn nào được truy cập? |
| Tác động | Có thêm tài nguyên hoặc quyền nhạy cảm nào? |
| Kiểm chứng | Làm sao biết quyền đủ và chức năng hoạt động? |
| Thu hồi | Khi ngừng chức năng, quyền nào cần được gỡ? |

Một mount chỉ đọc không tự biến mọi nguồn thành ít nhạy cảm. Chẳng hạn, quyền đọc một giao diện quản trị hoặc socket có thể cho phép những khả năng rộng hơn việc đọc một tệp log thông thường. Cần xem chức năng của nguồn chứ không chỉ tên tùy chọn mount.

Cấp quyền nên theo từng chức năng được triển khai, không theo giả định “Agent cần tất cả để hoạt động”.

## 12. Bảng chẩn đoán nhanh

| Triệu chứng | Lớp cần kiểm tra trước | Câu hỏi tiếp theo |
|---|---|---|
| Dịch vụ không khởi động | Cấu hình và trình quản lý dịch vụ | Có lỗi định dạng, danh tính hoặc quyền chạy không? |
| Dịch vụ chạy nhưng một check lỗi | Nguồn và cấu hình check | Địa chỉ, quyền đọc, xác thực có đúng không? |
| Đọc được tệp bằng tài khoản cá nhân nhưng Agent không đọc được | Danh tính collector | Tài khoản và chính sách dịch vụ khác nhau thế nào? |
| Thu được trước rotation rồi ngừng | Quyền và đường dẫn của tệp mới | Cấu hình tạo tệp có giữ quyền mong đợi không? |
| Có log cũ nhưng không có log mới | Hoạt động nguồn và collector | Có sự kiện mới và collector còn theo đúng nguồn không? |
| Agent khỏe nhưng Datadog không có dữ liệu mới | Đường gửi và phạm vi xem | Site, organization, mạng, xác thực, thời gian có đúng không? |
| Thêm nhóm nhưng chưa thay đổi hành vi | Danh tính tiến trình đang chạy | Thay đổi đã được áp dụng vào tiến trình chưa? |
| Quyền tệp có vẻ đúng nhưng vẫn bị chặn | Chính sách bổ sung | Có sandbox, mount hoặc kiểm soát bắt buộc nào liên quan? |

## 13. Bài tập: khắc phục một nguồn log không đọc được

### Bối cảnh

Một host thực hành có Agent hoạt động. Ứng dụng tạo logs trong một thư mục riêng. Bạn được giao quyền kiểm tra và sửa phạm vi đó.

### Bước 1: Ghi hiện trạng

Ghi hệ điều hành, cách quản lý dịch vụ, tài khoản chạy collector, đường dẫn nguồn và thông báo lỗi. Không thay quyền trước khi có hiện trạng.

### Bước 2: Xác minh nguồn mới

Tạo một sự kiện thử thông qua ứng dụng hoặc cơ chế được giao. Xác nhận log mới thực sự được ghi. Không đưa bí mật vào thông điệp thử.

### Bước 3: Kiểm tra quyền

Đối chiếu danh tính Agent với quyền tệp, thư mục và lớp chính sách liên quan. Ghi rõ chặng nào bị từ chối.

### Bước 4: Sửa tối thiểu

Chọn nhóm hoặc ACL phù hợp với mô hình máy. Chỉ cấp khả năng cần thiết trên nguồn được giao, đồng thời xem quyền của tệp mới sau rotation.

### Bước 5: Áp dụng và kiểm chứng

Nếu cần restart, ghi thời điểm và dùng lệnh của nền tảng. Sau đó xác nhận dịch vụ, collector và dữ liệu mới trong Datadog.

### Bước 6: Bàn giao

Báo cáo cần có:

- Nguyên nhân và bằng chứng.
- Danh tính dùng để thu thập.
- Phạm vi quyền đã thay đổi.
- Kết quả với tệp hiện tại và tệp mới.
- Thời điểm kiểm chứng trong Datadog.
- Nguồn cấu hình cần duy trì để lỗi không quay lại.

Một báo cáo “đã chmod và chạy được” chưa đủ để biết đã sửa đúng và có thể duy trì hay chưa.

## 14. Tự kiểm tra kiến thức

1. Quyền chạy lệnh quản trị dịch vụ khác quyền của tiến trình Agent ở đâu?
2. Vì sao dịch vụ đang chạy chưa chứng minh dữ liệu đã đến Datadog?
3. Start, stop, restart và cấu hình khởi động cùng hệ điều hành khác nhau như thế nào?
4. Vì sao cần kiểm tra tài khoản thực tế thay vì đoán từ một bản cài khác?
5. Khi đọc tệp log trên Linux, quyền thư mục cha có vai trò gì?
6. Tại sao thay quyền tệp hiện tại có thể không giải quyết lỗi sau rotation?
7. Một ACL đúng có loại trừ khả năng bị lớp chính sách khác chặn không?
8. Vì sao quyền đọc socket có thể cần được đánh giá khác quyền đọc tệp log?
9. Cần xác nhận những gì sau một lần restart Agent?
10. Làm thế nào chứng minh quyền đã đủ mà không mở rộng ngoài mục tiêu thu thập?

Quản lý Agent hiệu quả là kết nối được trạng thái dịch vụ, danh tính tiến trình, quyền của nguồn và bằng chứng dữ liệu mới. Khi từng lớp được kiểm chứng, việc bảo trì và xử lý lỗi sẽ có phạm vi rõ ràng hơn.