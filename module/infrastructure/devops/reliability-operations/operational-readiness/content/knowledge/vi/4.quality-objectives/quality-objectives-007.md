# Liên hệ ngân sách lỗi với quyết định thay đổi và phát hành

Ngân sách lỗi (error budget) giúp nhóm cân bằng tốc độ thay đổi với độ tin cậy mà người dùng cần. Khi dịch vụ đáp ứng SLO tốt và còn nhiều ngân sách, nhóm có thể tiếp tục phát hành trong giới hạn rủi ro đã thống nhất. Khi ngân sách bị tiêu thụ nhanh hoặc đã cạn, nhóm cần giảm các thay đổi không thiết yếu, tập trung khắc phục nguyên nhân suy giảm và chỉ tiếp tục những thay đổi có lý do cùng biện pháp kiểm soát rõ ràng.

Trong Operational Readiness, ngân sách lỗi là một đầu vào cho quyết định phát hành, quản lý thay đổi và ưu tiên công việc độ tin cậy. Nó kết nối dữ liệu SLI/SLO trên production với hành động cụ thể: phát hành bình thường, thu hẹp rollout, tăng giám sát, tạm dừng thay đổi có rủi ro hoặc ưu tiên cải thiện độ tin cậy. Với module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, nhóm cần hiểu cách tính ngân sách, cách đọc tốc độ tiêu thụ và cách đưa ra quyết định dựa trên bằng chứng.

## SLI, SLO và ngân sách lỗi liên hệ với nhau như thế nào?

**Service Level Indicator (SLI)** là chỉ số đo một khía cạnh chất lượng dịch vụ từ góc nhìn người dùng, chẳng hạn tỷ lệ yêu cầu thành công, độ trễ, tính sẵn sàng hoặc khả năng hoàn thành một hành trình nghiệp vụ. SLI phải có định nghĩa rõ ràng về sự kiện tốt, sự kiện xấu, phạm vi đo, nguồn dữ liệu và cách xử lý ngoại lệ.

**Service Level Objective (SLO)** là mục tiêu đặt cho SLI trong một cửa sổ thời gian. Ví dụ: ít nhất 99,9% yêu cầu hợp lệ của một API phải hoàn thành thành công trong cửa sổ 30 ngày. SLO thể hiện mức độ tin cậy mà nhóm cam kết hướng tới trong nội bộ hoặc với bên liên quan.

**Error budget** là lượng lỗi được phép xảy ra trong cửa sổ SLO trước khi dịch vụ không còn đáp ứng mục tiêu. Nếu SLO yêu cầu 99,9% sự kiện tốt, phần còn lại 0,1% là ngân sách lỗi. Ngân sách không phải mục tiêu để cố tình tiêu thụ; nó là giới hạn định lượng giúp nhóm quyết định mức độ thay đổi có thể chấp nhận.

Ví dụ với SLO dựa trên yêu cầu:

| Thành phần | Giá trị minh họa |
|---|---:|
| SLO tỷ lệ yêu cầu thành công | 99,9% trong 30 ngày |
| Tỷ lệ lỗi cho phép | 0,1% |
| Tổng yêu cầu hợp lệ trong cửa sổ | 1.000.000 |
| Số yêu cầu lỗi tối đa theo ngân sách | 1.000 |

Nếu có 1.000.000 yêu cầu hợp lệ trong cửa sổ và 1.000 yêu cầu lỗi, dịch vụ đã sử dụng hết ngân sách của cửa sổ đó. Nếu có 720 yêu cầu lỗi, đã tiêu thụ 72% ngân sách và còn 28%. Số liệu này chỉ có ý nghĩa khi cách xác định yêu cầu hợp lệ và yêu cầu lỗi đã được thống nhất, đồng thời telemetry đo đúng hành trình người dùng.

Với SLO dựa trên thời gian, có thể diễn giải ngân sách thành thời lượng không sẵn sàng cho phép. Ví dụ, SLO availability 99,9% trong 30 ngày có ngân sách downtime xấp xỉ 0,1% của 30 ngày, tức 43,2 phút. Cách tính này chỉ phù hợp khi SLI được định nghĩa theo thời gian. Không nên chuyển một SLO dựa trên tỷ lệ yêu cầu sang số phút downtime nếu mô hình lưu lượng và cách đo không hỗ trợ phép quy đổi đó.

