# Tổ chức datadog.yaml, conf.d và cấu hình integration

Datadog Agent có thể thu thập dữ liệu từ hệ điều hành, ứng dụng, logs và các dịch vụ được tích hợp. Để cấu hình dễ hiểu, cần phân biệt hai phạm vi: cấu hình hoạt động chung của Agent và cấu hình cho từng nguồn hoặc integration.

`datadog.yaml` thường chứa các thiết lập chung. Thư mục `conf.d` chứa cấu hình theo integration hoặc nguồn dữ liệu. Cách tổ chức này giúp biết một thay đổi ảnh hưởng toàn Agent hay chỉ một nguồn, kiểm tra đúng nơi khi dữ liệu thiếu và quản lý cấu hình khi số integration tăng.

Trong bài, ví dụ sử dụng một môi trường học với `env:lab`, một HTTP endpoint thử và một file JSON log. Các đường dẫn là ví dụ cho Agent được cài trực tiếp trên máy; cần đối chiếu cách đóng gói, hệ điều hành và cấu hình triển khai thực tế.

## 1. Mô hình hai lớp cấu hình

```text
Cấu hình chung của Agent
└─ datadog.yaml
   ├─ Điểm đến Datadog và các thiết lập chung
   ├─ Ngữ cảnh môi trường và tag dùng chung
   └─ Bật hoặc cấu hình các khả năng thu thập liên quan

Cấu hình theo nguồn hoặc integration
└─ conf.d/
   ├─ http_check.d/conf.yaml
   ├─ postgres.d/conf.yaml
   └─ learning_app.d/conf.yaml
```

Tên `learning_app.d` ở đây là nhóm cấu hình nguồn log tùy chọn. Nó không tự tạo ra một integration check tên `learning_app` chỉ vì thư mục đã tồn tại. Muốn chạy một check, Agent phải có check hoặc integration tương ứng được hỗ trợ và cài đặt phù hợp.

Một cách phân chia trách nhiệm dễ nhớ:

| Câu hỏi cấu hình | Phạm vi thường liên quan |
| --- | --- |
| Agent gửi đến site nào? | Cấu hình chung hoặc biến môi trường tương ứng |
| API key được cung cấp bằng cách nào? | Cơ chế bí mật cùng cấu hình khởi chạy Agent |
| Agent thuộc môi trường nào? | Ngữ cảnh chung hoặc cấu hình workload phù hợp |
| Có bật thu thập logs không? | Thiết lập chung của logs |
| Đọc file log nào, gắn service gì? | Cấu hình nguồn logs |
| HTTP endpoint nào cần kiểm tra? | Instance của HTTP Check |
| Database nào cần quan sát và dùng quyền gì? | Instance của integration database |
| Có những tag riêng nào cho một nguồn? | Cấu hình nguồn hoặc instance hỗ trợ tag |

Phạm vi chính xác của mỗi tùy chọn do integration và Agent quy định. Không chuyển một khóa sang file khác chỉ vì tên khóa có vẻ phù hợp.

## 2. Xác định đúng thư mục cấu hình đang được dùng

Với cách cài đặt Agent thông dụng trên Linux, cấu trúc thường gặp là:

```text
/etc/datadog-agent/
├─ datadog.yaml
└─ conf.d/
   ├─ http_check.d/
   │  └─ conf.yaml
   └─ learning_app.d/
      └─ conf.yaml
```

Trên Windows, thư mục cấu hình thường nằm dưới `%ProgramData%\Datadog`. Với container, Kubernetes hoặc một cách đóng gói khác, cấu hình có thể được tạo từ biến môi trường, volume, ConfigMap, chart values hoặc công cụ quản lý triển khai.

Điều cần xác định là **Agent đang chạy đọc cấu hình từ đâu**. Một file đúng nội dung nhưng đặt ngoài đường dẫn mà tiến trình sử dụng sẽ không có tác dụng.

### 2.1. Phân biệt file nguồn và file được sinh ra

Trong hệ thống có quản lý cấu hình, có thể tồn tại nhiều bản:

```text
Repository hoặc mẫu cấu hình
  → công cụ triển khai
  → file trên máy hoặc volume
  → cấu hình Agent thực sự nạp
```

