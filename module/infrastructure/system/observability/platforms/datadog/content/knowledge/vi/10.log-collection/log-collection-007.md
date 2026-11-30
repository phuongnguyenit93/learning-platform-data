# Lọc include/exclude và che nội dung trước khi gửi

Một nguồn logs có thể chứa nhiều dòng lặp, thông tin không cần cho vận hành hoặc các trường không nên chuyển ra ngoài phạm vi nguồn. Lọc include/exclude chọn bản ghi nào tiếp tục đi qua đường thu. Che nội dung giữ bản ghi nhưng thay một phần giá trị bằng dấu thay thế.

Trong Datadog Agent, các log processing rules được hỗ trợ có thể thực hiện những việc này trước khi gửi logs theo tuyến tương ứng. Muốn dùng đúng, cần biết rule áp dụng cho nguồn nào, khớp nội dung gì và dữ liệu nào sẽ không còn ở phía nhận.

Bài học dùng fixture tổng hợp và các rule ở cấp nguồn để thực hành. Giá trị có tên token trong ví dụ chỉ là chuỗi thử, không phải bí mật thật.

## 1. Phân biệt ba hành động

| Hành động | Ý nghĩa | Kết quả |
| --- | --- | --- |
| Include | Chỉ giữ những bản ghi đáp ứng điều kiện | Các bản ghi còn lại không được gửi theo rule |
| Exclude | Bỏ những bản ghi đáp ứng điều kiện | Bản ghi không khớp tiếp tục đi theo cấu hình |
| Mask | Thay phần nội dung khớp bằng placeholder | Bản ghi vẫn tồn tại nhưng một phần nội dung đổi |

Ví dụ:

```text
Health check thành công lặp nhiều
  → có thể cân nhắc exclude trong phạm vi phù hợp

Chỉ lấy sự kiện của một nguồn thử rất hẹp
  → có thể dùng include có hợp đồng rõ

Một trường thử cần giữ cấu trúc nhưng không giữ giá trị
  → mask giá trị đó
```

Lọc không phải lấy mẫu ngẫu nhiên. Một rule loại mọi bản ghi một loại sẽ làm mất cả loại đó theo điều kiện, không tạo một tập đại diện tự động.

## 2. Hiểu ranh giới “trước khi gửi”

```mermaid
flowchart LR
    A[Ứng dụng tạo log] --> S[File/stdout hoặc nguồn lưu ban đầu]
    S --> C[Agent đọc nguồn]
    C --> R[Rule lọc hoặc che tại Agent]
    R --> T[Đường gửi]
    T --> D[Datadog tiếp nhận và xử lý]
```

Trong tuyến này, rule tại Agent có thể thay dữ liệu được gửi từ Agent. Nó không tự sửa file gốc hoặc bản ghi runtime đã tồn tại ở trước Agent.

Cần phân biệt các vị trí:

| Vị trí xử lý | Điều có thể ảnh hưởng |
| --- | --- |
| Trong ứng dụng trước khi ghi | Nội dung được tạo và đưa vào nguồn logs |
| Tại Agent/collector trước intake | Dữ liệu đi từ chặng đó tới Datadog |
| Tại một pipeline phía nền tảng | Dữ liệu từ thời điểm xử lý tương ứng trở đi |
| Chính sách indexing/lưu giữ | Khả năng tìm kiếm hoặc giữ dữ liệu theo cơ chế cụ thể |

Một chính sách không lập chỉ mục không đồng nghĩa đã ngăn dữ liệu rời ứng dụng hoặc được tiếp nhận. Nếu yêu cầu là không gửi một trường, phải xử lý ở ranh giới đáp ứng đúng yêu cầu đó.

Thay rule hôm nay cũng không tự che hoặc xóa dữ liệu đã gửi trước đó. Dữ liệu lịch sử có vòng đời và cơ chế quản lý riêng.

## 3. Ưu tiên dữ liệu tối thiểu từ nguồn

Cách dễ kiểm soát nhất là ứng dụng chỉ ghi những trường cần cho quan sát. Không nên log toàn bộ headers, body hoặc biến môi trường rồi kỳ vọng một regex sẽ bắt hết thông tin không cần thiết.

