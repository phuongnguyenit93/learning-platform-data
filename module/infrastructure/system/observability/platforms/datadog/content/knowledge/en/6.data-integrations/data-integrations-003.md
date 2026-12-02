# Cấu trúc init_config, instances và quyền truy cập dịch vụ

Một integration đã có file cấu hình nhưng chưa chắc đã thu thập được dữ liệu. File có thể đúng cú pháp YAML nhưng sai kiểu `instances`; Agent có thể kết nối được cổng nhưng tài khoản không được đọc thông tin cần thiết; một nguồn thành công còn nguồn khác lỗi.

Trong các integration kiểu Agent check của Datadog, hai phần thường gặp là `init_config` và `instances`. Hiểu đúng cấu trúc giúp bạn biết cấu hình nào áp dụng ở cấp integration, nguồn nào được kiểm tra và thông tin xác thực nào cần được cấp.

Bài học tập trung vào cấu hình check đọc dịch vụ và các lớp truy cập liên quan. Integration cloud, SDK ứng dụng hoặc pipeline logs có thể có mô hình khác; không áp dụng một schema YAML cho mọi loại tích hợp Datadog.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt cấu hình cấp integration với danh sách instance.
- Viết một cấu trúc YAML đúng kiểu và đúng phạm vi nguồn.
- Giải thích vì sao tham số được hỗ trợ phụ thuộc integration và phiên bản.
- Tách API key Datadog khỏi thông tin xác thực dịch vụ nguồn.
- Kiểm tra các lớp mạng, TLS, xác thực và quyền đọc dữ liệu.
- Quản lý secret bằng cơ chế phù hợp thay vì đưa trực tiếp vào mã nguồn.
- Xác nhận từng instance thu thập và chuyển tiếp được dữ liệu.

Bạn nên biết YAML dùng thụt lề, mapping và sequence. Không cần có quyền quản trị cơ sở dữ liệu để làm bài tập tư duy.

## 2. Mô hình cấu hình cơ bản

Một file integration thường có hình dạng:

```yaml
init_config: {}

instances:
  - # Cấu hình nguồn thứ nhất theo schema của integration.
    # Các trường cụ thể được khai báo ở đây.
```

Ví dụ trên chỉ biểu diễn cấu trúc, chưa đủ cấu hình một nguồn thực tế.

Có thể hình dung:

```mermaid
flowchart TD
    F[File hoặc nguồn cấu hình integration] --> I[init_config: cấu hình cấp integration]
    F --> L[instances: danh sách nguồn]
    L --> A[Instance A]
    L --> B[Instance B]
    A --> S1[Dịch vụ hoặc endpoint A]
    B --> S2[Dịch vụ hoặc endpoint B]
    A --> D[Dữ liệu và trạng thái riêng]
    B --> D
```

Mỗi integration định nghĩa các trường và hành vi của nó. Không tự chuyển một trường từ `instances` lên `init_config` chỉ để giảm lặp, nếu integration không hỗ trợ cách đó.

## 3. init_config: cấu hình ở cấp integration

`init_config` thường là một mapping chứa những lựa chọn cấp integration được check định nghĩa. Với nhiều cấu hình đơn giản, nó có thể để rỗng:

```yaml
init_config: {}
```

Điều này không có nghĩa integration bị tắt. Nó chỉ cho biết không có lựa chọn bổ sung được khai báo trong phần đó.

### Không phải nơi chứa mọi giá trị dùng chung

Tên `init_config` dễ khiến người học nghĩ có thể đưa mọi tham số vào đây rồi mỗi instance tự kế thừa. Cách diễn giải đó không đúng cho mọi integration.

Ví dụ, nếu một integration yêu cầu `host`, `username` hoặc một tùy chọn ở từng instance, đặt nó vào `init_config` chưa chắc có tác dụng. Check có thể bỏ qua, báo lỗi hoặc dùng một hành vi khác theo schema.

Hãy đối chiếu file cấu hình mẫu và yêu cầu của đúng integration, đúng phiên bản. Một tùy chọn tồn tại trong integration A không tự có trong integration B.