Sửa trực tiếp file được sinh ra có thể có tác dụng tạm thời nhưng bị ghi đè ở lần triển khai tiếp theo. Sửa mẫu trong repository nhưng chưa triển khai cũng chưa thay đổi Agent đang chạy.

Khi xử lý sự cố, ghi rõ lớp đã kiểm tra: nguồn cấu hình, file hiện diện trên máy hay cấu hình đang có hiệu lực.

### 2.2. File mẫu không đồng nghĩa nguồn đã được bật

Các integration thường có file mẫu để tham khảo. Sự hiện diện của một file như `conf.yaml.example` chưa chứng minh có instance đang hoạt động.

Một số integration còn có cấu hình mặc định hoặc cơ chế tự phát hiện riêng. Vì vậy, không suy ra trạng thái chỉ từ tên một file. Cần dùng kết quả kiểm tra cấu hình và trạng thái Agent để biết nguồn nào thực sự được nạp.

Không tạo nhiều bản sao có đuôi YAML trong thư mục cấu hình để làm “backup” khi chưa biết cách Agent khám phá file. Bản sao có thể được hiểu là một cấu hình bổ sung. Bản lưu nên được quản lý ngoài phạm vi nạp cấu hình, theo quy trình của môi trường.

## 3. Tổ chức datadog.yaml

### 3.1. Giữ các thiết lập chung rõ ràng

Ví dụ minh họa một phần cấu hình chung:

```yaml
# Thay bằng site phù hợp với organization đang sử dụng.
site: "<DATADOG_SITE>"

env: lab

tags:
  - team:learning
  - purpose:training

logs_enabled: true
```

`<DATADOG_SITE>` là chỗ giữ chỗ, phải được thay bằng giá trị hợp lệ của môi trường. Không sử dụng nguyên placeholder làm cấu hình hoạt động.

Ví dụ không ghi API key vào file. Một cách triển khai có thể cấp API key qua biến `DD_API_KEY` bằng hệ thống quản lý bí mật. Các cơ chế khác được Agent hỗ trợ cũng có thể được dùng theo thiết kế của tổ chức.

`logs_enabled: true` bật khả năng thu thập logs ở phạm vi tương ứng. Để thu một file cụ thể, vẫn cần cấu hình nguồn và quyền đọc. Bật tính năng chung không tự làm Agent đọc mọi file ứng dụng.

### 3.2. Chỉ đưa ngữ cảnh thật sự dùng chung vào cấu hình chung

Một host có thể chạy nhiều service. Tag nhóm vận hành hoặc mục đích máy có thể là chung; service của từng nguồn có thể khác nhau.

Ví dụ, host có `team:platform` nhưng chứa cả `checkout-api` và `inventory-api`. Nếu gán mọi dữ liệu là cùng một service chỉ để cấu hình ngắn hơn, truy vấn và tương quan có thể sai.

`env` chung phù hợp khi phạm vi Agent đại diện cho một môi trường nhất quán. Nếu Agent quan sát workload ở nhiều phạm vi, cần thiết kế cách cấp ngữ cảnh theo khả năng của từng nguồn và nền tảng, tránh giá trị môi trường mâu thuẫn.

### 3.3. Tổ chức nội dung theo mục đích

Khi file dài hơn, có thể nhóm các thiết lập bằng comment:

```yaml
# Điểm đến
site: "<DATADOG_SITE>"

# Ngữ cảnh
 env_placeholder: "KHONG_SU_DUNG_DONG_NAY"
```

Đoạn trên cố ý cho thấy một lỗi dễ xảy ra: thụt lề ở khóa cấp cao và một khóa không thuộc schema. Không dùng nó làm cấu hình. Trong file hoạt động, các khóa cấp cao phải đặt đúng mức thụt lề và mọi khóa phải là tùy chọn thực sự được hỗ trợ.

Một phiên bản có thể dùng làm mẫu tổ chức là:

```yaml
# Điểm đến
site: "<DATADOG_SITE>"

# Ngữ cảnh
env: lab
tags:
  - team:learning

# Logs
logs_enabled: true
```

Comment nên giải thích lý do hoặc trách nhiệm, chẳng hạn ai quản lý điểm đến và nguồn nào cấp API key. Tránh comment chứa giá trị bí mật hoặc mô tả đã lỗi thời so với cấu hình.