## Xác định ngân sách lỗi đúng cách

### 1. Bắt đầu từ SLI phản ánh trải nghiệm người dùng

Ngân sách chỉ đáng tin khi SLI đo điều người dùng thực sự trải nghiệm. CPU, bộ nhớ, số pod hay trạng thái tiến trình có thể hữu ích cho chẩn đoán, nhưng tự chúng không cho biết yêu cầu nghiệp vụ có hoàn thành hay không. Một dịch vụ có CPU thấp vẫn có thể trả lỗi do cơ sở dữ liệu, xác thực hoặc nhà cung cấp bên ngoài.

Ví dụ, với API đặt hàng, SLI có thể đo tỷ lệ yêu cầu tạo đơn hợp lệ được xác nhận thành công. Nếu chỉ đo HTTP 200 ở gateway mà bỏ qua lỗi nghiệp vụ trong payload, SLI có thể đánh giá quá tốt chất lượng thật. Nếu một hành trình gồm nhiều bước, cần xác định sự kiện tốt ở điểm cuối mà người dùng quan tâm.

### 2. Xác định sự kiện tốt, sự kiện xấu và phạm vi đo

Với SLO dựa trên yêu cầu, có thể biểu diễn:

\[
\text{SLI} = \frac{\text{số sự kiện tốt}}{\text{tổng sự kiện hợp lệ}}\times 100\%
\]

Sự kiện tốt và tổng sự kiện hợp lệ phải được định nghĩa trước. Chẳng hạn, yêu cầu không hợp lệ do người dùng gửi có thể được loại khỏi mẫu số của SLI về độ tin cậy xử lý yêu cầu hợp lệ; tuy nhiên, lỗi xác thực do hệ thống hoặc lỗi nội bộ không được tùy tiện loại bỏ. Với SLO độ trễ, sự kiện tốt có thể là yêu cầu hoàn tất dưới ngưỡng đã chọn, thay vì chỉ đo độ trễ trung bình.

Phạm vi đo nên ghi rõ:

- Dịch vụ, endpoint hoặc hành trình nào được tính.
- Loại lưu lượng và người dùng nào thuộc phạm vi.
- Nguồn telemetry và cách loại bỏ dữ liệu trùng hoặc thiếu.
- Điều kiện xác định sự kiện tốt, xấu và không hợp lệ.
- Cách xử lý lưu lượng thấp, sự kiện tổng hợp và thời gian không có dữ liệu.
- Ngoại lệ được chấp thuận và lý do nghiệp vụ hoặc kỹ thuật của ngoại lệ.

Không loại bỏ một khoảng thời gian chỉ vì nó làm SLO xấu đi. Bảo trì dự kiến, lỗi của nhà cung cấp hoặc sự cố do thay đổi vẫn có thể ảnh hưởng trải nghiệm người dùng. Nếu chính sách SLO có ngoại lệ, ngoại lệ phải được xác định trước, công khai và nhất quán; không bổ sung sau sự cố để làm tăng ngân sách còn lại.

### 3. Chọn cửa sổ SLO và cách tính

Các nhóm thường sử dụng cửa sổ theo lịch, chẳng hạn tháng dương lịch, hoặc cửa sổ trượt, chẳng hạn 30 ngày gần nhất. Cửa sổ theo lịch dễ tổng hợp theo kỳ báo cáo nhưng có thể tạo cảm giác ngân sách được làm mới đột ngột khi sang tháng. Cửa sổ trượt phản ánh tình trạng gần đây liên tục hơn, nhưng cần công cụ đo và báo cáo phù hợp.

Với cửa sổ cố định, ngân sách được tính trong kỳ đã xác định và bắt đầu kỳ mới theo lịch. Với cửa sổ trượt, các sự kiện lỗi dần rời khỏi cửa sổ khi thời gian trôi qua, nên phần ngân sách còn lại có thể phục hồi theo phép tính của kỳ đo. Dù dùng cách nào, nhóm cần nêu rõ cửa sổ trên dashboard và trong chính sách phát hành để mọi người hiểu cùng một con số.