### Khởi tạo khác kết nối thành công

Phần cấu hình cấp integration được đọc không chứng minh nguồn truy cập được. Việc kết nối và thu thập vẫn cần xảy ra theo các instance và điều kiện của check.

## 4. instances: danh sách cấu hình nguồn

`instances` thường là một sequence. Mỗi phần tử mô tả một nguồn mà integration cần kiểm tra.

Ví dụ cấu hình Redis đơn giản:

```yaml
init_config: {}

instances:
  - host: cache-a.internal
    port: 6379
    tags:
      - env:staging
      - component:cache
      - cache_role:session

  - host: cache-b.internal
    port: 6379
    tags:
      - env:staging
      - component:cache
      - cache_role:catalog
```

Đây là ví dụ cấu trúc với các nguồn giả định. Nếu dịch vụ yêu cầu xác thực, TLS hoặc cấu hình khác, cần bổ sung đúng trường mà phiên bản integration hỗ trợ.

Hai mục trong danh sách tạo hai cấu hình nguồn khác nhau. Chúng có thể có kết quả thực thi, lỗi và dữ liệu riêng.

### Một nguồn có thể là gì?

Tùy integration, instance có thể mô tả:

- Host và port của một dịch vụ.
- URL của một endpoint.
- Cơ sở dữ liệu hoặc một phạm vi truy vấn.
- Socket hoặc một cơ chế kết nối cục bộ.
- Một đối tượng nguồn theo thiết kế check.

Đừng mặc định mọi integration đều dùng trường tên `host` hoặc `url`. Trường cụ thể và kiểu dữ liệu cần theo schema tương ứng.

### Danh sách rỗng cần được hiểu theo check

```yaml
instances: []
```

Với check cần khai báo nguồn qua danh sách này, danh sách rỗng không tự tạo một nguồn để thu thập. Một số integration hoặc cơ chế discovery có cách cung cấp cấu hình khác; cần biết nguồn instance thực tế đến từ đâu.

File có phần logs được cấu hình cũng không tự tạo instance metrics. Các pipeline có thể được khai báo và hoạt động riêng.

## 5. Đúng YAML chưa đủ, cần đúng schema

Ví dụ sau có thể được parser YAML đọc như một mapping:

```yaml
instances:
  host: cache-a.internal
  port: 6379
```

Nhưng nếu integration yêu cầu `instances` là danh sách, cấu trúc đó không đúng kiểu. Cần dấu `-` cho phần tử:

```yaml
instances:
  - host: cache-a.internal
    port: 6379
```

### Những điểm cần kiểm tra

| Điểm | Lỗi thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| Thụt lề | `tags` nằm nhầm ngoài instance | Xem quan hệ mapping và sequence |
| Kiểu dữ liệu | Truyền chuỗi khi trường yêu cầu boolean hoặc danh sách | Theo kiểu của schema, không dựa vào ép kiểu ngầm |
| Tên trường | Dùng tùy chọn của integration khác | Đối chiếu đúng check và phiên bản |
| Vị trí trường | Đặt tham số instance vào `init_config` | Kiểm tra phạm vi được định nghĩa |
| Nguồn cấu hình | Sửa file trên host nhưng Agent container không thấy file | Kiểm tra mount hoặc cơ chế phân phối |
| Giá trị trùng | Cùng nguồn được khai báo thủ công và qua discovery | Kiểm tra các instance Agent thực sự nhận diện |

Không chỉ sửa đến khi YAML parser hết lỗi. Cần xác nhận Agent nhận diện đúng instance và check đọc được nguồn.

## 6. Ví dụ quyền truy cập với một nguồn cơ sở dữ liệu

Một phần cấu hình PostgreSQL có thể có dạng:

```yaml
init_config: {}

instances:
  - host: postgres-staging.internal
    port: 5432
    dbname: appdb
    username: datadog_monitor
    password: ENC[postgres_monitor_password]
    tags:
      - env:staging
      - component:database
      - database_role:application
```