## 4. Tổ chức conf.d theo integration

Cấu trúc phổ biến cho một integration là:

```text
conf.d/
└─ <integration_name>.d/
   └─ conf.yaml
```

Một file integration check thường có các phần như:

```yaml
init_config: {}

instances:
  - # Cấu hình instance thứ nhất
  - # Cấu hình instance thứ hai nếu cần
```

Đây chỉ là hình dạng khái quát; các mục trong `instances` phải là cấu hình hợp lệ theo check cụ thể. Không dùng một phần tử danh sách chỉ có comment như một instance hoàn chỉnh.

| Thành phần | Vai trò thường gặp |
| --- | --- |
| `init_config` | Thiết lập khởi tạo ở phạm vi check, theo schema của integration |
| `instances` | Danh sách các mục tiêu hoặc cấu hình riêng của check |
| `logs` | Danh sách nguồn logs, nếu cấu hình đó có phần thu logs |

Không phải integration nào cũng dùng cùng khóa hoặc có cùng ý nghĩa cho `init_config`. Những trường như `host`, `port`, `username`, `url` hoặc `timeout` phải được lấy theo schema của integration tương ứng.

### 4.1. Một integration, nhiều instance

Ví dụ, HTTP Check có thể kiểm tra hai endpoint khác nhau. Mỗi endpoint là một instance với thông số riêng. Điều này khác với cài hai Agent độc lập chỉ để quan sát hai địa chỉ.

Tuy nhiên, nhiều instance trỏ về cùng một nguồn ngoài ý muốn có thể tạo thu thập lặp hoặc tăng tải lên nguồn. Khi thêm cấu hình, cần kiểm tra danh sách instance hiệu lực, nhất là khi có cả cấu hình tĩnh và tự động phát hiện.

### 4.2. Cấu hình không thay thế mã integration

Tạo thư mục `postgres.d` hoặc `http_check.d` chỉ là một phần của việc cấu hình. Agent phải có check tương ứng và các phụ thuộc cần thiết. Một integration không có trong bản cài hoặc có yêu cầu bổ sung sẽ không hoạt động chỉ nhờ tên thư mục đúng.

Tương tự, một file log tùy chỉnh có thể được thu bằng khả năng logs mà không có custom check. Hai chức năng này cần được phân biệt khi đọc trạng thái Agent.

## 5. Ví dụ: cấu hình HTTP Check cho endpoint học tập

Giả sử có ứng dụng thử nghiệm lắng nghe trên cùng host với Agent:

```text
http://127.0.0.1:8080/health
```

Cấu hình minh họa trong `conf.d/http_check.d/conf.yaml`:

```yaml
init_config: {}

instances:
  - name: learning-checkout-health
    url: http://127.0.0.1:8080/health
    timeout: 2
    tags:
      - service:learning-checkout-api
      - component:health-probe
```

Ví dụ dùng các tùy chọn của HTTP Check để định danh mục tiêu, URL, timeout và tag của instance. Cần đối chiếu khả năng của check trong phiên bản đang triển khai nếu mở rộng thêm tùy chọn.

### 5.1. Điều kiện để check hoạt động

- Ứng dụng đang chạy và endpoint thực sự tồn tại.
- Agent có thể kết nối đến địa chỉ đó từ môi trường mạng của chính Agent.
- HTTP Check có trong môi trường Agent.
- File được nạp đúng và YAML hợp lệ.
- Timeout phù hợp với mục đích kiểm tra.
- Không có cấu hình khác cùng mục tiêu gây nhầm lẫn.

`127.0.0.1` là loopback của môi trường nơi check chạy. Nếu Agent ở một container còn ứng dụng ở container khác, địa chỉ này có thể trỏ về chính container Agent. Khi đó cần dùng địa chỉ hoặc cơ chế discovery phù hợp với thiết kế mạng.

### 5.2. Check này chứng minh điều gì?

Kết quả có thể giúp biết Agent tiếp cận được endpoint và endpoint đáp ứng theo điều kiện kiểm tra. Nó chưa mô tả đầy đủ trải nghiệm người dùng từ Internet, toàn bộ hành trình nghiệp vụ hoặc mọi phụ thuộc của ứng dụng.

