# Phân bổ usage theo team, service và environment

Khi usage Datadog tăng, một biểu đồ tổng chỉ cho biết tổ chức đang sử dụng nhiều hơn. Để tìm nguyên nhân và giao đúng người xử lý, đội vận hành cần biết phần tăng thuộc team nào, dịch vụ nào và môi trường nào. Đây cũng là cơ sở để các đội hiểu tác động của chính sách metrics, logs và APM mà họ sở hữu.

Phân bổ usage là một bài toán dữ liệu: chọn đúng đơn vị, gắn đúng chủ sở hữu, xử lý phần dùng chung và đối chiếu được tổng. Có đủ tags chưa đồng nghĩa đã có báo cáo phân bổ đúng. Một host có thể phục vụ nhiều dịch vụ; một tag có thể thiếu giá trị; cùng một số liệu có thể bị cộng nhiều lần khi tổng hợp theo các chiều khác nhau.

Bài học thuộc chương **Chi phí và quản trị**, hướng dẫn thiết kế và kiểm chứng phân bổ usage trong Datadog theo `team`, `service` và `env`. Các bảng, con số và quy tắc chia nội bộ trong bài đều là giả định học tập, không phải dữ liệu tài khoản, cấu hình mặc định hoặc công thức hóa đơn.

## 1. Chốt câu hỏi quản trị trước khi dựng báo cáo

Ba câu hỏi sau cần những kết quả khác nhau:

| Câu hỏi | Kết quả cần có |
|---|---|
| Đội nào tạo ra phần tăng usage? | Phân tích theo chủ sở hữu và thời gian |
| Dịch vụ nào nên điều chỉnh thu thập? | Phân tích theo service, loại telemetry và nguồn phát |
| Môi trường thử nghiệm đang dùng bao nhiêu? | Phân tích theo env với cùng đơn vị và phạm vi |
| Chi phí nền tảng dùng chung chia cho ai? | Quy tắc phân bổ nội bộ đã được thống nhất |
| Có thể đối chiếu số liệu với kỳ tính không? | Nguồn dữ liệu, cách tổng hợp và bằng chứng đối chiếu |

Một báo cáo phục vụ xử lý usage tăng cần cập nhật đủ nhanh để hành động. Báo cáo phân bổ chi phí cuối kỳ cần ổn định và có căn cứ cho các phần điều chỉnh. Không nên dùng cùng một ảnh chụp chưa hoàn tất để đáp ứng mọi mục tiêu.

Có thể viết yêu cầu theo mẫu:

```text
Phạm vi tổ chức:
Sản phẩm hoặc billing dimension:
Kỳ hoặc khoảng thời gian:
Đơn vị:
Mức chi tiết cần xem:
Quyết định mà báo cáo hỗ trợ:
Nguồn tổng để đối chiếu:
Người chịu trách nhiệm:
```

Ví dụ giả định:

> Đội nền tảng cần biết lượng log nhận của checkout theo môi trường trong tuần phát hành, để xác định debug ở staging có phải nguồn tăng hay không.

Câu này chưa yêu cầu quy đổi tiền. Nó cần phân biệt môi trường, giữ đúng đơn vị log nhận và có thời điểm liên quan rollout. Nếu chuyển ngay sang chia hóa đơn tổng, đội có thể mất khả năng trả lời nguyên nhân vận hành.

## 2. Phân biệt usage, cost attribution và quy tắc chia nội bộ

Usage là lượng sử dụng theo một thước đo. Chi phí là giá trị tiền theo điều kiện tính phí. Quy tắc chia nội bộ là quyết định của tổ chức về việc ai nhận phần trách nhiệm hoặc chi phí nào.

| Lớp | Ví dụ giả định | Điều cần xác nhận |
|---|---|---|
| Usage đo được | Một nhóm log nhận 300 đơn vị dung lượng trong kỳ | Đơn vị, nguồn và cách tổng hợp |
| Usage attribution | 180 đơn vị gắn với một team trong cùng phạm vi | Tags và phạm vi dữ liệu được hỗ trợ |
| Cost attribution | Một phần chi phí của kỳ được gắn theo chiều báo cáo | Nguồn tiền, mức hoàn tất và phạm vi |
| Quy tắc nội bộ | Phân bổ một quỹ dùng chung theo trọng số | Chính sách, mẫu số và người duyệt |

Không cộng trực tiếp log bytes, spans, host usage và custom metrics thành một “tổng usage”. Chúng có đơn vị khác nhau. Có thể đặt cạnh nhau trong báo cáo, nhưng mỗi dòng phải giữ loại và đơn vị riêng.