Nếu dịch vụ có nhiều SLO, ví dụ availability, latency và tính chính xác dữ liệu, mỗi SLO có thể có ngân sách riêng. Chính sách thay đổi phải nói rõ cách xử lý khi một SLO cạn ngân sách nhưng các SLO khác vẫn còn. Không cộng hoặc lấy trung bình các ngân sách theo cách khiến một mục tiêu quan trọng bị che khuất bởi mục tiêu khác. Với hành trình quan trọng, có thể quy định rằng vi phạm một SLO trọng yếu là đủ để kích hoạt biện pháp bảo vệ.

### 4. Phân biệt ngân sách còn lại và tốc độ tiêu thụ

Ngân sách còn lại cho biết dịch vụ còn bao nhiêu lỗi được phép trong cửa sổ. Tốc độ tiêu thụ ngân sách (error budget burn rate) cho biết ngân sách đang bị dùng nhanh đến mức nào so với tốc độ có thể dùng nếu muốn đạt SLO trong cả cửa sổ.

Với SLO dựa trên tỷ lệ sự kiện, có thể tính gần đúng:

\[
\text{Tỷ lệ lỗi cho phép}=1-\text{SLO}
\]

\[
\text{Burn rate}=\frac{\text{tỷ lệ lỗi quan sát được}}{\text{tỷ lệ lỗi cho phép}}
\]

Burn rate bằng 1 nghĩa là lỗi đang xảy ra ở tốc độ đúng bằng tỷ lệ ngân sách trung bình cho cả cửa sổ. Burn rate bằng 3 nghĩa là ngân sách đang bị tiêu thụ nhanh gấp ba lần tốc độ đó. Burn rate cao trong một khoảng ngắn có thể báo hiệu sự cố cần xử lý ngay cả khi phần trăm ngân sách còn lại nhìn trên dashboard vẫn lớn.

Ví dụ, với SLO 99,9%, tỷ lệ lỗi cho phép là 0,1%. Nếu tỷ lệ lỗi quan sát trong một cửa sổ ngắn là 0,3%, burn rate xấp xỉ 3. Nếu tốc độ này kéo dài, ngân sách sẽ cạn nhanh hơn kế hoạch. Nhóm nên xem cả burn rate theo nhiều cửa sổ, phần ngân sách còn lại và thời gian còn lại trong kỳ.

## Dùng ngân sách lỗi để điều chỉnh quyết định thay đổi

Ngân sách lỗi giúp nhóm chọn mức độ thay đổi phù hợp với tình trạng độ tin cậy hiện tại. Chính sách nên được thống nhất trước khi có sự cố, có sự tham gia của service owner, SRE/operations, kỹ thuật và các bên chịu trách nhiệm sản phẩm. Nhờ đó, quyết định phát hành không phụ thuộc hoàn toàn vào cảm nhận của người chủ trì tại thời điểm áp lực.

### Trạng thái ngân sách và phản ứng quản lý

| Tình trạng | Dấu hiệu | Hướng quyết định thay đổi |
|---|---|---|
| Còn dư và ổn định | SLI đáp ứng SLO, burn rate bình thường, phần ngân sách còn lại phù hợp với thời gian còn lại | Tiếp tục kế hoạch phát hành đã được duyệt; vẫn áp dụng kiểm thử, canary và rollback như bình thường |
| Tiêu thụ nhanh | Burn rate tăng, một hoặc nhiều cửa sổ cảnh báo kích hoạt, ngân sách dự kiến cạn sớm | Điều tra nguyên nhân, giảm kích thước đợt phát hành, tăng giám sát và xem xét hoãn thay đổi rủi ro cao |
| Gần cạn | Phần lớn ngân sách đã tiêu thụ hoặc tốc độ hiện tại cho thấy sẽ cạn trước cuối kỳ | Ưu tiên sửa lỗi và cải thiện độ tin cậy; giới hạn phát hành tính năng có rủi ro; yêu cầu phê duyệt bổ sung cho thay đổi có tác động lớn |
| Đã cạn hoặc SLO bị vi phạm | Ngân sách bằng hoặc dưới 0 theo chính sách đo, hay SLO trọng yếu đã không đạt | Kích hoạt chính sách bảo vệ: tạm dừng thay đổi không thiết yếu, tập trung khắc phục, đánh giá rủi ro và chỉ cho phép ngoại lệ có thẩm quyền |