Một endpoint `/health` đơn giản trả 200 dù database đang lỗi sẽ cho kết quả khác với một endpoint có kiểm tra phụ thuộc. Cần hiểu hợp đồng của endpoint trước khi dùng kết quả làm cơ sở cảnh báo.

Các service check và metrics mà HTTP Check phát ra cần được đọc theo định nghĩa của integration. Không dùng tên instance làm bằng chứng rằng nó đang đo thành công giao dịch checkout thực tế.

## 6. Ví dụ: cấu hình một nguồn file log

Giả sử ứng dụng ghi JSON log tại:

```text
/var/log/learning-checkout-api/app.log
```

Có thể tổ chức cấu hình nguồn trong `conf.d/learning_app.d/conf.yaml`:

```yaml
logs:
  - type: file
    path: /var/log/learning-checkout-api/app.log
    service: learning-checkout-api
    source: nodejs
    tags:
      - component:application
```

Trong ví dụ:

- `type: file` chọn nguồn file.
- `path` chỉ file mà Agent phải đọc được.
- `service` gắn ngữ cảnh service cho nguồn.
- `source` cung cấp loại nguồn theo thiết kế thu thập và xử lý.
- `tags` bổ sung ngữ cảnh riêng của nguồn khi cần.

Việc gán `source` cần phù hợp dữ liệu và pipeline mong muốn. Không giả định một giá trị `source` bất kỳ sẽ tự phân tích đúng mọi định dạng log.

### 6.1. Ba lớp cần kiểm tra cho file log

1. **Ứng dụng có ghi không?** File tồn tại và có dữ liệu mới theo bài thử.
2. **Agent có đọc được không?** Tài khoản chạy Agent có quyền trên file và các thư mục cha; cơ chế xoay vòng file không làm mất khả năng đọc ngoài dự kiến.
3. **Datadog có diễn giải đúng không?** Timestamp, mức độ, service và thuộc tính được nhận diện theo cấu hình xử lý.

Không giải quyết lỗi đọc file bằng cách mở quyền rộng cho mọi người khi chưa biết quyền cần thiết. Xác định tài khoản chạy Agent và cấp quyền theo quy trình hệ thống.

### 6.2. Thu logs và chạy check là hai việc khác nhau

File chỉ có phần `logs` không nhất thiết xuất hiện như một integration check có instance trong phần Collector. Cần xem trạng thái của bộ thu thập logs và nguồn tương ứng.

Ngược lại, HTTP Check đang chạy không chứng minh file log của ứng dụng đã được thu. Hai tuyến cần được xác nhận riêng trước khi kết nối thành góc nhìn quan sát chung.

## 7. Khi integration có cả check và logs

Một số integration có thể được cấu hình cả thu metrics/check và thu logs. Hình dạng có thể là:

```yaml
init_config: {}

instances:
  - # Các khóa hợp lệ cho check cụ thể

logs:
  - # Các khóa hợp lệ cho nguồn log cụ thể
```

Đây là sơ đồ cấu trúc, không phải cấu hình để chạy nguyên vẹn. Hai danh sách cần được điền theo schema thực tế.

Khi một phần hoạt động còn phần kia lỗi, ưu tiên kiểm tra tuyến tương ứng:

| Hiện tượng | Khu vực cần kiểm tra |
| --- | --- |
| Có metrics nhưng không có logs | Bật logs, cấu hình nguồn, quyền đọc, đường vận chuyển logs |
| Có logs nhưng không có metrics từ check | Check có sẵn không, instance có hợp lệ không, quyền và kết nối đến mục tiêu |
| Cả hai có dữ liệu nhưng khác service/env | Nguồn cấp tag, cấu hình từng tuyến và pipeline xử lý |
| Dữ liệu lặp | Nhiều instance, nhiều nguồn log hoặc discovery chồng lên cấu hình tĩnh |

## 8. Biến môi trường và cấu hình đang có hiệu lực

Nhiều thiết lập Agent có biến môi trường tương ứng, như `DD_API_KEY`, `DD_SITE`, `DD_ENV` hoặc `DD_LOGS_ENABLED`. Phương thức triển khai có thể cung cấp chúng trực tiếp hoặc sinh chúng từ một công cụ khác.