Thiết kế schema có thể chọn:

- Timestamp và mức độ.
- Service, môi trường, phiên bản khi thích hợp.
- Sự kiện và kết quả có ý nghĩa.
- Định danh tương quan được phép sử dụng.
- Những số liệu hoặc nhóm lỗi cần cho điều tra.

Các rule che/lọc bổ sung một lớp xử lý, không thay thế hợp đồng logging. Cùng một giá trị có thể xuất hiện ở nhiều trường hoặc được ghi dưới dạng khác mà một rule chưa bao phủ.

## 4. Chuẩn bị fixture tổng hợp

Giả sử nguồn JSON một dòng có các bản ghi:

```json
{"event_name":"health_check_success","outcome":"success","message":"Synthetic healthy response"}
{"event_name":"checkout_completed","outcome":"success","auth_token":"DEMO_ONLY_TOKEN_ABC","message":"Synthetic checkout completed"}
{"event_name":"payment_timeout","outcome":"technical_error","auth_token":"DEMO_ONLY_TOKEN_DEF","message":"Synthetic dependency timeout"}
{"event_name":"health_check_failed","outcome":"technical_error","message":"Synthetic unhealthy response"}
```

Hợp đồng thử:

| Bản ghi | Kỳ vọng |
| --- | --- |
| Health check thành công | Bị loại theo rule exclude của bài |
| Checkout hoàn tất | Được giữ, giá trị `auth_token` được che |
| Payment timeout | Được giữ, giá trị `auth_token` được che |
| Health check thất bại | Được giữ để còn quan sát lỗi |

Fixture dùng tên sự kiện phân biệt rõ thành công và thất bại. Điều này giúp không phải loại toàn bộ mọi dòng có chữ health rồi vô tình bỏ cả lỗi cần xử lý.

## 5. Cấu hình exclude_at_match ở cấp nguồn

Giả sử Agent đã bật logs và đọc được file nguồn. Một phần cấu hình có thể là:

```yaml
logs:
  - type: file
    path: /var/log/learning-checkout-api/app.log
    service: learning-checkout-api
    source: nodejs
    tags:
      - env:lab
    log_processing_rules:
      - type: exclude_at_match
        name: drop_lab_successful_health_checks
        pattern: '"event_name"\s*:\s*"health_check_success"'
```

Đây là cấu hình minh họa cho nguồn lab; đường dẫn và source phải phù hợp triển khai.

### 5.1. Rule khớp nội dung, không phải query Explorer

`pattern` là biểu thức chính quy cho nội dung ở giai đoạn xử lý tương ứng. Nó không phải truy vấn như:

```text
@event_name:health_check_success
```

Cú pháp `@...` dùng trong tìm thuộc tính tùy chỉnh ở một góc truy vấn phù hợp; không nên đưa nguyên vào regex Agent rồi kỳ vọng nó đọc JSON như một parser trường.

### 5.2. Vì sao không chỉ khớp chữ health?

Một mẫu quá rộng có thể khớp cả lỗi thật, thông báo khởi động hoặc nội dung trong message. Fixture chọn cặp tên trường/giá trị cụ thể để thể hiện ý định.

Ngay cả regex cụ thể vẫn phải được kiểm tra với schema thực tế. Nếu nguồn đổi tên trường, rule có thể không còn khớp; nếu nội dung chứa chuỗi giống trường ở nơi khác, cần xem khả năng khớp ngoài ý định.

### 5.3. Exclude là mất dữ liệu ở phía sau

Bản ghi bị loại tại Agent không đến quy tắc tạo metric từ logs ở phía Datadog trong tuyến đó. Nếu trước đây dùng health checks cho một metric hoặc điều tra, việc lọc có thể đổi kết quả.

Bản gốc có thể còn tại nguồn theo vòng đời riêng, nhưng không nên mặc định luôn có thể đọc lại và gửi lại toàn bộ. Nguồn có thể xoay vòng hoặc bị xóa trước khi phát hiện sai rule.

## 6. Cấu hình include_at_match có phạm vi rõ