Các trạng thái trên cần được ánh xạ thành ngưỡng và hành động cụ thể của tổ chức. Không có một tỷ lệ “gần cạn” phù hợp với mọi dịch vụ. Dịch vụ có tác động cao, khả năng rollback thấp hoặc phụ thuộc khó kiểm soát có thể cần ngưỡng thận trọng hơn.

### Chính sách thay đổi khi ngân sách thấp hoặc cạn

Một chính sách phổ biến là chuyển trọng tâm từ phát triển tính năng sang khôi phục độ tin cậy khi ngân sách cạn. Điều đó không có nghĩa mọi thay đổi đều bị cấm. Các thay đổi cần thiết để xử lý lỗ hổng bảo mật, sửa lỗi gây sự cố, tăng khả năng phục hồi hoặc giảm rủi ro vận hành có thể cần được ưu tiên. Tuy nhiên, chúng vẫn phải qua đánh giá rủi ro, kiểm thử phù hợp, rollout có kiểm soát và phương án quay lui.

Chính sách nên phân loại thay đổi:

- **Thay đổi tính năng hoặc thay đổi có blast radius lớn:** có thể bị hoãn khi ngân sách thấp hoặc cạn, trừ khi có ngoại lệ được phê duyệt.
- **Sửa lỗi trực tiếp gây tiêu thụ ngân sách:** thường được ưu tiên vì có thể phục hồi độ tin cậy; cần chứng minh giải pháp và giám sát sau triển khai.
- **Bản vá bảo mật hoặc thay đổi bắt buộc:** đánh giá rủi ro của việc trì hoãn so với rủi ro triển khai; dùng rollout, kiểm tra và phê duyệt thích hợp.
- **Thay đổi giảm rủi ro vận hành:** ví dụ tăng khả năng dự phòng, sửa cảnh báo hoặc cải thiện khôi phục; có thể được ưu tiên nhưng phải kiểm soát tác động.
- **Thay đổi khẩn cấp để khôi phục dịch vụ:** tuân theo quy trình emergency change, ghi lại người quyết định, kiểm tra tối thiểu khả thi và review sau thay đổi.

Không nên để chính sách ngân sách lỗi ngăn nhóm triển khai bản sửa lỗi đang cần thiết để phục hồi dịch vụ. Đồng thời, không được gắn nhãn “reliability work” cho một tính năng thông thường nhằm né cơ chế kiểm soát. Mục đích và tác động của thay đổi phải được ghi rõ.

## Kết hợp ngân sách lỗi với mức rủi ro của thay đổi

Ngân sách lỗi phản ánh chất lượng dịch vụ trong một cửa sổ đo; nó không thể thay thế đánh giá rủi ro của từng thay đổi. Một dịch vụ còn nhiều ngân sách vẫn có thể gặp thay đổi nguy hiểm nếu migration không thể đảo ngược hoặc phụ thuộc mới chưa được kiểm chứng. Ngược lại, một dịch vụ đã cạn ngân sách có thể cần thay đổi khẩn cấp để khắc phục nguyên nhân đang gây lỗi.

Khi quyết định phát hành, hãy xem xét đồng thời:

