# Composite monitor và quan hệ giữa các monitor thành phần

Một tỷ lệ lỗi cao trên vài request có thể khác với tỷ lệ lỗi cao trên hàng nghìn request. Một tín hiệu tài nguyên bất thường có thể cần được xem cùng ảnh hưởng của dịch vụ trước khi tạo thông báo khẩn cấp. Khi mỗi điều kiện đã được một monitor xác định rõ, Composite monitor cho phép kết hợp các kết quả đó thành một điều kiện vận hành cụ thể hơn.

Điểm cần hiểu là composite sử dụng **trạng thái của các monitor thành phần**. Nó không tự lấy toàn bộ metric thô, tính lại công thức nghiệp vụ hoặc chứng minh quan hệ nhân quả giữa các thành phần. Thiết kế composite tốt bắt đầu từ ý nghĩa của từng đầu vào, cách ghép nhóm và những tình huống điều kiện kết hợp có thể bỏ sót.

Các dịch vụ, ngưỡng, số liệu và ID trong bài đều là giả định phục vụ học tập. Bài không thực hiện việc tạo monitor hoặc gửi thông báo thật trong tài khoản Datadog.

## 1. Mô hình: các monitor tạo trạng thái, composite kết hợp trạng thái

Giả sử có:

```text
Monitor A: tỷ lệ lỗi checkout vượt ngưỡng.
Monitor B: lưu lượng checkout đủ lớn để áp dụng chính sách tỷ lệ lỗi.
Monitor C: kết hợp A và B.
```

Quan hệ dữ liệu có thể được hình dung như sau:

```mermaid
flowchart LR
    M[Metrics của checkout] --> A[Monitor A: tỷ lệ lỗi]
    M --> B[Monitor B: mức lưu lượng]
    A -->|Trạng thái theo nhóm| C[Composite C: a AND b]
    B -->|Trạng thái theo nhóm| C
    A --> NA[Chính sách thông báo A]
    B --> NB[Chính sách thông báo B]
    C --> NC[Chính sách thông báo C]
```