Một nguồn thử có thể chỉ cần giữ hai loại sự kiện:

```yaml
log_processing_rules:
  - type: include_at_match
    name: include_selected_lab_events
    pattern: '"event_name"\s*:\s*"(checkout_completed|payment_timeout)"'
```

Ý định là chọn checkout hoàn tất hoặc payment timeout theo mẫu. Đây là lựa chọn khác với rule exclude ở trên: các sự kiện khác không nằm trong allowlist sẽ không đi qua rule include.

### 6.1. Nhiều rule include không phải cách viết OR tùy ý

Với cơ chế include của Agent, nhiều rule include yêu cầu bản ghi đáp ứng các mẫu include tương ứng. Không viết một rule chọn checkout và một rule chọn payment rồi giả định chỉ cần khớp một trong hai.

Nếu ý định là OR, biểu diễn các khả năng trong một mẫu phù hợp như ví dụ, hoặc dùng cơ chế được hỗ trợ có đúng ngữ nghĩa. Kiểm tra bằng bản ghi thuộc từng nhánh và bản ghi ngoài mọi nhánh.

### 6.2. Allowlist dễ bỏ sự kiện mới

Khi ứng dụng thêm một loại lỗi nhưng rule include chưa được cập nhật, dữ liệu mới có thể không được gửi. Vì vậy, include phù hợp khi nguồn và hợp đồng sự kiện được kiểm soát rõ.

Đừng dùng allowlist chỉ để giảm mọi khối lượng không hiểu. Cần biết những bản ghi nào đang bị loại và ai chịu trách nhiệm khi schema đổi.

## 7. Che nội dung bằng mask_sequences

Ví dụ source rule để thay cặp trường `auth_token` trong fixture:

```yaml
log_processing_rules:
  - type: mask_sequences
    name: mask_lab_auth_token
    pattern: '"auth_token"\s*:\s*"[^"]*"'
    replace_placeholder: '"auth_token":"[REDACTED]"'
```

Với dữ liệu thử:

```json
{"event_name":"checkout_completed","auth_token":"DEMO_ONLY_TOKEN_ABC"}
```

kết quả nội dung mong muốn là:

```json
{"event_name":"checkout_completed","auth_token":"[REDACTED]"}
```

Rule thay toàn bộ cặp trường khớp bằng một chuỗi vẫn có cấu trúc JSON phù hợp với fixture.

### 7.1. Giới hạn của regex này

Ví dụ giả định giá trị trường là một chuỗi đơn giản không có dấu nháy escape bên trong và khóa đúng cách viết. Nó không phải parser JSON đầy đủ.

Cần xem những trường hợp như:

- Tên khóa thay đổi hoặc khác hoa/thường.
- JSON lồng trong một string đã escape.
- Giá trị xuất hiện thêm trong message hoặc một trường khác.
- Cấu trúc nested hoặc định dạng không giống fixture.
- Log bị chia nhiều dòng trước giai đoạn áp rule.

Nếu hợp đồng nguồn phức tạp, xử lý có cấu trúc ở nguồn hoặc collector phù hợp có thể dễ kiểm soát hơn một tập regex ngày càng rộng.

### 7.2. Giữ khả năng điều tra sau khi che

Placeholder giúp biết trường đã tồn tại nhưng không giữ giá trị. Nếu còn cần loại thông tin, có thể thiết kế trường phân loại an toàn ở nguồn, chẳng hạn cơ chế xác thực hoặc nhóm lỗi, thay vì giữ token.

Đừng đưa giá trị nhạy cảm sang một tag mới để tránh rule che. Hashing hoặc đổi cách biểu diễn không tự làm mọi thông tin mất khả năng liên kết hoặc trở thành không nhạy cảm.

## 8. Ví dụ kết hợp exclude và mask

Với fixture của bài, có thể dùng:

```yaml
logs:
  - type: file
    path: /var/log/learning-checkout-api/app.log
    service: learning-checkout-api
    source: nodejs
    tags:
      - env:lab
    log_processing_rules:
      - type: exclude_at_match
        name: drop_lab_successful_health_checks
        pattern: '"event_name"\s*:\s*"health_check_success"'
      - type: mask_sequences
        name: mask_lab_auth_token
        pattern: '"auth_token"\s*:\s*"[^"]*"'
        replace_placeholder: '"auth_token":"[REDACTED]"'
```