1. **Tình trạng SLO:** SLI hiện tại, ngân sách còn lại, burn rate và xu hướng trong các cửa sổ liên quan.
2. **Mức độ ảnh hưởng của thay đổi:** số người dùng, hành trình, dữ liệu, vùng và thành phần có thể bị tác động.
3. **Khả năng phát hiện:** telemetry, cảnh báo, dashboard và tiêu chí xác định canary có đủ nhạy để phát hiện suy giảm không?
4. **Khả năng khôi phục:** rollback, feature flag, failover hoặc phương án khắc phục có khả thi trong thời gian cho phép không?
5. **Bằng chứng trước phát hành:** kiểm thử, review, diễn tập, tương thích dữ liệu và các điều kiện ORR đã đạt chưa?
6. **Giá trị của thay đổi:** thay đổi có sửa nguyên nhân lỗi, đáp ứng yêu cầu bảo mật, giảm rủi ro hoặc tạo giá trị cần thiết không?
7. **Khả năng kiểm soát rollout:** có thể phát hành theo đợt, giới hạn lưu lượng hoặc dừng tự động khi chỉ số xấu đi không?

Một thay đổi rủi ro cao cần bằng chứng mạnh hơn và mức phê duyệt cao hơn, bất kể ngân sách đang ở trạng thái nào. Một thay đổi nhỏ nhưng liên quan đến thành phần có blast radius rộng cũng cần được đánh giá thận trọng.

## Quy trình đưa ngân sách lỗi vào cổng phát hành

```mermaid
flowchart TD
    A[Đề xuất thay đổi] --> B[Kiểm tra SLI, SLO và ngân sách hiện tại]
    B --> C[Đánh giá burn rate và xu hướng]
    C --> D[Đánh giá rủi ro, phạm vi ảnh hưởng và rollback]
    D --> E{Ngân sách và rủi ro có phù hợp chính sách?}
    E -- Có --> F[Phê duyệt rollout theo kế hoạch]
    E -- Không --> G[Hoãn, giảm phạm vi hoặc xin ngoại lệ]
    G --> H{Có thay đổi khẩn cấp hoặc giảm rủi ro?}
    H -- Không --> I[Ưu tiên khắc phục độ tin cậy]
    I --> B
    H -- Có --> J[Phê duyệt emergency/reliability change]
    F --> K[Canary và theo dõi SLI]
    J --> K
    K --> L{Chỉ số và guardrail đạt?}
    L -- Có --> M[Tiếp tục rollout và theo dõi]
    L -- Không --> N[Dừng rollout hoặc rollback]
    N --> O[Điều tra, ghi nhận và cập nhật action register]
    O --> B
```

### Trước khi phát hành

Người đề xuất thay đổi và release manager cần xem dashboard SLO tại thời điểm gần quyết định nhất, xác định cửa sổ đo, phần ngân sách còn lại và burn rate. Dữ liệu phải đủ mới và không bị gián đoạn. Nếu telemetry không có dữ liệu hoặc pipeline SLI đang lỗi, không nên coi trạng thái ngân sách là “khỏe”; cần xử lý khoảng trống quan sát hoặc dùng biện pháp kiểm soát thay thế được phê duyệt.

Tiếp theo, so sánh thay đổi với chính sách đã thống nhất. Nếu ngân sách thấp, xác định thay đổi có thiết yếu hay không, có thể giảm blast radius bằng cách nào và ai có thẩm quyền chấp nhận ngoại lệ. Ghi quyết định cùng bằng chứng vào hồ sơ phát hành hoặc biên bản ORR.

### Trong rollout

Phát hành theo từng đợt nếu kiến trúc cho phép. Theo dõi SLI người dùng cùng các tín hiệu kỹ thuật và đặt guardrail trước khi bắt đầu: tỷ lệ lỗi, độ trễ, mức tiêu thụ ngân sách trong cửa sổ ngắn, lỗi phụ thuộc và các chỉ số nghiệp vụ quan trọng. Ngưỡng dừng cần đủ rõ để người trực hoặc hệ thống tự động hành động mà không phải thương lượng lại khi sự cố xảy ra.

Nếu canary cho thấy suy giảm vượt ngưỡng, dừng mở rộng và thực hiện rollback hoặc giảm thiểu theo kế hoạch. Không tiếp tục rollout chỉ vì ngân sách tổng thể vẫn còn một phần; sự suy giảm mới có thể đang tiêu thụ phần còn lại rất nhanh.

### Sau phát hành

