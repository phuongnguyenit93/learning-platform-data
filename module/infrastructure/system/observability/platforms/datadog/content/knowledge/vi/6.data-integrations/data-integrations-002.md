# Kích hoạt integration và xác minh dữ liệu thực sự được nhận

Một integration có thể đã được thêm vào organization nhưng chưa thu được dữ liệu. Dashboard đi kèm cũng có thể xuất hiện trước khi nguồn được cấu hình đúng. Vì vậy, cần phân biệt trạng thái cài đặt hoặc kết nối với bằng chứng telemetry mới đã đến Datadog.

Bài học xây dựng một quy trình chung, sau đó áp dụng vào HTTP Check: Agent gọi một endpoint được giao, tạo tín hiệu về khả năng đáp ứng và thời gian phản hồi, rồi bạn kiểm chứng đúng dữ liệu ở Datadog.

## 1. Xác định loại integration trước khi kích hoạt

Datadog có những kiểu kết nối khác nhau, gồm Agent-based integrations, integrations dùng xác thực với dịch vụ bên ngoài và integrations thông qua thư viện. Cách cài và cấu hình phụ thuộc kiểu kết nối. [Introduction to Integrations](https://docs.datadoghq.com/getting_started/integrations/)

| Loại đường thu | Nơi cần chú ý | Ví dụ câu hỏi |
|---|---|---|
| Qua Agent | Gói check, cấu hình instance, nguồn mà Agent truy cập | Agent có đọc được trạng thái dịch vụ không? |
| Qua tài khoản hoặc API nhà cung cấp | Kết nối, quyền, phạm vi tài khoản và tài nguyên | Tích hợp có quyền đọc đúng tài nguyên không? |
| Qua thư viện ứng dụng | Cài thư viện, khởi tạo, cấu hình và đường xuất | Tiến trình có thực sự phát telemetry không? |

Không áp dụng quy trình sửa tệp conf.d cho mọi integration. Ngược lại, bấm một mục trong giao diện không tự cấu hình một endpoint riêng mà chỉ Agent trong mạng nội bộ tiếp cận được.

## 2. “Đã bật” có thể chỉ là một chặng

Một chuỗi kiểm chứng hữu ích:

```mermaid
flowchart LR
    A[Chọn integration] --> B[Cài hoặc kết nối thành phần cần thiết]
    B --> C[Cấu hình đúng nguồn]
    C --> D[Truy cập và thu được tín hiệu]
    D --> E[Xuất dữ liệu]
    E --> F[Truy vấn dữ liệu mới trong Datadog]
```

Mỗi chặng có một loại bằng chứng:

| Chặng | Bằng chứng |
|---|---|
| Thành phần đã có | Gói, thư viện hoặc kết nối phù hợp được xác nhận |
| Cấu hình được nhận | Instance hoặc phạm vi nguồn xuất hiện đúng |
| Thu thành công | Kết quả thực thi và trạng thái nguồn |
| Gửi thành công | Không có lỗi chặn ở tuyến xuất liên quan |
| Nhận đúng | Có dữ liệu mới trong đúng site, organization và phạm vi truy vấn |

Một tài nguyên giao diện được tạo không tự chứng minh các chặng sau đã hoàn tất.

## 3. Đọc trang integration theo mục tiêu

Trước khi cấu hình, xác định từ tài liệu chính thức:

1. **Installation:** thành phần đã đi kèm Agent hay cần cài thêm?
2. **Configuration:** nguồn nào cần khai báo và quyền nào cần có?
3. **Data Collected:** metrics, events hoặc service checks nào được tạo?
4. **Validation:** cách kiểm tra tại nguồn thu?
5. **Troubleshooting:** lỗi thường nằm ở đâu?

Ghi tên check và tên tín hiệu dự kiến. Tên sản phẩm hiển thị trong danh mục có thể khác tên dùng ở CLI.

Không đoán metric từ tên integration. Nếu integration tạo service check, việc tìm một metric không tồn tại sẽ dẫn bạn sang hướng điều tra sai.

## 4. Tình huống thực hành: HTTP Check

HTTP Check kiểm tra endpoint HTTP cục bộ hoặc từ xa và có thể gửi thời gian phản hồi. Check này đi kèm gói Agent; cấu hình instance được đặt trong http_check.d/conf.yaml, sau đó xác minh http_check trong trạng thái Agent. [HTTP Check](https://docs.datadoghq.com/integrations/http_check/)

### 4.1. Điều kiện đầu vào

Chuẩn bị:

- Một Agent đã gửi được dữ liệu cơ bản.
- Một endpoint kiểm tra được phép truy cập định kỳ.
- Địa chỉ có thể tiếp cận từ môi trường Agent.
- Quyền chỉnh integration trên host hoặc nguồn quản lý tương ứng.
- Quyền xem dữ liệu ở organization đích.
- Một tên và tag riêng cho instance thử.

Ví dụ dùng:

```text
http://127.0.0.1:8080/health
```

Địa chỉ này chỉ phù hợp khi endpoint thực sự nằm trong không gian mạng mà Agent hiểu là localhost. Nếu Agent ở container hoặc trên máy khác, thay bằng địa chỉ phù hợp từ chính nơi Agent chạy.

### 4.2. Chọn endpoint không gây thay đổi nghiệp vụ

Health endpoint nên là đường đọc trạng thái phù hợp với mục tiêu kiểm tra. Không chọn một URL tạo đơn hàng, xóa dữ liệu hoặc gửi thông báo rồi gọi lặp để kiểm chứng integration.

Cũng cần hiểu endpoint đang kiểm tra điều gì. Một phản hồi khỏe của tiến trình chưa chắc xác nhận toàn bộ hành trình đăng ký khóa học hoặc mọi dịch vụ phụ thuộc.

## 5. Khai báo cấu hình có phạm vi rõ

Trên Linux, ví dụ tệp:

```text
/etc/datadog-agent/conf.d/http_check.d/conf.yaml
```

Nội dung minh họa:

```yaml
init_config:

instances:
  - name: learning-api-health-lab
    url: http://127.0.0.1:8080/health
    timeout: 3
    http_response_status_code: 200
    collect_response_time: true
    tags:
      - env:staging
      - service:learning-api
      - probe:learning-api-health-lab
```

Các tùy chọn timeout, mã phản hồi mong đợi, thu thời gian và tags được mô tả trong mẫu cấu hình chính thức. Tùy chọn phải phù hợp phiên bản integration đang dùng. [HTTP Check Configuration Example](https://github.com/DataDog/integrations-core/blob/master/http_check/datadog_checks/http_check/data/conf.yaml.example)

Đây là cấu hình cho một endpoint thực hành; thay URL theo nguồn được giao. Không thêm bản sao nếu đã có một instance kiểm tra cùng nguồn.

### 5.1. Ý nghĩa các quyết định

| Thành phần | Mục đích |
|---|---|
| name | Nhận diện instance cấu hình |
| url | Nguồn thực sự được Agent gọi |
| timeout | Giới hạn chờ của lần kiểm tra |
| http_response_status_code | Tiêu chí phản hồi phù hợp bài thử |
| collect_response_time | Thu tín hiệu thời gian phản hồi |
| env và service | Đặt kết quả vào ngữ cảnh vận hành |
| probe | Phân biệt nguồn kiểm tra thực hành |

Probe là tag do bài học đặt để truy vấn rõ phạm vi, không phải một trường bắt buộc của HTTP Check.

Nếu kiểm tra một dịch vụ từ xa, host của metric có thể là máy chạy Agent kiểm tra. Không suy ra máy gửi phép đo chính là máy cung cấp endpoint; hãy dùng ngữ cảnh probe và nguồn để đọc đúng ý nghĩa.

### 5.2. Thông tin xác thực và TLS

Nếu endpoint dùng xác thực hoặc HTTPS, cần cấu hình theo tài liệu và yêu cầu của môi trường. Không đưa bí mật vào tên instance, URL có thể hiển thị rộng hoặc tag.

Một lỗi TLS cần được điều tra về chứng chỉ, tên truy cập và chuỗi tin cậy. Không mặc định bỏ kiểm tra TLS là cách hoàn tất integration.

## 6. Áp dụng rồi kiểm tra tại Agent

Trên Linux dùng systemd:

```bash
sudo systemctl restart datadog-agent
sudo datadog-agent status
```

Để xem cấu hình và thử check, với tài khoản Agent đã xác nhận là dd-agent:

```bash
sudo -u dd-agent -- datadog-agent configcheck
sudo -u dd-agent -- datadog-agent check http_check
```

Dùng lệnh quản lý dịch vụ và danh tính phù hợp với nền tảng thực tế.

Status, configcheck và check phục vụ các mục tiêu khác nhau: xem trạng thái, xem cấu hình đã nạp và thực thi check được chỉ định. [Agent Commands](https://docs.datadoghq.com/agent/configuration/agent-commands/)

### 6.1. Cấu hình có được nhận không?

Trong kết quả liên quan, xác nhận:

- Có http_check.
- Đúng instance.
- URL đúng.
- Tag đúng.
- Không có instance trùng ngoài dự định.
- Không có lỗi cấu hình chặn.

Nếu cấu hình chưa được nhận, chưa cần điều tra metric tại dashboard. Hãy sửa đúng nguồn cấu hình và cách áp dụng.

### 6.2. Check thực thi được không?

Đọc kết quả theo từng instance.

Có hai loại kết luận cần tách:

- Collector chạy được và tạo một kết quả báo endpoint không đáp ứng yêu cầu.
- Collector không chạy được do lỗi cấu hình hoặc thành phần.

Một service check báo trạng thái xấu có thể là dữ liệu đúng về nguồn, không phải bằng chứng integration chưa hoạt động.

### 6.3. Thử thủ công có giới hạn gì?

Một lần check thủ công không chứng minh dịch vụ đã chạy đúng theo lịch. Tiến trình thử có thể khác ngữ cảnh quyền hoặc thời điểm với dịch vụ.

Sau khi thử, quay lại status của Agent đang chạy và xác nhận dữ liệu mới tại Datadog.

Không chạy một check có nhiều instance ngoài phạm vi được giao chỉ để xem có gì xảy ra. Lần thực thi có thể tạo yêu cầu đến các nguồn đã khai báo.

## 7. Xác minh dữ liệu mới trong Datadog

### 7.1. Chọn đúng phạm vi

Mở đúng site và organization. Chọn thời gian bao quanh lúc áp dụng cấu hình, với múi giờ rõ ràng.

Bắt đầu từ tên tín hiệu đã xác định trong Data Collected, không từ một dashboard tổng quát chưa rõ bộ lọc.

### 7.2. Xem thời gian phản hồi

HTTP Check cung cấp metric network.http.response_time với đơn vị giây. Khi không nhận được phản hồi, không nên mặc định metric thời gian phản hồi vẫn có một giá trị mới để xem. [HTTP Check](https://docs.datadoghq.com/integrations/http_check/)

Truy vấn minh họa:

```text
avg:network.http.response_time{env:staging,service:learning-api,probe:learning-api-health-lab}
```

Nếu có nhiều Agent cùng kiểm tra, có thể cần nhóm hoặc lọc thêm host để phân biệt vị trí đo.

Kiểm tra:

1. Có điểm dữ liệu sau mốc triển khai.
2. Tag probe đúng.
3. Giá trị có đơn vị phù hợp.
4. Dữ liệu tiếp tục cập nhật theo thiết kế.
5. Không vô tình trộn một probe cũ có tên gần giống.

### 7.3. Xem service check

HTTP Check có service check http.can_connect. Hãy tìm nó trong công cụ xem hoặc cấu hình cảnh báo phù hợp, rồi giới hạn theo tag của instance thực hành.

Không nhầm:

```text
http.can_connect          -> service check
network.http.response_time -> metric thời gian
```

Tên gần nhau không đồng nghĩa cùng loại dữ liệu. Cách truy vấn và cách dùng trong monitor cần phù hợp với từng loại.

### 7.4. Có dữ liệu xấu vẫn có thể là nhận dữ liệu thành công

Giả sử endpoint trả mã ngoài tiêu chí đã cấu hình. Service check có thể phản ánh trạng thái không đạt.

Khi đó, kết luận đúng có thể là:

- Integration đã nhận và gửi kết quả.
- Endpoint chưa đạt điều kiện kiểm tra.
- Cần xử lý nguyên nhân ở nguồn hoặc sửa tiêu chí nếu tiêu chí không đúng mục tiêu.

Không sửa trạng thái bằng cách mở rộng mọi mã phản hồi được chấp nhận mà chưa hiểu hành vi endpoint.

## 8. Xác nhận tính liên tục và độ mới

Một metric có trong danh sách gợi ý chưa chứng minh lần triển khai hiện tại hoạt động. Đó có thể là dữ liệu từ cấu hình cũ.

Quy trình đề xuất:

1. Ghi thời điểm áp dụng.
2. Xác định điểm mới trong phạm vi đó.
3. Quan sát ở một thời điểm tiếp theo.
4. Xác nhận dữ liệu tiến lên.
5. Đối chiếu Agent và tag nguồn.

Không yêu cầu một con số phải thay đổi rõ mới coi là dữ liệu mới. Endpoint nhẹ có thể có thời gian phản hồi tương đối ổn định.

Ngược lại, đừng coi đường biểu đồ còn được hiển thị là bằng chứng nguồn còn hoạt động; cần hiểu thời gian điểm dữ liệu và cách trình bày khoảng trống.

## 9. Nếu integration dùng API cloud thay vì Agent

Quy trình kiểm chứng vẫn có cùng logic nhưng bằng chứng đổi vị trí.

| Với Agent-based integration | Với tích hợp tài khoản hoặc API |
|---|---|
| Xem cấu hình instance | Xem tài khoản, dự án và phạm vi nguồn |
| Kiểm tra quyền truy cập của Agent | Kiểm tra quyền của kết nối nhà cung cấp |
| Chạy check có mục tiêu | Xem trạng thái đồng bộ hoặc thông báo lỗi được cung cấp |
| Xem trạng thái collector | Xem trạng thái kết nối và thu dữ liệu |
| Truy vấn dữ liệu mới | Truy vấn đúng tài nguyên, vùng và loại tín hiệu |

Không tự mở rộng quyền đến toàn bộ tài khoản cloud khi chỉ thiếu một tín hiệu. Cần biết dữ liệu yêu cầu quyền gì, nguồn nào đang thiếu và giới hạn của sản phẩm.

Một tài nguyên xuất hiện trong inventory chưa chắc có mọi metric được mong đợi. Đọc phạm vi dữ liệu thực sự của integration.

## 10. Dashboard có sẵn là công cụ hỗ trợ

Một dashboard đi kèm integration có thể giúp khám phá dữ liệu nhanh, nhưng thường chứa những giả định về metric, tag và nguồn.

Nếu dashboard trống:

1. Kiểm tra dữ liệu bằng truy vấn tối thiểu.
2. Đối chiếu bộ lọc môi trường, instance và host.
3. Xem metric đó có thuộc phạm vi đã bật không.
4. Kiểm tra khoảng thời gian.
5. Kiểm tra quyền của người xem.

Không đổi nguồn thu chỉ vì một widget có bộ lọc không phù hợp. Cũng không coi việc mở được dashboard là bằng chứng integration đã nhận dữ liệu.

Sau khi xác minh tuyến cơ bản, có thể lưu góc nhìn phù hợp và tạo monitor có mục tiêu vận hành riêng.

## 11. Bảng chẩn đoán

| Dấu hiệu | Lớp nên kiểm tra |
|---|---|
| Không thấy check trong Agent | Thành phần cài, tên check, cấu hình nạp |
| Có cấu hình nhưng sai endpoint | Nguồn quản lý và giá trị được triển khai |
| Connection refused | Địa chỉ, cổng, trạng thái nguồn và không gian mạng |
| Timeout | Kết nối, nguồn chậm, proxy và giới hạn chờ |
| Lỗi xác thực | Bí mật và quyền phía nguồn |
| Kết quả check báo nguồn không đạt | Tiêu chí và trạng thái thực của endpoint |
| Check tốt nhưng không thấy metric | Đường gửi, tên metric, tag, thời gian và quyền |
| Có metric nhưng thiếu service check | Loại tín hiệu, bộ lọc và vị trí tìm |
| Có dữ liệu nhưng thuộc môi trường sai | Cấu hình tag tại các lớp |
| Có hai nguồn giống nhau | Instance trùng hoặc nhiều Agent cùng đo |

Đi từ bằng chứng cụ thể. Một lỗi trên endpoint nguồn khác với lỗi kết nối từ Agent đến Datadog.

## 12. Tránh thu trùng và đo sai ý nghĩa

Nếu nhiều Agent kiểm tra cùng một URL, kết quả có thể phản ánh nhiều vị trí đo hợp lệ. Nhưng nếu không biết điều đó, một phép trung bình có thể trộn các điều kiện mạng khác nhau.

Trước khi nhân rộng, xác định:

- Cần một hay nhiều vị trí kiểm tra?
- Tag nào phân biệt vị trí?
- Ai sở hữu các instance?
- Dashboard cần tổng hợp theo cách nào?
- Monitor cần phản ứng với một vị trí hay toàn bộ?

Không gỡ một nguồn chỉ vì thấy cùng URL nếu hai nguồn được thiết kế để quan sát hai đường mạng khác nhau. Ngược lại, không giữ các bản sao ngoài dự định mà không có trách nhiệm vận hành.

Với một integration nhiều metrics, chỉ bật những tùy chọn phục vụ câu hỏi cần trả lời. Mở rộng dữ liệu cần đi cùng quản lý quyền, tài nguyên và phạm vi.

## 13. Tiêu chí nghiệm thu một integration

| Tiêu chí | Bằng chứng cần có |
|---|---|
| Đúng mục tiêu | Nguồn và câu hỏi vận hành được mô tả |
| Đúng cách kết nối | Agent, API hoặc thư viện phù hợp |
| Cấu hình có hiệu lực | Instance hoặc tài khoản nguồn được xác nhận |
| Quyền đủ | Thu được dữ liệu bằng danh tính thực tế |
| Dữ liệu mới | Có điểm hoặc sự kiện sau mốc triển khai |
| Ngữ cảnh đúng | Host, tài nguyên, môi trường và sở hữu phù hợp |
| Ý nghĩa đúng | Phân biệt trạng thái nguồn với trạng thái collector |
| Duy trì được | Có nguồn quản lý, người phụ trách và cách thay bí mật |
| Giới hạn rõ | Nêu loại dữ liệu hoặc chức năng chưa triển khai |

Một kết quả “integration đã installed” chưa đủ cho bảng này.

## 14. Bài tập thực hành

1. Chọn HTTP Check hoặc một integration được giao.
2. Đọc cách cài, cấu hình, dữ liệu tạo và bước validation.
3. Ghi nguồn, vị trí collector và tên tín hiệu dự kiến.
4. Thiết lập một instance có tag riêng.
5. Áp dụng cấu hình.
6. Kiểm tra cấu hình và thực thi tại nguồn thu.
7. Truy vấn dữ liệu mới ở Datadog.
8. Đối chiếu ít nhất hai thời điểm.
9. Ghi trạng thái nguồn và giới hạn kết luận.
10. Bàn giao cấu hình và trách nhiệm.

Nếu có yêu cầu thử trạng thái lỗi, chỉ dùng nguồn thử được phép và phương pháp đã được giao. Không làm gián đoạn một endpoint nghiệp vụ để chứng minh integration có thể báo lỗi.

Báo cáo đề xuất:

```text
Integration và kiểu kết nối:
Nguồn hoặc instance:
Vị trí thu thập:
Thông tin cấu hình không chứa bí mật:
Thời điểm áp dụng:
Bằng chứng cấu hình:
Bằng chứng thực thi:
Tín hiệu và truy vấn kiểm chứng:
Dữ liệu mới:
Trạng thái nguồn:
Chủ sở hữu và giới hạn:
```

## 15. Tự kiểm tra kiến thức

1. Vì sao thêm integration trong giao diện chưa đủ chứng minh có dữ liệu?
2. Ba kiểu đường thu phổ biến khác nhau ở vị trí cấu hình nào?
3. Data Collected giúp tránh lỗi điều tra nào?
4. Vì sao localhost phải được hiểu từ nơi Agent chạy?
5. Một check thực thi thành công nhưng báo endpoint không khỏe có phải là lỗi cài integration không?
6. Service check khác metric thời gian phản hồi ở đâu?
7. Vì sao cần điểm dữ liệu mới sau mốc triển khai?
8. Dashboard trống cần được kiểm tra bằng những bước nào?
9. Khi nào nhiều Agent kiểm tra cùng URL là hợp lệ?
10. Những bằng chứng nào đủ để nghiệm thu một integration?

Kích hoạt integration là bắt đầu một tuyến dữ liệu. Chỉ khi bạn xác nhận được cấu hình, thực thi, ngữ cảnh và dữ liệu mới tại đích, tuyến đó mới có cơ sở để phục vụ dashboard, điều tra và cảnh báo.