Ý định:

1. Health check thành công không được gửi theo nguồn này.
2. Các bản ghi còn lại tiếp tục đi qua.
3. Trường token thử ở dạng được nhận diện được che trước khi gửi.
4. Health check thất bại vẫn còn để điều tra.

Khi mở rộng, cần hiểu thứ tự áp dụng cùng vị trí xử lý trong tuyến Agent thực tế. Tránh thiết kế một bộ lọc phụ thuộc vào phần nội dung đã bị một bước trước thay đổi mà chưa kiểm chứng.

Không ghép thêm ví dụ include ở mục trước vào cấu hình này chỉ vì muốn có đủ mọi loại rule. Mỗi rule phải phục vụ một điều kiện thực sự cần.

## 9. Regex, YAML và lớp đóng gói cấu hình

### 9.1. Có thể có nhiều lớp escape

Một pattern trong `datadog.yaml` khác cách biểu diễn cùng chuỗi trong JSON label hoặc annotation. JSON cần escape dấu gạch chéo ngược theo quy tắc của nó; YAML còn có cách quote riêng.

Trong ví dụ file YAML, dấu nháy đơn giúp biểu diễn nhiều ký tự regex theo nghĩa literal của YAML. Nếu đưa cấu hình vào biến môi trường, chart hoặc một chuỗi JSON, phải xử lý đúng lớp tương ứng.

Đừng thêm hoặc bỏ dấu escape chỉ vì pattern nhìn không giống ở hai nơi. So giá trị cuối cùng Agent thực sự nhận.

### 9.2. Dùng tính năng regex được hỗ trợ

Cơ chế rule Agent có tập cú pháp regex riêng theo triển khai. Không mặc định lookaround, backreference trong pattern hoặc những phần mở rộng của một công cụ regex trên web đều được hỗ trợ.

Chọn mẫu đơn giản, có mục đích và thử bằng chính đường xử lý dùng trong Agent. Một mẫu hợp lệ trong một ngôn ngữ khác chưa đủ chứng minh hợp lệ ở đây.

### 9.3. Ranh giới bản ghi quan trọng

Nếu một stack trace được gom nhiều dòng, rule có thể nhìn thấy nội dung khác với từng dòng thô tại nguồn. Cần xác định bước nhiều dòng, parse và rule nằm ở đâu theo tuyến hỗ trợ.

Các ký hiệu đầu/cuối dòng và mẫu có dấu chấm cần được kiểm tra trên bản ghi thực tế. Tránh suy ngữ nghĩa chỉ từ một fixture một dòng rồi áp cho mọi nguồn.

## 10. Rule cấp nguồn và rule phạm vi rộng

Bài học dùng rule tại một nguồn để dễ xác định phạm vi. Các triển khai có thể có khả năng cấu hình xử lý ở phạm vi rộng hơn.

Trước khi mở rộng, kiểm tra:

| Câu hỏi | Ý nghĩa |
| --- | --- |
| Rule áp dụng nguồn nào? | Tránh lọc cả nguồn không liên quan |
| Nguồn có cùng format không? | Một regex chung có thể khớp khác nhau |
| Tên trường/mức độ có thống nhất không? | Tránh bỏ lỗi do khác schema |
| Có metric hoặc monitor phụ thuộc không? | Lọc trước intake có thể đổi tập đầu vào |
| Ai duy trì? | Có người xử lý khi ứng dụng đổi log |
| Khôi phục ra sao? | Trở lại chính sách đã được kiểm chứng |

Một rule toàn bộ fleet có thể ảnh hưởng nhiều service. Thử ở phạm vi lab hoặc một nhóm nhỏ có dữ liệu đại diện trước khi mở rộng theo quy trình môi trường.

## 11. Kiểm chứng bằng ma trận dữ liệu

Không chỉ thử một dòng khớp. Cần cả trường hợp giữ, bỏ, che và không nên che.