Ghi lại phiên bản, thời điểm, phạm vi rollout, SLI trước và sau thay đổi, các cảnh báo và hành động đã thực hiện. Nếu có suy giảm, điều tra quan hệ thời gian giữa thay đổi và lỗi nhưng không mặc định thay đổi là nguyên nhân duy nhất. Kiểm tra cả lưu lượng, phụ thuộc, thay đổi cấu hình khác và sự cố nền tảng.

Khi phát hiện vấn đề, tạo hành động khắc phục với owner, thời hạn và tiêu chí xác minh. Cập nhật SLO dashboard, runbook hoặc chính sách phát hành nếu phát hiện cách đo hay ngưỡng hiện tại chưa phù hợp. Kết quả này cũng là bằng chứng cho các lượt ORR tiếp theo.

## Tính burn rate và dự báo ngân sách

### Ví dụ tính số lượng lỗi được phép

Giả sử một API có SLO tỷ lệ yêu cầu thành công 99,9% trong 30 ngày. Trong cửa sổ hiện tại có 1.000.000 yêu cầu hợp lệ. Tỷ lệ lỗi cho phép là 0,1%, nên ngân sách tương đương 1.000 yêu cầu lỗi. Nếu đã quan sát 720 yêu cầu lỗi:

\[
\text{Ngân sách đã dùng}=\frac{720}{1000}=72\%
\]

\[
\text{Ngân sách còn lại}=100\%-72\%=28\%
\]

Nếu tỷ lệ lỗi trong một cửa sổ ngắn tăng lên 0,3%, burn rate là 3. Khi burn rate 3 kéo dài, phần ngân sách còn lại có thể cạn nhanh. Ước lượng đơn giản trong điều kiện tốc độ lỗi không đổi là:

\[
\text{Thời gian đến khi cạn} \approx
\frac{\text{tỷ lệ ngân sách còn lại}}{\text{burn rate}}
\times \text{độ dài cửa sổ SLO}
\]

Với 28% ngân sách còn lại, burn rate 3 và cửa sổ 30 ngày, ước lượng khoảng 2,8 ngày nếu tốc độ đó duy trì liên tục. Đây chỉ là phép ngoại suy minh họa; lưu lượng, tỷ lệ lỗi và cửa sổ trượt có thể thay đổi, nên không dùng con số này như dự báo chắc chắn.

### Cảnh báo burn rate nhiều cửa sổ

Một cửa sổ dài giúp nhận biết mức tiêu thụ đáng kể, trong khi cửa sổ ngắn giúp phát hiện sự cố mới. Dùng nhiều cửa sổ kết hợp giúp giảm cảnh báo nhiễu do một đợt lỗi rất ngắn hoặc do dữ liệu ít. Ví dụ, một chính sách có thể yêu cầu burn rate cao trong cửa sổ 1 giờ và đồng thời có dấu hiệu tương ứng trong cửa sổ 5 phút trước khi gửi cảnh báo khẩn.

Ngưỡng cụ thể phụ thuộc độ dài SLO, mức độ quan trọng, lưu lượng và khả năng phản ứng của đội trực. Nhóm cần kiểm thử cảnh báo để bảo đảm nó đến đúng người, có ngữ cảnh và có runbook. Burn rate là tín hiệu ưu tiên điều tra; nó không tự giải thích nguyên nhân hoặc mức độ ảnh hưởng nghiệp vụ.

Với dịch vụ có lưu lượng thấp, tỷ lệ phần trăm có thể biến động mạnh khi chỉ có một vài yêu cầu lỗi. Cần cân nhắc số lượng sự kiện tối thiểu, synthetic monitoring, cửa sổ dài hơn hoặc SLI bổ sung để tránh kết luận sai. Không được bỏ qua lỗi chỉ vì mẫu số nhỏ; cần nêu rõ độ tin cậy của phép đo.

## Ví dụ: quyết định phát hành khi ngân sách đang bị tiêu thụ nhanh

Một dịch vụ API có SLO 99,9% trong 30 ngày. Dashboard cho thấy ngân sách còn lại giảm nhanh trong vài giờ gần đây. Nhóm chuẩn bị phát hành một tính năng mới có thay đổi schema và gọi thêm một dịch vụ bên ngoài.