Trong Datadog, composite có thể dùng tối đa 10 monitor không phải composite; không lồng một composite làm thành phần của composite khác. Biểu thức dùng các toán tử `&&`, `||`, `!` và dấu ngoặc. [Composite Monitor](https://docs.datadoghq.com/monitors/types/composite/)

Cách đọc ví dụ:

```text
C = a && b
```

C chỉ phản ánh điều kiện kết hợp khi trạng thái đầu vào thỏa biểu thức cho nhóm có thể ghép. A và B vẫn là các cấu hình có mục tiêu, cửa sổ, logic thiếu dữ liệu và vòng đời riêng.

Đây không phải quan hệ sở hữu như một đối tượng cha quản lý toàn bộ đối tượng con. Từ góc nhìn vận hành, C phụ thuộc vào ý nghĩa và khả năng hoạt động của A/B. Nếu ai đó sửa ngưỡng A, câu hỏi mà C trả lời cũng có thể thay đổi dù biểu thức `a && b` giữ nguyên.

## 2. Viết hợp đồng của từng đầu vào trước khi kết hợp

Một composite sẽ khó hiểu nếu các thành phần chỉ được mô tả bằng tên mơ hồ như “monitor latency” hoặc “monitor traffic”. Với mỗi đầu vào, cần biết trạng thái đáng cảnh báo thực sự có nghĩa gì.

| Thuộc tính | Cần ghi rõ |
|---|---|
| Câu hỏi | Điều kiện nào được monitor này xác nhận? |
| Nguồn và đơn vị | Metric, logs, check hoặc dữ liệu nào; đơn vị giá trị là gì? |
| Phạm vi | Môi trường, dịch vụ, region và đối tượng nào? |
| Nhóm | Mỗi trạng thái tương ứng tổ hợp tag nào? |
| Thời gian | Cửa sổ, delay, điều kiện mới nhóm và phục hồi ra sao? |
| Trạng thái | Alert, Warn hoặc No Data được tạo theo logic nào? |
| Vai trò thông báo | Đầu vào chỉ hỗ trợ composite hay cần thông báo riêng? |

Ví dụ hợp đồng minh họa:

```text
A — Checkout error rate cao
Phạm vi: checkout-api/prod.
Nhóm: service,region.
Điều kiện chính: tỷ lệ lỗi theo request vượt 5% trong cửa sổ 5 phút.
Chưa cấu hình warning trong ví dụ đơn giản này.
Cần xác minh: tử số, mẫu số và việc đánh dấu request lỗi.

B — Checkout có đủ lưu lượng cho chính sách này
Phạm vi: checkout-api/prod.
Nhóm: service,region, cùng cách nhận diện với A.
Điều kiện chính: tổng request vượt 100 trong cửa sổ 5 phút.
Chưa cấu hình warning trong ví dụ đơn giản này.
Vai trò: điều kiện đủ lưu lượng, không phải một sự cố tự thân.
```

Điểm có vẻ ngược trực giác là B có thể ở Alert khi lưu lượng **đủ lớn**. Đây là cách mã hóa điều kiện đầu vào của composite, không phải khẳng định lưu lượng cao đó đang gây sự cố. Tên và mô tả B cần thể hiện rõ vai trò này để người vận hành không xử lý nhầm.

Tài liệu Datadog có use case kết hợp một monitor tỷ lệ lỗi với một monitor hits vượt ngưỡng. Thiết kế vẫn cần chọn metric, đơn vị và ngưỡng đúng với ứng dụng thực tế. [Composite monitor cho error rates](https://docs.datadoghq.com/monitors/guide/composite_use_cases/#error-rates)

Không sao chép một tên metric minh họa từ tài liệu rồi mặc định nó tồn tại trong tài khoản. APM operation, metric nghiệp vụ hoặc nguồn request của hệ thống bạn có thể khác.

## 3. Hiểu biểu thức logic trong trường hợp đầu vào chỉ có OK và Alert

Trước hết dùng mô hình đơn giản: các monitor có dữ liệu hợp lệ, đã ghép đúng nhóm và chỉ xét OK/Alert. Khi đó có thể lập bảng dự kiến:

| A | B | a && b | a || b | a && !b |
|---|---|---|---|---|
| OK | OK | OK | OK | OK |
| Alert | OK | OK | Alert | Alert |
| OK | Alert | OK | Alert | OK |
| Alert | Alert | Alert | Alert | OK |

Bảng này dùng để kiểm tra ý định trong một tập trạng thái giới hạn. Nó không thay thế quy tắc Warn và No Data của Datadog.

### 3.1. AND: cần cả hai điều kiện

```text
 a && b
```

Ví dụ: tỷ lệ lỗi cao **và** lưu lượng đủ lớn. Phù hợp khi điều kiện thứ hai là một cổng kiểm tra có ý nghĩa. Tuy nhiên, mỗi điều kiện thêm vào AND tạo thêm khả năng chặn cảnh báo nếu điều kiện đó không đúng, thiếu dữ liệu hoặc không ghép được nhóm.

Trước khi dùng, viết một tình huống có sự cố thật nhưng B không thỏa. Nếu tình huống đó cần phát hiện, phải có một tín hiệu hoặc chính sách khác bảo vệ, không chỉ trông chờ vào composite này.

### 3.2. OR: một trong các điều kiện là đủ

```text
 a || b
```

Ví dụ: ít nhất một trong hai dấu hiệu ảnh hưởng cần được đưa vào cùng một phạm vi cảnh báo. Điều này không có nghĩa hai dấu hiệu cùng nguyên nhân hoặc cần một cách xử lý giống hệt.

Nếu A và B cần hành động hoàn toàn khác nhau, gộp chúng có thể làm thông báo khó hiểu. Chọn OR khi người nhận có thể xác định đầu vào nào đang thỏa điều kiện và có bước xử lý phù hợp.

### 3.3. NOT: đảo ý nghĩa trạng thái cần được dùng cẩn thận

```text
 a && !b
```

Một ví dụ học tập là “đã có tín hiệu tạo công việc nhưng chưa có tín hiệu hoàn tất tương ứng”. Tuy nhiên, composite không tự ghép từng transaction hoặc ID nghiệp vụ. Nếu A có sự kiện tạo của đối tượng X còn B có sự kiện hoàn tất của Y, một điều kiện tổng hợp không chứng minh X đã hoàn tất.

Muốn theo dõi một quan hệ như vậy, dữ liệu và nhóm phải biểu diễn đúng đơn vị cần ghép. Chỉ có tên monitor nghe liên quan chưa đủ để biến trạng thái của chúng thành bằng chứng cho từng công việc.

### 3.4. Dùng ngoặc để làm rõ ý định

So sánh:

```text
(a || b) && c

a || (b && c)
```

Ở biểu thức đầu, c là điều kiện cần cho cả hai nhánh a/b. Ở biểu thức sau, a có thể làm biểu thức thỏa mà không cần c trong mô hình OK/Alert.

Ngay cả khi biết quy tắc ưu tiên toán tử, dùng ngoặc giúp người sửa cấu hình sau này đọc đúng ý định. Mỗi nhánh nên có một câu diễn giải bằng ngôn ngữ vận hành.

## 4. Warn và No Data làm mô hình khác Boolean hai giá trị

Datadog xem Alert, Warn và No Data là các trạng thái alert-worthy; OK không alert-worthy. Khi AND cho kết quả alert-worthy, mức kết quả lấy trạng thái ít nghiêm trọng hơn; OR lấy trạng thái nghiêm trọng hơn. Thứ tự là Alert, Warn, No Data, OK. [Quy tắc tính trạng thái composite](https://docs.datadoghq.com/monitors/types/composite/#computing-trigger-conditions)

Hai ví dụ quan trọng:

| A | B | a && b | a || b |
|---|---|---|---|
| Alert | Warn | Warn | Alert |
| Warn | OK | OK | Warn |

Do đó, `a && b` không có nghĩa “cả A lẫn B đều phải ở mức critical”. Nếu một đầu vào có warning, nó có thể tham gia logic theo cách khác thiết kế chỉ gồm OK/Alert ở phần trước.

Trong ví dụ cổng lưu lượng B, một warning được thêm về sau có thể làm thay đổi vùng mà điều kiện kết hợp trở nên đáng cảnh báo. Người sửa B phải biết nó đang được composite sử dụng; không coi warning là một thay đổi chỉ ảnh hưởng thông điệp riêng của B.

### 4.1. Không dùng ! để coi thiếu dữ liệu là khỏe

Theo quy tắc composite, `!No Data` vẫn cho kết quả No Data, không đơn giản trở thành OK hoặc Alert. [NOT và trạng thái No Data](https://docs.datadoghq.com/monitors/types/composite/#computing-trigger-conditions)

Khi điều tra một biểu thức có NOT, cần kiểm tra cả trường hợp B thật sự OK lẫn trường hợp B không có dữ liệu. “Không thấy cảnh báo của B” không chứng minh B đang xác nhận điều kiện ngược lại.

Ngoài trạng thái thành phần, lựa chọn thông báo No Data của composite còn ảnh hưởng kết quả được duy trì. Cần thiết kế tình huống thiếu dữ liệu riêng; đừng ép mọi trạng thái vào một bảng true/false rồi kết luận hệ thống được bảo vệ.
## 5. Ghép nhóm: cùng loại tag chưa chắc có kết quả chung

Khi kết hợp nhiều multi alert monitor, composite xét các nguồn báo cáo chung của chúng. Có cùng tên chiều nhóm nhưng không có giá trị chung vẫn có thể gây `Group Matching Error`; biểu thức hợp lệ chưa bảo đảm composite tạo được kết quả. [Common reporting sources](https://docs.datadoghq.com/monitors/types/composite/#common-reporting-sources)

Xét một ví dụ mới:

```text
Các host có dữ liệu ở A: api-01, api-02, api-03.
Các host có dữ liệu ở B: api-03, api-04.
Nguồn host chung: api-03.
```

Không nên kỳ vọng C đánh giá mọi host nằm trong hợp của hai tập. api-01 có trạng thái ở A nhưng không có đối tác tương ứng ở B trong ví dụ này. Việc OR thay cho AND không tự biến composite thành một phép nối toàn bộ nguồn theo ý muốn.

### 5.1. Tổng trạng thái Alert không đủ để kết hợp đúng đối tượng

Giả sử A và B cùng nhóm theo host:

| Host | A: tỷ lệ lỗi | B: đủ lưu lượng |
|---|---|---|
| api-01 | Alert | OK |
| api-02 | OK | Alert |

Nhìn tổng quan, A đang có nhóm Alert và B cũng có nhóm Alert. Nhưng không có host nào đồng thời thỏa cả hai điều kiện trong bảng. Với ý định `a && b` theo cùng host, không thể lấy trạng thái xấu của api-01 ghép với api-02 để kết luận một host thỏa cả hai.

Khi đọc composite, hỏi “A và B đang đúng cho **cùng đơn vị nào**?” thay vì chỉ hỏi “cả hai monitor có màu đỏ không?”.

### 5.2. Giữ ý nghĩa nhóm nhất quán

Đối với checkout, nếu mục tiêu là tỷ lệ lỗi và đủ lưu lượng của từng region, nên thiết kế hai thành phần cùng phạm vi và cùng đơn vị nhận diện, chẳng hạn `service,region`.

Không ghép tỷ lệ lỗi toàn dịch vụ với lưu lượng riêng một region rồi diễn giải thành “region đó đang lỗi và có đủ lưu lượng” nếu dữ liệu A không xác nhận lỗi ở region. Đó là lỗi về ý nghĩa, ngay cả khi hệ thống cho phép kết hợp trạng thái.

Tài liệu Datadog lưu ý cơ chế ghép có thể xét giá trị tag, không chỉ tên key. Vì vậy, giá trị giống nhau thuộc hai khái niệm khác nhau cũng cần được kiểm tra. [Ghép giá trị nhóm khác tên key](https://docs.datadoghq.com/monitors/types/composite/#common-reporting-sources)

Ví dụ, tên một service tình cờ bằng tên host không chứng minh hai đối tượng đại diện cho cùng đơn vị vận hành. Thiết kế tag nhất quán và kiểm tra nhóm thực tế trong giao diện, không dựa vào sự trùng chuỗi.

### 5.3. Khi số chiều khác nhau

Một monitor theo `host,device` và một monitor theo `host` có thể mô tả quan hệ cần kết hợp ở cấp host. Tuy nhiên, monitor theo `host,url` có thể mang một cấu trúc đối tượng khác. Không thiết kế việc ghép như thể composite là một công cụ SQL có thể tùy ý chọn khóa join.

Trước khi lưu, lập một bảng nhỏ những nhóm dự kiến ghép được và kiểm tra với nhóm đang báo dữ liệu. Nếu mục tiêu cần phép nối hoặc công thức trên dữ liệu gốc, cân nhắc thiết kế monitor nguồn thích hợp thay vì ép một quan hệ chưa rõ vào composite.

Nếu toàn bộ thành phần là simple alert, composite có phạm vi simple; có thành phần multi alert thì phải xem các nhóm tương ứng. [Kiểu cảnh báo của composite](https://docs.datadoghq.com/monitors/types/composite/#number-of-alerts)

Trộn simple và multi alert có thể là một thiết kế có chủ đích, ví dụ một điều kiện chung kết hợp với từng đối tượng. Nhưng cần diễn giải đúng: điều kiện chung không tự trở thành bằng chứng riêng cho từng host, queue hoặc region.

## 6. Quan hệ thời gian: đồng thời về trạng thái không phải cùng dữ liệu

Mỗi monitor thành phần tự đánh giá theo cấu hình của nó. Khi kết hợp trạng thái, cần xem các khoảng dữ liệu đã tạo ra những trạng thái đó.

Giả sử cùng quan sát lúc 14:30 UTC+07:00:

| Thành phần | Window | Evaluation delay | Khoảng dữ liệu minh họa |
|---|---|---|---|
| A | 5 phút | 0 | 14:25–14:30 |
| B | 15 phút | 10 phút | 14:05–14:20 |

A và B cùng ở trạng thái đáng cảnh báo tại 14:30 chưa chứng minh hai hiện tượng đã xuất hiện trên cùng khoảng timestamp. Composite đang sử dụng trạng thái đầu vào, không tự đồng bộ lại dữ liệu thô của hai khoảng trên.

Đây là hệ quả cần đánh giá khi thiết kế, không phải yêu cầu mọi thành phần luôn phải có cùng window. Cửa sổ khác nhau vẫn có thể đúng nếu vai trò của B là xác nhận một điều kiện nền kéo dài. Nhưng mô tả phải nói rõ điều đó.

Những thiết lập cần đối chiếu:

- Window và phép tổng hợp của từng thành phần.
- Evaluation delay và độ trễ nguồn.
- New group delay với các nhóm động.
- Điều kiện Alert, Warn và recovery.
- Missing data, auto-resolve và dữ liệu thưa.

Monitor giữ trạng thái qua nhiều lần đánh giá; một lần không có dữ liệu hoặc bị bỏ qua không nhất thiết tạo ra một trạng thái khỏe mới. [Trạng thái và các lần đánh giá monitor](https://docs.datadoghq.com/monitors/guide/troubleshooting-monitor-alerts/)

Ví dụ, A còn Alert từ một cửa sổ trước trong khi B mới chuyển Alert vì một nguyên nhân khác. Trước khi kết luận “hai dấu hiệu cùng sự cố”, kiểm tra lịch sử và dữ liệu nguồn của cả hai. Biểu thức Boolean không thay thế việc điều tra quan hệ nhân quả.

## 7. Thiết kế No Data như một tình huống vận hành riêng

Một thành phần không có dữ liệu có thể phản ánh mất telemetry, sai phạm vi, nhóm vừa tạo hoặc một metric vốn chỉ phát sinh khi có sự kiện. Cần biết trường hợp nào bình thường và trường hợp nào cần can thiệp.

Đối với composite, lựa chọn No Data không tự sửa cấu hình No Data ở các thành phần. Tài liệu nêu cần cấu hình phù hợp ở cả hai cấp để nhận cảnh báo thiếu dữ liệu; khi kết quả lẽ ra là No Data nhưng composite không notify No Data, nó có thể dùng trạng thái đã biết gần nhất. [No Data của composite](https://docs.datadoghq.com/monitors/guide/create-monitor-dependencies/#computing-trigger-conditions)

Vì vậy, không suy luận:

```text
Không có thông báo No Data của C
→ A và B chắc chắn có dữ liệu
→ Điều kiện không xảy ra.
```

Chuỗi suy luận đó có thể sai ở cả hai bước. Cần xem trạng thái từng thành phần, dữ liệu nguồn và cấu hình thông báo.

Một bảng thiết kế tối thiểu:

| Tình huống | Điều cần xác định |
|---|---|
| A thiếu dữ liệu, B còn dữ liệu | C dự kiến ra sao; có cần báo mất tín hiệu tỷ lệ lỗi riêng không? |
| A có dữ liệu, B thiếu dữ liệu | Cổng lưu lượng có đang chặn hoặc làm kết quả không xác định? |
| Cả hai thiếu dữ liệu | Có đường phát hiện mất thu thập hoặc dịch vụ mất hoàn toàn không? |
| Nhóm chưa từng xuất hiện ở một thành phần | Đây là thiếu độ bao phủ hay thay đổi hợp lệ? |
| Nhóm từng có dữ liệu rồi biến mất | Đã kiểm tra lifecycle và retention nhóm chưa? |

Nếu một nguồn bị thiếu tag, monitor có thể không còn theo dõi được đúng nhóm dự kiến dù dashboard vẫn thấy dữ liệu theo cách khác. Việc sửa composite không thay thế việc sửa nguồn và tag. [Khắc phục No Data và thiếu tag](https://docs.datadoghq.com/monitors/guide/troubleshooting-no-data/)

## 8. Cổng lưu lượng có thể giảm nhiễu và cũng tạo khoảng mù

Quay lại ví dụ A/B ở phần 2, chỉ xét những đầu vào có trạng thái OK/Alert hợp lệ:

| Request trong cửa sổ | Request lỗi | A: lỗi trên 5% | B: hơn 100 request | a && b |
|---:|---:|---|---|---|
| 200 | 20 | Alert | Alert | Alert |
| 2 | 1 | Alert | OK | OK |
| 200 | 2 | OK | Alert | OK |

Trường hợp 1/2 request lỗi có tỷ lệ 50% nhưng chưa qua cổng 100 request. Đây có thể là chủ đích để tránh một tỷ lệ không ổn định tạo thông báo khẩn cấp. Tuy nhiên, cần xem những luồng ít request có thật sự ít quan trọng không.

Trường hợp toàn bộ request biến mất cần được thiết kế riêng. Mẫu số 0 không phải một tỷ lệ lỗi bình thường có thể coi là 0%, và B có thể không còn thỏa điều kiện đủ lưu lượng. Composite tỷ lệ lỗi cao AND đủ lưu lượng không bảo đảm phát hiện dịch vụ hoàn toàn không nhận request.

Một bộ tín hiệu có thể có các vai trò bổ sung:

```text
C: phát hiện tỷ lệ lỗi cao trong điều kiện đủ lưu lượng.
Tín hiệu khác: phát hiện suy giảm hoặc mất lưu lượng khi đáng lẽ phải có.
Tín hiệu khác: phát hiện mất telemetry hoặc phép thử chủ động thất bại.
```

Không cần mọi tín hiệu cùng gửi một mức khẩn cấp. Cần bảo đảm câu hỏi bị composite chặn đã được xem xét, thay vì giả định ít thông báo luôn là kết quả tốt.

Cũng không đồng nhất số mẫu metric với số request nghiệp vụ. Một điểm gauge có thể tóm tắt nhiều request; đếm điểm metric để làm cổng “đủ request” sẽ sai nếu không có quan hệ đã xác minh. Chọn B theo đơn vị thực sự cần bảo vệ.
## 9. Thông báo và downtime là các cấu hình riêng

Kết hợp A/B thành C không đồng nghĩa đã có một chính sách gửi thông báo phù hợp. Cần xác định monitor nào dùng làm tín hiệu kỹ thuật và monitor nào cần trực tiếp liên hệ người xử lý.

Tài liệu giới thiệu composite của Datadog mô tả việc có thể tắt thông báo từ monitor riêng sau khi đã thiết lập composite, nhằm giảm thông báo dư. Đây là một lựa chọn cấu hình có chủ đích, không phải lý do mặc định tắt mọi monitor thành phần. [Thông báo của các monitor thành phần](https://www.datadoghq.com/blog/composite-monitors/)

Một thiết kế minh họa:

| Monitor | Vai trò | Chính sách cần thống nhất |
|---|---|---|
| A: tỷ lệ lỗi | Tạo trạng thái đầu vào, hỗ trợ điều tra | Có cần thông báo riêng ngoài điều kiện C không? |
| B: đủ lưu lượng | Cổng kiểm tra cho C | Thường không nên đặt tên như một sự cố tự thân |
| C: lỗi cao và đủ lưu lượng | Tín hiệu hành động kết hợp | Định tuyến tới nhóm xử lý checkout |
| Tín hiệu mất lưu lượng | Bảo vệ trường hợp C có thể bỏ sót | Xác định giờ hoạt động và ảnh hưởng thực tế |

Không thay đổi người nhận của A/B đang được hệ thống khác sử dụng chỉ vì một composite mới cần giảm nhiễu. Kiểm tra các mục đích hiện có và thống nhất vai trò trước khi triển khai thay đổi vận hành.

### 9.1. Downtime không tự truyền theo quan hệ thành phần

Downtime trên C chỉ mute thông báo của C; downtime trên A không tự mute C. A vẫn có thể đóng góp trạng thái vào điều kiện kết hợp. [Composite và downtime](https://docs.datadoghq.com/monitors/guide/create-monitor-dependencies/#composites-and-downtimes)

Vì vậy, cần mô tả phạm vi bảo trì:

```text
Nếu bảo trì một phụ thuộc ảnh hưởng A/B/C:
- Những monitor hoặc nhóm nào dự kiến phát sinh trạng thái?
- Thông báo nào cần tạm ngưng theo kế hoạch?
- Phạm vi và thời hạn downtime là gì?
- Sau bảo trì, kiểm tra trạng thái và dữ liệu nào để xác nhận?
```

Không suy luận “A đang muted nên a là false”. Mute nói về thông báo; biểu thức composite nói về trạng thái đầu vào. Dùng mute để thay thế một điều kiện logic sẽ tạo mô hình vận hành sai.

### 9.2. Nội dung thông báo cần dẫn về từng đầu vào

Composite có thể tham chiếu giá trị và trạng thái của các monitor thành phần qua biến như `{{a.value}}`, `{{a.status}}`. Các biến này thể hiện ngữ cảnh lúc cảnh báo và phải được kiểm tra với thành phần thực tế. [Composite monitor variables](https://docs.datadoghq.com/monitors/notify/variables/#composite-monitor-variables)

Mẫu nội dung minh họa:

```text
Điều kiện checkout kết hợp đang đáng chú ý.

A — Tỷ lệ lỗi:
Trạng thái {{a.status}}, giá trị {{a.value}}.

B — Điều kiện đủ lưu lượng:
Trạng thái {{b.status}}, giá trị {{b.value}}.

Kiểm tra đúng nhóm dịch vụ/region và cửa sổ của từng thành phần.
Xem tỷ lệ lỗi, số request và tình trạng thu thập trước khi kết luận.
```

Mẫu không chứa người nhận hay liên kết giả. Trong cấu hình thật, thêm liên kết tới A/B, dashboard và runbook khi đã có; ghi đơn vị và ý nghĩa giá trị thay vì để người nhận đoán.

Nếu dùng tag hoặc facet trong thông điệp, xác minh biến có sẵn theo nhóm chung và nguồn thành phần. Không mặc định mọi thuộc tính thô của mọi monitor đều hiện diện trong mọi lần Alert hoặc recovery.

Thông báo khôi phục của C cũng cần nói đúng: **điều kiện kết hợp không còn thỏa**. C có thể về trạng thái không cảnh báo vì B giảm dưới mức đủ lưu lượng trong khi A vẫn lỗi. Điều đó không chứng minh tỷ lệ lỗi đã hồi phục hoặc mọi request đã thành công.

## 10. Tạo cấu hình có thể kiểm tra lại

Trong giao diện Datadog, chọn tạo monitor loại Composite, chọn những monitor thành phần phù hợp rồi viết biểu thức theo nhãn `a`, `b`, `c` mà giao diện gán. Trước khi lưu, đọc lại ánh xạ nhãn tới đúng monitor và kiểm tra cảnh báo ghép nhóm nếu có.

Một bản ghi thiết kế có thể là:

```text
Tên C: Checkout lỗi cao trong điều kiện đủ lưu lượng.
A: tên/ID monitor tỷ lệ lỗi đã xác minh.
B: tên/ID monitor đủ lưu lượng đã xác minh.
Biểu thức: a && b.
Nhóm dự kiến: service,region trong phạm vi production.
Điều kiện thiếu dữ liệu: ghi riêng cho A, B và C.
Ý nghĩa recovery: điều kiện kết hợp không còn thỏa, cần đọc từng đầu vào.
Người phụ trách: nhóm đã nhận trách nhiệm vận hành.
```

Với API, truy vấn composite tham chiếu ID monitor, không dùng tên biến `a` và `b` như trong phần chọn của giao diện. [Composite Query trong Monitors API](https://docs.datadoghq.com/api/latest/monitors/create-a-monitor/)

Đoạn JSON sau chỉ minh họa cấu trúc, với hai ID giả định; không gửi nó vào tài khoản thật:

```json
{
  "name": "Learning composite: checkout error rate and traffic",
  "type": "composite",
  "query": "100001 && 100002",
  "message": "Check both constituent monitors and the matched reporting group."
}
```

ID phải thuộc các monitor đã tồn tại và được xác minh đúng mục đích. Một tên gần giống không bảo đảm đúng phạm vi hoặc đúng môi trường. Việc API chấp nhận cấu trúc cũng chưa chứng minh logic và nhóm đang bảo vệ đúng dịch vụ.

Không cần viết biểu thức dài nhất có thể. Nếu có nhiều nhánh, tạo một bảng diễn giải mỗi nhánh và các trường hợp cần chặn. Một biểu thức mà nhóm vận hành không giải thích được sẽ khó duy trì khi một thành phần đổi ý nghĩa.

## 11. Quản lý thay đổi trong quan hệ tham chiếu

Composite phụ thuộc vào cấu hình thành phần. Những thay đổi sau cần được xem xét cùng tác động tới C:

- Đổi ngưỡng hoặc thêm warning ở A/B.
- Đổi scope hoặc tag nhóm.
- Đổi window, evaluation delay hoặc điều kiện recovery.
- Đổi cách xử lý thiếu dữ liệu.
- Thay nguồn metric hoặc định nghĩa tử số/mẫu số.
- Thay monitor bằng một cấu hình mới có ID khác.

Ví dụ, người sửa B từ “hơn 100 request trong 5 phút” thành “hơn 100 request trong 1 phút” đã đổi cổng áp dụng của C. Biểu thức `a && b` không đổi, nhưng câu hỏi vận hành đã đổi đáng kể.

Vì thế, lưu một danh sách phụ thuộc trong hệ thống quản lý cấu hình hoặc hồ sơ vận hành của tổ chức. Khi thay một thành phần, người thực hiện cần tìm các composite đang tham chiếu nó và thử lại những trường hợp quan trọng. Đây là thực hành quản lý quan hệ, không phải yêu cầu tạo một tầng composite lồng nhau.

Nếu một thành phần bị xóa, không giả định C tiếp tục bảo vệ hệ thống. Datadog Monitor Quality có mục phát hiện composite thiếu constituents; tài liệu nêu các composite tham chiếu thành phần đã xóa không đánh giá hoặc gửi thông báo như bình thường. [Composite thiếu thành phần trong Monitor Quality](https://docs.datadoghq.com/monitors/quality/)

Không dùng việc xóa A/B như một cách ngừng cảnh báo của C. Nếu cần dừng một cấu hình, chọn cách quản lý rõ ràng theo quy trình của tổ chức và xác nhận các phạm vi bảo vệ bị ảnh hưởng.

## 12. Điều tra khi C không có hành vi như dự đoán

Đi từ đầu vào tới biểu thức rồi mới tới thông báo:

### Bước 1: Xác định đúng phiên bản cấu hình

Ghi thời điểm, múi giờ, biểu thức và ánh xạ nhãn tới ID thành phần. Nếu A/B vừa được sửa, phân biệt cấu hình trước và sau thay đổi.

### Bước 2: Kiểm tra từng thành phần ở đúng nhóm

Mở A và B riêng. Ghi Alert, Warn, No Data hoặc OK cho cùng đơn vị cần ghép. Không lấy màu trạng thái tổng của monitor để thay thế trạng thái nhóm.

Nếu một thành phần có giá trị bất thường, xem dữ liệu nguồn và lần đánh giá của chính nó. Composite không sửa lỗi mẫu số, sai đơn vị hay ngưỡng ở thành phần.

### Bước 3: Kiểm tra khả năng ghép nguồn

Liệt kê các nhóm hiện có của A/B, chỉ ra nhóm nào chung. Nếu không có, điều tra tag, scope hoặc nguồn dữ liệu trước khi chỉnh AND thành OR.

Kiểm tra cả tính đúng nghĩa: hai giá trị giống chuỗi có đại diện cùng đối tượng không? Nếu có nhiều chiều, ghi cả tổ hợp thay vì chỉ một tag nổi bật.

### Bước 4: Áp quy tắc trạng thái và No Data

Dùng bảng OK/Alert chỉ khi đầu vào thật sự nằm trong hai trạng thái đó. Có Warn hoặc No Data thì đối chiếu quy tắc composite cùng cài đặt thiếu dữ liệu; tránh ép chúng thành một giá trị false thuận tiện.

### Bước 5: Đối chiếu thời gian và lịch sử

Kiểm tra window, delay, trạng thái trước đó và điều kiện recovery. Hai trạng thái cùng xuất hiện trên màn hình không nhất thiết xuất phát từ cùng cửa sổ nguồn hoặc cùng một sự cố.

### Bước 6: Kiểm tra thông báo riêng

Nếu C đã có trạng thái đúng, xem người nhận, biến message, downtime/mute và chính sách thông báo. Kiểm tra A/B còn gửi thông báo riêng hay không để giải thích những tin trùng.

Các màn hình và đồ thị hỗ trợ có thể khác theo loại monitor; không giả định composite có đầy đủ đồ thị dữ liệu nguồn như một metric monitor. Khi cần xác minh giá trị gốc, kiểm tra từng thành phần và nguồn của nó. [Giới hạn của đồ thị trên trang trạng thái](https://docs.datadoghq.com/monitors/status/graphs/)

## 13. Bài thực hành: một composite, nhiều tình huống cần kiểm chứng

Dùng môi trường học hoặc bảng trạng thái mô phỏng. Không cần làm hỏng production, tắt cảnh báo hiện có hoặc gửi thử vào kênh trực thật.

### 13.1. Chuẩn bị hai thành phần có hợp đồng rõ

Chọn A và B như ví dụ tỷ lệ lỗi/đủ lưu lượng, hoặc một cặp điều kiện khác có ý nghĩa. Ghi nguồn, đơn vị, scope, nhóm, thời gian, trạng thái và chính sách thông báo của từng thành phần.

Nếu chỉ dùng mô phỏng, đánh dấu rõ mọi trạng thái là giả định. Nếu dùng monitor thật của môi trường học, kiểm tra dữ liệu đã có trước khi tạo C; một monitor mới chưa có nhóm chưa đủ để chứng minh ghép hoạt động.

### 13.2. Lập bảng kết quả dự kiến trước khi xem giao diện

Tối thiểu kiểm tra:

| Tình huống | Câu hỏi cần trả lời |
|---|---|
| A OK, B OK | Biểu thức có giữ phạm vi không cảnh báo như ý định? |
| A Alert, B OK | Vì sao C bị chặn hoặc thỏa theo biểu thức? |
| A OK, B Alert | B là cổng kỹ thuật hay một sự cố cần xử lý? |
| A Alert, B Alert cùng nhóm | C có kết quả mong đợi cho đúng nhóm đó không? |
| A Alert, B Warn | Mức kết quả có đúng quy tắc severity không? |
| A No Data hoặc B No Data | C xử lý theo cấu hình nào và ai phát hiện mất tín hiệu? |
| A/B Alert nhưng ở hai nhóm khác nhau | Có nhóm nào thực sự thỏa cả hai điều kiện không? |
| Không có nguồn nhóm chung | Có cảnh báo ghép nhóm hoặc thiếu khả năng đánh giá không? |

Dùng thêm một tình huống mất hoàn toàn lưu lượng nếu B là cổng đủ request. Giải thích tín hiệu nào bảo vệ tình huống này.

### 13.3. Tạo hoặc mô tả C và đối chiếu

Trong môi trường đã thống nhất cho thực hành, chọn đúng A/B, viết biểu thức và kiểm tra nhóm đang có dữ liệu. Đối chiếu trạng thái với bảng dự kiến; ghi nguyên nhân nếu chưa thể kiểm thử một dòng.

Không coi một test message thành công là xác minh logic của composite. Nó không chứng minh A/B có nhóm chung, không thử hết Warn/No Data và không xác nhận dữ liệu thực tế cùng phạm vi.

### 13.4. Kiểm tra phục hồi từng phần

Cho một đầu vào trở lại OK trong mô phỏng hoặc dùng lịch sử đại diện. Nếu C không còn cảnh báo, chỉ ra đầu vào nào đã đổi và điều đó có nghĩa gì với dịch vụ.

Với `a && b`, kiểm tra trường hợp tỷ lệ lỗi còn cao nhưng lưu lượng giảm dưới cổng. Thông báo recovery phải giúp người đọc nhận biết tình huống đó, không khẳng định mọi thứ đã khỏe.

### 13.5. Ghi hồ sơ quyết định

```text
Mục tiêu của composite:
Thành phần và ID đã xác minh:
Ý nghĩa Alert/Warn/No Data của từng đầu vào:
Biểu thức và diễn giải từng nhánh:
Phạm vi và nhóm chung dự kiến:
Window/delay/recovery của từng thành phần:
Tình huống bị chặn có chủ đích:
Khoảng mù và tín hiệu bổ sung:
Chính sách thông báo và downtime ở từng cấp:
Kết quả kiểm thử cùng giới hạn chưa kiểm chứng:
Người phụ trách quan hệ phụ thuộc:
```

Mục tiêu bài học là giải thích được C sử dụng trạng thái nào, cho đối tượng nào, trong bối cảnh thời gian nào và vì sao thông báo được gửi hoặc không gửi. Một composite tốt làm điều kiện hành động rõ hơn, đồng thời giữ các quan hệ thành phần đủ đơn giản để điều tra và duy trì.