Cần hiểu giá trị đang có hiệu lực từ toàn bộ nguồn cấu hình. File đã ghi `env:lab` nhưng lớp triển khai cấp một giá trị khác có thể khiến kết quả nhận được khác kỳ vọng, tùy tùy chọn và cơ chế nạp.

Không xây một quy tắc ưu tiên chung cho mọi khóa và mọi nền tảng từ một lần thử. Xác định cách tùy chọn đó được hỗ trợ rồi kiểm chứng cấu hình đã nạp.

### 8.1. Môi trường của shell không phải môi trường của service

Đặt biến trong một terminal chỉ thay đổi môi trường của terminal và các tiến trình con được khởi động từ đó. Agent chạy dưới một service manager có thể không nhận biến đó.

Với container, biến môi trường thuộc định nghĩa container; với Kubernetes, chúng có thể đến từ manifest, Secret hoặc công cụ triển khai. Khi sửa nguồn cấu hình, cần bảo đảm workload Agent thực sự được cập nhật theo cơ chế vận hành tương ứng.

### 8.2. Tránh phụ thuộc vào nội suy không được hỗ trợ

Một chuỗi như `${DATABASE_PASSWORD}` trong YAML không tự bảo đảm Agent sẽ thay bằng biến môi trường. Từng cơ chế templating hoặc secret resolution có cú pháp và điều kiện riêng.

Sử dụng cơ chế được hỗ trợ bởi integration, Agent hoặc công cụ triển khai. Nếu có bước render mẫu, kiểm tra cả mẫu và kết quả được đưa đến Agent mà không làm lộ giá trị bí mật.

### 8.3. Giữ bí mật ở nơi được thiết kế cho bí mật

Cấu hình một integration có thể cần thông tin xác thực để đọc database hoặc dịch vụ. Không đưa giá trị thật vào ví dụ, log debug hoặc lịch sử mã nguồn.

Nếu dùng cơ chế quản lý bí mật của Agent hoặc nền tảng triển khai, cần hiểu lúc nào bí mật được giải quyết, tài khoản nào có quyền đọc và hành vi khi đọc thất bại. Một YAML đúng cú pháp vẫn có thể không hoạt động vì không lấy được bí mật.

## 9. Kiểm tra cấu hình theo nhiều lớp

Với Agent cài trên Linux theo cách thông dụng, các lệnh sau thường dùng trong quá trình kiểm tra:

```bash
sudo datadog-agent version
sudo datadog-agent configcheck
sudo datadog-agent status
```

Tên lệnh, quyền và cách gọi có thể khác với Windows hoặc Agent trong container. Dùng cách gọi phù hợp với bản cài đang vận hành.

### 9.1. Kiểm tra cấu hình đã nạp

`configcheck` giúp xem các cấu hình integration được Agent nhận diện. Nó hữu ích để tìm instance bị thiếu, cấu hình lặp hoặc nguồn cấu hình khác với kỳ vọng.

Không coi việc xuất hiện trong kết quả là bằng chứng mục tiêu đang truy cập được. Cấu hình có thể được nhận diện nhưng check thất bại vì mạng, quyền hoặc thông tin xác thực.

Đầu ra chẩn đoán có thể chứa ngữ cảnh cấu hình và hệ thống. Chỉ chia sẻ trong phạm vi phù hợp, kiểm tra nội dung trước khi đưa vào trao đổi hoặc tài liệu công khai.

### 9.2. Chạy check được chỉ định để chẩn đoán

Ví dụ với HTTP Check:

```bash
sudo datadog-agent check http_check
```

Kết quả giúp quan sát việc chạy check và thông tin nó phát ra hoặc lỗi gặp phải. Lệnh này thực sự có thể truy cập mục tiêu, nên cần dùng với endpoint được phép và hiểu tác động của integration đang chạy.

Một lần chạy thủ công thành công chưa chứng minh lịch chạy tự động, cấu hình service và đường gửi cuối cùng đều đúng. Tiếp tục xác nhận bằng trạng thái Agent và dữ liệu mới trong Datadog.

### 9.3. Xem trạng thái sau khi áp dụng

`status` giúp kiểm tra các thành phần liên quan, lần chạy check, lỗi thu thập hoặc gửi dữ liệu và trạng thái nguồn logs theo phần được hỗ trợ.

