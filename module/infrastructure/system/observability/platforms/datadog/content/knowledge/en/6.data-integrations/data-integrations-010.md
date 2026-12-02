# Đánh giá integration cộng đồng, phiên bản và trách nhiệm vận hành

Một integration cộng đồng có thể bổ sung nguồn dữ liệu mà hệ thống quan sát đang thiếu. Tuy nhiên, việc có mã nguồn và một cấu hình mẫu chưa đủ để quyết định triển khai lâu dài. Nhóm sử dụng cần hiểu ai duy trì integration, phiên bản nào tương thích, dữ liệu được đo ra sao và ai xử lý khi đường thu thập gặp lỗi.

Bài học xây dựng một quy trình đánh giá từ nhu cầu đến vận hành. Mục tiêu là đưa ra quyết định có bằng chứng, đồng thời phân biệt trách nhiệm của người phát triển integration với trách nhiệm của nhóm vận hành nội bộ.

## 1. Phân biệt nguồn integration và phạm vi hỗ trợ

Datadog có các integrations đi kèm Agent và integrations được bổ sung riêng. Community integrations có thể được tìm trong integrations-extras và cài theo phương thức phù hợp môi trường. [Use Community and Marketplace Integrations](https://docs.datadoghq.com/agent/guide/use-community-integrations/)

| Khái niệm | Điều cần xác nhận |
|---|---|
| Integration đi kèm Agent | Có trong bản Agent nào và cập nhật theo cách nào? |
| Integration cộng đồng | Repository, maintainer, package và phạm vi tương thích là gì? |
| Integration do đối tác hoặc nhà phát hành cung cấp | Ai phát triển, ai phân phối và ai tiếp nhận vấn đề? |
| Integration tự xây dựng | Nhóm nội bộ nào sở hữu mã, phát hành và trực vận hành? |

Tên nơi phân phối không thay thế việc xác định chủ sở hữu và phạm vi hỗ trợ thực tế của integration cụ thể.

Repository integrations-extras nêu rõ integrations được cộng đồng duy trì, maintainer được ghi trong manifest.json và Datadog hỗ trợ theo khả năng. [Integrations Extras — Community Maintenance](https://github.com/DataDog/integrations-extras)

Không chuyển lời mô tả đó thành một cam kết phản hồi sự cố theo thời gian mà dự án không cung cấp.

## 2. Bắt đầu từ câu hỏi vận hành

Trước khi so sánh package, viết nhu cầu thành câu cụ thể.

Ví dụ:

```text
Cần biết một dịch vụ hàng đợi nội bộ có đang tích lũy công việc,
thời gian xử lý có tăng và nguồn dữ liệu có còn được thu đều không.
```

Sau đó xác định dữ liệu tối thiểu:

- Số công việc chờ hoặc một đại lượng backlog phù hợp.
- Lưu lượng xử lý.
- Lỗi của nguồn.
- Trạng thái thu thập.
- Tag để phân biệt môi trường và instance.

Một integration có nhiều metrics nhưng không có tín hiệu cần thiết vẫn có thể không đáp ứng mục tiêu.

### 2.1. Xem những lựa chọn đang có

Có thể đã có một integration khác được hỗ trợ trong môi trường, một endpoint OpenMetrics hoặc một nguồn logs đáp ứng câu hỏi. Không cần thêm một thành phần mới nếu nguồn hiện có đã đủ và có trách nhiệm vận hành rõ.

Ngược lại, không loại một integration cộng đồng chỉ vì nó không đi kèm Agent. Quyết định cần dựa trên khoảng trống dữ liệu cùng bằng chứng về khả năng sử dụng.

## 3. Hồ sơ đánh giá tối thiểu

Với integration được chọn, ghi:

| Nhóm thông tin | Nội dung cần có |
|---|---|
| Nguồn | Repository hoặc trang phân phối chính thức |
| Chủ sở hữu | Maintainer và đầu mối nội bộ |
| Phiên bản | Package, commit hoặc release được đánh giá |
| Mục tiêu | Câu hỏi vận hành và dữ liệu cần nhận |
| Tương thích | Agent, hệ điều hành, kiến trúc và phiên bản nguồn |
| Cài đặt | Phương thức trên host hoặc image container |
| Quyền | Tài nguyên và API mà integration cần tiếp cận |
| Dữ liệu | Metrics, service checks, logs hoặc sự kiện tạo ra |
| Kiểm chứng | Kịch bản và bằng chứng chấp nhận |
| Duy trì | Nâng cấp, thay bí mật, rollback và kết thúc sử dụng |

Hồ sơ phải gắn với một bản cụ thể. Đánh giá nhánh phát triển hôm nay nhưng triển khai một artifact khác mà không kiểm tra lại sẽ làm mất khả năng tái hiện.

## 4. Đánh giá người duy trì và trạng thái dự án

Những câu hỏi hữu ích:

1. Ai là maintainer được công bố?
2. Có hướng dẫn cài và cấu hình rõ không?
3. Có changelog hoặc mô tả thay đổi không?
4. Có kiểm thử liên quan đến hành vi integration không?
5. Những vấn đề đang mở có ảnh hưởng phiên bản dự định dùng không?
6. Có phản hồi hoặc phương án xử lý cho lỗi quan trọng không?
7. Dự án có được ghi nhận là ngừng duy trì hoặc chuyển nơi phát triển không?

### 4.1. Không dùng một dấu hiệu đơn lẻ để quyết định

Một dự án ít commit có thể đã ổn định, hoặc có thể bị bỏ mặc. Một dự án cập nhật thường xuyên có thể tích cực phát triển, hoặc có nhiều thay đổi chưa ổn định.

Cần xem nội dung thay đổi cùng yêu cầu của nguồn. Số lượng sao hoặc lượt tải không chứng minh tính đúng của metric hay khả năng xử lý sự cố trong môi trường của bạn.

### 4.2. Xác định phương án khi upstream chậm

Nếu phát hiện lỗi chặn vận hành, nhóm nội bộ cần biết có thể:

- Chuyển sang bản đã kiểm chứng.
- Tạm ngừng một chức năng thu.
- Duy trì bản sửa nội bộ có chủ sở hữu.
- Chuyển sang nguồn dữ liệu khác.
- Gửi vấn đề cùng bằng chứng đã loại bỏ thông tin nhạy cảm theo quy trình.

Không đưa một integration vào đường cảnh báo quan trọng mà chưa biết ai xử lý khi maintainer chưa thể phản hồi.

## 5. Ma trận tương thích phiên bản

Một integration không tồn tại độc lập. Nó chạy cùng Agent và những dependency khác.

| Thành phần | Cần ghi cụ thể |
|---|---|
| Agent | Phiên bản và cách triển khai |
| Integration package | Phiên bản chính xác |
| Runtime hoặc dependency | Những điều kiện mà bản integration yêu cầu |
| Hệ điều hành | Bản và họ nền tảng |
| Kiến trúc CPU | Kiến trúc thực tế của host hoặc image |
| Dịch vụ nguồn | Phiên bản và chế độ triển khai |
| Cơ chế xác thực | Loại tài khoản, TLS hoặc phương thức kết nối |
| Container image | Tag đã chọn và định danh artifact khi có |

### 5.1. Cài thành công chưa chứng minh tương thích ngữ nghĩa

Một package có thể cài được nhưng:

- Endpoint của nguồn đã đổi schema.
- Một metric đã đổi ý nghĩa.
- Tên trạng thái mới chưa được xử lý.
- Một tùy chọn bị bỏ qua.
- Quyền cần thiết khác với bản nguồn trước.

Vì vậy, kiểm tra tương thích gồm cả khả năng cài, khả năng chạy và tính đúng của dữ liệu.

### 5.2. Pin phiên bản để tái hiện

Ghi rõ bản integration và bản Agent đã kiểm chứng. Pin giúp tránh việc cùng một quy trình cài lấy hai nội dung khác nhau ngoài ý muốn.

Nhưng pin không bảo đảm tương thích với mọi bản Agent tương lai. Khi nâng Agent, cần xem lại cặp phiên bản và dependency liên quan.

Integration Management cung cấp show và freeze để xem package, phiên bản và các dependency Python trong môi trường Agent; tài liệu cũng nêu những ràng buộc khi nâng integration riêng. [Integration Management](https://docs.datadoghq.com/agent/guide/integration-management/)

Ví dụ đọc thông tin trên Linux:

```bash
sudo -u dd-agent -- datadog-agent integration freeze
```

Với một package cụ thể:

```text
sudo -u dd-agent -- datadog-agent integration show datadog-<TEN_PACKAGE>
```

Thay placeholder theo package thực tế và dùng danh tính phù hợp bản cài.

## 6. Xem quyền, dependency và đường dữ liệu

Một integration là mã thực thi trong môi trường quan sát. Cần hiểu nó làm gì với nguồn và dữ liệu, không chỉ xem cấu hình mẫu.

### 6.1. Quyền nguồn

Xác định:

- API, cổng, tệp hoặc socket được truy cập.
- Tài khoản và quyền cần thiết.
- Có thao tác chỉ đọc hay có khả năng thay đổi trạng thái.
- Có thể giới hạn tài nguyên được quan sát không.
- Có truy vấn nặng hoặc gọi nhiều endpoint không.

Không dùng quyền quản trị rộng để bù cho việc chưa biết integration cần quyền gì.

### 6.2. Dependency

Xem dependency được khai báo và nguồn cài. Nếu cần thư viện native hoặc runtime bổ sung, đưa chúng vào kế hoạch build và vận hành.

Một bản chạy được trên x86-64 chưa tự chứng minh chạy được trên ARM64. Một thay đổi base image cũng có thể ảnh hưởng dependency dù version integration không đổi.

### 6.3. Nội dung dữ liệu

Kiểm tra những gì được gửi:

- Metric và đơn vị.
- Tag và số lượng giá trị.
- Nội dung log hoặc thông báo lỗi.
- Địa chỉ nội bộ hoặc định danh tài khoản.
- Khả năng đưa bí mật từ lỗi xác thực vào output.

Mục tiêu là biết phạm vi telemetry, để dữ liệu phục vụ câu hỏi đã xác định và có quyền sử dụng phù hợp.

### 6.4. Điều kiện phân phối

Xác nhận điều kiện sử dụng và phân phối theo quy trình của tổ chức, đặc biệt nếu cần đóng gói một image nội bộ hoặc duy trì bản sửa.

Không suy ra mọi repository có mã công khai đều có cùng điều kiện sử dụng.

## 7. Kiểm tra chất lượng dữ liệu

Integration tốt cần tạo dữ liệu có nghĩa, không chỉ có nhiều dòng output.

| Khía cạnh | Câu hỏi kiểm chứng |
|---|---|
| Đúng nguồn | Metric thuộc đúng instance không? |
| Đơn vị | Byte, giây, mili giây hay tỷ lệ? |
| Loại metric | Gauge, count hoặc rate có phù hợp đại lượng? |
| Phạm vi | Một instance, một tài nguyên con hay toàn cluster? |
| Trạng thái lỗi | Mất kết nối được biểu diễn ra sao? |
| Dữ liệu thiếu | Có bị biến thành 0 không đúng nghĩa không? |
| Tag | Có env, danh tính nguồn và chủ sở hữu cần thiết không? |
| Khối lượng | Số chuỗi có tăng không giới hạn theo ID không? |

### Ví dụ về lỗi ngữ nghĩa

Nguồn trả một bộ đếm tích lũy, nhưng integration coi nó là tốc độ tức thời. Biểu đồ có thể tăng đều và trông hợp lý nhưng không trả lời lưu lượng theo giây.

Một trường hợp khác là nguồn timeout, integration phát backlog bằng 0. Khi đó monitor có thể hiểu là hàng đợi đã hết việc dù thực tế không có phép đo.

Những lỗi này không nhất thiết làm package crash. Cần kiểm thử ý nghĩa với một trạng thái nguồn đã biết.

## 8. Thiết kế kiểm chứng trước khi triển khai rộng

Một chương trình thử có mục tiêu nên bao gồm:

| Kịch bản | Kết quả cần quan sát |
|---|---|
| Nguồn khỏe | Có dữ liệu đúng và trạng thái phù hợp |
| Nguồn không có tải | Giá trị 0 hoặc trạng thái không tải có nghĩa đúng |
| Sai thông tin xác thực trong môi trường thử | Có lỗi rõ, không lộ bí mật |
| Nguồn ngắt tạm thời có kiểm soát | Phân biệt mất dữ liệu với giá trị khỏe |
| Phục hồi kết nối | Thu trở lại và trạng thái cập nhật |
| Nguồn có nhiều tài nguyên con | Phạm vi cùng tag đúng, không bùng tổ hợp ngoài dự định |
| Collector khởi động lại | Cấu hình và package còn đúng |
| Nâng hoặc quay về bản đã chọn | Có thể tái hiện dữ liệu mong đợi |

Chỉ tạo tình huống lỗi trong nguồn thử và phạm vi được giao. Không cần làm gián đoạn production để đánh giá một integration mới.

### 8.1. So sánh với nguồn chuẩn

Đối chiếu một vài metric quan trọng với công cụ hoặc endpoint của chính nguồn.

So sánh cùng thời điểm và hiểu cách tổng hợp. Không yêu cầu số đọc tức thời trùng tuyệt đối với một biểu đồ đã lấy mẫu qua khoảng thời gian khác.

### 8.2. Kiểm tra ảnh hưởng lên nguồn

Đo tài nguyên và hành vi khi integration chạy:

- Số kết nối.
- Thời gian truy vấn.
- Tần suất gọi API.
- CPU và bộ nhớ collector.
- Băng thông và lượng dữ liệu.

Một integration thu đúng dữ liệu nhưng gây tải không phù hợp vẫn cần điều chỉnh trước khi nhân rộng.

## 9. Cài trên host và đóng gói container

Tài liệu community integration cung cấp dạng lệnh cài một phiên bản xác định trên host:

```text
sudo -u dd-agent -- datadog-agent integration install -t datadog-<TEN_INTEGRATION>==<PHIEN_BAN>
```

Với container, nên build image Agent chứa integration để thành phần tồn tại qua các lần tạo container. Ví dụ cấu trúc Dockerfile:

```dockerfile
FROM registry.datadoghq.com/agent:<PHIEN_BAN_AGENT_DA_CHON>
RUN agent integration install -r -t datadog-<TEN_INTEGRATION>==<PHIEN_BAN_INTEGRATION>
```

Các placeholder phải được thay bằng bản đã đánh giá; đây chưa phải Dockerfile chạy được nguyên trạng. [Use Community and Marketplace Integrations](https://docs.datadoghq.com/agent/guide/use-community-integrations/)

### 9.1. Tách build và cấu hình runtime

Image xác định phần mềm được chạy. Cấu hình runtime xác định nguồn, tag, bí mật và những tùy chọn vận hành.

Không đóng gói mật khẩu của production vào image chỉ vì integration cần thông tin xác thực.

### 9.2. Không dựa vào chỉnh sửa một container đang chạy

Cài thủ công trong một container có thể chỉ sửa instance hiện tại. Lần tạo lại từ image gốc có thể không có thay đổi đó.

Cần kiểm chứng artifact triển khai và một lần tạo mới theo mô hình thực tế, không chỉ kiểm tra container vừa được sửa.

### 9.3. Hành vi qua nâng cấp phải được xác nhận

Khả năng giữ package bổ sung qua nâng Agent phụ thuộc phiên bản và phương thức cài. Đọc hướng dẫn của cặp phiên bản đang dùng và kiểm chứng sau nâng; không mặc định mọi nâng cấp đều giữ hoặc đều xóa integration. [Integration Management](https://docs.datadoghq.com/agent/guide/integration-management/)

## 10. Trách nhiệm vận hành nội bộ

Một phân công đề xuất:

| Trách nhiệm | Đầu mối cần xác định |
|---|---|
| Chọn dữ liệu và ngưỡng vận hành | Chủ dịch vụ |
| Đánh giá mã và tương thích | Nhóm phụ trách integration hoặc nền tảng |
| Build và triển khai artifact | Nhóm nền tảng hoặc pipeline được giao |
| Cấp quyền nguồn | Chủ tài nguyên và quản trị truy cập |
| Quản lý bí mật | Cơ chế và người phụ trách của tổ chức |
| Xử lý collector lỗi | Nhóm trực hoặc chủ đường thu |
| Làm việc với upstream | Maintainer nội bộ hoặc đầu mối được chỉ định |
| Quyết định nâng, rollback, ngừng dùng | Chủ sở hữu có trách nhiệm |

Một người có thể giữ nhiều vai trò, nhưng không để một hàng không có người phụ trách.

### 10.1. Runbook cần có

Một runbook ngắn nên trả lời:

1. Integration phục vụ điều gì?
2. Nó đang chạy ở đâu và bằng bản nào?
3. Nguồn cấu hình và bí mật ở đâu?
4. Xem trạng thái và lỗi bằng cách nào?
5. Dữ liệu mới nào chứng minh đang hoạt động?
6. Khi mất nguồn, điều gì xảy ra với monitor?
7. Cách quay về artifact đã kiểm chứng?
8. Liên hệ ai nếu lỗi ở nguồn hoặc upstream?

Không ghi giá trị bí mật vào runbook.

## 11. Quản lý thay đổi và rollback

### Trước nâng

- Đọc changelog và những thay đổi cấu hình liên quan.
- So sánh metric, tag, đơn vị và hành vi lỗi.
- Kiểm tra tương thích với Agent và nguồn.
- Giữ artifact cùng cấu hình đã biết hoạt động.
- Xác định dashboard và monitor chịu ảnh hưởng.

### Trong thử nghiệm

Triển khai vào một phạm vi đại diện được giao. So sánh dữ liệu cũ và mới mà không tạo hai nguồn thu trùng ngoài dự định.

### Sau nâng

Xác nhận package thực tế, cấu hình có hiệu lực, dữ liệu mới và hành vi cảnh báo.

### Khi rollback

Quay về cặp artifact và cấu hình đã kiểm chứng. Không chỉ hạ package trong khi giữ một cấu hình mới không tương thích.

Ghi rõ dữ liệu lịch sử có thể dùng tên hoặc ý nghĩa cũ. Rollback phần mềm không tự sửa dữ liệu đã được gửi.

## 12. Đưa ra quyết định có điều kiện rõ

Không nên dùng một tổng điểm duy nhất để che một vấn đề chặn triển khai.

| Kết quả đánh giá | Ý nghĩa |
|---|---|
| Chấp nhận | Đáp ứng mục tiêu, bằng chứng đủ, có trách nhiệm vận hành |
| Chấp nhận trong phạm vi thử | Còn điều chưa biết nhưng có giới hạn và kế hoạch kiểm chứng |
| Cần bản sửa trước khi dùng | Có lỗi ảnh hưởng mục tiêu hoặc điều kiện triển khai |
| Chưa phù hợp | Không có nguồn dữ liệu cần thiết, không tương thích hoặc không có khả năng duy trì |

Ví dụ, tài liệu đẹp và nhiều metrics không bù được việc metric backlog sai đơn vị. Một dự án có maintainer tích cực cũng không bù được việc tổ chức chưa có quyền tiếp cận nguồn.

Quyết định cần ghi điều kiện, người chịu trách nhiệm và bằng chứng còn thiếu.

## 13. Tình huống đánh giá minh họa

Một integration cộng đồng cho dịch vụ hàng đợi nội bộ có:

- Metrics backlog và throughput.
- Một package có phiên bản rõ.
- Tài liệu chỉ ghi đã thử trên một phiên bản nguồn cũ.
- Không có kiểm thử khi API trả thiếu trường.
- Maintainer còn hoạt động.
- Nhóm nền tảng có thể build image và giữ bản sửa.

Kết luận ban đầu hợp lý có thể là chấp nhận trong phạm vi thử, kèm các điều kiện:

1. Xác minh schema API của nguồn thực tế.
2. Đối chiếu hai metrics quan trọng.
3. Kiểm tra dữ liệu thiếu và phục hồi.
4. Đánh giá lượng tag và tài nguyên.
5. Chốt chủ sở hữu cùng artifact rollback.

Đây là tình huống giả định để thực hành suy luận, không phải nhận xét về một integration cụ thể.

## 14. Bài tập đánh giá một integration được giao

1. Xác định nhu cầu và tín hiệu tối thiểu.
2. Tìm nguồn chính thức của integration.
3. Ghi maintainer cùng bản được đánh giá.
4. Lập ma trận tương thích.
5. Xem quyền, dependency và dữ liệu được phát.
6. Thiết kế kiểm chứng ngữ nghĩa và hành vi lỗi.
7. Chọn phương thức cài hoặc build có thể tái hiện.
8. Ghi đầu mối vận hành, runbook và rollback.
9. Thực hiện thử trong phạm vi được giao nếu có môi trường.
10. Đưa ra kết luận kèm bằng chứng và giới hạn.

Nếu chưa chạy được thử nghiệm, ghi rõ đánh giá đang dựa trên tài liệu hoặc mã nguồn, không báo đã xác nhận hoạt động thực tế.

Mẫu báo cáo:

```text
Integration và mục tiêu:
Nguồn, maintainer:
Phiên bản hoặc artifact:
Ma trận tương thích:
Quyền và dependency:
Dữ liệu quan trọng:
Kết quả kiểm chứng:
Ảnh hưởng tài nguyên:
Chủ sở hữu và runbook:
Nâng cấp, rollback:
Quyết định và điều kiện còn lại:
```

## 15. Tự kiểm tra kiến thức

1. Nguồn phân phối và trách nhiệm hỗ trợ khác nhau như thế nào?
2. Vì sao số sao hoặc ngày commit gần nhất chưa đủ để quyết định?
3. Tương thích cài đặt khác tương thích ngữ nghĩa dữ liệu ở đâu?
4. Pin integration có bảo đảm chạy với mọi Agent tương lai không?
5. Vì sao cần kiểm tra metric khi nguồn không có tải và khi nguồn mất kết nối?
6. Một bộ đếm tích lũy bị hiểu là tốc độ có thể làm sai kết luận gì?
7. Image container và cấu hình runtime nên được quản lý khác nhau ở đâu?
8. Nhóm nội bộ vẫn có trách nhiệm gì dù upstream có maintainer?
9. Rollback cần xem cả artifact và cấu hình như thế nào?
10. Khi nào nên chấp nhận trong phạm vi thử thay vì báo đã đủ điều kiện vận hành?

Integration cộng đồng có thể đem lại giá trị lớn khi được đánh giá như một thành phần phần mềm đang vận hành. Quyết định sử dụng đáng tin cậy cần gắn mục tiêu dữ liệu, phiên bản, bằng chứng kiểm chứng và trách nhiệm duy trì vào cùng một hồ sơ.