Ngay với custom metrics cũng cần đọc đúng mô hình của tổ chức. Metric Name Pricing sử dụng số tên metric cùng point volume, khác mô hình theo cardinality. Không nên lấy số chuỗi trong một mô hình làm đại diện cho mọi khoản usage của mô hình khác. [Tài liệu Metric Name Pricing for Custom Metrics](https://docs.datadoghq.com/account_management/billing/metric_name_pricing/).

Để quy đổi usage thành tiền còn cần các điều kiện hợp đồng và cách tính tương ứng. Vì vậy, một báo cáo ghi “team A chiếm 40% log bytes” không tự chứng minh team A chiếm 40% toàn bộ hóa đơn Datadog.

Hãy gắn nhãn rõ ràng: **usage**, **chi phí từ nguồn chính thức**, **ước tính nội bộ** hoặc **phần chia theo chính sách**. Nhãn này giúp người đọc hiểu con số có thể dùng cho quyết định nào.

## 3. Xây hợp đồng tags cho team, service và environment

Unified Service Tagging của Datadog sử dụng ba tags chuẩn `env`, `service` và `version` để liên kết telemetry. `team` là một chiều sở hữu cần được tổ chức định nghĩa và đưa vào đúng đường dữ liệu; không nên mặc định việc có một đội trong danh mục dịch vụ làm mọi usage tự mang tag đội đó. [Tài liệu Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/).

Một hợp đồng giả định:

| Tag | Ý nghĩa | Quy tắc ví dụ |
|---|---|---|
| `team` | Đội chịu trách nhiệm vận hành hoặc ngân sách | Mã đội ổn định, có đầu mối |
| `service` | Định danh dịch vụ | Không dùng tên pod hoặc request làm tên dịch vụ |
| `env` | Môi trường triển khai | Một danh sách giá trị được thống nhất |
| `version` | Phiên bản triển khai | Dùng cho điều tra rollout, không thay định danh đội |

Trong bài này, **environment** của báo cáo được biểu diễn bằng key `env`. Không tạo đồng thời `environment`, `stage` và `env` rồi mặc định công cụ coi chúng là một chiều.

Ví dụ hợp đồng:

```text
team:payments
service:checkout
env:prod
version:release-42
```

Đây là dữ liệu minh họa, không phải lệnh cấu hình.

Nên xác định trước:

- `prod` và `production` có phải hai giá trị hợp lệ hay một lỗi chuẩn hóa?
- Một service được phép có bao nhiêu team chịu trách nhiệm trong cùng kỳ?
- Team đổi tên có đổi mã dùng phân bổ không?
- Dữ liệu dùng chung được gắn đội nền tảng hay đi vào nhóm shared riêng?
- Khi chưa xác định chủ sở hữu, ai xử lý và trong hạn nào?

Tên nhóm phải đủ ổn định để so sánh qua thời gian. Đưa tên người trực hoặc tên nhánh triển khai vào tag đội sẽ làm báo cáo sở hữu biến động theo những yếu tố không phản ánh trách nhiệm dài hạn.

## 4. Kiểm tra tags ở đúng đối tượng của từng sản phẩm

Một tag nhìn thấy trong log không chứng minh cùng tag có mặt trên host usage hoặc custom metrics. Mỗi đường thu thập có đối tượng, cấu hình và cách truyền metadata riêng.

Lập bản đồ trước khi chọn nguồn phân bổ:

| Đường dữ liệu giả định | Nơi cần kiểm tra |
|---|---|
| Logs của checkout | Tags và attributes trên log thực tế cùng báo cáo usage liên quan |
| APM của checkout | Metadata được gắn ở đường tracing và chiều usage đang xét |
| Host dùng riêng | Tags trên tài nguyên hoặc cấu hình thu thập phù hợp |
| Host dùng chung | Đối tượng usage được tính và quan hệ với nhiều workload |
| Custom metrics | Tags thực sự được gửi, cấu hình queryable và mô hình usage |
| Dữ liệu do collector tổng hợp | Metadata trước, sau bước gộp và nơi tạo usage |

Bảng là khung kiểm tra, không khẳng định mọi chiều đều được Datadog hỗ trợ cho mọi sản phẩm.

Ví dụ: team payments sở hữu checkout, nhưng checkout chạy trên cluster chung của đội nền tảng. Log của checkout có thể gắn `team:payments`, trong khi một thước đo hạ tầng chung cần chính sách khác. Gán toàn bộ cluster cho payments chỉ vì có workload checkout là một quyết định không đủ căn cứ.

Nên kiểm tra một đường dữ liệu từ đầu đến cuối:

```text
Nguồn phát hoặc tài nguyên
  -> nơi gắn tags
  -> bước thu thập và biến đổi
  -> đối tượng hoặc chiều usage
  -> bản ghi phân bổ
  -> nhóm trong báo cáo
```

Với mỗi mũi tên, ghi nơi tags có thể bị thiếu, đổi tên hoặc bổ sung nhiều giá trị. Nếu không biết một đoạn, đánh dấu chưa xác minh.

Đừng thêm mọi tag chi tiết vào mọi metric chỉ để tăng khả năng phân bổ. Chiều team, service và env nên phục vụ câu hỏi ổn định; định danh theo từng request hoặc thực thể tạm cần được đánh giá riêng về cardinality và giá trị sử dụng.

## 5. Dùng Usage Attribution trong đúng phạm vi hỗ trợ

Usage Attribution trong Plan & Usage cho phép chọn tối đa ba tag keys; người xem cần quyền phù hợp như Usage Read. Báo cáo có thể xuất CSV theo tháng đang chạy hoặc theo giờ. Dữ liệu đầu tiên cần thời gian tạo sau cấu hình; đổi tags không sửa lại tags của các báo cáo cũ. Các sản phẩm không thể gắn tag trong instrumentation không được tính năng này hỗ trợ. [Tài liệu Usage Attribution](https://docs.datadoghq.com/account_management/billing/usage_attribution/).

Ba chiều `team`, `service` và `env` vì thế là một thiết kế có thể xem xét, với điều kiện chúng tồn tại đúng nơi, có ý nghĩa ổn định và sản phẩm được chọn hỗ trợ phân bổ như mong muốn.

Trình tự đề xuất:

1. Xác nhận tổ chức, site, quyền và tính năng đang có.
2. Chọn một sản phẩm hoặc chiều usage cần phân tích.
3. Kiểm tra tags đã được chuẩn hóa.
4. Xem hoặc đề xuất bộ ba key phù hợp.
5. Ghi thời điểm cấu hình và kỳ bắt đầu dùng báo cáo.
6. Đọc kết quả, phần thiếu tags và tổng của cùng phạm vi.
7. Chỉ dùng báo cáo cho công việc đã xác minh được.

Đây là hướng dẫn học và thiết kế. Không cần sửa cấu hình tài khoản thật để hoàn thành bài.

Nếu tính năng hoặc chiều cần thiết chưa có trong tài khoản, đừng thay bằng một biểu đồ telemetry rồi gọi đó là usage attribution chính thức. Có thể lập báo cáo vận hành bổ sung, nhưng phải nêu nguồn và giới hạn của nó.

Cũng không nên đổi bộ tags báo cáo liên tục để trả lời từng câu hỏi nhỏ. Việc đổi schema khiến so sánh kỳ khó hơn; cần có kế hoạch và người chịu trách nhiệm quản lý thay đổi.

## 6. Đo chất lượng phân bổ bằng lượng usage được giải thích

Tỷ lệ có tags theo số dòng có thể gây hiểu nhầm. Một dòng không có chủ sở hữu có thể mang phần lớn usage, trong khi hàng nghìn dòng còn lại rất nhỏ.

Ví dụ giả định cùng một loại usage:

| Nhóm dòng | Số dòng | Lượng usage |
|---|---:|---:|
| Đủ tags và chủ sở hữu hợp lệ | 990 | 600 |
| Thiếu chủ sở hữu | 10 | 400 |
| Tổng | 1.000 | 1.000 |

Tỷ lệ dòng đủ tags là 99%, nhưng chỉ 60% usage đã được giải thích theo chủ sở hữu. Với mục tiêu phân bổ, 40% chưa rõ vẫn là vấn đề lớn.

Có thể định nghĩa chỉ tiêu nội bộ:

```text
Coverage theo usage =
  usage có bộ phân loại hợp lệ trong phạm vi
  / tổng usage của cùng phạm vi
```

Công thức cần áp dụng cho một chỉ tiêu có thể cộng gộp theo cách đã xác nhận. Không dùng nó để trộn các đơn vị khác nhau hoặc cộng sai thước đo trung bình.

Nên báo riêng các phần:

- Đã xác định trực tiếp.
- Dùng chung theo chính sách.
- Chưa có tags cần thiết.
- Có tags nhưng không hợp lệ hoặc mâu thuẫn.
- Ngoài phạm vi công cụ hoặc dữ liệu đang có.

Phần chưa rõ không nên bị bỏ khỏi mẫu số để làm tỷ lệ đẹp hơn. Nó là một hạng mục cần xử lý và có chủ sở hữu theo dõi.

Một báo cáo đáng dùng không nhất thiết ngay lập tức đạt 100% phân bổ. Nó phải cho thấy phần nào đã có căn cứ, phần nào còn thiếu và kế hoạch cải thiện có thể kiểm chứng.

## 7. Giữ nguyên thông tin thiếu, rỗng và nhiều giá trị khi đọc dữ liệu gốc

Trong báo cáo Usage Attribution, `<empty>` biểu thị key có mặt nhưng không có giá trị; ô không có giá trị có thể biểu thị không gắn key. Các giá trị phân cách bằng `|` cho biết key được gắn nhiều lần. Cần đọc đúng trạng thái trước khi chuẩn hóa. [Tài liệu diễn giải Usage Attribution](https://docs.datadoghq.com/account_management/billing/usage_attribution/#interpreting-the-data).

Một lớp báo cáo nội bộ có thể dùng các trạng thái:

| Dữ liệu quan sát | Trạng thái nội bộ đề xuất | Hành động |
|---|---|---|
| `team:payments` hợp lệ | direct | Gắn với chủ sở hữu đã xác nhận |
| Không có team | unassigned | Tìm nguồn phát hoặc ánh xạ sở hữu |
| Team có key nhưng rỗng | invalid | Sửa nơi tạo giá trị |
| Hai team chưa rõ ý nghĩa | ambiguous | Xác minh dùng chung hay gắn sai |
| Team nền tảng cho tài nguyên chung | shared | Áp dụng chính sách dùng chung đã duyệt |
| Giá trị cũ đã đổi tên | needs_mapping | Dùng bảng ánh xạ có thời hạn |

Tên trạng thái là thiết kế của bài, không phải field mặc định trong API Datadog.

Không tự biến một giá trị nhiều team thành hai dòng, mỗi dòng nhận 100% usage. Cách làm đó nhân đôi tổng. Cần giữ nguyên bản ghi gốc và xác định ý nghĩa: có thật là dùng chung, có phải hai nguồn tags bị chồng hay là lỗi cấu hình?

Ví dụ giả định: một dòng usage 100 đơn vị gắn cả payments và platform. Có thể xử lý trong báo cáo tạm là 100 đơn vị `ambiguous`. Sau khi có chính sách, nếu quyết định chia 60/40 thì hai phần là 60 và 40. Việc chia là quyết định nội bộ có căn cứ riêng, không được suy ra chỉ từ việc có hai giá trị.

Phần chưa rõ cần giữ trong báo cáo đối chiếu. Việc bỏ dòng làm báo cáo có vẻ sạch hơn nhưng phá khả năng giải thích toàn bộ usage.

## 8. Xác định độ chi tiết của một bản ghi để tránh đếm trùng

Trước khi group hoặc pivot, phải biết mỗi dòng đại diện cho điều gì. Một bộ khóa nội bộ có thể gồm:

```text
organization_id
Datadog site hoặc region
product hoặc billing dimension
period_start và period_end
granularity
unit và aggregation_method
tag_configuration_version
team, service, env
source_snapshot
```

Đây là schema thiết kế cho báo cáo học tập. API thực tế có tên field riêng và cần được đọc theo tài liệu.

Nếu thiếu `organization_id`, hai tổ chức cùng có service checkout có thể bị gộp không chủ ý. Nếu thiếu `product`, số của Logs có thể trộn với APM. Nếu thiếu phiên bản tags, dữ liệu trước và sau thay đổi có thể bị so như cùng schema.

Cần phân biệt ba lỗi thường gặp:

| Lỗi | Ví dụ | Hậu quả |
|---|---|---|
| Nạp cùng bản xuất hai lần | Hai lần tải cùng kỳ được nối vào nhau | Tổng bị nhân đôi |
| Nối bảng sở hữu một-nhiều | Một service khớp hai dòng owner | Usage lặp sau join |
| Cộng cả tổng và chi tiết | Có dòng all teams và từng team | Cùng usage được cộng nhiều lần |

Một phép join cần có điều kiện thời gian nếu sở hữu thay đổi. Bảng service-owner có thể có nhiều dòng lịch sử, nhưng tại thời điểm cần áp dụng phải chọn đúng một dòng hoặc một quy tắc dùng chung đã xác nhận.

Nên giữ hai lớp: dữ liệu gốc không chỉnh sửa và dữ liệu đã phân loại. Ở lớp sau, thêm trạng thái, quy tắc cùng phiên bản ánh xạ để giải thích được mỗi con số xuất phát từ đâu.

Khóa kiểm soát không nên dựa chỉ vào tên file tải về. Tên có thể đổi hoặc một file mới có thể chứa số liệu cập nhật của cùng kỳ. Cần phân biệt bản chụp, kỳ dữ liệu và cách thay thế dữ liệu trong báo cáo.

## 9. Không cộng mọi số theo giờ thành tổng tháng

Một số thước đo có thể cộng theo thời gian; một số cần trung bình, giá trị lớn nhất hoặc phép đếm phân biệt theo quy tắc riêng. Phải biết ngữ nghĩa trước khi tổng hợp.

Ví dụ toán học giả định:

| Loại đại lượng | Hai giờ quan sát | Cách diễn giải có thể đúng |
|---|---|---|
| Sự kiện của hai cửa sổ không giao nhau | 100 và 200 | Tổng 300 nếu cùng định nghĩa và đầy đủ |
| Số đối tượng hiện diện mỗi giờ | 10 và 10 | Có thể cùng 10 đối tượng, chưa thể nói 20 đối tượng tháng |
| Giá trị trung bình theo giờ | 10 và 30 | Cần trọng số nếu số mẫu hai giờ khác nhau |
| Số tích lũy từ đầu kỳ | 100 và 150 | Điểm sau đã chứa phần trước, không cộng thành 250 |

Bảng chỉ minh họa ngữ nghĩa tổng hợp, không gán các công thức này cho một SKU cụ thể.

Với dữ liệu Datadog theo tháng, API Monthly Usage Attribution cung cấp metadata về aggregates và định danh cấu hình tags trong `tag_config_source`. Đọc chúng cùng phần usage thay vì tự áp dụng một phép SUM chung cho mọi field. [Tài liệu Get monthly usage attribution](https://docs.datadoghq.com/api/latest/usage-metering/get-monthly-usage-attribution/).

Khi đối chiếu theo team, cần dùng cùng phương pháp với nguồn tổng. Nếu tổng cấp tổ chức là một đại lượng trung bình hoặc có quy tắc tính riêng, việc cộng các bản đếm thô theo giờ có thể không khớp dù tags đúng.

Một ghi chú đủ rõ nên viết:

```text
Chỉ tiêu:
Đơn vị:
Độ chi tiết nguồn:
Cách tổng hợp thời gian:
Cách tổng hợp theo các nhóm:
Nguồn tổng đối chiếu:
Sai lệch được quan sát:
Phần chưa giải thích:
```

Không “sửa” chênh lệch bằng cách nhân mọi nhóm với một hệ số để ép khớp khi chưa biết nguyên nhân. Cách đó có thể che thiếu trang dữ liệu, trùng join hoặc khác định nghĩa kỳ.

## 10. Đối chiếu từng tổ chức trước khi tổng hợp nhiều tổ chức

Phần trăm usage trong CSV Usage Attribution được tính theo từng tổ chức. Vì vậy, khi gom nhiều tổ chức phải kiểm tra mẫu số, không cộng hoặc lấy trung bình phần trăm một cách máy móc. [Tài liệu Usage Attribution](https://docs.datadoghq.com/account_management/billing/usage_attribution/).

Ví dụ cùng loại usage, cùng kỳ và có thể cộng:

| Tổ chức | Tổng usage | Payments | Tỷ lệ Payments |
|---|---:|---:|---:|
| org-a | 100 | 80 | 80% |
| org-b | 900 | 90 | 10% |
| Toàn phạm vi | 1.000 | 170 | 17% |

Trung bình đơn giản của 80% và 10% là 45%, nhưng tỷ lệ toàn phạm vi trong bài là 170/1.000 = 17%.

Sự khác biệt đến từ trọng số mẫu số, không phải lỗi tags.

Để tổng hợp đúng, cần:

1. Xác nhận mỗi tổ chức dùng cùng loại và đơn vị usage.
2. Kiểm tra kỳ cùng phạm vi.
3. Giữ phần unassigned và shared của từng tổ chức.
4. Đối chiếu từng tổng trước.
5. Tổng hợp lượng có thể cộng theo ngữ nghĩa đã xác nhận.
6. Tính lại tỷ lệ trên mẫu số mới.

Nếu tài khoản cha đã cung cấp một tổng nhiều tổ chức, cần biết tổng đó có bao gồm các tổ chức con đã nạp riêng hay không. Nạp cả hai mà không loại trừ phần giao sẽ đếm trùng.

Trong API Hourly Usage Attribution, `include_descendants` điều khiển việc đưa usage tổ chức con vào phản hồi; `tag_breakdown_keys` xác định nhóm tags và `tag_config_source` giúp biết cấu hình sẵn có. Các tham số cần được ghi cùng nguồn dữ liệu. [Tài liệu Get hourly usage attribution](https://docs.datadoghq.com/api/latest/usage-metering/get-hourly-usage-attribution/).

Báo cáo cuối nên cho phép người đọc đi từ tổng nhiều tổ chức về từng tổ chức, rồi về các nhóm phân bổ có căn cứ.

## 11. Tách usage trực tiếp và usage dùng chung

Tài nguyên dùng chung cần một quy tắc có thể giải thích. Cách gắn team quản lý nền tảng và cách chia lợi ích cho các đội sử dụng là hai việc khác nhau.

Ví dụ: đội platform vận hành một collector chung. Họ có thể là chủ sở hữu kỹ thuật, trong khi usage liên quan phục vụ nhiều dịch vụ. Báo cáo nên giữ được cả thông tin nguồn đo và quy tắc chia nội bộ.

Các phương án nội bộ có thể cân nhắc:

| Cách xử lý | Khi có thể hợp lý | Giới hạn cần nêu |
|---|---|---|
| Giữ nguyên ở platform/shared | Muốn nhìn chi phí dịch vụ nền tảng tập trung | Không thể hiện đầy đủ phần hưởng lợi của từng đội |
| Chia đều cho các đội đủ điều kiện | Chính sách đơn giản đã được thống nhất | Không phản ánh chênh lệch sử dụng |
| Chia theo trọng số sử dụng | Có một chỉ tiêu phù hợp làm trọng số | Cần dữ liệu và mẫu số đáng tin |
| Chia theo năng lực đặt trước | Trách nhiệm gắn với phần công suất đã dành | Có thể khác mức sử dụng tức thời |

Đây là các lựa chọn quản trị do bài học minh họa, không phải hành vi phân bổ mặc định của Datadog.

Công thức nội bộ cho một quỹ dùng chung P:

```text
Phần của nhóm i = P × w_i / tổng các w của nhóm đủ điều kiện
```

Phải định nghĩa `w_i`, kỳ và tập nhóm đủ điều kiện. Nếu tổng trọng số bằng 0, cần một trạng thái chờ hoặc quy tắc dự phòng đã duyệt, không thực hiện phép chia không xác định.

Ví dụ giả định: P = 100 đơn vị nội bộ, payments có trọng số 3 và catalog có trọng số 2. Hai phần là 60 và 40. Tổng vẫn là 100.

Sau phân bổ, không cộng thêm dòng shared 100 vào tổng các đội đã nhận 60 và 40 rồi báo 200. Có thể giữ dòng gốc để truy vết, nhưng cần đánh dấu nó là nguồn quỹ, không phải một phần phân bổ bổ sung.

## 12. Đối chiếu lượng trước khi dùng báo cáo để chia tiền

Đối với một chỉ tiêu có thể cộng trong phạm vi đã định, có thể đặt quan hệ kiểm soát:

```text
Tổng đối chiếu =
  phần xác định trực tiếp
  + phần dùng chung giữ nguyên
  + phần chưa xác định hoặc mâu thuẫn
  + phần khác đã được giải thích
```

Nếu quỹ dùng chung được chia, tổng sau chia phải bảo toàn cùng lượng; các phần được chuyển trách nhiệm chứ không tự tạo thêm usage.

Ví dụ giả định:

| Thành phần | Lượng |
|---|---:|
| Payments trực tiếp | 400 |
| Catalog trực tiếp | 300 |
| Shared | 200 |
| Unassigned | 100 |
| Tổng | 1.000 |

Chia shared 200 theo tỷ lệ 60/40 tạo thêm phần trách nhiệm 120 cho payments và 80 cho catalog:

| Nhóm sau phân bổ nội bộ | Lượng |
|---|---:|
| Payments | 520 |
| Catalog | 380 |
| Unassigned | 100 |
| Tổng | 1.000 |

Coverage trực tiếp ban đầu là 700/1.000 = 70%. Sau khi chia quỹ có căn cứ, phần có trách nhiệm được giải thích là 900/1.000 = 90%. Hai chỉ tiêu cần được đặt tên riêng để không che việc chỉ 70% có attribution trực tiếp.

Khi cần chi phí thực tế theo tags, Datadog có API Monthly Cost Attribution riêng với các field tiền và tỷ lệ tương ứng; khả năng truy cập còn phụ thuộc tổ chức, quyền và site. Không thay nguồn này bằng phép nhân một tỷ lệ usage với toàn bộ hóa đơn mà không có chính sách rõ ràng. [Tài liệu Get Monthly Cost Attribution](https://docs.datadoghq.com/api/latest/usage-metering/get-monthly-cost-attribution/).

Một quỹ tiền nội bộ có thể vẫn được chia theo chính sách như ví dụ, nhưng phải ghi rằng đó là phép phân bổ của tổ chức. Phân biệt này giúp đội tài chính và kỹ thuật cùng hiểu căn cứ của báo cáo.

## 13. Dựng góc nhìn theo team, service và env từ cùng một tập gốc

Ba chiều là ba cách đọc cùng một lượng usage, không phải ba phần có thể cộng lại.

Ví dụ một bản ghi 100 đơn vị thuộc payments / checkout / prod:

```text
Trong bảng theo team: payments có 100
Trong bảng theo service: checkout có 100
Trong bảng theo env: prod có 100

Tổng nguồn vẫn là 100, không phải 300.
```

Một dashboard hoặc báo cáo có thể bố trí:

| Góc nhìn | Mục đích |
|---|---|
| Tổng theo sản phẩm và đơn vị | Theo dõi quy mô và nguồn đối chiếu |
| Theo team | Giao trách nhiệm và đánh giá xu hướng |
| Theo service trong team | Tìm nguồn tăng có thể hành động |
| Theo env của service | Phân biệt production, staging và lab |
| Shared, unassigned, ambiguous | Theo dõi chất lượng phân bổ |
| Bảng thay đổi gần đây | Liên hệ rollout, debug và đổi chính sách |

Mỗi biểu đồ phải ghi kỳ, nguồn và trạng thái hoàn tất. Một dashboard usage sớm và một bảng phân bổ đã khóa kỳ có thể cùng tồn tại, miễn là người đọc không nhầm chúng.

Estimated usage hữu ích để phát hiện biến động gần thời gian thực; finalized usage phản ánh dữ liệu đã xử lý phục vụ tính phí. Chọn nguồn theo quyết định cần đưa ra và ghi mức độ cập nhật thay vì coi mọi đường số là đồng thời. [Tài liệu Usage Metrics](https://docs.datadoghq.com/account_management/billing/usage_metrics/).

Khi một team tăng usage, hãy đi xuống service và env trước khi kết luận cần giảm thu thập. Ví dụ, staging tăng mạnh sau rollout có thể dẫn tới kiểm tra debug; production tăng cùng lượng giao dịch có thể là tăng trưởng hợp lệ.

Có thể thêm chỉ số nội bộ “usage trên 1.000 giao dịch” nếu hai nguồn có cùng phạm vi và kỳ. Chỉ số cần ghi mẫu số, cách tính cùng trường hợp mẫu số bằng 0. Nó hỗ trợ giải thích hiệu quả, không tự thay thế usage hoặc chi phí chính thức.

## 14. Quản lý đổi tên team và chuyển quyền sở hữu theo thời gian

Sở hữu dịch vụ có thể thay đổi giữa kỳ. Đội cần quyết định đang muốn xem lịch sử theo chủ sở hữu lúc phát sinh hay quy trách nhiệm theo cấu trúc hiện tại.

Hai góc nhìn có thể đều hữu ích:

| Góc nhìn nội bộ | Câu hỏi trả lời |
|---|---|
| Owner tại thời điểm phát sinh | Đội nào chịu trách nhiệm trong kỳ đã ghi nhận? |
| Owner hiện tại | Đội nào đang cần xử lý và lập kế hoạch cho dịch vụ? |

Không nên ghi đè dữ liệu gốc để chỉ giữ một cách nhìn. Có thể thêm bảng ánh xạ có hiệu lực theo thời gian:

```text
service: checkout
owner_team: payments
valid_from: mốc bắt đầu hiệu lực
valid_to: mốc kết thúc hiệu lực, nếu có
mapping_reason: căn cứ thay đổi
mapping_version: phiên bản quy tắc
```

Đây là thiết kế nội bộ; không phải schema cấu hình Datadog.

Khi join, một bản ghi của ngày trước chuyển giao cần khớp quy tắc tương ứng nếu báo cáo đang dùng owner theo thời điểm. Một bản ghi không khớp hoặc khớp hai khoảng hiệu lực phải vào danh sách cần xử lý.

Cần phân biệt đổi tên và đổi trách nhiệm:

- Đổi nhãn hiển thị của team có thể giữ cùng mã chủ sở hữu.
- Chuyển dịch vụ sang team khác cần mốc hiệu lực.
- Tách một team thành nhiều team cần quy tắc cho từng service hoặc phần dùng chung.
- Thay key tags là thay schema nguồn, cần kế hoạch tương thích.

Nếu một kỳ bị chia thành nhiều giai đoạn cấu hình tags, hãy giữ thông tin giai đoạn khi tổng hợp. Không coi thiếu key ở đầu kỳ là usage bằng 0 của team mới.

Trước khi khóa báo cáo, chủ sở hữu dữ liệu cần xác nhận các ánh xạ có ảnh hưởng lớn. Điều này giúp tránh việc một thao tác đổi tên tạo ra “tiết kiệm” ở team cũ và “tăng đột biến” ở team mới dù lượng tổng không đổi.

## 15. Thiết kế đường lấy dữ liệu có thể truy vết

Có thể lấy báo cáo qua giao diện được cấp quyền hoặc API phù hợp. Với API Monthly Usage Attribution, mỗi yêu cầu hiện trả dữ liệu cho tháng `start_month`; muốn nhiều tháng cần xử lý từng tháng. API có phân trang bằng `next_record_id` và cần đọc hết trang để có tập đầy đủ. [Tài liệu Get monthly usage attribution](https://docs.datadoghq.com/api/latest/usage-metering/get-monthly-usage-attribution/).

Một quy trình khái niệm, không phải mã thực thi:

```text
Chọn phạm vi và kỳ
  -> lấy đủ các trang hoặc bản xuất
  -> ghi nguồn, thời điểm và schema
  -> giữ lớp dữ liệu gốc
  -> kiểm tra khóa và độ đầy đủ
  -> chuẩn hóa tên theo quy tắc có phiên bản
  -> phân loại direct / shared / unresolved
  -> áp dụng chính sách nội bộ
  -> đối chiếu tổng
  -> phát hành báo cáo trong phạm vi được giao
```

Bài học chỉ mô tả đường dữ liệu; không yêu cầu gửi API request, xuất dữ liệu thật hoặc phát hành báo cáo ra ngoài.

Một bản manifest nội bộ có thể ghi:

| Trường | Mục đích |
|---|---|
| Source | Giao diện hoặc endpoint được dùng |
| Organization và site | Xác định phạm vi |
| Product hoặc dimension | Xác định chỉ tiêu |
| Period và timezone | Tránh lệch cửa sổ |
| Tag keys và cấu hình nguồn | Giải thích schema |
| Extracted at | Biết thời điểm chụp |
| Completeness | Đủ trang, đang chờ hoặc lỗi |
| Mapping version | Truy vết chuẩn hóa |
| Allocation policy version | Truy vết cách chia |
| Reconciliation result | Biết tổng đã được giải thích tới đâu |

Không nạp tiếp một file được cập nhật của cùng kỳ như thể đó là kỳ mới. Cần chính sách thay thế bản chụp hoặc giữ nhiều phiên bản có phân biệt, để tránh cộng trùng.

Nếu có lỗi hoặc thiếu trang, trạng thái báo cáo phải phản ánh điều đó. Một phản hồi thành công của một trang chưa chứng minh toàn bộ kỳ đã đầy đủ.

Đối với tác vụ được tự động hóa sau này, cần quản lý quyền đọc và credentials qua cơ chế phù hợp, đồng thời giữ đủ metadata để điều tra nguồn gốc một con số. Không cần đưa secrets vào dữ liệu phân bổ hoặc nội dung báo cáo.

## 16. Thực hành: phân bổ một tập usage giả định và bảo toàn tổng

Bài tập có thể thực hiện trên giấy. Không cần đọc tài khoản thật hoặc tạo bảng tính. Mọi dòng dưới đây thuộc cùng một tổ chức, cùng kỳ, cùng chỉ tiêu cộng được, với đơn vị giả định là GB log nhận.

### Dữ liệu gốc

| Dòng | Team quan sát | Service | Env | Usage |
|---|---|---|---|---:|
| 1 | payments | checkout | prod | 300 |
| 2 | payments | checkout | staging | 100 |
| 3 | catalog | catalog-api | prod | 200 |
| 4 | catalog | catalog-api | staging | 50 |
| 5 | platform | shared-collector | prod | 150 |
| 6 | Không gắn team | billing-worker | prod | 120 |
| 7 | payments và catalog | reconciliation | prod | 80 |
| Tổng | | | | 1.000 |

Giả định đã xác nhận dòng 5 là quỹ dùng chung trong chính sách nội bộ; dòng 7 chưa biết vì sao có hai team. Không tự chia dòng 7 ngay từ dữ liệu tags.

### Bước 1: phân loại trước khi ánh xạ

| Trạng thái | Usage |
|---|---:|
| Payments trực tiếp | 400 |
| Catalog trực tiếp | 250 |
| Shared | 150 |
| Unassigned | 120 |
| Ambiguous | 80 |
| Tổng | 1.000 |

Coverage trực tiếp bằng 650/1.000 = 65%. Hai phần chưa giải quyết cộng lại bằng 200, tương ứng 20%.

Nếu bỏ hai dòng thiếu hoặc mâu thuẫn, báo cáo chỉ còn 800 và sẽ không đối chiếu được với tổng 1.000. Không được báo phần mất đó là tiết kiệm.

### Bước 2: xác minh chủ sở hữu bằng bằng chứng

Bài tập bổ sung hai bằng chứng giả định:

- Chủ sở hữu xác nhận billing-worker thuộc payments trong toàn kỳ.
- Cấu hình của reconciliation đã gắn dư một team; chủ sở hữu xác nhận catalog là đội chịu trách nhiệm trong toàn kỳ.

Sau khi áp dụng mapping có căn cứ:

| Nhóm | Usage trực tiếp |
|---|---:|
| Payments | 520 |
| Catalog | 330 |
| Tổng trực tiếp | 850 |
| Shared chưa chia | 150 |
| Tổng | 1.000 |

Việc sửa nguồn tags vẫn cần được thực hiện theo quy trình của hệ thống; mapping báo cáo không tự sửa instrumentation.

### Bước 3: chia quỹ dùng chung theo chính sách

Giả định tổ chức đã chọn trọng số nội bộ 3 cho payments và 2 cho catalog trong kỳ. Quỹ shared là 150:

```text
Payments nhận phần shared: 150 × 3 / 5 = 90
Catalog nhận phần shared:  150 × 2 / 5 = 60
```

Kết quả trách nhiệm usage nội bộ:

| Team nhận phân bổ | Trực tiếp | Shared nhận | Tổng |
|---|---:|---:|---:|
| Payments | 520 | 90 | 610 |
| Catalog | 330 | 60 | 390 |
| Tổng | 850 | 150 | 1.000 |

Không thêm lại dòng shared 150 vào tổng cuối. Có thể giữ bản ghi nguồn đó ở bảng truy vết, với vai trò nguồn quỹ.

Cũng không đổi service của 150 đơn vị thành checkout hoặc catalog-api chỉ vì đã chia team. Có thể thêm `allocated_team` và giữ `source_service:shared-collector` để còn biết usage bắt nguồn ở đâu.

### Bước 4: kiểm tra góc nhìn theo môi trường

Từ dữ liệu gốc:

```text
Prod = 300 + 200 + 150 + 120 + 80 = 850
Staging = 100 + 50 = 150
Tổng = 1.000
```

Hai góc nhìn team và env đều đối chiếu về 1.000. Không cộng chúng thành 2.000.

Nếu muốn bảng team × env sau phân bổ, cần giữ env của nguồn quỹ hoặc đặt một quy tắc khác có căn cứ. Trong bài này, shared-collector thuộc prod nên phần shared vẫn gắn nguồn prod khi chia team.

### Bước 5: viết kết luận có giới hạn

Một kết luận phù hợp:

> Trong tập mẫu, 85% usage được gắn trực tiếp sau xác minh và 15% được chia theo chính sách dùng chung. Tổng phân bổ bằng 1.000 GB giả định; payments nhận 610 và catalog nhận 390. Kết quả là phân bổ usage nội bộ, chưa quy đổi thành chi phí Datadog thực tế.

Cần nộp kèm trạng thái trước mapping, bằng chứng ánh xạ và quy tắc chia để người đọc có thể kiểm tra phép tính.

## 17. Gắn báo cáo với hành động và trách nhiệm

Mục tiêu của phân bổ usage là giúp các đội ra quyết định dựa trên dữ liệu. Một bảng xếp hạng team lớn nhất chưa đủ để xác định nơi nên tối ưu.

Ví dụ các hành động có thể phát sinh:

| Quan sát | Hướng điều tra |
|---|---|
| Staging của một service tăng log bytes | Kiểm tra debug, rollout hoặc nguồn phát lặp |
| Custom metrics tăng sau một phiên bản | Kiểm tra tags, số tổ hợp và mô hình usage |
| APM usage tăng cùng lưu lượng | Đối chiếu tải và chính sách thu thập |
| Shared tăng nhưng usage trực tiếp ổn định | Kiểm tra nguồn chung và quy tắc trọng số |
| Unassigned tăng | Sửa đường gắn tags hoặc cập nhật mapping |
| Team giảm usage đột ngột | Kiểm tra có phải nguồn ngừng gửi hay đổi tên không |

Bảng là gợi ý điều tra, không khẳng định một nguyên nhân từ một dấu hiệu.

Mỗi hành động nên có người sở hữu, phạm vi, bằng chứng và ngày xem lại. Khi điều chỉnh thu thập, phải giữ các câu hỏi vận hành quan trọng cùng đường điều tra đã được giao.

Không nên tạo động lực khiến đội xóa tags để usage rơi vào nhóm chưa phân bổ. Báo cáo cần công khai phần chất lượng dữ liệu theo phạm vi quản trị thích hợp, đồng thời giao trách nhiệm sửa phần thiếu.

Cũng không nên coi team dùng nhiều nhất là team kém hiệu quả nhất. Một đội phục vụ tải lớn hoặc vận hành thành phần dùng chung có thể tạo usage cao hợp lý. Cần xem giá trị nghiệp vụ, khả năng quan sát và các cơ hội giảm dữ liệu ít sử dụng.

Một buổi xem lại định kỳ có thể tập trung vào phần tăng chưa giải thích, phần shared cần cập nhật và phần unassigned có chủ sở hữu xử lý. Kết quả cần là các quyết định cụ thể, không chỉ thêm một biểu đồ.

## 18. Các câu hỏi kiểm tra trước khi sử dụng báo cáo

**Tại sao đủ tags trên một log chưa đủ để phân bổ mọi usage của service?**

Vì tags phải có trên đối tượng và đường usage đang xét. Cần kiểm tra từng sản phẩm, nguồn thu thập và phạm vi hỗ trợ; metadata ở một telemetry không tự chứng minh các đường khác đã tương ứng.

**Tại sao tỷ lệ 99% dòng có team vẫn có thể chưa tốt?**

Vì các dòng không có team có thể mang lượng usage lớn. Chất lượng phân bổ cần đánh giá theo lượng usage trong cùng phạm vi, không chỉ theo số dòng.

**Có nên chia đôi một dòng có hai team không?**

Chưa có căn cứ chỉ từ tags. Cần xác minh đó là dùng chung hay cấu hình sai, rồi áp dụng quy tắc có chủ sở hữu và giữ tổng. Nếu chưa rõ, giữ trạng thái unresolved thay vì nhân bản hoặc tự chia.

**Vì sao không cộng phần trăm của nhiều tổ chức?**

Các tỷ lệ có thể dùng mẫu số khác nhau. Cần đối chiếu lượng theo cùng loại, tổng hợp phù hợp rồi tính lại tỷ lệ trên phạm vi mới.

**Tại sao team, service và env không tạo ba tổng usage riêng để cộng?**

Chúng là các chiều của cùng dữ liệu. Mỗi góc nhìn có thể cùng đối chiếu về một tổng; cộng các tổng ấy sẽ đếm lại cùng usage.

**Có thể dùng báo cáo usage để chia toàn bộ hóa đơn theo một tỷ lệ duy nhất không?**

Chỉ khi đó là chính sách nội bộ được xác định rõ, với các giới hạn được chấp nhận. Usage từng loại có đơn vị và điều kiện tính khác nhau; cost attribution hoặc nguồn tiền cần được phân biệt với một phép chia nội bộ.

**Một báo cáo có thể kiểm chứng cần những gì?**

Nó cần nguồn, kỳ, đơn vị, phạm vi tổ chức, cấu hình tags, độ đầy đủ, mapping, chính sách shared và kết quả đối chiếu. Người đọc phải biết phần nào đo trực tiếp, phần nào phân bổ theo quy tắc và phần nào chưa giải thích.

Phân bổ usage có ích khi mọi phần đều có căn cứ: biết nguồn nào tạo usage, đội nào chịu trách nhiệm, quy tắc nào chia phần dùng chung và tổng cuối được đối chiếu như thế nào.