Tập trung vào integration đang thay đổi và thời điểm sau thay đổi. Một trạng thái Agent tổng thể đang chạy không đủ để kết luận mọi nguồn đã khỏe.

### 9.4. Xác nhận tại nơi nhận

Cuối cùng, truy vấn dữ liệu mới trong đúng organization, khoảng thời gian và bộ lọc. Với HTTP Check, xác định dữ liệu do check phát. Với logs, tạo một dòng thử không nhạy cảm rồi tìm đúng bản ghi.

Cách xác nhận đầu cuối:

```text
File hoặc nguồn cấu hình đúng
  → Agent nạp đúng
  → nguồn được đọc hoặc check chạy được
  → dữ liệu được gửi
  → Datadog nhận đúng ngữ cảnh
  → truy vấn thấy kết quả dự kiến
```

Mỗi mũi tên là một ranh giới cần bằng chứng. Khi có lỗi, tìm ranh giới cuối cùng đã được chứng minh rồi kiểm tra bước kế tiếp.

## 10. Áp dụng thay đổi và khôi phục

Không phải mọi thay đổi đều được áp dụng tức thời theo cùng một cách. Agent hoặc nền tảng có thể hỗ trợ nạp lại một số phần, trong khi phần khác cần khởi động lại hay tạo lại workload. Dùng quy trình phù hợp với cách triển khai.

Ví dụ với service Linux dùng systemd:

```bash
sudo systemctl restart datadog-agent
sudo systemctl status datadog-agent
```

Chỉ dùng khi đây là cách Agent được quản lý trên máy. Restart có thể tạo khoảng gián đoạn thu thập ngắn và không thay thế việc kiểm tra cấu hình nguồn.

Một quy trình thay đổi có thể gồm:

1. Xác định file hoặc nguồn cấu hình chuẩn và phạm vi ảnh hưởng.
2. Ghi lại cấu hình trước thay đổi bằng cơ chế quản lý cấu hình.
3. Thực hiện một thay đổi có mục đích rõ.
4. Kiểm tra YAML cùng schema liên quan trước khi đưa vào chạy khi có công cụ phù hợp.
5. Áp dụng theo phương thức triển khai.
6. Kiểm tra cấu hình đã nạp và trạng thái nguồn.
7. Tạo dữ liệu thử có kiểm soát, xác nhận ở Datadog.
8. Nếu có lỗi, khôi phục nguồn cấu hình chuẩn và xác minh lại.

Trong môi trường có nhiều Agent, nên thử ở một phạm vi nhỏ trước khi mở rộng. Thay đổi một tag chung hoặc bật một loại thu thập có thể ảnh hưởng nhiều dữ liệu hơn một instance đơn lẻ.

## 11. Quản lý cấu hình khi số lượng integration tăng

### 11.1. Mỗi nguồn cần có chủ sở hữu

Có thể quản lý một danh mục ngắn:

| Cấu hình | Mục tiêu | Chủ sở hữu | Loại dữ liệu | Cách xác nhận |
| --- | --- | --- | --- | --- |
| HTTP Check | Health endpoint của service học | Nhóm ứng dụng | Service check và metrics liên quan | Check chạy, dữ liệu mới có đúng tag |
| Nguồn file log | JSON logs ứng dụng | Nhóm ứng dụng/nền tảng | Logs | Dòng thử xuất hiện và parse đúng |
| Integration database | Database thử nghiệm | Nhóm phụ trách database | Metrics/check theo tích hợp | Instance khỏe và quyền đúng |

Danh mục giúp giải thích tại sao một nguồn tồn tại và ai quyết định khi cần sửa, tắt hoặc đổi chính sách.

### 11.2. Tránh thu thập lặp giữa cấu hình tĩnh và discovery

Container hoặc Kubernetes có thể dùng Autodiscovery và các nguồn cấu hình được sinh từ nền tảng. Cùng lúc có file tĩnh trỏ vào cùng mục tiêu có thể khiến người vận hành khó biết instance nào đang tạo dữ liệu.

Khi chuyển phương thức cấu hình, xác nhận nguồn cấu hình hiệu lực và kế hoạch loại bỏ bản cũ. Không chỉ xóa một file rồi giả định mọi cấu hình liên quan đã biến mất.

### 11.3. Giữ tag có tập giá trị phù hợp