Ví dụ chỉ minh họa cấu trúc và tham chiếu secret; không phải bộ hướng dẫn cấp quyền hoàn chỉnh. Những khả năng quan sát bổ sung, phiên bản PostgreSQL và integration có thể yêu cầu cấu hình hoặc quyền khác.

`ENC[postgres_monitor_password]` là hình dạng tham chiếu theo cơ chế secret được Agent hỗ trợ. Nó chỉ hoạt động khi secret backend và quyền liên quan đã được cấu hình phù hợp. Viết chuỗi đó vào file không tự tạo secret hay một cơ chế giải mã.

### API key không phải mật khẩu cơ sở dữ liệu

```text
Agent → cơ sở dữ liệu:
Dùng thông tin xác thực và quyền của dịch vụ nguồn.

Agent → Datadog:
Dùng thông tin xác thực và endpoint Datadog tương ứng.
```

Nếu check báo lỗi đăng nhập PostgreSQL, cần kiểm tra tài khoản nguồn. Không thay API key Datadog để sửa một lỗi xác thực ở cơ sở dữ liệu.

Application key dùng cho các API Datadog yêu cầu loại key đó cũng không thay thế mật khẩu dịch vụ nguồn.

## 7. Các lớp truy cập cần kiểm tra

Kết nối thành công phụ thuộc nhiều lớp:

```text
Tiến trình Agent
→ quyền đọc cấu hình và lấy secret
→ đường mạng hoặc socket
→ thiết lập kết nối bảo mật nếu có
→ xác thực vào nguồn
→ được phép thực hiện thao tác thu thập
→ nhận và diễn giải dữ liệu
```

| Lớp | Câu hỏi cần trả lời | Ví dụ lỗi |
| --- | --- | --- |
| Cấu hình và secret | Tài khoản chạy Agent có đọc được cấu hình và lấy đúng secret không? | Thiếu quyền đọc hoặc tham chiếu secret sai |
| Mạng | Agent có tới được địa chỉ nguồn từ môi trường của nó không? | DNS, firewall, network policy hoặc port không đúng |
| TLS | Tên máy chủ, chứng chỉ và cấu hình tin cậy có phù hợp không? | Chứng chỉ không được tin cậy hoặc tên không khớp |
| Xác thực | Nguồn có chấp nhận danh tính không? | Sai tài khoản, mật khẩu hết hiệu lực hoặc cơ chế xác thực không khớp |
| Phân quyền | Danh tính được phép đọc những trạng thái cần thiết không? | Kết nối được nhưng truy vấn hoặc lệnh bị từ chối |
| Dữ liệu | Nguồn có phát thông tin theo điều kiện integration cần không? | Tính năng nguồn chưa bật hoặc dữ liệu không thuộc phạm vi được cấp |

Đây là các lớp lập luận, không phải ánh xạ chắc chắn từ một mã lỗi sang một nguyên nhân. Đọc thông báo cùng ngữ cảnh check và đường kết nối.

## 8. Cấp quyền theo thao tác thực tế của integration

Một tài khoản quan sát nên có quyền cần thiết cho các phép thu thập được sử dụng. Không cấp quyền quản trị toàn dịch vụ chỉ vì check đầu tiên báo thiếu quyền.

Quy trình phù hợp:

1. Xác định dữ liệu và khả năng của integration cần bật.
2. Liệt kê thao tác nguồn mà những khả năng đó yêu cầu.
3. Dùng yêu cầu chính thức cho đúng phiên bản nguồn và integration.
4. Cấp quyền cho danh tính quan sát theo phạm vi đã xác định.
5. Kiểm tra kết quả và bổ sung có căn cứ nếu còn thiếu.
6. Ghi lại người sở hữu và quy trình thay thông tin xác thực.

### “Read-only” cần được cụ thể hóa

Một nhãn “read-only” chung có thể không đủ để đọc các view trạng thái hoặc lệnh quản trị dạng quan sát. Ngược lại, một quyền đọc rộng có thể cho phép truy cập dữ liệu nghiệp vụ không cần thiết.

Cần xác định quyền trên những view, lệnh hoặc endpoint cụ thể theo integration. Một tính năng thu thập sâu hơn có thể cần phạm vi khác với metrics cơ bản.