Trước phát hành, release manager xác nhận burn rate tăng trên cả cửa sổ ngắn và dài, đồng thời có cảnh báo độ trễ ở hành trình quan trọng. Nhóm không tiếp tục rollout tính năng mới theo lịch. SRE và nhóm phát triển điều tra lỗi, phát hiện một phụ thuộc đang phản hồi chậm và retry làm tăng tải lên API. Nhóm ưu tiên sửa giới hạn retry và bổ sung kiểm soát timeout; sau đó kiểm thử hành vi khi phụ thuộc chậm.

Nếu thay đổi sửa lỗi có thể làm giảm burn rate, nhóm đánh giá nó như một reliability change, triển khai trong phạm vi nhỏ và theo dõi guardrail. Khi SLI ổn định và chính sách cho phép, nhóm xem xét lại tính năng mới với kế hoạch canary và rollback rõ ràng. Quyết định, dữ liệu trước/sau và các hành động còn mở được lưu trong hồ sơ phát hành.

Ví dụ này không có nghĩa mọi dịch vụ phải chờ ngân sách trở về một mức cố định trước khi phát hành. Nhóm cần dùng chính sách đã thống nhất, mức rủi ro của thay đổi và bằng chứng thực tế để quyết định.

## Ngoại lệ và chấp nhận rủi ro

Đôi khi cần triển khai thay đổi khi ngân sách đã cạn, ví dụ bản vá bảo mật khẩn cấp, thay đổi cần thiết để khôi phục dịch vụ hoặc biện pháp loại bỏ nguyên nhân đang gây lỗi. Ngoại lệ phải được xem xét theo quy trình thay đổi khẩn cấp hoặc chính sách risk acceptance của tổ chức.

Một bản ghi ngoại lệ nên có:

- SLO liên quan, ngân sách hiện tại, burn rate và thời điểm đo.
- Lý do cần phát hành dù chính sách thông thường không cho phép.
- Rủi ro của việc triển khai và rủi ro của việc trì hoãn.
- Phạm vi thay đổi, blast radius và cách giảm phạm vi.
- Kiểm thử, canary, guardrail, người theo dõi và phương án rollback.
- Người phê duyệt trong đúng thẩm quyền và thời hạn hiệu lực của ngoại lệ.
- Điều kiện dừng, tiêu chí xác minh và kế hoạch review sau thay đổi.

Không dùng ngoại lệ để hợp thức hóa việc tiếp tục phát hành tính năng không thiết yếu khi độ tin cậy đang suy giảm. Nếu cùng một ngoại lệ được lặp lại, cần xem xét lại chính sách, năng lực đội ngũ hoặc nguyên nhân hệ thống thay vì gia hạn tự động.

## Tích hợp ngân sách lỗi vào Operational Readiness Review

Trong ORR, nhóm cần chứng minh SLO có thể đo được và ngân sách lỗi được tính từ dữ liệu đáng tin cậy. Người đánh giá nên kiểm tra:

1. SLI có phản ánh hành trình quan trọng và phân biệt đúng sự kiện tốt, xấu không?
2. SLO có mục tiêu, cửa sổ và phạm vi rõ ràng không? Các ngoại lệ có được xác định trước không?
3. Dashboard thể hiện ngân sách còn lại, mức tiêu thụ và burn rate với thời điểm cập nhật rõ ràng không?
4. Cảnh báo burn rate đã được thử nghiệm, định tuyến đến đúng ca trực và liên kết runbook chưa?
5. Chính sách thay đổi khi ngân sách thấp hoặc cạn đã được service owner và các bên liên quan thống nhất chưa?
6. Quy trình phát hành có thể giới hạn rollout, dừng và rollback dựa trên SLI thực tế không?
7. Có người chịu trách nhiệm phê duyệt ngoại lệ và theo dõi các hành động khắc phục không?

Nếu dịch vụ chưa có SLO đáng tin cậy, chưa đo được ngân sách hoặc không có cách phản ứng khi burn rate tăng, đây là khoảng trống readiness. Nhóm có thể cần hoàn thiện telemetry và chính sách trước khi cho phép phát hành rộng. Một SLO được viết trong tài liệu nhưng không có dữ liệu hoặc người theo dõi chưa phải kiểm soát vận hành.