Tag trong integration góp phần tạo các nhóm dữ liệu để truy vấn. Chọn các chiều ổn định như môi trường, service, region hoặc thành phần.

Định danh request, đường dẫn chứa mã riêng hoặc một giá trị ngẫu nhiên mỗi lần chạy có thể tạo cardinality cao nếu đưa vào metric tags. Một trường phù hợp với log chi tiết không nhất thiết phù hợp với mọi số liệu integration.

### 11.4. Có tiêu chí cho việc tắt nguồn

Một cấu hình không còn chủ sở hữu hoặc mục tiêu đã ngừng có thể tạo lỗi lặp, nhiễu trạng thái và dữ liệu không cần thiết. Khi bỏ workload, cập nhật cấu hình thu thập, monitor và tài liệu liên quan theo vòng đời đó.

## 12. Những lỗi thường gặp

| Lỗi | Biểu hiện có thể thấy | Cách kiểm tra |
| --- | --- | --- |
| Sửa nhầm thư mục cấu hình | Không có thay đổi sau triển khai | Đường dẫn Agent dùng và cấu hình được nạp |
| Chỉ sửa file mẫu | Không có instance hoạt động như kỳ vọng | File hoạt động và kết quả `configcheck` |
| Thụt lề sai hoặc dùng tab | Agent không đọc được YAML hoặc hiểu cấu trúc khác | YAML nguồn và thông báo lỗi |
| Khóa YAML trùng | Giá trị có thể bị ghi đè hoặc bị từ chối tùy bộ đọc | Loại bỏ khóa lặp, xác nhận giá trị hiệu lực |
| Dùng khóa không thuộc integration | Check lỗi hoặc tùy chọn không có tác dụng | Schema và ví dụ đúng integration |
| Bật logs nhưng không có nguồn | Không thấy log ứng dụng | Phần `logs`, đường dẫn và trạng thái nguồn |
| Có nguồn log nhưng không có quyền | Lỗi đọc hoặc không có dữ liệu mới | Tài khoản chạy Agent và quyền thư mục/file |
| Dùng loopback sai môi trường mạng | Check không kết nối được | Vị trí Agent, container và địa chỉ mục tiêu |
| Shell có biến nhưng service không nhận | Giá trị chạy khác kỳ vọng | Môi trường khởi chạy thực của Agent |
| Một nguồn có nhiều cấu hình | Dữ liệu lặp hoặc tag khó giải thích | Cấu hình tĩnh, discovery và danh sách instance |
| Check khỏe nhưng tìm sai nơi | Datadog không thấy kết quả theo truy vấn hiện tại | Site, organization, timestamp và bộ lọc |

## 13. Bài thực hành tổ chức và xác minh cấu hình

Trong môi trường học được phép, chuẩn bị một HTTP endpoint và một nguồn log không nhạy cảm. Sau đó:

1. Xác định đường dẫn cấu hình Agent thực tế và nguồn quản lý nó.
2. Phân loại những thiết lập chung cần đặt trong `datadog.yaml` hoặc nguồn tương ứng.
3. Tạo một instance HTTP Check có tên, mục tiêu, timeout và tag rõ ràng.
4. Tạo một nguồn file log với service/source phù hợp, xác nhận quyền đọc.
5. Kiểm tra cấu hình được nạp; ghi lại có bao nhiêu instance và chúng đến từ đâu.
6. Áp dụng thay đổi theo cách triển khai Agent đang dùng.
7. Kiểm tra check và nguồn logs riêng, không dùng kết quả của tuyến này để kết luận tuyến kia.
8. Tạo dữ liệu mới và xác nhận trong Datadog với đúng môi trường, service và thời gian.
9. Giải thích một lỗi giả định như sai loopback, biến môi trường chưa vào service hoặc file log không đọc được.
10. Ghi lại chủ sở hữu và cách khôi phục cấu hình trước thay đổi.

Bài thực hành đạt yêu cầu khi người học có thể chỉ ra nơi quản lý mỗi thiết lập, chứng minh Agent đã nạp đúng và nối kết quả đó với dữ liệu ở Datadog. Cấu hình được tổ chức rõ giúp việc quan sát hạ tầng, logs và ứng dụng có thể mở rộng mà vẫn truy ra được nguồn của từng hành vi thu thập.