| Dữ liệu thử | Kỳ vọng |
| --- | --- |
| `health_check_success` | Bị exclude theo rule cụ thể |
| `health_check_failed` | Được giữ |
| Checkout có token thử | Được giữ, giá trị được che |
| Timeout có token thử | Được giữ, giá trị được che |
| Bản ghi không có trường token | Không bị thay ngoài ý định |
| Chuỗi giống token ở trường khác | Xác định rule có bao phủ hay chưa; không tự coi đã an toàn |
| Schema có escaped JSON | Được đánh giá theo hợp đồng, phát hiện giới hạn regex |
| Một event mới | Xem tác động nếu dùng include allowlist |

Tất cả fixture nên là dữ liệu tổng hợp. Không cần dùng bí mật thật để chứng minh cơ chế che.

### Quy trình thực hành

1. Lưu hoặc xác định cấu hình nguồn chuẩn và cách khôi phục.
2. Đưa fixture vào nguồn lab theo cách ứng dụng phát log hợp lệ.
3. Áp dụng rule bằng phương thức Agent triển khai hỗ trợ.
4. Kiểm tra cấu hình được nạp và trạng thái nguồn.
5. Tạo bản ghi mới sau thời điểm áp dụng.
6. Xác nhận các bản ghi cần giữ đã đến và nội dung che đúng.
7. Kiểm tra những dòng cần loại trong bối cảnh tập tìm kiếm có thể đối chiếu.
8. Ghi kết quả từng trường hợp và giới hạn chưa bao phủ.

Với Agent Linux thông dụng, có thể dùng:

```bash
sudo datadog-agent configcheck
sudo datadog-agent status
```

Cách gọi khác theo hệ điều hành/container. Cấu hình được nhận diện không tự chứng minh regex làm đúng điều mong muốn; vẫn cần kiểm tra đầu ra.

## 12. Không tìm thấy chưa phải bằng chứng duy nhất về việc che hoặc loại

Một log có thể không xuất hiện trong Explorer vì sai thời gian, service, quyền, chính sách dữ liệu hoặc tuyến gửi lỗi. Không dùng sự vắng mặt đơn lẻ làm chứng minh rằng rule đã loại đúng.

Cần có các đối chiếu:

- Nguồn đã có bản ghi thử.
- Những bản ghi cần giữ cùng lượt đã đến nơi.
- Rule/cấu hình đúng đã có hiệu lực.
- Cửa sổ và phạm vi tìm kiếm phù hợp.
- Chính sách tìm kiếm/lưu giữ của bài thử không làm che mất kết quả kiểm chứng.

Với masking, bằng chứng mạnh hơn là bản ghi cần giữ vẫn xuất hiện nhưng giá trị thử đã được thay đúng. Đồng thời kiểm tra các trường khác để không bỏ sót bản sao của cùng thông tin.

Nếu cần kiểm tra dữ liệu rời một ranh giới cụ thể, dùng cách quan sát được phép của môi trường với fixture tổng hợp. Không bật log thô toàn bộ payload thật chỉ để kiểm tra một rule che.

## 13. Tác động lên metrics, điều tra và chi phí

### Metrics từ logs

Bản ghi bị lọc trước intake không đóng góp vào quy tắc tạo metric phía sau trong tuyến đó. Nếu error rate trước đây được suy từ một tập log, thay include/exclude có thể đổi tử số, mẫu số hoặc cả hai.

### Điều tra sự cố

Bỏ hết log định kỳ có thể giảm nhiễu nhưng cũng mất một tín hiệu chứng minh nguồn còn hoạt động. Nếu cần heartbeat, thiết kế tín hiệu phù hợp thay vì vô tình phụ thuộc vào dữ liệu đã bỏ.

Che một trường có thể làm mất khả năng tìm theo giá trị đó. Cần giữ các định danh tương quan được phép và thông tin phân loại đủ cho cuộc điều tra.

### Khối lượng và sử dụng

Lọc trước khi gửi có thể giảm dữ liệu từ chặng đó trở đi. Masking giữ bản ghi nên không tự tương đương giảm số log. Cách tính sử dụng phụ thuộc sản phẩm cùng cấu hình tài khoản.