## Mẫu chính sách ngân sách lỗi

Ví dụ YAML sau minh họa cách ghi chính sách. Đây không phải schema chuẩn bắt buộc; tổ chức cần điều chỉnh theo hệ thống đo SLO và quy trình thay đổi đang sử dụng.

```yaml
service: example-api
slo:
  name: successful_requests
  target: 99.9
  window: 30d
  good_event: "Yêu cầu hợp lệ hoàn tất thành công"
  bad_event: "Yêu cầu hợp lệ thất bại do dịch vụ hoặc phụ thuộc"
  source: "production telemetry"
error_budget_policy:
  healthy:
    change_policy: "Phát hành theo quy trình chuẩn"
  fast_burn:
    change_policy: "Điều tra, giảm blast radius, tăng giám sát"
  exhausted:
    change_policy: "Tạm dừng thay đổi không thiết yếu; ưu tiên reliability work"
  exceptions:
    approver: "authorized-risk-owner"
    required_controls:
      - "Documented rationale"
      - "Canary and monitoring"
      - "Rollback criteria"
      - "Post-change review"
```

Chính sách thật cần chỉ rõ ngưỡng burn rate, mức ngân sách còn lại, cách xử lý nhiều SLO, nhóm thay đổi được miễn hoặc ưu tiên, thẩm quyền phê duyệt và thời hạn review. Các trường trong ví dụ chỉ minh họa nội dung cần có.

## Những sai lầm thường gặp

- **Coi ngân sách lỗi là số downtime chung cho mọi SLO:** SLO dựa trên yêu cầu, độ trễ và tính chính xác dữ liệu có cách tính khác nhau. Hãy giữ đúng mô hình đo của từng SLI.
- **Dùng SLI hạ tầng thay cho trải nghiệm người dùng:** máy chủ khỏe không có nghĩa hành trình nghiệp vụ thành công. Đo kết quả người dùng và dùng chỉ số hạ tầng để chẩn đoán.
- **Thay đổi định nghĩa sự kiện sau khi đã có lỗi:** việc này làm mất khả năng so sánh và có thể che giấu mức tiêu thụ thật. Quản lý thay đổi định nghĩa SLI như một thay đổi có review và lịch sử.
- **Chỉ nhìn phần ngân sách còn lại:** burn rate cao có thể làm cạn ngân sách trước khi kỳ kết thúc. Theo dõi cả ngân sách và tốc độ tiêu thụ theo nhiều cửa sổ.
- **Đóng băng mọi thay đổi khi ngân sách cạn:** có thể trì hoãn bản vá hoặc sửa lỗi cần thiết để phục hồi. Phân loại thay đổi và áp dụng kiểm soát phù hợp.
- **Cho rằng mọi lỗi đều do release gần nhất:** ngân sách phản ánh độ tin cậy người dùng trải nghiệm, không tự quy trách nhiệm nguyên nhân. Điều tra dựa trên bằng chứng.
- **Không có chính sách được thống nhất trước:** quyết định phát hành dễ thay đổi theo áp lực lịch trình. Thống nhất ngưỡng, vai trò và ngoại lệ trước khi xảy ra sự cố.
- **Không xác minh cảnh báo và rollback:** có dashboard hoặc tài liệu không chứng minh người trực có thể hành động. Thực hiện thử nghiệm và diễn tập.
- **Dùng ngoại lệ không thời hạn:** chấp nhận rủi ro phải có người phê duyệt, phạm vi, biện pháp giảm thiểu và thời điểm xem xét lại.

Ngân sách lỗi biến mục tiêu SLO thành tín hiệu quản lý thay đổi có thể hành động. Khi được tính từ SLI đáng tin cậy, theo dõi cả mức còn lại lẫn burn rate, và liên kết với chính sách phát hành, nó giúp nhóm bảo vệ trải nghiệm người dùng trong khi vẫn duy trì khả năng cải tiến dịch vụ. Quyết định cuối cùng cần có bằng chứng, người chịu trách nhiệm, điều kiện dừng và kế hoạch xác minh sau thay đổi.
