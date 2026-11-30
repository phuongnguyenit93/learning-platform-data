# Điều tra logs chỉ có ở Live Tail nhưng không có trong Explorer

Khi một bản ghi vừa xuất hiện trong Live Tail nhưng tìm lại bằng Log Explorer không thấy, người trực đang có một bằng chứng hữu ích: log đã đi tới đường xem luồng. Bước tiếp theo là xác định vì sao bản ghi không nằm trong kết quả tìm kiếm hiện tại, thay vì sửa ngay Agent hoặc mở toàn bộ indexing.

Bài học trong chương **Vận hành và khắc phục** này hướng dẫn điều tra theo một log mẫu: giữ dấu vết, chuẩn hóa truy vấn, xác định timestamp và nguồn tìm kiếm, lần theo index, exclusion, quota và quyền truy cập. Kết quả cần đạt là giải thích được số phận của bản ghi và chứng minh thay đổi đã sửa đúng phần gặp vấn đề.

Các bản ghi, tên dịch vụ, index, thời gian và chính sách trong ví dụ là giả định học tập. Bài không yêu cầu thay đổi tài khoản thật, tăng quota, tắt bộ lọc hoặc gửi lại dữ liệu production.

## 1. Live Tail chứng minh điều gì?

Datadog Live Tail hiển thị logs gần thời gian thực, bao gồm cả logs indexed và không indexed. Log ở đây đã được xử lý và bổ sung thông tin qua Log Pipelines. Khi lưu lượng phù hợp cao, màn hình có thể lấy mẫu để dễ theo dõi; vì vậy, số dòng nhìn thấy không phải số đếm đầy đủ của nguồn. [Tài liệu Live Tail](https://docs.datadoghq.com/logs/live_tail/).

Một số suy luận cần tách rõ:

| Bằng chứng | Điều đã biết | Điều còn phải kiểm tra |
|---|---|---|
| Thấy đúng mã giao dịch trong Live Tail | Bản ghi đó xuất hiện ở luồng đang xem | Có được chọn để index và giữ lại không? |
| Thấy nhiều log cùng service | Có dữ liệu từ service trong luồng | Bản ghi đang điều tra có cùng cấu trúc và chính sách không? |
| Explorer trả 0 kết quả | Không có kết quả trong truy vấn hiện tại | Có phải do thời gian, nguồn, filter, quyền hoặc chính sách? |
| Một log mới tương tự xuất hiện sau sửa | Luồng mới có một kết quả phù hợp | Bản ghi cũ có được khôi phục không? |

Không nên đồng nhất ingestion, indexing và truy vấn. Trong điều tra, hãy dùng câu đầy đủ: “đã thấy bản ghi có mã X ở Live Tail vào lúc Y” thay cho “log đã lên nên chắc chắn phải tìm được”.

Cũng không coi Live Tail là kho lưu lịch sử. Một ảnh chụp luồng giúp giữ dấu vết, nhưng không chứng minh có đường tìm lại sau khi rời màn hình.

Nếu bản ghi cụ thể đã xuất hiện, giả thuyết về lỗi xảy ra trước điểm đó cần được xét thận trọng. Restart nguồn gửi không trực tiếp giải thích vì sao cùng bản ghi không khớp một truy vấn lịch sử.

## 2. Đặt mô hình điều tra theo các điều kiện cần có

Để một bản ghi xuất hiện trong kết quả tìm kiếm, người điều tra cần kiểm tra một chuỗi điều kiện:

```text
Đúng tổ chức và Datadog site
  + đúng khoảng thời gian của bản ghi
  + đúng nguồn hoặc tầng dữ liệu
  + bản ghi thuộc phần còn được giữ để tìm
  + query khớp dữ liệu sau xử lý
  + người xem có quyền phù hợp
  + truy vấn đã hoàn tất trong phạm vi có thể đánh giá
= khả năng tìm thấy bản ghi cần điều tra
```

Đây là mô hình chẩn đoán, không phải công thức tính số logs.

Một sơ đồ định hướng:

```mermaid
flowchart TD
    A[Thấy log mẫu trong Live Tail] --> B[Ghi định danh và dữ liệu sau xử lý]
    B --> C[Kiểm tra phạm vi truy vấn]
    C --> D[Kiểm tra timestamp và nguồn tìm]
    D --> E[Kiểm tra đường indexing]
    E --> F[Kiểm tra exclusion và quota]
    F --> G[Kiểm tra quyền cùng bằng chứng bổ sung]
    G --> H[Xác nhận nguyên nhân và xử lý có phạm vi]
```

Quy trình này không bắt buộc mọi lần đều đi hết mọi bước. Nếu query tối giản đã tìm thấy log ở index khác, hãy ghi nhận nguyên nhân phạm vi rồi xác minh, không tiếp tục đổi các chính sách không liên quan.

Mỗi bước nên tạo một kết quả: xác nhận, loại trừ hoặc chưa đủ bằng chứng. Tránh ghi “đã kiểm tra” mà không nói đã thấy gì.

Khi nhiều người cùng điều tra, bảng kết quả giúp họ tránh lặp thao tác và phân biệt sự thật với giả thuyết. Một người có thể đọc cấu hình, người khác có thể xác nhận dữ liệu mẫu, nhưng cả hai cần đối chiếu cùng định danh và thời gian.

## 3. Bắt đầu bằng một bản ghi phân biệt được

Dùng một log có định danh cụ thể, không chỉ một thông báo lặp lại. Ví dụ:

```json
{
  "service": "checkout-lab",
  "env": "lab",
  "status": "info",
  "timestamp": "2026-11-30T03:05:00Z",
  "probe_id": "LT-LAB-042",
  "event_type": "payment_completed",
  "message": "Lab payment workflow completed"
}
```

Các fields riêng như `probe_id` và `event_type` là thiết kế của ví dụ. Một hệ thống thật cần dùng thuộc tính đang tồn tại và được phép xử lý.

Phiếu bằng chứng:

| Thông tin | Lý do cần giữ |
|---|---|
| Định danh log hoặc sự kiện | Đảm bảo đang so cùng bản ghi |
| Thời điểm thấy trong Live Tail | Xác định mốc quan sát luồng |
| Timestamp chính thức | Chọn cửa sổ tìm kiếm |
| Service, env, source sau xử lý | Viết query dựa trên dữ liệu thực |
| Tổ chức, site và người xem | So sánh cùng phạm vi truy cập |
| Query ở hai chế độ | Tìm khác biệt về điều kiện |
| Nguồn/index và thời gian đã chọn | Tránh bỏ sót một điều kiện ngoài search bar |
| Cấu hình liên quan tại thời điểm xảy ra | Giải thích dữ liệu cũ |

Không thay log mẫu giữa chừng mà không ghi nhận. Nếu mẫu đầu bị loại theo chính sách, việc chọn một mẫu thứ hai được giữ có thể làm cuộc điều tra có kết luận sai.

Nếu cần tạo mẫu mới trong lab được cấp quyền, dùng một sự kiện nhỏ và nội dung không nhạy cảm. Ghi mốc trước, sau và định danh để xác nhận chính luồng đang thử.

Bản ghi thô tại ứng dụng và bản ghi sau pipeline có thể khác cấu trúc. Cần giữ phần thông tin đủ để giải thích biến đổi, không mặc định field ở nguồn vẫn còn nguyên tên hoặc giá trị ở đích.

## 4. Rút gọn truy vấn mà không làm mất dấu nguyên trạng

Log Explorer có thể được mở từ Saved View, dashboard, monitor hoặc ngữ cảnh điều tra khác. Query và kiểu hiển thị cần được ghi lại trước khi rút gọn. Explorer hỗ trợ danh sách và phân tích tổng hợp; hai kiểu xem trả lời các câu hỏi khác nhau. [Tài liệu Log Explorer](https://docs.datadoghq.com/logs/explorer/).

Với bản ghi mẫu, thử một điều kiện định danh trong phạm vi được phép:

```text
@probe_id:"LT-LAB-042"
```

Sau đó thêm lại từng điều kiện:

```text
service:checkout-lab @probe_id:"LT-LAB-042"
```

```text
service:checkout-lab env:lab @probe_id:"LT-LAB-042"
```

Thuộc tính riêng dùng `@`, còn reserved attributes như `service` và `status` không cần tiền tố đó. Cú pháp full-text có phạm vi hỗ trợ khác và không áp dụng cho mọi nơi, gồm Live Tail hoặc index filters. Vì vậy, nên đối chiếu theo thuộc tính rõ ràng thay vì mặc định mọi query có cùng ngữ nghĩa giữa các chế độ. [Tài liệu Log Search Syntax](https://docs.datadoghq.com/logs/explorer/search_syntax/).

Một bảng thử query có thể ghi:

| Lần thử | Điều kiện thêm | Kết quả |
|---|---|---|
| 1 | Chỉ định danh, cửa sổ đã xác minh | Có / không / lỗi |
| 2 | Thêm service thực tế | Có / không / lỗi |
| 3 | Thêm env thực tế | Có / không / lỗi |
| 4 | Thêm filter từ truy vấn gốc | Có / không / lỗi |

Nếu log mất ở lần 4, tập trung vào điều kiện vừa thêm. Không sửa indexing để bù cho filter sai.

Việc tìm theo thuộc tính không yêu cầu tạo facet trước. Facet hỗ trợ việc khám phá và phân tích; tạo facet không làm một log chưa được giữ tự đi vào index. [Tài liệu Log Facets](https://docs.datadoghq.com/logs/explorer/facets/).

Cần xem cả bộ chọn thời gian, index và nguồn dữ liệu. Search bar không chứa mọi điều kiện đang tác động đến kết quả.

## 5. Xác minh thời gian bằng mốc tuyệt đối

Timestamp trong log, thời điểm người xem nhìn thấy và thời điểm nguồn ghi sự kiện là các mốc cần phân biệt.

Log Date Remapper có thể chọn thuộc tính làm timestamp chính thức. Chính timestamp sau xử lý cần được dùng để đối chiếu cửa sổ tìm kiếm; không chỉ dựa vào thời gian người trực nhớ đã thấy log. [Tài liệu Log Date Remapper](https://docs.datadoghq.com/logs/log_configuration/processors/log_date_remapper/).

Ví dụ giả định:

```text
Quan sát Live Tail: 10:05 theo UTC+7
Timestamp log:     03:05 UTC
Hai mốc:           cùng thời điểm

Truy vấn đặt nhầm: 10:00–10:10 UTC
Kết quả:           không bao phủ timestamp log
```

Một trường hợp khác là log tới muộn: người trực thấy lúc 10:05, nhưng timestamp chính thức tương ứng 09:20 cùng múi giờ. Cần tìm quanh 09:20 rồi điều tra vì sao có độ trễ.

Trình tự:

1. Đọc timestamp chính thức của log mẫu.
2. Đưa các mốc về UTC hoặc một múi giờ được ghi rõ.
3. Dùng cửa sổ tuyệt đối hẹp nhưng bao phủ timestamp.
4. Kiểm tra clock nguồn và pipeline nếu hai mốc không hợp lý.
5. Ghi rõ vấn đề nằm ở cửa sổ xem, dữ liệu đến muộn hay cách diễn giải timestamp.

Mở rộng thời gian có thể giúp thử giả thuyết, nhưng không thay thế việc giải thích thời gian đúng. Một cửa sổ quá rộng còn làm truy vấn khó đọc và tăng công việc điều tra.

Không sửa timestamp để đưa dữ liệu vào “hiện tại” nếu thời điểm sự kiện cũ là đúng. Cách sửa cần giữ ý nghĩa dữ liệu và được kiểm chứng trên luồng mới.

## 6. Xác định nơi tìm, thời hạn giữ và chế độ hiển thị

Bản ghi có thể không thuộc index hoặc tầng dữ liệu mà người trực đang chọn. Cần kiểm tra lựa chọn thực tế trên giao diện, không dựa vào tên service để đoán nơi lưu.

Bảng câu hỏi:

| Phần | Câu hỏi cần trả lời |
|---|---|
| Index | Bản ghi được định tuyến vào đâu theo cấu hình liên quan? |
| Nguồn/tầng | Truy vấn đang bao phủ đường dữ liệu nào? |
| Retention | Dữ liệu ở thời điểm đó còn trong cửa sổ được giữ không? |
| Chế độ | Đang đọc danh sách bản ghi hay một phép group? |
| Historical data | Nếu dữ liệu cũ được lấy lại, đang xem đúng nơi chứa kết quả chưa? |

Một kết quả tổng hợp thiếu một nhóm không luôn đồng nghĩa bản ghi không tồn tại. Có thể có điều kiện group, giá trị thiếu hoặc giới hạn hiển thị cần xem. Trước hết hãy thử danh sách của đúng định danh.

Nếu tổ chức dùng nhiều tầng lưu, cần biết phần nào hỗ trợ công việc đang làm. Chẳng hạn, Flex Logs và Standard Indexing có mục đích cùng khả năng sử dụng khác nhau; tài liệu hiện hành của Flex không hỗ trợ monitors và Watchdog dù có hỗ trợ dashboard. [Tài liệu Flex Logs](https://docs.datadoghq.com/logs/log_configuration/flex_logs/).

Đối với log vừa thấy trong Live Tail, retention thường là một kiểm tra về chính sách và nguồn đang tìm. Đối với một bản ghi nhìn thấy từ nhiều ngày trước, cần xác nhận thêm bản ghi có còn ở đường lưu nào.

Nếu chỉ đổi bộ chọn nguồn đã tìm được đúng log, kết luận nên nêu “sai phạm vi tìm kiếm”, không ghi “mất log đã được sửa” khi không có thay đổi dữ liệu nào.

## 7. Lần theo index đầu tiên phù hợp và exclusion có hiệu lực

Datadog định tuyến log vào index đầu tiên có filter phù hợp. Bên trong index, chỉ exclusion đầu tiên đang hoạt động và khớp log được xét; log không tiếp tục qua các exclusion phía sau dù lần chọn đó giữ hay loại. Vì vậy, cần kiểm tra cả thứ tự lẫn nội dung filter. [Tài liệu Log Indexes](https://docs.datadoghq.com/logs/log_configuration/indexes/).

Bảng cấu hình giả định:

| Thứ tự index | Tên | Filter theo ý định |
|---:|---|---|
| 1 | lab-general | Mọi log có env lab |
| 2 | checkout-important | Log checkout phục vụ điều tra |
| 3 | default | Phần còn lại |

Một log checkout-lab có env lab sẽ cần được đánh giá từ dòng 1. Không thể chỉ mở checkout-important, thấy không có exclusion rộng rồi kết luận log chắc chắn được giữ ở đó.

Tiếp tục xem exclusion trong index thực sự phù hợp:

| Thứ tự exclusion giả định | Phạm vi | Hành vi của ví dụ |
|---:|---|---|
| 1 | Log info trong lab | Chọn loại toàn bộ nhóm |
| 2 | Log thuộc sự kiện nghiệp vụ | Một quy tắc khác |
| 3 | Phần còn lại | Một tỷ lệ khác |

Vấn đề thiết kế của ví dụ nằm ở quy tắc rộng trước quy tắc hẹp. Người điều tra cần xác nhận dữ liệu thật khớp dòng nào, không dựa vào tên “important” hoặc “business”.

Lập một dòng bằng chứng:

```text
Log mẫu:
Giá trị attributes sau pipeline:
Index đầu tiên phù hợp:
Exclusion đầu tiên có hiệu lực:
Kết quả được giải thích theo cấu hình:
Thời điểm cấu hình có hiệu lực:
```

Nếu cấu hình đã thay sau thời điểm log mẫu tới, cấu hình hiện tại chưa đủ để kết luận lịch sử. Cần timeline hoặc bản cấu hình có căn cứ tương ứng.

Đừng giả định log bị loại ở một index sẽ tự tìm một index phía sau. Bản đồ định tuyến phải được đọc theo cơ chế thực tế và kiểm chứng bằng mẫu.

## 8. Phân biệt chính sách có chủ đích và filter quá rộng

Tài liệu Logs Troubleshooting chỉ rõ trường hợp Live Tail có log nhưng Explorer thiếu có thể liên quan index filter hoặc exclusion quá rộng; đặc biệt cần chú ý khác biệt dữ liệu đã parse và truy vấn text. Đây là hướng điều tra, chưa phải kết luận cho mọi bản ghi. [Tài liệu Logs Troubleshooting](https://docs.datadoghq.com/logs/troubleshooting/#logs-present-in-live-tail-but-missing-from-logs-explorer).

Một số giả thuyết cần thử:

| Giả thuyết | Mẫu đối chiếu |
|---|---|
| Mọi log info đang bị coi là ít giá trị | Sự kiện nghiệp vụ có status info |
| Filter theo message bắt nhầm nhóm | Hai log cùng từ khóa nhưng mục đích khác |
| Attribute đã đổi tên sau parser | Log trước, sau thay đổi schema |
| Nhóm thiếu env đi sai đường mặc định | Log có env và log không có env |
| Exclusion lấy mẫu theo thực thể | Nhiều log cùng và khác định danh thực thể |
| Quy tắc lab bao phủ quá nhiều service | Checkout và một service đối chứng |

Các mẫu phải đi qua cùng trình tự quy tắc. Kiểm tra từng filter riêng không phát hiện được việc một filter rộng phía trước đã xử lý hết dữ liệu.

Một ví dụ query mô tả nhóm để điều tra:

```text
env:lab status:info
```

Query này không mang ý nghĩa “log ít quan trọng”. Đó là cách phân loại do người viết cấu hình quyết định. Nếu sự kiện nghiệp vụ cũng có hai thuộc tính đó, nó có thể thuộc cùng tập.

Nếu chính sách dự định không giữ nhóm đó trong đường tìm kiếm thường dùng, việc không thấy trong Explorer có thể là hành vi đúng. Khi ấy, cần xem yêu cầu điều tra có thay đổi hay không và đường bằng chứng khác đã sẵn sàng chưa.

Nếu chính sách giữ thông tin nghiệp vụ nhưng filter thực tế không phản ánh ý định, cần sửa phạm vi có mục tiêu. Không tắt mọi exclusion của tổ chức để giải quyết một nhóm dữ liệu nhỏ.

## 9. Kiểm tra quota theo đúng index và chu kỳ

Daily quota giới hạn lượng log được index sau exclusion. Khi quota đạt, log mới không được index vào index đó nhưng vẫn có thể thấy ở Live Tail và đi qua các đường khác theo cấu hình. Vì vậy, Live Tail tiếp tục có dữ liệu không loại trừ giả thuyết quota. [Tài liệu daily quota](https://docs.datadoghq.com/logs/log_configuration/indexes/#set-daily-quota).

Bằng chứng cần tìm:

1. Index mà log mẫu thực sự thuộc về.
2. Quota cùng mốc reset đang áp dụng.
3. Thời điểm đạt ngưỡng hoặc chạm quota.
4. Thời điểm log mẫu được quan sát.
5. Phạm vi logs thiếu trước và sau mốc đó.
6. Các thay đổi quota hoặc chính sách trong cùng khoảng.

Ví dụ giả định:

| Mốc | Quan sát |
|---|---|
| 10:00 UTC | Log trước đó vẫn được tìm thấy |
| 10:03 UTC | Có bằng chứng index đạt quota |
| 10:05 UTC | Log mẫu có trong Live Tail |
| 10:08 UTC | Query đúng định danh và thời gian không trả log mẫu |

Chuỗi này hỗ trợ giả thuyết quota nếu các điều kiện khác cũng phù hợp. Nó không chứng minh chỉ từ sự trùng thời điểm rằng log mẫu chắc chắn đã bị chặn; vẫn cần đối chiếu đường index và bằng chứng liên quan.

Đừng giả định reset theo ngày lịch của người trực. Ghi rõ múi giờ và mốc cấu hình.

Tăng quota hoặc chờ reset có thể tác động việc xử lý dữ liệu mới. Điều đó không tự đưa bản ghi cũ đã không được index trở lại. Phần dữ liệu cũ phải được đánh giá riêng qua bản lưu còn tồn tại.

Nếu quota là nguyên nhân đã xác nhận, biện pháp lâu dài có thể là phân nhóm lại, giảm nguồn nhiễu, đặt cảnh báo sớm hoặc điều chỉnh mức có căn cứ. Không có một lựa chọn đúng cho mọi hệ thống.

## 10. Dùng usage metrics như bằng chứng tổng hợp

Usage metrics có thể giúp tìm phạm vi bị ảnh hưởng, chẳng hạn index hoặc service liên quan. Tài liệu Datadog nêu các chiều như `datadog_index`, `datadog_is_excluded` và lưu ý `datadog_index:N/A` cho dữ liệu không khớp index. Estimated Usage Metrics không phản ánh daily quotas, nên không dùng chúng riêng lẻ để khẳng định một log đã được index sau khi quota đạt. [Tài liệu Logs Troubleshooting](https://docs.datadoghq.com/logs/troubleshooting/#estimated-usage-metrics).

Có thể dùng chúng để hỗ trợ các câu hỏi:

| Câu hỏi tổng hợp | Vai trò bằng chứng |
|---|---|
| Có tăng lượng vào của service không? | Gợi ý nguồn mới, tải tăng hoặc debug |
| Phần bị exclusion có đổi theo thời gian không? | Gợi ý thay đổi chính sách hoặc dữ liệu |
| Có dữ liệu không khớp index không? | Gợi ý xem lại phạm vi routing |
| Một index có thay đổi bất thường không? | Thu hẹp phạm vi điều tra |
| Hành vi trước, sau sửa có khác không? | Bổ sung kiểm chứng xu hướng |

Một điểm usage không nhận diện số phận của một bản ghi cụ thể. Ngược lại, một log tìm thấy không chứng minh mọi log cùng service được giữ.

Để xác nhận theo từng mẫu, cần kết hợp:

```text
Bản ghi mẫu + cấu hình liên quan + thời điểm + trạng thái quota
+ query đúng phạm vi + quyền phù hợp
```

Khi báo cáo, nêu cấp độ bằng chứng:

- “Thấy xu hướng exclusion tăng ở nhóm service này.”
- “Xác nhận log mẫu khớp quy tắc có chủ đích.”
- “Chưa đủ dữ liệu để xác định mọi bản ghi trong khoảng.”

Tránh chuyển một xu hướng tổng hợp thành khẳng định tuyệt đối. Điều này đặc biệt quan trọng khi nguồn có sampling hoặc chính sách khác nhau giữa các nhóm logs.

## 11. Xác minh quyền mà không mở rộng truy cập tùy tiện

Logs RBAC có quyền đọc dữ liệu, restriction queries và các cơ chế legacy theo index tùy cấu hình tổ chức. Cần kiểm tra quyền có hiệu lực của chính người dùng đang điều tra, thay vì chỉ so tên vai trò. [Tài liệu Logs RBAC Permissions](https://docs.datadoghq.com/logs/guide/logs-rbac-permissions/).

Việc người dùng đã thấy đúng log mẫu trong Live Tail là một bằng chứng quan trọng khi đánh giá giả thuyết quyền. Một hạn chế tác động cả hai chế độ không nên được dùng làm lời giải duy nhất cho sự khác biệt mà không kiểm tra thêm.

Bảng so sánh có kiểm soát:

| Điều kiện | Người trực | Người được giao xác minh |
|---|---|---|
| Tổ chức và site | Giống | Giống |
| Query và timestamp | Giống | Giống |
| Index/nguồn đang chọn | Ghi rõ | Ghi rõ |
| Quyền có hiệu lực | Theo vai trò thực tế | Theo quyền được cấp |
| Kết quả log mẫu | Có hoặc không | Có hoặc không |

Người xác minh có thẩm quyền có thể kiểm tra cấu hình quyền hoặc một truy vấn trong phạm vi của họ. Không chia sẻ tài khoản, không xuất dữ liệu ngoài phạm vi và không cấp quyền rộng chỉ để “thử xem”.

Nếu người có quyền phù hợp tìm thấy log còn người trực không thấy, đó là hướng để kiểm tra cấu hình quyền hoặc phạm vi, chưa phải lỗi ingestion.

Nếu cả hai cùng không thấy nhưng Live Tail có mẫu, tiếp tục kiểm tra indexing, quota và thời gian. Đừng mở quyền nhiều hơn khi chưa có căn cứ quyền là nguyên nhân.

Khi sửa quyền là cần thiết, xác nhận lại với đúng người dùng dự định sử dụng dữ liệu. Một kiểm tra bằng tài khoản quản trị không chứng minh trải nghiệm của người trực đã được sửa.

## 12. Tách khôi phục log cũ khỏi sửa luồng mới

Sau khi xác định log không thuộc tập được giữ tìm kiếm, hãy hỏi có bản lưu phù hợp nào còn tồn tại không.

Log Archives có thể lưu dữ liệu ingest ở cloud storage theo cấu hình, gồm cả logs không indexed. Nhưng chỉ có cấu hình archive không chứng minh bản ghi mẫu đã tới đích hoặc còn tồn tại; cần kiểm tra phạm vi, thời điểm và dữ liệu thực. [Tài liệu Log Archives](https://docs.datadoghq.com/logs/log_configuration/archives/).

Một bảng trạng thái:

| Tình trạng | Hướng tiếp tục |
|---|---|
| Log có trong archive phù hợp | Đánh giá đường truy cập được phép |
| Có archive nhưng chưa xác minh mẫu | Kiểm tra trước khi hứa khả năng lấy lại |
| Không có bản lưu hoặc đã hết vòng đời | Ghi giới hạn bằng chứng lịch sử |
| Chỉ sửa filter cho luồng mới | Kiểm chứng bằng log mới, chưa kết luận log cũ được phục hồi |

Archive Search hiện cho phép tìm trực tiếp trong archive; kết quả Search có phạm vi sử dụng và thời gian tạm riêng. Khi cần giữ lâu hơn hoặc dùng rộng trong nền tảng, cần xem Search & Rehydration cùng các lựa chọn phù hợp. [Tài liệu Archive Search](https://docs.datadoghq.com/logs/explorer/archive_search/).

Tìm lại dữ liệu cũ cần một phiếu phạm vi:

```text
Archive:
Khoảng thời gian UTC:
Định danh hoặc điều kiện tìm:
Kết quả cần lấy:
Giới hạn quét hoặc khôi phục:
Quyền:
Người chịu trách nhiệm:
```

Bài học không yêu cầu chạy thao tác này trên dữ liệu thật. Việc tìm hoặc khôi phục có thể tạo chi phí và bản dữ liệu mới, nên cần nằm trong phạm vi được giao.

Không phát lại log bằng cách đổi timestamp để làm nó trông như mới. Cách đó có thể gây trùng, thay ý nghĩa timeline và kích hoạt các tài sản khác. Chọn đường truy cập lịch sử phù hợp thay cho việc che mất đặc điểm dữ liệu cũ.

## 13. Chọn bước tiếp theo theo bằng chứng đang có

Dùng bảng này để tránh sửa nhầm chặng:

| Bằng chứng hiện tại | Bước ưu tiên | Chưa nên kết luận |
|---|---|---|
| Query định danh tìm được log sau khi đổi thời gian | Giải thích timestamp và sửa cách chọn cửa sổ | Ingestion từng bị hỏng |
| Chỉ tìm được khi chọn thêm index | Kiểm tra nguồn, Saved View và quyền | Log đã bị mất rồi tự xuất hiện |
| Log khớp exclusion có chủ đích | Xác nhận yêu cầu sử dụng và đường lưu khác | Phải tắt bộ lọc |
| Filter thực tế rộng hơn ý định | Chuẩn bị sửa phạm vi nhỏ với tập mẫu | Mọi exclusion đều sai |
| Có quota event phù hợp cùng index | Đối chiếu timeline, lượng và chính sách | Mọi log cũ sẽ xuất hiện sau reset |
| Không có index phù hợp | Kiểm tra routing và nhóm mặc định | Cần sửa Agent |
| Người có thẩm quyền tìm thấy, người trực không thấy | Kiểm tra quyền và phạm vi thực tế | Cần cấp toàn quyền |
| Chưa có nguyên nhân sau các kiểm tra | Giữ bằng chứng, thu hẹp phạm vi và chuyển hỗ trợ | Có thể khẳng định nền tảng mất dữ liệu |

Với mỗi giả thuyết, ghi một phép thử có khả năng phân biệt nó với giả thuyết khác.

Ví dụ:

```text
Giả thuyết:
  Saved View chỉ chọn index cũ.

Phép thử:
  Giữ nguyên định danh, thời gian và người xem;
  thay phạm vi nguồn trong giới hạn được phép.

Kết quả phân biệt:
  Tìm được đúng bản ghi ở index khác.

Kết luận:
  Vấn đề của mẫu này nằm ở phạm vi tìm.
```

Một phép thử làm thay đổi đồng thời query, thời gian, người dùng và cấu hình sẽ khó giải thích nếu kết quả đổi. Cố gắng giữ các điều kiện còn lại ổn định.

Cũng cần chấp nhận kết quả “chưa đủ bằng chứng”. Nó hữu ích hơn một kết luận chắc chắn nhưng không có căn cứ, đặc biệt khi đang tìm lại cấu hình lịch sử.

## 14. Sửa đúng phạm vi và kiểm chứng bằng dữ liệu mới

Khi cần thay đổi chính sách, chuẩn bị kết quả có thể xem xét trước khi áp dụng:

```text
Nguyên nhân đã xác minh:
Nhóm log chịu ảnh hưởng:
Cấu hình hiện tại:
Cấu hình đề xuất:
Log mẫu nên được giữ:
Log đối chứng vẫn nên bị loại:
Tác động usage dự kiến:
Tác động dashboard hoặc monitor:
Thời điểm áp dụng:
Cách kiểm chứng:
Cách kết thúc hoặc điều chỉnh thử nghiệm:
```

Ví dụ, nếu exclusion `env:lab status:info` đang loại cả sự kiện nghiệp vụ cần giữ, đề xuất nên nhận diện rõ nhóm nghiệp vụ qua attribute có cấu trúc. Không chỉ thay bằng một cụm message mà chưa thử parser và dữ liệu thiếu field.

Tập kiểm chứng cần có cả hai phía:

| Mẫu | Kỳ vọng trong đề xuất |
|---|---|
| Sự kiện nghiệp vụ thuộc phạm vi cần giữ | Tìm được ở đường đã chỉ định |
| Health check thành công vẫn ít giá trị | Giữ chính sách đã thống nhất |
| Log production ngoài phạm vi lab | Không chịu thay đổi lab ngoài ý định |
| Log thiếu thuộc tính phân loại | Đi theo đường mặc định đã xác định |
| Log khớp nhiều điều kiện | Có kết quả đúng theo thứ tự |

Sau khi lưu cấu hình trong một thao tác được phép, đọc lại giá trị thực tế. Tiếp đó dùng log mới có định danh khác, chẳng hạn `LT-LAB-043`, để kiểm tra luồng sau thay đổi.

Không dùng chỉ riêng log cũ `LT-LAB-042` để kết luận sửa filter thất bại. Bản ghi cũ có thể đã không được giữ; chính sách mới cần được đánh giá trên dữ liệu mới.

Ngược lại, tìm được một log mới không chứng minh mọi trường hợp trong tập kiểm chứng đều đúng. Cần ghi phạm vi đã thử và phần chưa xác minh.

Nếu lượng indexed tăng sau sửa là đúng chủ đích, báo rõ đó là tác động của việc giữ thêm bằng chứng. Không gọi mọi tăng usage là lỗi, nhưng cần theo dõi để filter mới không bao phủ rộng hơn nhu cầu.

## 15. Ba tình huống luyện cách kết luận

### Tình huống A: filter rộng hơn mục đích sử dụng

Giả định đội muốn giảm log lab lặp lại. Cấu hình exclusion dùng mọi `status:info`, trong khi sự kiện hoàn tất thanh toán cũng là info.

Bằng chứng:

- Log mẫu có trong Live Tail.
- Timestamp và query định danh đã được kiểm tra.
- Log đi vào index lab.
- Exclusion đang hoạt động phù hợp với log mẫu.
- Không có bằng chứng quota là nguyên nhân trong khoảng được xét.

Kết luận hợp lý là chính sách thực tế đang loại một tập bao gồm cả sự kiện nghiệp vụ. Cần xác nhận nó có trái yêu cầu hay không, rồi sửa phạm vi nếu được giao.

Kết luận “Agent mất log info” không phù hợp với bằng chứng đã thấy bản ghi ở Live Tail và xác định đường exclusion.

Sau sửa, dùng sự kiện nghiệp vụ mới và health check đối chứng. Nếu nghiệp vụ được giữ nhưng health check vẫn theo chính sách dự định, thử nghiệm có bằng chứng phân biệt đúng hai nhóm.

### Tình huống B: đường tìm kiếm dừng sau quota

Giả định cùng index có log trước mốc Q được tìm thấy, có sự kiện quota tại Q, và các log mới sau Q chỉ thấy ở Live Tail.

Bằng chứng này hướng tới quota nếu index của các mẫu đã được xác định. Việc log mẫu không khớp exclusion không đủ để loại quota.

Một biện pháp có thể là điều chỉnh mức hoặc nguồn gây tăng theo trách nhiệm được giao. Tuy nhiên, cần ghi riêng:

```text
Luồng mới sau biện pháp:
  cần kiểm chứng bằng mẫu mới.

Khoảng cũ sau mốc Q:
  cần đánh giá archive hoặc bản lưu có thật.

Nguyên nhân dùng hết quota:
  cần điều tra để tránh lặp lại.
```

Không báo đã khôi phục toàn bộ lịch sử chỉ vì luồng mới lại tìm được.

### Tình huống C: timestamp lệch với cửa sổ đã chọn

Giả định log nhìn thấy lúc 11:00 theo giờ Việt Nam, nhưng người trực chọn lịch sử 11:00 UTC. Query đúng định danh vẫn rỗng.

Sau khi chuẩn hóa múi giờ, họ tìm được đúng log trong cửa sổ UTC tương ứng. Không có thay đổi index, quota hoặc quyền.

Kết luận là sai phạm vi thời gian trong lần tìm kiếm đó. Có thể cập nhật hướng dẫn hoặc Saved View phù hợp nếu cần, nhưng không có căn cứ tăng indexing để sửa.

Ba tình huống cho thấy cùng triệu chứng ban đầu có thể cần ba biện pháp hoàn toàn khác nhau. Chất lượng điều tra nằm ở phép thử phân biệt, không ở số lượng thao tác đã chạy.

## 16. Thực hành trên giấy: lần theo routing, exclusion và quota

Bài tập dùng mô hình đơn giản để dễ theo dõi. Không cần tạo index thật hoặc làm cạn quota của tài khoản. Mọi thứ tự và số lượng dưới đây là giả định, không phải giới hạn của giao diện Datadog.

### Cấu hình mô hình

| Thứ tự | Index | Điều kiện vào theo mô hình |
|---:|---|---|
| 1 | lab | `env:lab` |
| 2 | checkout | Service thuộc nhóm checkout của bài |
| 3 | fallback | Phần còn lại |

Trong index lab:

- Exclusion đầu tiên loại toàn bộ log `status:info`.
- Các log còn lại đủ điều kiện đi tiếp.
- Quota của mô hình giữ được tối đa hai log đủ điều kiện trong chu kỳ đang xét.

Để luyện logic, giả định ban đầu quota chưa dùng và các log được xử lý tuần tự theo bảng. Đây không phải mô phỏng thời gian xử lý thực tế của nền tảng.

### Tập mẫu

| Thứ tự | Mã | Service | Env | Status |
|---:|---|---|---|---|
| 1 | L1 | checkout-lab | lab | info |
| 2 | L2 | checkout-lab | lab | error |
| 3 | P1 | checkout-prod | prod | error |
| 4 | L3 | checkout-lab | lab | error |
| 5 | L4 | checkout-lab | lab | error |
| 6 | X1 | worker-other | prod | info |

Giả định cả sáu mẫu đã được quan sát trong Live Tail và timestamp, quyền xem đều phù hợp.

### Bước 1: chọn index

| Mã | Index đầu tiên phù hợp |
|---|---|
| L1 | lab |
| L2 | lab |
| P1 | checkout |
| L3 | lab |
| L4 | lab |
| X1 | fallback |

Việc service có tên checkout không làm các mẫu lab tự đi qua index đầu tiên để vào index checkout.

### Bước 2: áp dụng exclusion và quota của mô hình

| Mã | Kết quả trong mô hình |
|---|---|
| L1 | Bị exclusion của lab loại khỏi tập index |
| L2 | Đủ điều kiện, dùng một phần quota lab |
| P1 | Không thuộc quota lab, đi theo chính sách checkout riêng |
| L3 | Đủ điều kiện, dùng phần quota lab còn lại |
| L4 | Đủ điều kiện theo filter nhưng vượt quota lab đã dùng |
| X1 | Đi theo chính sách fallback riêng |

Ở đây L1 và L4 đều có thể không tìm được trong tập index lab, nhưng nguyên nhân khác nhau. Tắt exclusion info không tự giải quyết việc quota đã hết; tăng quota không tự làm L1 vượt qua exclusion.

### Bước 3: đặt phép thử phân biệt

Đối với L1, cần đối chiếu exclusion thực sự có hiệu lực. Đối với L4, cần đối chiếu quota và timeline. Đối với P1, nếu truy vấn chỉ chọn lab thì phải kiểm tra phạm vi index trước.

Có thể lập phiếu:

```text
Mã mẫu:
Lý do dự đoán không xuất hiện:
Bằng chứng cần có để xác nhận:
Giả thuyết cạnh tranh:
Phép thử phân biệt:
Kết luận có giới hạn:
```

### Bước 4: đề xuất thay đổi có kiểm chứng

Giả định L1 là sự kiện nghiệp vụ cần giữ, L4 là lỗi cần điều tra và tổ chức vẫn muốn giảm health check thành công.

Người học cần đề xuất:

1. Cách phân biệt nghiệp vụ với health check.
2. Thứ tự routing và exclusion phù hợp.
3. Cách bảo vệ dữ liệu cần thiết trước nguy cơ quota.
4. Đường lưu hoặc tìm lại cho phần không được index.
5. Mẫu mới và mẫu đối chứng để nghiệm thu.
6. Usage và tài sản cần theo dõi sau thay đổi.

Không có một quota hoặc một tỷ lệ chung bắt buộc cho đáp án. Đáp án cần giải thích chính sách bằng công việc vận hành và giữ được khả năng kiểm chứng.

### Bước 5: phân biệt luồng mới và lịch sử

Sau khi đổi chính sách mô hình, tạo các mã mới như L5 hoặc L6 để kiểm tra. L1 và L4 cũ cần được đánh giá theo bản lưu lịch sử của chúng.

Viết kết luận riêng cho hai phạm vi này. Không dùng việc L5 xuất hiện để nói L1 đã tự được khôi phục.

## 17. Tiêu chí đóng vấn đề và gói bằng chứng chuyển hỗ trợ

Một vấn đề có thể được đóng khi nguyên nhân và kết quả được giải thích đủ cho phạm vi đã giao, không chỉ vì một màn hình vừa xuất hiện log.

Bảng xác nhận:

| Hạng mục | Bằng chứng cần ghi |
|---|---|
| Mẫu gốc | Định danh, thời gian và dữ liệu sau xử lý |
| Phạm vi truy vấn | Tổ chức, site, nguồn, query và người xem |
| Nguyên nhân | Cấu hình hoặc điều kiện được xác minh |
| Biện pháp | Giá trị hoặc phạm vi đã thay đổi |
| Log mới | Kết quả ở Live Tail và đường tìm kiếm dự kiến |
| Mẫu đối chứng | Nhóm ngoài mục tiêu vẫn có hành vi phù hợp |
| Usage | Tác động được theo dõi bằng đơn vị rõ ràng |
| Log cũ | Đã tìm lại, không còn bản lưu hoặc chưa xác minh |
| Chủ sở hữu | Người theo dõi phần còn lại |

Nếu chưa giải quyết, chuyển một gói bằng chứng nhỏ có mục tiêu:

```text
Triệu chứng:
Log mẫu đã xử lý phù hợp để chia sẻ:
Mốc thời gian tuyệt đối:
Tổ chức và site:
Query cùng nguồn đang chọn:
Index/exclusion liên quan tại thời điểm cần xét:
Trạng thái quota:
Quyền đã được xác minh:
Các phép thử và kết quả:
Phần còn chưa giải thích:
```

Không cần gửi toàn bộ dữ liệu ứng dụng hoặc credentials để chứng minh một filter. Chọn phần mẫu đủ cho người có trách nhiệm tái hiện suy luận.

Nếu không có cấu hình lịch sử, ghi rõ giới hạn đó. Người hỗ trợ không nên phải đoán rằng cấu hình hiện tại chính là cấu hình lúc mẫu tới.

Một kết luận có thể viết:

> Log mới đã được tìm thấy theo chính sách sửa ở phạm vi lab; mẫu đối chứng vẫn theo đúng chính sách. Bản ghi cũ không tự xuất hiện sau thay đổi và đang được đánh giá qua archive. Chưa có căn cứ kết luận khả năng khôi phục phần lịch sử ngoài khoảng đã kiểm tra.

Cách viết này giữ đúng ranh giới giữa việc khôi phục luồng và khôi phục dữ liệu.

## 18. Ngăn tái diễn bằng kiểm tra chính sách và ngữ cảnh tìm

Sau điều tra, chọn hành động phù hợp nguyên nhân:

| Nguyên nhân đã xác minh | Hành động phòng ngừa có thể xem xét |
|---|---|
| Saved View thiếu nguồn cần xem | Cập nhật phạm vi và hướng dẫn sử dụng |
| Sai múi giờ hoặc remapping | Chuẩn hóa timestamp, kiểm chứng các mẫu giờ |
| Routing hoặc exclusion quá rộng | Có tập mẫu dương, âm và giao nhau trước thay đổi |
| Quota cạn do nguồn nhiễu | Theo dõi sớm, phân nhóm và trách nhiệm phản ứng |
| Quyền chưa phù hợp công việc | Sửa quyền có phạm vi và xác minh bằng người dùng dự kiến |
| Không có đường lấy log cũ | Xem lại yêu cầu retention, archive và kiểm chứng truy cập |

Một tập mẫu chính sách nên có:

- Log cần giữ để điều tra.
- Log chủ đích giảm trong tập tìm kiếm.
- Log thiếu hoặc sai thuộc tính.
- Log thuộc nhiều nhóm.
- Log trước và sau thay đổi pipeline.
- Mốc thời gian với timezone rõ ràng.

Các mẫu này giúp biến một yêu cầu chung như “giữ log quan trọng” thành hành vi có thể kiểm tra. Không cần tăng thu thập mọi thứ để phòng một filter sai; cần nhận diện nhóm dữ liệu có giá trị và thể hiện đúng trong chính sách.

Đội trực cũng nên có một checklist đọc, trước khi yêu cầu thay đổi:

```text
Đúng log mẫu?
Đúng timestamp?
Đúng tổ chức và site?
Đúng query cùng nguồn?
Đúng index theo routing?
Exclusion nào có hiệu lực?
Quota ở thời điểm đó?
Quyền của người xem?
Bản lưu lịch sử còn ở đâu?
```

Nhìn thấy log ở Live Tail là điểm bắt đầu có giá trị. Cuộc điều tra hoàn thành khi đội có thể giải thích vì sao đúng bản ghi xuất hiện hoặc không xuất hiện trong tập tìm kiếm, và chứng minh biện pháp đã đáp ứng nhu cầu sử dụng mà không che giới hạn dữ liệu cũ.