Không suy ra mọi thao tác có dạng truy vấn đều không có tác động. Truy vấn hoặc lệnh quan sát vẫn sử dụng tài nguyên và có thể có đặc tính riêng theo nguồn.

### Tài khoản quan sát khác tài khoản ứng dụng

Sử dụng danh tính phù hợp cho quan sát giúp quản lý trách nhiệm và thay secret mà ít phụ thuộc vào tài khoản nghiệp vụ. Thiết kế cụ thể cần phù hợp với chính sách của tổ chức và khả năng dịch vụ.

Không dùng tài khoản cá nhân làm phụ thuộc lâu dài mà không có kế hoạch sở hữu, thay quyền hoặc bàn giao.

## 9. Mạng phải được kiểm tra từ nơi Agent thực sự chạy

Máy cá nhân kết nối được nguồn không chứng minh container Agent kết nối được. Hai môi trường có thể khác DNS, network policy, proxy và tài khoản.

Đặc biệt với `localhost`:

```text
Agent chạy trên host:
localhost thường trỏ tới host trong network namespace đó.

Agent ở container riêng:
localhost trỏ tới network namespace của container,
không tự trỏ tới dịch vụ ở container khác.
```

Nếu nguồn và Agent ở cùng mạng container, có thể dùng tên dịch vụ theo mô hình triển khai. Nếu nguồn ở host hoặc mạng khác, cần địa chỉ và đường truy cập phù hợp với nền tảng.

Đừng giải quyết mọi lỗi kết nối bằng cách mở dịch vụ ra Internet. Chỉ cấp đường truy cập cần thiết cho nguồn thu thập và giữ xác thực cùng bảo vệ kết nối phù hợp.

### TLS là một lớp riêng

Một cổng mở không chứng minh TLS được thiết lập đúng. Nếu có lỗi chứng chỉ, kiểm tra trust store, tên máy chủ, thời gian và cấu hình TLS theo nguồn.

Không bỏ xác thực chứng chỉ chỉ để làm check hết lỗi. Cần sửa nguyên nhân và giữ khả năng xác minh đích kết nối.

## 10. Secret trong cấu hình cần có cơ chế rõ ràng

Các lựa chọn quản lý secret phụ thuộc Agent và môi trường triển khai. Dù dùng cơ chế nào, cần biết:

- Secret được lưu ở đâu?
- Thành phần nào được phép lấy?
- Thời điểm lấy và cách cập nhật là gì?
- Có xuất hiện trong file render, log hoặc output chẩn đoán không?
- Khi thay secret, tiến trình nào cần nhận lại cấu hình?

Không mặc định một file YAML tự nội suy biến shell:

```yaml
password: '${DATABASE_PASSWORD}'
```

Nếu không có cơ chế hỗ trợ thay thế, đây có thể vẫn là chuỗi literal. Cần phân biệt nội suy của công cụ triển khai, biến môi trường của tiến trình và cơ chế secret backend của Agent.

### Khi thay mật khẩu nguồn

Phải phối hợp thay giá trị ở nguồn và nơi Agent nhận secret theo quy trình phù hợp. Một cửa sổ không khớp có thể làm check lỗi và tạo khoảng trống dữ liệu.

Sau thay đổi, kiểm tra lần thực thi mới và lần thành công mới của đúng instance. Không chỉ xác nhận secret store đã có giá trị mới.

Khi chia sẻ output, dùng tên tham chiếu secret và loại lỗi đã che thông tin nhạy cảm. Không in password, API key hoặc toàn bộ môi trường.

## 11. Kiểm tra cấu hình, thực thi và kết quả đầu cuối

### Bước 1: Agent có nhận diện cấu hình không?

Trên triển khai Linux phù hợp, có thể xem:

```bash
sudo datadog-agent configcheck
```

Kiểm tra integration và instance đã được nhận diện đúng chưa. Cách gọi lệnh và nơi xem cấu hình khác nhau theo môi trường.

