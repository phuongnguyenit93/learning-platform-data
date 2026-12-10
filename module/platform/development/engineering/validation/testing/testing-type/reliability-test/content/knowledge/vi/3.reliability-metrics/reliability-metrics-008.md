# Error budget và ảnh hưởng của sự cố lên mục tiêu dịch vụ

*Chương: Chỉ số độ tin cậy*

Trong mô-đun `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, kiểm thử độ tin cậy đánh giá khả năng duy trì chất lượng dịch vụ khi tải thay đổi, dependency gặp lỗi, hệ thống chuyển vùng hoặc phục hồi sau sự cố. Các mục tiêu SLI/SLO, chạy dài hạn, fault injection, failover và bằng chứng RTO/RPO giúp nhóm hiểu hệ thống đang hoạt động ra sao. Bài học này đi sâu vào **error budget**: cách tính phần lỗi được phép, cách đo tốc độ tiêu thụ ngân sách, cách lượng hóa tác động của sự cố và cách dùng kết quả để quyết định ưu tiên vận hành, phát hành và cải thiện độ tin cậy.

Error budget tạo ra một cách trao đổi dựa trên dữ liệu giữa nhóm phát triển và nhóm vận hành. Khi ngân sách còn đủ, nhóm có thể tiếp tục phát hành trong giới hạn rủi ro đã thống nhất. Khi ngân sách bị tiêu thụ nhanh hoặc đã cạn, dữ liệu cho thấy cần ưu tiên khắc phục độ tin cậy trước khi tiếp tục tăng thay đổi. Ngân sách không phải mục tiêu để “tiêu cho hết”, cũng không phải thước đo thành tích của một cá nhân hay nhóm.

## 1. Error budget là gì và được tính từ đâu?

**Error budget** là lượng lỗi tối đa mà dịch vụ có thể gặp trong một cửa sổ SLO mà vẫn đáp ứng mục tiêu đã cam kết. Ngân sách được suy ra từ SLO và cách định nghĩa SLI. Vì vậy, không thể tính ngân sách chính xác nếu chưa xác định rõ sự kiện nào được tính là tốt, sự kiện nào được tính là xấu và cửa sổ đo kéo dài bao lâu.

Với SLO dựa trên tỷ lệ sự kiện thành công:

\[
\text{Error budget fraction} = 1 - \text{SLO}
\]

Ví dụ, SLO yêu cầu 99,9% request hợp lệ thành công trong 30 ngày. Tỷ lệ request lỗi tối đa tương ứng là:

\[
1 - 0{,}999 = 0{,}001 = 0{,}1\%
\]

Nếu trong 30 ngày có 10.000.000 request hợp lệ, ngân sách lỗi là:

\[
10.000.000 \times 0{,}001 = 10.000 \text{ request lỗi}
\]

Nếu có 4.000 request lỗi trong cửa sổ đó, nhóm đã sử dụng 40% ngân sách và còn 6.000 request lỗi có thể xảy ra trước khi vượt mục tiêu. Đây là cách tính theo số sự kiện. Nếu SLO được định nghĩa theo thời gian khả dụng, số phút gián đoạn cho phép sẽ được tính theo tổng thời gian của cửa sổ. Hai cách đo có ý nghĩa khác nhau và không nên trộn lẫn.

| Loại SLO | Đơn vị ngân sách | Ví dụ cách tính |
|---|---|---|
| Tỷ lệ request thành công | Số request lỗi | Tổng request hợp lệ × tỷ lệ lỗi cho phép |
| Tỷ lệ transaction thành công | Số transaction lỗi | Tổng transaction hợp lệ × tỷ lệ lỗi cho phép |
| Khả dụng theo thời gian | Thời gian gián đoạn | Tổng thời gian cửa sổ × tỷ lệ không khả dụng cho phép |
| Độ trễ theo percentile | Số sự kiện vượt ngưỡng, nếu SLI được định nghĩa theo tỷ lệ sự kiện | Tổng sự kiện hợp lệ × tỷ lệ sự kiện được phép vượt ngưỡng |

Với SLO khả dụng 99,9% theo thời gian trong một tháng 30 ngày, ngân sách gián đoạn là 0,1% của 43.200 phút, tức 43,2 phút. Con số này chỉ áp dụng khi SLO thực sự đo tỷ lệ thời gian khả dụng. Nếu SLI đo tỷ lệ request thành công, một phút có lưu lượng cao có thể tiêu thụ nhiều ngân sách hơn một phút lưu lượng thấp.

### 1.1. Định nghĩa sự kiện tốt và sự kiện xấu

Trước khi tính ngân sách, cần chốt các quy tắc sau:

- **Phạm vi request:** endpoint, luồng nghiệp vụ, tenant, vùng hoặc nhóm người dùng nào thuộc SLO.
- **Request hợp lệ:** có tính request bị từ chối do dữ liệu đầu vào sai hay không; cách xử lý request bị hủy, trùng lặp hoặc bị client đóng kết nối.
- **Sự kiện xấu:** timeout, lỗi máy chủ, phản hồi sai nghiệp vụ, dữ liệu không được lưu hoặc độ trễ vượt ngưỡng có được tính là lỗi hay không.
- **Mẫu số:** chỉ tính request hợp lệ đã tới dịch vụ, hay tính cả request được tiếp nhận ở gateway.
- **Cửa sổ đo:** ngày lịch, 28 ngày, 30 ngày hoặc cửa sổ trượt; thời điểm bắt đầu và kết thúc phải thống nhất.
- **Nguồn dữ liệu:** metric, log, trace hoặc sự kiện nghiệp vụ nào là nguồn có thẩm quyền khi các nguồn lệch nhau.

Ví dụ, API tạo thanh toán trả HTTP 200 nhưng không ghi nhận giao dịch thành công ở hệ thống sổ cái thì không nên được tính là request tốt chỉ dựa vào mã HTTP. SLI phải đo kết quả nghiệp vụ cuối cùng mà người dùng phụ thuộc. Ngược lại, lỗi nhập sai dữ liệu do người dùng có thể không thuộc phạm vi lỗi dịch vụ nếu quy tắc SLO đã loại trừ rõ ràng loại request đó.

Không thay đổi định nghĩa sự kiện sau khi thấy kết quả bất lợi. Nếu cần sửa SLI vì phát hiện thiếu sót, hãy ghi phiên bản định nghĩa, lý do, thời điểm có hiệu lực và cách xử lý dữ liệu lịch sử để các kỳ so sánh vẫn có ý nghĩa.

## 2. Đo mức tiêu thụ và tốc độ đốt ngân sách

Một số lỗi nhỏ trong nhiều ngày và một sự cố lớn trong vài phút có thể tạo ra cùng lượng lỗi tích lũy, nhưng yêu cầu phản ứng khác nhau. Vì thế, nhóm cần theo dõi cả **ngân sách đã dùng** và **burn rate**.

Tỷ lệ ngân sách đã dùng:

\[
\text{Budget consumed} =
\frac{\text{Số sự kiện xấu thực tế}}
{\text{Tổng ngân sách lỗi}}
\times 100\%
\]

Tỷ lệ ngân sách còn lại:

\[
\text{Budget remaining} = 100\% - \text{Budget consumed}
\]

**Burn rate** biểu thị tốc độ phát sinh lỗi thực tế so với tốc độ lỗi được phép theo SLO:

\[
\text{Burn rate} =
\frac{\text{Tỷ lệ sự kiện xấu quan sát được}}
{\text{Tỷ lệ sự kiện xấu cho phép}}
\]

- Burn rate bằng 1: tiêu thụ ngân sách đúng tốc độ tương ứng với SLO.
- Burn rate lớn hơn 1: ngân sách đang bị tiêu thụ nhanh hơn tốc độ dự kiến.
- Burn rate nhỏ hơn 1: tốc độ lỗi thấp hơn mức tối đa cho phép.

Giả sử SLO cho phép 0,1% request lỗi. Trong một cửa sổ ngắn, tỷ lệ lỗi quan sát được là 0,6%. Khi đó:

\[
\text{Burn rate} = \frac{0{,}6\%}{0{,}1\%} = 6
\]

Dịch vụ đang đốt ngân sách nhanh gấp 6 lần tốc độ tương ứng với SLO. Burn rate không cho biết trực tiếp đã dùng bao nhiêu phần trăm ngân sách trong cả tháng; cần kết hợp nó với thời lượng của cửa sổ quan sát.

### 2.1. Liên hệ burn rate với thời gian SLO

Với SLO dựa trên tỷ lệ sự kiện và lưu lượng đủ đại diện, có thể ước tính phần ngân sách tiêu thụ trong một khoảng thời gian:

\[
\text{Budget consumed fraction}
\approx
\text{Burn rate}
\times
\frac{\text{Thời lượng quan sát}}
{\text{Độ dài cửa sổ SLO}}
\]

Ví dụ: SLO có cửa sổ 30 ngày (720 giờ), burn rate bằng 6 trong 1 giờ. Phần ngân sách bị tiêu thụ xấp xỉ:

\[
6 \times \frac{1}{720} = 0{,}00833
\]

Tức khoảng 0,833% ngân sách của cửa sổ 30 ngày. Nếu burn rate này kéo dài liên tục, ngân sách sẽ cạn nhanh hơn rất nhiều so với tốc độ được thiết kế.

Đây là ước tính dựa trên tỷ lệ sự kiện. Với lưu lượng thay đổi mạnh, nên tính trực tiếp số sự kiện xấu và tổng số sự kiện trong cửa sổ thay vì giả định mỗi giờ có lưu lượng tương đương. Với SLO dựa trên thời gian, cần dùng mô hình tính theo thời gian gián đoạn.

### 2.2. Phân biệt ngân sách tích lũy và burn rate tức thời

Dashboard nên thể hiện ít nhất hai góc nhìn:

| Góc nhìn | Câu hỏi trả lời | Cách sử dụng |
|---|---|---|
| Ngân sách tích lũy trong kỳ | Từ đầu cửa sổ SLO đến hiện tại đã dùng bao nhiêu? | Đánh giá mức độ còn dư địa và xu hướng dài hạn |
| Burn rate cửa sổ ngắn | Trong vài phút hoặc vài giờ gần đây, lỗi đang tăng nhanh đến đâu? | Phát hiện sự cố đang diễn ra và kích hoạt cảnh báo |
| Burn rate cửa sổ dài | Trong nhiều giờ hoặc nhiều ngày, chất lượng có suy giảm kéo dài không? | Phát hiện vấn đề âm ỉ, lỗi lặp lại hoặc nợ vận hành |
| Dự báo thời điểm cạn ngân sách | Nếu tốc độ hiện tại tiếp tục, ngân sách còn đủ bao lâu? | Lập kế hoạch ứng phó, phát hành và ưu tiên sửa lỗi |

Không nên chỉ dùng phần trăm ngân sách còn lại để phát hiện sự cố. Một lỗi mới bắt đầu có thể đốt ngân sách rất nhanh trong khi phần trăm đã dùng cả tháng vẫn còn thấp. Ngược lại, burn rate tăng trong một cửa sổ cực ngắn với rất ít request có thể là nhiễu thống kê. Cần xem số lượng mẫu, lưu lượng, phạm vi ảnh hưởng và các cửa sổ thời gian kết hợp.

## 3. Xác định tác động của sự cố lên SLO

Một incident có thể ảnh hưởng đến SLO theo nhiều cách: làm request thất bại, kéo dài thời gian phản hồi, trả kết quả sai, làm mất dữ liệu hoặc khiến một vùng dịch vụ không khả dụng. Để tính phần ngân sách bị tiêu thụ, hãy xác định sự kiện xấu theo đúng SLI đã công bố.

### 3.1. Tính ngân sách bị sự cố sử dụng

Giả sử dịch vụ có:

- SLO: 99,9% request hợp lệ thành công trong 30 ngày.
- Tổng request hợp lệ dự kiến trong tháng: 10 triệu.
- Ngân sách lỗi tháng: 10.000 request.
- Một incident kéo dài 12 phút, trong đó có 80.000 request hợp lệ.
- 25% request trong khoảng incident thất bại theo định nghĩa SLI.

Số request lỗi do incident:

\[
80.000 \times 25\% = 20.000
\]

Mức sử dụng ngân sách:

\[
\frac{20.000}{10.000} \times 100\% = 200\%
\]

Riêng incident này đã tiêu thụ gấp đôi toàn bộ ngân sách lỗi của tháng theo giả định trên. Nếu trước incident đã có 2.000 request lỗi, tổng mức sử dụng sẽ là 220%. Nhóm cần xác minh lại số liệu, phạm vi và nguồn telemetry, nhưng không nên loại bỏ incident khỏi phép tính chỉ vì sự cố đã kết thúc.

Ví dụ này cho thấy thời lượng sự cố không đủ để mô tả tác động. Một sự cố ngắn trong giờ cao điểm có thể làm hỏng nhiều request hơn một sự cố dài trong giờ thấp điểm. Với SLI theo request, cần tính số sự kiện xấu thực tế. Với SLI theo thời gian, cần tính phần thời gian không khả dụng theo quy tắc đã định.

### 3.2. Phân tích tác động theo luồng và nhóm người dùng

Tổng tỷ lệ lỗi toàn dịch vụ có thể che khuất một luồng quan trọng bị ảnh hưởng nghiêm trọng. Hãy phân đoạn theo các chiều phù hợp, chẳng hạn:

- API hoặc luồng nghiệp vụ: đăng nhập, tìm kiếm, tạo đơn hàng, thanh toán.
- Vùng triển khai hoặc cụm: một region, availability zone, cluster hoặc node pool.
- Nhóm người dùng: tenant, loại tài khoản hoặc phân khúc khách hàng.
- Loại thao tác: đọc, ghi, đồng bộ, xử lý nền.
- Dependency: database, cache, message broker hoặc API bên ngoài.
- Loại lỗi: timeout, lỗi 5xx, phản hồi sai, dữ liệu mất hoặc độ trễ vượt ngưỡng.

Phân đoạn giúp xác định sự cố có ảnh hưởng rộng hay tập trung. Tuy nhiên, không được tùy ý bỏ một nhóm người dùng khỏi SLO tổng để làm đẹp chỉ số. Nếu một luồng có mức độ quan trọng riêng, nhóm có thể thiết lập SLO riêng hoặc SLI tổng hợp có trọng số đã công bố trước.

### 3.3. Tác động lan truyền qua dependency

Một dependency chậm có thể làm dịch vụ chính tăng latency, hết connection pool, kích hoạt retry và cuối cùng làm lỗi lan rộng. Khi phân tích ngân sách, cần tách biệt:

1. Sự kiện xấu mà người dùng thực sự trải nghiệm ở dịch vụ được đo.
2. Nguyên nhân kỹ thuật nằm ở dependency hoặc thành phần nội bộ.
3. Các request retry, request bị hủy hoặc xử lý trùng theo quy tắc SLI.
4. Tác động thứ cấp như backlog, dữ liệu chưa đồng bộ hoặc giao dịch cần đối soát.

Nếu SLI của dịch vụ chính đo kết quả người dùng, request thất bại do dependency vẫn có thể là sự kiện xấu của dịch vụ chính. Việc xác định nguyên nhân giúp sửa đúng thành phần, nhưng không tự động xóa lỗi khỏi ngân sách của dịch vụ đã cam kết chất lượng.

## 4. Cảnh báo burn rate và ngưỡng phản ứng

Cảnh báo cần phát hiện sự cố đủ nhanh nhưng tránh đánh thức đội trực vì nhiễu. Một cách phổ biến là dùng nhiều cửa sổ thời gian: cửa sổ ngắn để nhận biết lỗi đang tăng mạnh, cửa sổ dài để xác nhận mức ảnh hưởng có ý nghĩa.

Ví dụ minh họa cho SLO 30 ngày:

| Loại cảnh báo | Cửa sổ ngắn | Cửa sổ dài | Ý nghĩa |
|---|---|---|---|
| Đốt ngân sách rất nhanh | 5 phút | 1 giờ | Có thể cần phản ứng khẩn cấp nếu cả hai cửa sổ cùng vượt ngưỡng |
| Đốt ngân sách nhanh | 30 phút | 6 giờ | Phát hiện sự cố kéo dài hoặc ảnh hưởng lớn |
| Đốt ngân sách chậm | 6 giờ | 3 ngày | Phát hiện suy giảm âm ỉ hoặc nhiều lỗi nhỏ lặp lại |

Các khoảng thời gian trong bảng là gợi ý để thiết kế, không phải ngưỡng bắt buộc. Ngưỡng burn rate cần được chọn dựa trên mức độ quan trọng của dịch vụ, thời gian phản ứng của đội trực, lưu lượng thực tế, độ nhiễu và mức ngân sách mà tổ chức chấp nhận tiêu thụ trước khi nhận cảnh báo.

Một quy tắc cảnh báo có thể yêu cầu cả cửa sổ ngắn và dài vượt ngưỡng. Cách này giảm khả năng cảnh báo giả do một đợt lỗi ngắn. Có thể bổ sung điều kiện số request tối thiểu để tránh kết luận từ vài mẫu. Với dịch vụ lưu lượng thấp, cần điều chỉnh cửa sổ dài hơn hoặc dùng tín hiệu bổ sung như probe tổng hợp và kiểm tra luồng nghiệp vụ.

### 4.1. Ví dụ cấu hình quy tắc cảnh báo

Đây là cấu hình minh họa, cần thay tên metric, cửa sổ và ngưỡng theo hệ thống giám sát đang dùng:

~~~yaml
slo:
  name: checkout-success
  objective: 0.999
  period: 30d
  good_event: "checkout completed and persisted"
  bad_event: "eligible checkout failed or timed out"

burn_rate_alerts:
  - name: fast-burn
    short_window: 5m
    long_window: 1h
    burn_rate_threshold: 14
    min_eligible_events: 100
    action: page_on_call

  - name: sustained-burn
    short_window: 30m
    long_window: 6h
    burn_rate_threshold: 6
    min_eligible_events: 500
    action: notify_service_owner

budget_policy:
  remaining_percent_warning: 25
  remaining_percent_critical: 10
  exhausted_action: review_release_risk
~~~

Trong ví dụ, `burn_rate_threshold` là ngưỡng giả định. Cấu hình thực tế cần xác định cách tính tỷ lệ lỗi, cách kết hợp hai cửa sổ, hành vi khi thiếu dữ liệu và nơi gửi cảnh báo. Không nên sao chép ngưỡng vào production mà chưa kiểm tra bằng dữ liệu lịch sử hoặc diễn tập.

### 4.2. Thiết kế cảnh báo có thể hành động

Mỗi cảnh báo nên trả lời được:

- Dịch vụ và SLO nào đang bị ảnh hưởng?
- Burn rate hiện tại và ngân sách còn lại là bao nhiêu?
- Cửa sổ nào vượt ngưỡng, số request hợp lệ trong cửa sổ là bao nhiêu?
- Luồng nghiệp vụ, vùng hoặc nhóm người dùng nào chịu ảnh hưởng?
- Dashboard, trace và runbook nào cần mở?
- Ai là người nhận cảnh báo và hành động đầu tiên là gì?

Cảnh báo “error rate cao” thường không đủ để quyết định mức độ ưu tiên. Cảnh báo có SLO, burn rate, cửa sổ, số mẫu và phân đoạn giúp người trực xác định nhanh liệu đây là một sự cố cần xử lý ngay hay một xu hướng cần điều tra.

## 5. Chính sách sử dụng error budget

Error budget chỉ hữu ích khi có chính sách phản ứng đã thống nhất trước. Chính sách cần mô tả điều gì xảy ra khi ngân sách còn nhiều, khi tiêu thụ nhanh và khi đã cạn.

| Trạng thái ngân sách | Cách hiểu | Hành động có thể áp dụng |
|---|---|---|
| Còn nhiều, burn rate bình thường | Chất lượng đang nằm trong mức mục tiêu | Tiếp tục phát hành theo quy trình và theo dõi SLO |
| Tiêu thụ nhanh | Có sự cố hoặc lỗi mới làm giảm chất lượng | Điều tra, giảm rủi ro thay đổi, chuẩn bị rollback hoặc mitigation |
| Còn ít | Dư địa cho lỗi mới thấp | Ưu tiên sửa lỗi độ tin cậy, kiểm tra thay đổi có rủi ro cao |
| Đã cạn hoặc vượt | SLO của kỳ hiện tại không còn đáp ứng | Kích hoạt chính sách đã thống nhất, xem xét tạm dừng phát hành tính năng và tập trung khôi phục |

Chính sách không nên chỉ là một lệnh cấm phát hành tự động. Cần phân biệt loại thay đổi: bản vá bảo mật, sửa lỗi đang gây sự cố, thay đổi giảm rủi ro và tính năng mới có thể có mức ưu tiên khác nhau. Nếu một thay đổi là cần thiết để khôi phục độ tin cậy, quy trình vẫn phải cho phép triển khai có kiểm soát.

Một chính sách thực tế thường quy định:

1. Ngưỡng ngân sách hoặc burn rate kích hoạt đánh giá.
2. Người chịu trách nhiệm xác nhận tình trạng SLO.
3. Các hành động tạm thời: rollback, tắt feature flag, giảm tải, giới hạn traffic hoặc chuyển sang chế độ degraded.
4. Tiêu chí để tiếp tục phát hành.
5. Cách ghi nhận ngoại lệ và người có quyền chấp thuận.
6. Cách theo dõi hiệu quả sau khi áp dụng biện pháp khắc phục.

Không dùng ngân sách như công cụ phạt đội phát triển. Mục đích là làm rõ chi phí của lỗi đối với người dùng và giúp tổ chức lựa chọn giữa tốc độ thay đổi với độ tin cậy dựa trên cùng một bộ dữ liệu.

## 6. Dùng kiểm thử độ tin cậy để xác minh ngân sách

Dữ liệu production cho biết ngân sách đang được sử dụng thế nào; kiểm thử độ tin cậy giúp xác định hệ thống sẽ phản ứng ra sao khi có điều kiện lỗi. Bài kiểm thử nên xác minh cả metric lẫn cơ chế cảnh báo và quy trình phản ứng.

### 6.1. Fault injection và kiểm tra burn rate

Có thể chủ động mô phỏng các tình huống trong môi trường được kiểm soát:

- Tăng latency của database hoặc API phụ thuộc.
- Làm một phần request timeout hoặc trả lỗi có chủ đích.
- Giới hạn connection pool hoặc tài nguyên CPU/bộ nhớ.
- Làm message broker chậm tiêu thụ để queue tăng.
- Ngắt một instance hoặc một vùng để kiểm tra failover.
- Tạo lỗi ghi dữ liệu để kiểm tra đối soát và tính đúng đắn nghiệp vụ.

Với mỗi tình huống, hãy xác định trước tỷ lệ lỗi hoặc latency dự kiến, thời gian duy trì, phạm vi chịu tác động, điều kiện dừng và cách khôi phục. Không thực hiện fault injection trên hệ thống thật nếu chưa có phạm vi cho phép, cơ chế cô lập và người vận hành chịu trách nhiệm.

### 6.2. Các bằng chứng cần xác minh

Trong một bài diễn tập, nhóm cần xác minh:

- SLI ghi nhận đúng sự kiện tốt và xấu theo định nghĩa.
- Error budget giảm đúng theo số sự kiện lỗi hoặc thời gian gián đoạn.
- Burn rate phản ánh tốc độ tiêu thụ trong các cửa sổ đã cấu hình.
- Cảnh báo xuất hiện đúng ngưỡng, không trễ quá mức và có đủ ngữ cảnh.
- Dashboard phân biệt được lỗi dịch vụ chính và lỗi dependency.
- Retry không làm nhân đôi giao dịch hoặc che giấu lỗi nghiệp vụ.
- Khi failover, dữ liệu được đối soát và thời gian phục hồi đáp ứng mục tiêu RTO/RPO.
- Khi ngừng inject lỗi, SLI và backlog trở về trạng thái bình thường trong thời hạn dự kiến.

Nếu metric chỉ tăng sau khi incident đã kết thúc, nhóm cần kiểm tra độ trễ thu thập và xử lý telemetry. Nếu cảnh báo không kích hoạt, kiểm tra quy tắc, nhãn metric, cửa sổ, ngưỡng mẫu và đường truyền thông báo. Một bài diễn tập thành công phải tạo được bằng chứng rằng tín hiệu và quy trình phản ứng hoạt động đúng, không chỉ chứng minh dịch vụ có thể tiếp tục chạy.

### 6.3. Đối chiếu SLI, error budget và RTO/RPO

RTO/RPO và error budget đo các khía cạnh khác nhau:

- RTO giới hạn thời gian để khôi phục dịch vụ theo tiêu chí đã xác định.
- RPO giới hạn lượng dữ liệu có thể mất khi khôi phục.
- Error budget thể hiện mức lỗi được phép theo SLO trong cửa sổ đo.

Một dịch vụ có thể khôi phục trong RTO nhưng vẫn tiêu thụ hết error budget nếu trong thời gian gián đoạn có nhiều request thất bại. Tương tự, đạt RTO không chứng minh đã đáp ứng RPO; dữ liệu cần được đối soát riêng. Vì vậy, báo cáo incident nên đặt ba kết quả cạnh nhau và ghi rõ nguồn bằng chứng cho từng kết quả.

## 7. Những sai lầm thường gặp khi sử dụng error budget

- **Không định nghĩa SLI rõ ràng:** thay đổi mẫu số hoặc loại lỗi giữa kỳ khiến ngân sách không thể so sánh. Hãy công bố quy tắc đo và phiên bản định nghĩa.
- **Chỉ nhìn phần trăm ngân sách còn lại:** bỏ lỡ một sự cố đang đốt ngân sách rất nhanh. Hãy theo dõi cả burn rate ở nhiều cửa sổ.
- **Dùng một SLO cho mọi luồng:** luồng quan trọng có thể bị che khuất trong số trung bình toàn dịch vụ. Hãy tách SLO khi có yêu cầu nghiệp vụ khác nhau.
- **Coi mọi lỗi dependency là ngoại lệ:** người dùng vẫn chịu ảnh hưởng dù nguyên nhân ở bên ngoài. Hãy tính theo cam kết của dịch vụ và phân tích nguyên nhân riêng.
- **Cảnh báo từ quá ít mẫu:** một vài request lỗi có thể tạo burn rate cao không đại diện. Hãy kết hợp ngưỡng mẫu và cửa sổ thời gian.
- **Đặt chính sách nhưng không có người chịu trách nhiệm:** ngân sách cạn mà không có hành động cụ thể. Hãy xác định chủ dịch vụ, người phê duyệt và runbook.
- **Loại incident khỏi số liệu sau khi xử lý:** làm mất dấu tác động thực tế. Chỉ loại trừ sự kiện nếu quy tắc SLI đã công bố cho phép và có bằng chứng.
- **Dùng error budget để đánh giá cá nhân:** tạo động cơ che giấu lỗi. Hãy dùng dữ liệu để ưu tiên cải thiện hệ thống và quy trình.

## 8. Mẫu ghi nhận tác động incident lên error budget

Có thể dùng mẫu sau để lưu kết quả phân tích. Các giá trị trong dấu ngoặc nhọn cần được thay bằng dữ liệu của dịch vụ:

~~~yaml
slo:
  service: "<service-name>"
  sli: "<định nghĩa sự kiện tốt/xấu>"
  objective: 0.999
  period: "30d"
  eligible_events: "<tổng sự kiện hợp lệ trong kỳ>"
  allowed_bad_fraction: 0.001
  allowed_bad_events: "<ngân sách lỗi tuyệt đối>"

incident:
  id: "<incident-id>"
  start: "<timestamp>"
  end: "<timestamp>"
  affected_flows:
    - "<luồng nghiệp vụ>"
  affected_dependencies:
    - "<dependency>"
  eligible_events_during_incident: "<số sự kiện hợp lệ>"
  bad_events_during_incident: "<số sự kiện xấu>"
  impact_fraction: "<bad events / eligible events>"
  burn_rate: "<impact fraction / allowed bad fraction>"
  budget_consumed_percent: "<bad events / allowed bad events * 100>"

recovery:
  rto_target: "<mục tiêu>"
  rto_observed: "<thực tế>"
  rpo_target: "<mục tiêu>"
  rpo_observed: "<thực tế>"
  data_reconciliation: "<kết quả đối soát>"

actions:
  mitigation: "<biện pháp giảm tác động>"
  root_cause: "<nguyên nhân đã xác minh hoặc trạng thái điều tra>"
  corrective_work: "<việc cần làm, người phụ trách, hạn hoàn thành>"
  release_policy: "<quyết định theo chính sách ngân sách>"
  evidence_links:
    - "<dashboard, log, trace hoặc báo cáo>"
~~~

Báo cáo nên phân biệt dữ liệu đã xác minh với ước tính. Nếu telemetry thiếu trong thời gian incident, hãy ghi rõ khoảng thiếu dữ liệu và phương pháp ước lượng; không trình bày số ước tính như số đo chính xác.

## 9. Checklist trước khi kết luận về ngân sách

Trước khi đóng phân tích một kỳ SLO hoặc incident, hãy kiểm tra:

- [ ] SLI, SLO, cửa sổ đo và mẫu số đã được xác định rõ.
- [ ] Sự kiện tốt/xấu được áp dụng nhất quán trong toàn bộ kỳ.
- [ ] Ngân sách lỗi tuyệt đối được tính từ đúng tổng sự kiện hoặc thời gian.
- [ ] Burn rate được tính trên các cửa sổ phù hợp và có đủ số mẫu.
- [ ] Tác động được phân đoạn theo luồng, vùng hoặc nhóm người dùng khi cần.
- [ ] Lỗi do dependency vẫn được đánh giá theo tác động của dịch vụ tới người dùng.
- [ ] Cảnh báo và chính sách phản ứng đã được kiểm chứng.
- [ ] RTO, RPO và tính nhất quán dữ liệu có bằng chứng riêng.
- [ ] Quyết định phát hành hoặc ưu tiên sửa lỗi có người chịu trách nhiệm và lý do rõ ràng.

Error budget giúp biến mục tiêu độ tin cậy thành một giới hạn vận hành có thể đo và hành động. Khi định nghĩa SLI nhất quán, theo dõi cả ngân sách tích lũy lẫn burn rate, phân tích tác động incident theo sự kiện thực tế và diễn tập cảnh báo trong môi trường kiểm soát, nhóm có thể giải thích rõ sự cố đã ảnh hưởng đến SLO đến đâu và cần thay đổi điều gì để giảm rủi ro tái diễn.