Đánh giá kết quả bằng cả giá trị vận hành, khối lượng và chất lượng dữ liệu, không chỉ số bản ghi giảm.

## 14. Quản lý thay đổi và phục hồi

Quản lý rules như cấu hình có phiên bản. Ghi mục đích, nguồn áp dụng, fixture kiểm chứng và chủ sở hữu.

Khi thay ứng dụng hoặc format log, chạy lại những tình huống quan trọng. Một khóa đổi tên hoặc chuỗi JSON được bọc thêm một lớp có thể làm rule không còn tác dụng.

Khi một rule gây mất dữ liệu cần thiết, dừng mở rộng, xác định phạm vi và khôi phục cấu hình theo quy trình. Với rule che, kế hoạch phục hồi phải duy trì chính sách dữ liệu đã được chấp nhận; không vô tình mở lại việc gửi nội dung không cần thiết chỉ để hết lỗi cấu hình.

Dữ liệu đã bị loại có thể không khôi phục được nếu nguồn không còn. Đây là lý do cần kiểm chứng bằng fixture cùng phạm vi nhỏ trước khi áp dụng rộng.

## 15. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Dùng query Explorer làm regex Agent | Rule không khớp như mong muốn | Phân biệt thuộc tính đã parse và nội dung nguồn |
| Regex quá rộng như mọi dòng có health | Bỏ cả lỗi cần điều tra | Chọn sự kiện/điều kiện có hợp đồng rõ |
| Nhiều include bị hiểu như OR | Dữ liệu bị loại ngoài ý định | Dùng một mẫu OR phù hợp và thử từng nhánh |
| Che một vị trí nhưng giá trị còn ở message | Thông tin vẫn được gửi | Kiểm tra toàn schema và giảm từ nguồn |
| Regex làm JSON hỏng | Không parse được đầu ra | Kiểm tra cấu trúc sau thay thế |
| Sai escape khi chuyển sang label/annotation | Agent nhận mẫu khác | Kiểm tra giá trị cuối sau mọi lớp đóng gói |
| Không tìm thấy được coi là đã lọc đúng | Bỏ qua lỗi đường thu hoặc chính sách tìm kiếm | Có đối chiếu bản ghi giữ và trạng thái tuyến |
| Rule mới được kỳ vọng sửa lịch sử | Dữ liệu cũ vẫn còn theo vòng đời riêng | Tách thay đổi tương lai khỏi quản lý dữ liệu đã gửi |
| Bỏ dữ liệu rồi quên metric phụ thuộc | Metric suy ra đổi nghĩa | Kiểm tra downstream trước thay đổi |

## 16. Bài thực hành và tiêu chí hoàn thành

Trong nguồn lab được phép:

1. Định nghĩa bản ghi nào cần giữ, loại hoặc che cùng lý do.
2. Chuẩn bị fixture tổng hợp có cả thành công, lỗi và trường hợp không khớp.
3. Viết rule nguồn theo schema Agent hỗ trợ.
4. Giải thích cách quote/escape ở nơi cấu hình thực sự được lưu.
5. Áp dụng ở phạm vi nhỏ và kiểm tra cấu hình hiệu lực.
6. Xác nhận các bản ghi giữ vẫn đến, trường che được thay đúng và JSON còn hợp lệ.
7. Kiểm tra giới hạn regex với một schema biến thể.
8. Giải thích ảnh hưởng lên metric từ logs và khả năng điều tra.
9. Ghi chủ sở hữu, fixture cùng cách phục hồi cấu hình.
10. Nêu dữ liệu nào ở trước Agent hoặc trong lịch sử không bị rule này thay đổi.

Bài học hoàn tất khi người học chứng minh được rule thực hiện đúng ý định trên nguồn cụ thể và mô tả giới hạn của nó. Lọc có mục đích, che có kiểm chứng và giảm dữ liệu từ nơi phát sinh giúp đường thu Datadog giữ đủ bằng chứng vận hành mà không chuyển những nội dung không cần thiết.