Nếu thiếu instance, kiểm tra vị trí file, mount, cú pháp, schema hoặc cơ chế discovery. File tồn tại trong repository chưa chứng minh Agent đang đọc nó.

### Bước 2: instance có thực thi thành công không?

```bash
sudo datadog-agent status
```

Đọc từng instance:

- Lần thực thi gần nhất.
- Lần thành công gần nhất.
- Error hoặc warning liên quan.
- Loại dữ liệu thực tế được tạo.

Nếu có hai nguồn, kiểm tra cả hai. Một nguồn tốt không làm mất ý nghĩa lỗi của nguồn còn lại.

### Bước 3: dùng một lần chạy thủ công nếu phù hợp

Ví dụ với integration Redis được hỗ trợ trong triển khai:

```bash
sudo datadog-agent check redisdb
```

Lệnh check thực thi hoạt động thu thập; nó có thể gửi lệnh hoặc truy vấn tới nguồn. Chỉ dùng theo phạm vi kiểm tra phù hợp và không lặp liên tục thiếu mục đích.

Kết quả thủ công giúp khoanh vùng nhưng chưa chứng minh lịch chạy và pipeline chuyển tiếp của Agent đang vận hành đã hoàn tất.

### Bước 4: xác nhận dữ liệu tại Datadog

Chọn đúng organization, site, khoảng thời gian và tag của instance. Tìm dữ liệu mới của nguồn, không chỉ một biểu đồ còn giá trị cũ.

Check thu thập thành công nhưng dữ liệu chưa hiện có thể cần kiểm tra chuyển tiếp, quyền xem, bộ lọc hoặc độ trễ. Tiếp tục theo từng chặng thay vì cấp thêm quyền nguồn không có căn cứ.

## 12. Tải lên dịch vụ nguồn

Một integration có thể thực hiện nhiều thao tác mỗi chu kỳ. Khi tăng số instance hoặc giảm khoảng thu thập, tải quan sát lên nguồn có thể tăng.

Ví dụ giả định mỗi instance thực hiện 4 thao tác trong một chu kỳ 15 giây. Với 3 instance và giả định các chu kỳ tương đương:

```text
Số thao tác trung bình theo giây = 4 × 3 / 15 = 0,8
```

Đây chỉ là ước lượng đơn giản. Nó chưa phản ánh chi phí mỗi thao tác, đợt chạy dồn, retry hoặc truy vấn bổ sung. Một truy vấn đắt có thể quan trọng hơn nhiều truy vấn rẻ.

Trước khi mở rộng, xác nhận metrics nào cần thiết, chu kỳ nào đáp ứng freshness và nguồn có chịu được tải không. Không bật mọi khả năng bổ sung chỉ vì chúng có trong file mẫu.

Tag của instance cũng cần chọn lọc. Dùng những giá trị mô tả nguồn ổn định; không thêm user ID hoặc request ID vào mọi metric integration.

## 13. Tình huống: kết nối được nhưng không đọc đủ dữ liệu

Một instance cơ sở dữ liệu đăng nhập thành công nhưng một phần phép thu thập bị từ chối. Người vận hành muốn cấp quyền quản trị toàn bộ nguồn để xử lý nhanh.

Cách kiểm tra có căn cứ:

1. Xác định thao tác hoặc thông tin nào bị từ chối.
2. Kiểm tra khả năng đó có cần thiết cho mục tiêu quan sát không.
3. Đối chiếu yêu cầu quyền theo phiên bản nguồn và integration.
4. Cấp đúng phạm vi cần thiết qua người có trách nhiệm, hoặc tắt khả năng không cần dùng theo cơ chế hỗ trợ.
5. Kiểm tra lại instance và dữ liệu mới.
6. Ghi nhận quyền đã cấp cùng lý do.

Nếu thiếu quyền trên một view trạng thái, không có cơ sở tự mở toàn bộ dữ liệu nghiệp vụ. Nếu nguồn không hỗ trợ một khả năng, tăng quyền cũng không tạo ra khả năng đó.

## 14. Tình huống: hai instance nhưng chỉ thấy một nguồn

Cấu hình có `cache-a` và `cache-b`. `cache-a` có dữ liệu, `cache-b` không có.

Kiểm tra riêng:

| Câu hỏi | Mục đích |
| --- | --- |
| `cache-b` có được Agent nhận diện thành instance không? | Phân biệt lỗi tải cấu hình với lỗi thực thi |
| Agent có kết nối được từ môi trường hiện tại không? | Kiểm tra mạng và địa chỉ |
| Thông tin xác thực có đúng nguồn không? | Tránh dùng nhầm secret của `cache-a` |
| Quyền có đủ cho thao tác cần thiết không? | Phân biệt đăng nhập và phân quyền |
| Tag nguồn có làm hai bộ dữ liệu khó phân biệt không? | Kiểm tra truy vấn và cách định danh |
| Dữ liệu mới có được chuyển tiếp không? | Xác nhận chặng cuối |

Đừng dùng tên integration ở cấp tổng hoặc dữ liệu của `cache-a` làm bằng chứng `cache-b` khỏe.

## 15. Mẫu ghi nhận một instance

```text
Integration và phiên bản:
Nguồn cấu hình:
Instance / nguồn đích:
Môi trường và tag:

Địa chỉ và đường kết nối:
Cơ chế TLS:
Danh tính nguồn:
Tham chiếu secret:
Những thao tác cần được cấp quyền:

Chu kỳ và tải dự kiến:
Lần kiểm tra cấu hình:
Lần thực thi thành công:
Dữ liệu mới đã xác nhận:
Người phụ trách và cách thay secret:
```

Mẫu này là ghi chú vận hành, không phải schema YAML. Không điền giá trị bí mật vào báo cáo.

Ghi chú đủ tốt giúp người khác phân biệt lỗi nguồn, lỗi cấu hình và lỗi gửi tới Datadog mà không phải truy tìm tài khoản hoặc hỏi lại toàn bộ bối cảnh.

## 16. Bài tập thực hành tư duy

Bạn nhận một file có `init_config` chứa `host` và `password`, còn `instances` là mapping thay vì danh sách. Agent container không mount thư mục cấu hình mới. Người vận hành kiểm tra kết nối từ laptop thành công rồi kết luận integration có lỗi.

Hãy đề xuất thứ tự xử lý:

1. Điều gì cần kiểm tra về schema của integration?
2. Vì sao YAML có thể đọc được nhưng vẫn sai cấu trúc?
3. Làm sao xác định Agent thực sự nhận file nào?
4. Vì sao kết nối từ laptop chưa đủ?
5. Cần kiểm tra những lớp quyền nào của chính Agent?
6. Bạn sẽ bảo vệ và tham chiếu password ra sao?
7. Bằng chứng nào xác nhận instance thu thập và gửi dữ liệu thành công?

Bài làm đạt yêu cầu khi sửa đúng cấu trúc theo schema, kiểm tra môi trường thực thi và không dùng quyền quản trị toàn dịch vụ như biện pháp mặc định.

## 17. Tự kiểm tra

1. `init_config` và `instances` khác nhau ở phạm vi nào?
2. Vì sao không thể tự chuyển mọi tham số dùng chung lên `init_config`?
3. Một integration có nhiều instance cần được kiểm tra như thế nào?
4. API key Datadog khác thông tin xác thực nguồn ra sao?
5. Kết nối, xác thực và phân quyền là ba lớp khác nhau như thế nào?
6. Vì sao một chuỗi `${...}` hoặc `ENC[...]` chỉ hoạt động khi có cơ chế hỗ trợ đúng?
7. Những bằng chứng nào phân biệt chưa nhận cấu hình với lỗi khi thực thi?
8. Chạy check thủ công chứng minh được gì và chưa chứng minh được gì?
9. Số instance và chu kỳ thu thập ảnh hưởng tải nguồn như thế nào?

Hãy trả lời bằng một nguồn cụ thể và chuỗi kiểm tra từ cấu hình tới dữ liệu mới. Cách tiếp cận này giúp integration vừa có đủ dữ liệu phục vụ vận hành, vừa giữ quyền truy cập và tải thu thập trong phạm vi phù hợp.
