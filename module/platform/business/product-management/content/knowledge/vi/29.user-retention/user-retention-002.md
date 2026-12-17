# Phân biệt churn khách hàng, churn doanh thu và giảm mức sử dụng

> **Trọng tâm bài học:** Tách mất khách hàng, mất doanh thu từ khách hàng cũ và giảm hành vi tạo giá trị thành ba phép đo riêng để chẩn đoán đúng vấn đề giữ chân. **Nguyên tắc cốt lõi:** Cố định cohort, công thức và cửa sổ trước khi so sánh; một tín hiệu xấu chỉ mở ra giả thuyết cần kiểm chứng, không tự chứng minh nguyên nhân hay giải pháp.

## Mục tiêu học tập

- Phân loại một thay đổi thực tế thành churn khách hàng, contraction, expansion hoặc giảm sử dụng, kể cả khi các hiện tượng giao nhau.
- Tính churn khách hàng, churn doanh thu gộp/ròng, GRR và NRR từ cầu nối MRR của cohort cố định.
- Phân biệt tỷ lệ có hoạt động trong cohort với tỷ lệ giữ chân của chính tập đã hoạt động ở cửa sổ trước.
- Thiết kế hợp đồng chỉ số và quy tắc xử lý hủy trước hạn, mẫu số bằng 0, sự kiện thiếu hoặc tái kích hoạt.
- Đề xuất bước kiểm chứng nguyên nhân dựa trên tổ hợp chỉ số thay vì vội giảm giá hay thay đổi lộ trình.

Một sản phẩm có thể giữ được gần như toàn bộ khách hàng nhưng vẫn mất doanh thu vì khách hàng hạ gói. Một sản phẩm khác vẫn tăng doanh thu nhờ tăng giá, trong khi người dùng ngày càng ít nhận được giá trị. Ngược lại, khách hàng có thể dùng ít thao tác hơn vì sản phẩm đã tự động hóa tốt hơn, chứ không phải vì sắp rời đi.

Vì vậy, câu hỏi “người dùng có ở lại không?” cần được tách thành ba câu hỏi:

- **Quan hệ khách hàng:** có bao nhiêu khách hàng thực sự rời đi?
- **Giá trị thương mại:** doanh thu từ tập khách hàng cũ được giữ lại bao nhiêu?
- **Giá trị sử dụng:** khách hàng còn thực hiện hành vi tạo ra kết quả mong muốn không?

Bài học này giúp người làm quản lý sản phẩm định nghĩa và đọc ba nhóm tín hiệu đó, tránh dùng một chỉ số để trả lời thay cho chỉ số khác, rồi lựa chọn giả thuyết và hành động phù hợp.

## 1. Ba hiện tượng khác nhau, có thể xuất hiện cùng nhau

| Hiện tượng | Đơn vị quan sát chính | Ví dụ | Điều chưa thể kết luận ngay |
|---|---|---|---|
| Churn khách hàng | Khách hàng, tài khoản trả phí hoặc tổ chức | Một công ty chấm dứt toàn bộ thuê bao | Mức tổn thất doanh thu lớn hay nhỏ |
| Churn doanh thu | Doanh thu định kỳ của tập khách hàng đầu kỳ | Công ty vẫn trả phí nhưng giảm từ 100 xuống 40 chỗ ngồi | Khách hàng đã rời sản phẩm hoàn toàn |
| Giảm mức sử dụng | Hành vi có ý nghĩa, người dùng hoạt động, khối lượng công việc | Số dự án hoàn thành mỗi tuần giảm từ 20 xuống 8 | Người dùng không hài lòng hoặc chắc chắn sẽ hủy |

Trong bài, **khách hàng** là đơn vị có quan hệ thương mại được thống nhất để đo. Với sản phẩm B2B, đó thường là một tổ chức chứ không phải từng nhân viên. Với sản phẩm B2C trả phí, đó có thể là một tài khoản thuê bao.

Một tổ chức có 100 nhân viên nhưng ngừng 20 chỗ ngồi chưa nhất thiết tạo ra 20 khách hàng churn. Nếu đơn vị đo là tổ chức và tổ chức đó còn trả phí, đây có thể là giảm doanh thu hoặc giảm mức sử dụng, không phải churn khách hàng.

Ví dụ triển khai ở cấp khách hàng: Stripe chỉ tính một subscriber rời đi khi người đó không còn thuê bao hoạt động nào, thay vì đếm từng thuê bao đã hủy. Xem [Stripe — Subscriber metrics](https://support.stripe.com/questions/subscriber-metrics?locale=en-GB).

Sản phẩm miễn phí không có doanh thu thuê bao vẫn đo được việc người dùng ngừng hoạt động. Tuy nhiên, cần gọi rõ đó là **ngừng hoạt động theo quy tắc hành vi**, không đồng nhất với việc một khách hàng trả phí chấm dứt hợp đồng.

> Trước khi tính tỷ lệ, hãy chốt: đang đo ai, trong kỳ nào, sự kiện nào được coi là rời đi và tập nào nằm trong mẫu số.

Sơ đồ dưới đây là luồng đọc báo cáo, không phải chuỗi nhân quả từ giảm sử dụng đến churn. Ba nhánh phép đo dùng cùng định danh tổ chức nhưng có thể cho kết quả khác nhau.

```mermaid
flowchart TD
    A["Chốt đơn vị, cohort đầu kỳ và cửa sổ"] --> B["Kiểm tra định danh, hóa đơn và sự kiện"]
    B --> C{"Dữ liệu đủ và đối soát được?"}
    C -->|Không| D["Gắn trạng thái thiếu dữ liệu và sửa phép đo"]
    D --> B
    C -->|Có| E["Đếm tổ chức mất toàn bộ quyền trả phí"]
    C -->|Có| F["Tách MRR mất, giảm và mở rộng của cohort"]
    C -->|Có| G["So sánh hành vi giá trị theo nhịp dùng"]
    E --> H["Đọc tổ hợp chỉ số theo phân đoạn đầu kỳ"]
    F --> H
    G --> H
    H --> I["Lập giả thuyết về nguyên nhân"]
    I --> J["Kiểm chứng rồi thử can thiệp có chỉ số bảo vệ"]
```

## 2. Churn khách hàng: mất quan hệ khách hàng

### 2.1. Định nghĩa và công thức

Churn khách hàng, còn gọi là customer churn hoặc logo churn trong bối cảnh B2B, là tỷ lệ khách hàng thuộc tập đầu kỳ không còn là khách hàng theo định nghĩa tại cuối kỳ.

```text
Tỷ lệ churn khách hàng
= Số khách hàng đầu kỳ đã rời đi tại cuối kỳ
  / Số khách hàng ở đầu kỳ

Tỷ lệ giữ chân khách hàng
= Số khách hàng đầu kỳ còn được giữ lại tại cuối kỳ
  / Số khách hàng ở đầu kỳ
```

Khi cùng dùng một cohort đầu kỳ, cùng đơn vị đo và hai trạng thái “được giữ lại/rời đi” bao phủ toàn bộ cohort:

```text
Tỷ lệ giữ chân khách hàng = 1 - Tỷ lệ churn khách hàng
```

**Cohort đầu kỳ** là tập khách hàng cố định có mặt ở thời điểm bắt đầu. Khách hàng mới phát sinh trong kỳ không được đưa vào mẫu số hay tử số giữ chân của cohort này.

Ví dụ: đầu tháng có 100 khách hàng trả phí, 8 khách hàng trong số đó không còn thuê bao tại cuối tháng. Tỷ lệ churn là 8/100 = 8%, dù trong tháng có thêm 20 khách hàng mới.

Nếu lấy 8 chia cho 112 khách hàng cuối tháng, tỷ lệ sẽ thấp hơn nhưng không còn trả lời đúng câu hỏi “bao nhiêu phần trăm tập đầu tháng đã rời đi?”.

### 2.2. Chọn thời điểm rời đi có ý nghĩa

Với thuê bao, cần phân biệt ít nhất ba mốc:

1. Khách hàng bấm yêu cầu hủy gia hạn.
2. Quyền sử dụng trả phí thực sự kết thúc.
3. Tài khoản bị xóa hoặc dữ liệu bị xóa theo quy định.

Ba mốc này có thể cách nhau nhiều ngày hoặc nhiều tháng. Một khách hàng hủy gia hạn nhưng vẫn còn quyền sử dụng đến hết năm không nhất thiết đã churn theo chỉ số thuê bao có hiệu lực.

Một quy ước hợp lý có thể là:

> Khách hàng churn khi toàn bộ quyền sử dụng trả phí của tổ chức kết thúc và tổ chức không còn thuê bao trả phí có hiệu lực, sau khi áp dụng quy tắc xử lý thanh toán trễ đã thống nhất.

Đây là ví dụ về quy ước, không phải định nghĩa áp dụng cho mọi sản phẩm. Nhóm phải ghi rõ cách xử lý giai đoạn gia hạn thanh toán, tạm dừng thuê bao, gói miễn phí sau khi hủy và khách hàng quay lại.

Để vận hành tốt, có thể theo dõi thêm **ý định hủy** và **thất bại thanh toán**, nhưng không cộng tất cả thành churn đã xảy ra.

### 2.3. Giới hạn của churn khách hàng

Chỉ số này coi mỗi khách hàng là một đơn vị ngang nhau. Mất một khách hàng trả 1 triệu đồng/tháng và mất một khách hàng trả 50 triệu đồng/tháng đều tăng số khách hàng rời đi thêm một.

Điều đó hữu ích khi cần hiểu độ rộng của vấn đề, nhưng không thể thay thế phân tích tác động doanh thu. Nó cũng không chỉ ra khách hàng rời vì thiếu giá trị, ngừng kinh doanh, thay đổi ngân sách hay lỗi thu tiền.

## 3. Churn doanh thu: mất bao nhiêu giá trị từ khách hàng cũ

### 3.1. Chốt loại doanh thu trước khi tính

Trong phần này, dùng **MRR**, tức doanh thu thuê bao định kỳ được quy đổi về một tháng. MRR là thước đo vận hành, không tự động đồng nghĩa với doanh thu ghi nhận kế toán hoặc tiền thực thu trong tháng.

Ví dụ giả định: một hợp đồng thuê bao 120 triệu đồng cho 12 tháng tương đương 10 triệu đồng MRR nếu phân bổ đều và không có thành phần khác. Không đưa toàn bộ 120 triệu vào MRR của tháng thu tiền rồi ghi nhận mất 120 triệu ở tháng tiếp theo.

Để so sánh nhất quán, cần thống nhất cách xử lý thuế, phí triển khai một lần, giảm giá, hoàn tiền, tỷ giá và phần doanh thu không định kỳ. Với mô hình tính tiền theo mức dùng, nên tách rõ biến động doanh thu do sử dụng khỏi thay đổi cam kết thuê bao.

### 3.2. Bốn thành phần của cầu nối doanh thu

Với cohort khách hàng đầu kỳ, đặt:

- **R₀:** MRR của toàn bộ cohort tại đầu kỳ.
- **L:** MRR đầu kỳ bị mất hoàn toàn do khách hàng churn.
- **D:** phần MRR giảm ở các khách hàng vẫn còn trả phí, gọi là contraction hoặc giảm doanh thu.
- **E:** phần MRR tăng ở các khách hàng được giữ lại, gọi là expansion hoặc mở rộng doanh thu.

Khi phân loại theo trạng thái đầu kỳ và cuối kỳ, ta có:

```text
MRR cuối kỳ từ cohort đầu kỳ = R₀ - L - D + E
```

Để không đếm trùng:

- Khách hàng có MRR đầu kỳ dương và MRR cuối kỳ bằng 0 được xếp vào churn; toàn bộ MRR đầu kỳ của họ thuộc L.
- Khách hàng vẫn có MRR cuối kỳ dương nhưng thấp hơn đầu kỳ đóng góp phần chênh lệch vào D.
- Khách hàng có MRR cuối kỳ cao hơn đầu kỳ đóng góp phần chênh lệch vào E.
- Khách hàng mới ngoài cohort đầu kỳ không thuộc E.

Một khách hàng có thể đổi gói nhiều lần trong kỳ. Nếu báo cáo dùng phương pháp so sánh hai thời điểm, chỉ lấy chênh lệch đầu-cuối theo quy tắc trên. Nếu cần phân tích mọi lần nâng/hạ gói, phải có báo cáo luồng sự kiện riêng; không trộn tổng các sự kiện với công thức so sánh hai thời điểm.

### 3.3. Gross revenue churn và GRR

**Gross revenue churn** đo phần doanh thu mất đi trước khi bù bằng mở rộng:

```text
Tỷ lệ churn doanh thu gộp = (L + D) / R₀

GRR, tỷ lệ giữ chân doanh thu gộp
= (R₀ - L - D) / R₀
= 1 - Tỷ lệ churn doanh thu gộp
```

GRR trả lời: **nếu không tính phần khách hàng cũ chi thêm, doanh nghiệp giữ được bao nhiêu doanh thu đầu kỳ?**

Cách tách contraction và churn khỏi expansion phù hợp với mô tả chỉ số trong [ChartMogul — Gross MRR Retention](https://help.chartmogul.com/article/142-chart-gross-mrr-retention).

Với MRR không âm và cách phân loại đầu-cuối ở trên, GRR nằm từ 0% đến 100%. Nó không được làm đẹp nhờ nâng gói hoặc tăng giá ở khách hàng khác.

Một số báo cáo dùng “revenue churn” chỉ cho L/R₀, không bao gồm D. Vì cách đặt tên có thể khác nhau giữa các đội, tên chỉ số phải đi kèm công thức. Trong bài này, cụm “churn doanh thu gộp” luôn bao gồm cả mất toàn bộ và giảm doanh thu.

### 3.4. Net revenue churn và NRR

**Net revenue churn** cho phép phần mở rộng ở khách hàng cũ bù lại doanh thu mất:

```text
Tỷ lệ churn doanh thu ròng = (L + D - E) / R₀

NRR, tỷ lệ giữ chân doanh thu ròng
= (R₀ - L - D + E) / R₀
= 1 - Tỷ lệ churn doanh thu ròng
```

NRR trả lời: **tập khách hàng đầu kỳ tạo ra bao nhiêu doanh thu cuối kỳ so với chính họ ở đầu kỳ?**

- NRR dưới 100%: cohort khách hàng cũ co lại về doanh thu.
- NRR bằng 100%: mở rộng bù vừa đủ phần mất và giảm.
- NRR trên 100%: cohort khách hàng cũ tạo ra nhiều doanh thu hơn trước.

Ví dụ: R₀ = 100 triệu, L + D = 8 triệu, E = 15 triệu. NRR = 107%, còn churn doanh thu ròng = -7%.

**Churn doanh thu ròng âm không có nghĩa là không có khách hàng rời đi.** Nó chỉ nói phần mở rộng đã lớn hơn tổng tổn thất doanh thu. Một vài khách hàng lớn mở rộng mạnh có thể che việc nhiều khách hàng nhỏ rời đi.

NRR cũng không chứng minh mức sử dụng tăng: tăng giá có thể nâng NRR ngay cả khi sản lượng sử dụng không đổi. Khi ra quyết định sản phẩm, nên tách tác động giá, số lượng chỗ ngồi, mức dùng và thay đổi cơ cấu gói.

### 3.5. Không đưa doanh thu khách hàng mới vào NRR

Doanh thu khách hàng mới trả lời câu hỏi về thu hút và chuyển đổi, không phải giữ chân cohort cũ.

```text
Tổng MRR cuối kỳ
= MRR cuối kỳ từ cohort đầu kỳ
  + MRR cuối kỳ từ khách hàng nằm ngoài cohort đầu kỳ
```

Nếu có khách hàng từng trả phí trong quá khứ nhưng không thuộc cohort trả phí đầu kỳ rồi quay lại, cần tách nhóm tái kích hoạt theo quy ước báo cáo. Không âm thầm coi họ là expansion của cohort đầu kỳ.

Khi đối chiếu công cụ, kiểm tra cài đặt thay vì mặc định cùng tên là cùng công thức: [ChartMogul — Net MRR Retention](https://help.chartmogul.com/article/143-chart-net-mrr-retention) có thành phần reactivation và tùy chọn loại thành phần này. Bài này dùng so sánh hai thời điểm của cohort trả phí đầu kỳ; người quay lại từ ngoài cohort không được thêm vào tử số của cohort đó.

## 4. Giảm mức sử dụng: tín hiệu hành vi, chưa phải kết luận churn

### 4.1. Đo hành vi gắn với giá trị

Giảm mức sử dụng là sự suy giảm của một hoặc nhiều hành vi được xác định rõ trong khoảng thời gian so sánh. Có thể theo dõi theo ba lớp:

| Lớp hành vi | Câu hỏi | Ví dụ với công cụ quản lý công việc |
|---|---|---|
| Độ phủ | Bao nhiêu người hoặc tài khoản còn nhận giá trị? | Số tổ chức có ít nhất một dự án hoàn thành |
| Tần suất | Họ quay lại nhận giá trị thường xuyên thế nào? | Số tuần có hoạt động có ý nghĩa trong bốn tuần |
| Cường độ hoặc kết quả | Mỗi đơn vị còn hoạt động tạo ra bao nhiêu giá trị? | Số dự án hoàn thành trên một tổ chức hoạt động |

Số lần đăng nhập hoặc số lần mở ứng dụng có thể hữu ích để chẩn đoán, nhưng không phải lúc nào cũng là hành vi giá trị. Với phần mềm kế toán, một kỳ đối soát hoàn tất có thể quan trọng hơn nhiều lần mở màn hình.

Trong phân tích hành vi, cần khai báo sự kiện bắt đầu và sự kiện quay lại cùng tập người được đo; đó cũng là các thành phần của [Amplitude — Build a retention analysis](https://www.amplitude.com/docs/analytics/charts/retention-analysis/retention-analysis-build). Chọn sự kiện phản ánh giá trị là quyết định thiết kế phép đo của nhóm, không phải điều công cụ tự bảo đảm.

Một sản phẩm tự động hóa tốt có thể làm giảm số thao tác thủ công nhưng tăng số tác vụ hoàn thành thành công. Nếu chỉ nhìn số lượt nhấp, đội sản phẩm có thể đánh giá sai một cải tiến có ích là vấn đề giữ chân.

### 4.2. Viết quy tắc đo đủ cụ thể

Thay vì “khách hàng dùng ít đi”, hãy viết một quy tắc có thể tái tạo:

> Với tổ chức đã hoàn tất kích hoạt, so sánh số dự án hoàn thành thành công trong 28 ngày gần nhất với 28 ngày liền trước. Đánh dấu để kiểm tra nếu mức giảm vượt ngưỡng đã chọn, sau khi xét số ngày làm việc và thay đổi quy mô nhóm.

Ngưỡng cảnh báo phải được chọn dựa trên phân bố dữ liệu và nhịp dùng của sản phẩm. Không có một mức giảm cố định phù hợp cho mọi sản phẩm. Một tổ chức giảm từ hai dự án xuống một dự án có cùng tỷ lệ giảm 50% với tổ chức giảm từ 200 xuống 100, nhưng độ ổn định thống kê và tác động có thể rất khác nhau.

Nên ghi đồng thời:

- Chênh lệch tuyệt đối và chênh lệch phần trăm.
- Mức dùng gốc trước khi giảm.
- Số người hoặc chỗ ngồi có thể sử dụng.
- Tuổi khách hàng và giai đoạn kích hoạt.
- Cửa sổ quan sát, số ngày đủ dữ liệu và trạng thái thu thập sự kiện.

### 4.3. Bốn cách đọc một tín hiệu giảm

**Giảm vì mất giá trị:** người dùng không hoàn thành công việc, gặp lỗi, thiếu tính năng cần thiết hoặc chuyển sang giải pháp khác. Đây là giả thuyết cần kiểm chứng, không phải kết luận từ biểu đồ.

**Giảm vì nhịp nhu cầu:** công cụ khai thuế, lập kế hoạch quý hay tổ chức sự kiện có thể chỉ cần dùng theo đợt. So sánh hai tuần bất kỳ có thể tạo cảnh báo giả.

**Giảm vì hiệu quả tăng:** ít thao tác hơn nhưng kết quả tốt hơn nhờ tự động hóa, nhập dữ liệu hàng loạt hoặc tích hợp.

**Giảm vì sai số đo:** thay đổi tên sự kiện, thiếu dữ liệu từ một phiên bản ứng dụng, thay đổi nhận dạng tài khoản hoặc dữ liệu về chậm.

Mỗi cách đọc dẫn tới một hành động khác nhau. Không nên gửi ưu đãi giữ chân chỉ vì số lượt mở ứng dụng giảm mà chưa biết nguyên nhân.

### 4.4. Giảm sử dụng có thể là chỉ báo sớm

Trong nhiều mô hình thuê bao, hành vi có thể thay đổi trước khi hợp đồng kết thúc. Tuy nhiên, để coi một tín hiệu sử dụng là chỉ báo sớm có ích, đội sản phẩm cần kiểm tra trên dữ liệu quá khứ:

- Tín hiệu xuất hiện trước churn bao lâu?
- Bao nhiêu trường hợp được cảnh báo thực sự rời đi sau đó?
- Bao nhiêu khách hàng rời đi mà không có cảnh báo?
- Tín hiệu có còn hữu ích khi tách theo tuổi khách hàng, quy mô và nhịp sử dụng không?

Chỉ dùng dữ liệu có sẵn trước thời điểm dự báo. Ví dụ, không đưa trạng thái “đã hết hợp đồng” vào mô hình rồi tuyên bố mô hình dự báo được churn trước khi xảy ra.

Ngay cả một tín hiệu dự báo tốt cũng chưa chứng minh can thiệp vào tín hiệu đó sẽ làm tăng giữ chân. Việc tăng số lần đăng nhập bằng thông báo không đồng nghĩa với tăng giá trị khách hàng nhận được.

## 5. Sản phẩm mẫu: báo cáo giữ chân khi doanh thu tăng nhưng cohort cũ suy giảm

### 5.1. Dữ kiện giả định

Một sản phẩm quản lý công việc B2B theo dõi trong một tháng. Đơn vị khách hàng là tổ chức; tiền tệ là triệu đồng MRR. Không có tái kích hoạt, thay đổi tỷ giá hoặc thay đổi cách ghi nhận trong ví dụ.

| Khoản mục | Số khách hàng | Ảnh hưởng MRR |
|---|---:|---:|
| Cohort trả phí đầu tháng | 100 | MRR đầu kỳ: 100 |
| Khách hàng đầu kỳ mất toàn bộ thuê bao | 8 | Mất 12 |
| Khách hàng còn trả phí nhưng giảm gói | 10 | Giảm 5 |
| Khách hàng cũ mở rộng gói | 12 | Tăng 9 |
| Khách hàng cũ không thay đổi MRR | 70 | Không thay đổi |
| Khách hàng mới ngoài cohort đầu kỳ | 20 | Thêm 15 |

Bốn nhóm khách hàng cũ sau dòng đầu là các nhóm không giao nhau: 8 + 10 + 12 + 70 = 100.

### 5.2. Tính các chỉ số quan hệ và doanh thu

```text
Khách hàng cũ còn lại = 100 - 8 = 92
Tổng khách hàng cuối kỳ = 92 + 20 = 112

Churn khách hàng = 8 / 100 = 8%
Giữ chân khách hàng = 92 / 100 = 92%

MRR cuối kỳ từ khách hàng cũ = 100 - 12 - 5 + 9 = 92
Churn doanh thu gộp = (12 + 5) / 100 = 17%
GRR = (100 - 12 - 5) / 100 = 83%

Churn doanh thu ròng = (12 + 5 - 9) / 100 = 8%
NRR = 92 / 100 = 92%

Tổng MRR cuối kỳ = 92 + 15 = 107
Tăng trưởng tổng MRR = (107 - 100) / 100 = 7%
```

Kết luận đúng không phải “giữ chân tốt vì doanh thu tăng 7%”. Tăng trưởng tổng có đóng góp từ khách hàng mới. Cohort cũ mất ròng 8% MRR và mất gộp 17% trước khi tính mở rộng.

Tỷ lệ churn khách hàng và churn doanh thu ròng cùng bằng 8% ở ví dụ này chỉ là trùng hợp về số học. Chúng có tử số khác nhau và không thể thay thế nhau.

### 5.3. Thêm lớp hành vi

Tiếp tục quan sát **đúng 100 tổ chức đầu kỳ**, không gộp 20 tổ chức mới:

- Trong cửa sổ 28 ngày trước thời điểm bắt đầu, cả 100 tổ chức đều có ít nhất một dự án hoàn thành thành công; tổng cộng hoàn thành 10.000 dự án.
- Trong cửa sổ 28 ngày kết thúc tại cuối kỳ, có 82 tổ chức đạt hành vi này; tổng cộng hoàn thành 7.400 dự án.
- Giả định thêm: cả 8 tổ chức đã churn đều không có hành vi này trong cửa sổ cuối; do đó trong 92 tổ chức còn trả phí có 10 tổ chức không hoàn thành dự án nào.

Từ đó:

```text
Giữ chân hoạt động của cohort = 82 / 100 = 82%
Mức giảm tổng dự án hoàn thành = (10.000 - 7.400) / 10.000 = 26%

Tỷ lệ có hoạt động trong nhóm còn trả phí = 82 / 92 ≈ 89,1%
```

Tỷ lệ 82% và 89,1% không mâu thuẫn. Một tỷ lệ dùng toàn bộ cohort đầu kỳ, tỷ lệ kia chỉ dùng nhóm còn trả phí ở cuối kỳ. Chúng trả lời hai câu hỏi khác nhau.

Các con số chưa cho biết vì sao hoạt động giảm. Cần kiểm tra xem 10 khách hàng còn trả phí nhưng không có hành vi giá trị có đang gặp trở ngại, nghỉ theo mùa vụ, thay đổi cách làm việc hay sử dụng một luồng mới chưa được ghi nhận. Cũng cần phân tích mức dùng của 82 khách hàng vẫn hoạt động, thay vì chỉ chú ý nhóm về 0.

### 5.4. Sản phẩm đầu ra: phiếu chỉ số và quy tắc hành động

PM và người phân tích dùng phiếu sau để chốt báo cáo tháng M. Mọi mốc và quy tắc vận hành dưới đây là giả định của sản phẩm mẫu, không phải chuẩn chung cho tất cả doanh nghiệp.

| Trường của phiếu | Giá trị hoặc quy tắc đã chốt |
|---|---|
| Chủ sở hữu | PM chịu trách nhiệm diễn giải; người phân tích chịu trách nhiệm truy vết số liệu và đối soát |
| Đơn vị và cohort | Một tổ chức thanh toán theo `organization_id`; cố định 100 tổ chức có quyền trả phí lúc đầu tháng M |
| Hai ảnh chụp | Trạng thái tại đầu ngày 1 tháng M và ngay trước đầu ngày 1 tháng kế tiếp, múi giờ Asia/Ho_Chi_Minh |
| Churn khách hàng | Không còn bất kỳ quyền trả phí có hiệu lực tại ảnh chụp cuối; 8/100 = 8%; giữ chân = 92% |
| Cầu nối MRR | Đơn vị triệu đồng; 100 đầu kỳ − 12 mất hoàn toàn − 5 giảm gói + 9 mở rộng = 92 từ cohort cũ |
| Chỉ số doanh thu | Gross churn = 17%; GRR = 83%; net churn = 8%; NRR = 92%; MRR mới 15 chỉ đi vào tổng 107 |
| Hành vi giá trị | Ít nhất một dự án hoàn thành thành công, loại sự kiện thử và trùng theo `event_id`, gộp về `organization_id` |
| Cửa sổ hành vi | Hai cửa sổ 28 ngày kết thúc ở hai mốc ảnh chụp; cả 100 tổ chức hoạt động ở cửa sổ trước, còn 82 ở cửa sổ sau |
| Chỉ số hành vi | Giữ chân hoạt động = 82/100 = 82%; tổng dự án giảm 26%; có 10 tổ chức còn trả phí nhưng không có dự án hoàn thành |
| Điều kiện chốt | Cầu nối khớp và không có nguồn sự kiện bị gián đoạn; chờ 72 giờ sau mốc cuối để nhận dữ liệu trễ theo giả định vận hành của ví dụ |
| Cập nhật muộn | Ghi thời điểm tính, phiên bản và nguyên nhân; nếu dữ liệu bổ sung làm đổi số liệu thì phát hành lại có dấu vết, không âm thầm thay số |
| Giới hạn kết luận | Tổng MRR tăng 7% không chứng minh giữ chân tốt; chưa kết luận 10 tổ chức giảm dùng đều sắp hủy |

**Bảng quyết định khi đọc phiếu:** Áp dụng cổng chất lượng trước; chỉ khi phần dữ liệu liên quan đạt mới dùng các dòng phân tích phía sau. Các nhóm cần điều tra có thể giao nhau, không cộng số lượng từ các nhóm để suy ra tổng khách hàng.

| Điều kiện | Đầu ra trên báo cáo | Hành động được đề xuất |
|---|---|---|
| Hóa đơn hoặc định danh không đối soát được | Phần churn/MRR mang nhãn “chưa chốt”; không hiển thị như kết quả cuối cùng | Người phân tích sửa và đối soát lại trước khi PM diễn giải |
| MRR đã khớp nhưng luồng sự kiện bị thiếu | Chốt churn và MRR; phần hành vi mang nhãn “chưa đủ dữ liệu”, không đổi thành 0 | Kiểm tra phiên bản, ánh xạ và dữ liệu trễ; tính lại cùng cohort khi phục hồi |
| Dữ liệu đủ; tổng MRR tăng nhưng NRR 92%, GRR 83% | Nêu rõ tổn thất của cohort cũ và phần tăng do khách hàng mới | Phân đoạn 8 tổ chức rời đi và 10 tổ chức giảm gói theo thuộc tính đầu kỳ; kiểm tra nơi tập trung tổn thất |
| Dữ liệu đủ; 10 tổ chức còn trả phí không có hành vi giá trị | Gắn cờ điều tra hành vi, không gắn nhãn “đã churn” | Đối chiếu mùa vụ, lỗi, tự động hóa và nhịp dùng; chỉ chọn can thiệp sau khi có bằng chứng nguyên nhân |

**Ba lựa chọn thiết kế và lý do:**

1. **Cố định tổ chức đầu kỳ:** Không để 20 khách hàng mới làm loãng churn; cùng một tổ chức có nhiều nhân viên vẫn chỉ chiếm một đơn vị khách hàng.
2. **Tách cầu nối doanh thu khỏi tổng tăng trưởng:** Người đọc thấy riêng 17 triệu tổn thất gộp và 9 triệu mở rộng, thay vì chỉ thấy tổng MRR tăng 7 triệu rồi bỏ qua vấn đề.
3. **Tách trạng thái thanh toán, hành vi và chất lượng dữ liệu:** Mất sự kiện không bị biến thành mất giá trị, còn chưa có dự án hoàn thành không bị biến thành chấm dứt hợp đồng; mỗi loại tín hiệu có bước kiểm chứng riêng.

**Nhánh biên và tiêu chí nghiệm thu Given–When–Then:**

- **Given** tổ chức vẫn còn một thuê bao trả phí hiệu lực sau khi bỏ một thuê bao khác, **When** chốt ảnh cuối kỳ, **Then** không tăng số khách hàng churn; chỉ tính phần MRR thực giảm vào contraction nếu tổng MRR thấp hơn đầu kỳ.
- **Given** một tổ chức dự kiến hủy ở kỳ gia hạn sau nhưng quyền trả phí vẫn còn tại ảnh cuối kỳ, **When** tính kỳ hiện tại, **Then** giữ tổ chức trong nhóm còn trả phí và theo dõi ý định hủy riêng; không ghi churn sớm.
- **Given** nguồn sự kiện của một phiên bản bị gián đoạn, **When** báo cáo đếm được 0 dự án từ phiên bản đó, **Then** đánh dấu thiếu dữ liệu theo bảng quyết định, không đưa ra kết luận khách hàng bỏ dùng hay tự động gửi ưu đãi.
- **Given** không có khách hàng trả phí đầu kỳ hoặc MRR đầu kỳ bằng 0 trong một phân đoạn, **When** tính tỷ lệ có mẫu số bằng 0, **Then** hiển thị “không áp dụng”; vẫn có thể hiển thị số lượng và số tiền tuyệt đối, không ghi tỷ lệ 0%.

Phiếu đã đi từ đầu vào, phép tính đến quyết định điều tra có thể nghiệm thu. Kết quả tiếp theo cần thu thập là bằng chứng về nguyên nhân tổn thất theo phân đoạn, không phải một tuyên bố rằng can thiệp giữ chân đã thành công.

## 6. Thiết kế phép đo để không tự đánh lừa mình

### 6.1. Lập hợp đồng chỉ số

Trước khi đưa vào dashboard, nên có mô tả đủ để hai người độc lập tính ra cùng kết quả:

| Thành phần | Ví dụ cần chốt |
|---|---|
| Đơn vị định danh | Tổ chức thanh toán, không phải từng tài khoản nhân viên |
| Điều kiện vào cohort | Có thuê bao trả phí hiệu lực tại thời điểm đầu kỳ |
| Cửa sổ và múi giờ | Tháng dương lịch theo một múi giờ thống nhất |
| Sự kiện churn | Toàn bộ quyền trả phí đã kết thúc theo quy tắc đã công bố |
| Tử số, mẫu số | Chỉ xét các tổ chức trong cohort đầu kỳ |
| Doanh thu | MRR định kỳ chuẩn hóa, cùng quy tắc giảm giá và tỷ giá |
| Quy tắc ngoại lệ | Dùng thử, tạm dừng, nợ thanh toán, tái kích hoạt, hợp nhất tài khoản |
| Hành vi giá trị | Dự án hoàn thành thành công, đã loại sự kiện thử và trùng |
| Độ trễ dữ liệu | Thời điểm dữ liệu đủ để chốt kỳ và chính sách cập nhật muộn |

Nếu R₀ bằng 0, không tính được tỷ lệ giữ chân doanh thu bằng các công thức trên. Nếu không có khách hàng đầu kỳ, tỷ lệ churn khách hàng cũng không xác định. Không hiển thị 0% như thể đã chứng minh không có churn; hãy hiển thị “không áp dụng” hoặc trạng thái tương đương.

### 6.2. Giữ mẫu số ổn định và tránh đếm trùng

Khóa danh sách định danh thuộc cohort trước khi tổng hợp; khách hàng mới được lưu thành nhóm ngoài cohort. Với mỗi tổ chức đầu kỳ, chỉ phân loại chênh lệch MRR đầu-cuối vào đúng một nhóm: mất hoàn toàn, giảm, tăng hoặc không đổi. Đối chiếu số tổ chức trong bốn nhóm với số tổ chức đầu kỳ trước khi tính tỷ lệ. Các cách làm sai và cách sửa tương ứng được tổng hợp ở mục “Lỗi thường gặp và cách sửa”.

Một bảng đối soát tốt phải giải thích được cả số lượng khách hàng lẫn cầu nối doanh thu. Nếu các thành phần không khớp tổng cuối kỳ, cần tìm nguyên nhân trước khi diễn giải hiệu quả sản phẩm.

### 6.3. Phân đoạn trước khi ưu tiên

Tỷ lệ toàn sản phẩm có thể che các nhóm rất khác nhau. Những lát cắt hữu ích gồm:

- Khách hàng mới kích hoạt so với khách hàng đã sử dụng ổn định.
- Gói sản phẩm, quy mô tổ chức và giá trị hợp đồng đầu kỳ.
- Nhu cầu chính hoặc tình huống sử dụng.
- Kênh thu hút, thị trường và loại hợp đồng.
- Cohort bắt đầu sử dụng ở các giai đoạn khác nhau.

Nên phân nhóm theo thuộc tính đã biết trước kết quả cần phân tích, chẳng hạn gói **đầu kỳ**. Nếu phân nhóm theo gói cuối kỳ, khách hàng hạ gói sẽ bị chuyển sang nhóm khác và có thể làm méo diễn giải.

Đừng ưu tiên chỉ từ một tỷ lệ cao ở nhóm quá nhỏ. Cần nhìn đồng thời số khách hàng, doanh thu bị ảnh hưởng, mức độ chắc chắn của dữ liệu và khả năng can thiệp.

### 6.4. Tôn trọng kỳ hạn hợp đồng và nhịp dùng

Khách hàng ký hợp đồng năm có thể giảm dùng mạnh nhưng chưa thể hiện churn doanh thu cho đến kỳ gia hạn. Khi cần hiểu rủi ro gia hạn, hãy xem thêm tỷ lệ gia hạn trên **tập hợp đồng thực sự đến hạn**, thay vì lấy tất cả hợp đồng năm làm mẫu số.

Tương tự, sản phẩm chỉ được dùng mỗi quý không nên dùng “không hoạt động trong bảy ngày” như định nghĩa rời đi mà không kiểm chứng. Cửa sổ quá ngắn tạo báo động giả; cửa sổ quá dài khiến đội nhận ra vấn đề quá muộn.

Không cộng đơn giản các tỷ lệ churn tháng để suy ra churn năm. Khi theo dõi cùng một cohort qua nhiều kỳ, cần dựa trên số khách hàng thực tế còn lại hoặc tích các tỷ lệ giữ chân theo kỳ phù hợp với cohort đó.

## 7. Từ tín hiệu đến quyết định sản phẩm

### 7.1. Đọc tổ hợp chỉ số, không tìm một con số thay cho tất cả

| Mẫu quan sát | Giả thuyết cần kiểm tra | Bước tiếp theo phù hợp |
|---|---|---|
| Churn khách hàng cao, tổn thất doanh thu thấp | Khách hàng nhỏ rời đi nhiều; vấn đề nằm ở phân khúc hoặc kích hoạt | Tách cohort và tình huống sử dụng; tìm điểm không đạt giá trị ban đầu |
| Churn khách hàng thấp, GRR thấp | Khách hàng còn ở lại nhưng giảm gói hoặc giảm chỗ ngồi | Phân tích contraction, nhu cầu và mức khai thác theo tổ chức |
| NRR trên 100%, GRR giảm | Mở rộng ở một nhóm đang che mất tổn thất ở nhóm khác | Xem phân bố doanh thu và độ tập trung expansion; không tuyên bố hết vấn đề |
| Doanh thu ổn định, mức dùng giảm | Hợp đồng chưa đến hạn, mùa vụ, tự động hóa hoặc mất giá trị | Kiểm tra dữ liệu, kết quả công việc và lịch gia hạn |
| Mức dùng ổn định, churn khách hàng tăng | Giá, thanh toán, mua sắm nội bộ hoặc nhu cầu ngoài sản phẩm có thể thay đổi | Tách churn do thu tiền với churn chủ động; đối chiếu phản hồi và thời điểm thay đổi |
| Mức dùng tăng, doanh thu giảm | Có thể có hạ gói, giảm giá hoặc lệch giữa mức dùng và đơn vị tính phí | Đối chiếu hợp đồng, quyền lợi và cầu nối doanh thu |

Bảng này tạo hướng điều tra, không khẳng định quan hệ nhân quả. Cùng một mẫu số liệu có thể có nhiều cơ chế phía sau.

### 7.2. Một quy trình xử lý thực tế

**Bước 1: xác nhận phép đo.** Kiểm tra dữ liệu thiếu, thay đổi tracking, định danh, mẫu số và cách tính tiền trước khi thay đổi lộ trình sản phẩm.

**Bước 2: xác định nơi tổn thất tập trung.** Chỉ ra nhóm khách hàng nào mất quan hệ, nhóm nào giảm doanh thu và nhóm nào giảm hành vi giá trị. Các nhóm có thể giao nhau nhưng không đồng nhất.

**Bước 3: hình thành giả thuyết cụ thể.** Ví dụ: “Nhóm tổ chức mới có nhiều thành viên gặp khó khi phân quyền, nên không hoàn tất dự án đầu tiên và sau đó giảm số chỗ ngồi.” Giả thuyết này có đối tượng, trở ngại và cơ chế có thể kiểm tra.

**Bước 4: kiểm chứng bằng nhiều loại bằng chứng.** Kết hợp chuỗi hành vi, lỗi sản phẩm, dữ liệu hỗ trợ và nghiên cứu với khách hàng theo quy trình phù hợp. Lý do hủy tự khai báo là một nguồn thông tin, không phải toàn bộ sự thật.

**Bước 5: thử một can thiệp gắn với nguyên nhân.** Có thể là sửa lỗi, cải tiến kích hoạt, làm rõ giá trị gói, hỗ trợ thiết lập hoặc xử lý thu tiền. Không mặc định mọi vấn đề giữ chân đều cần thêm tính năng hay giảm giá.

**Bước 6: đo kết quả và giới hạn tác dụng phụ.** Chọn chỉ số chính đúng với vấn đề, đồng thời theo dõi các chỉ số bảo vệ. Nếu cải tiến kích hoạt nhằm giảm churn, có thể đo hành vi giá trị sớm và theo dõi churn ở thời gian đủ dài; không coi lượt nhấp tăng là bằng chứng cuối cùng.

Ví dụ, ưu đãi giảm giá có thể giúp giữ số lượng khách hàng nhưng làm giảm MRR. Việc gây khó cho hủy thuê bao có thể làm chỉ số churn ngắn hạn trông tốt hơn mà không cải thiện giá trị, đồng thời làm tổn hại trải nghiệm và niềm tin. Đánh giá can thiệp phải bao gồm những đánh đổi này.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chia 8 khách hàng rời đi cho 112 khách hàng cuối kỳ | Gộp khách hàng mới vào mẫu số làm loãng tổn thất của cohort cũ | Khóa 100 khách hàng đầu kỳ; sửa từ 8/112 thành 8/100 = 8%; báo cáo 20 khách hàng mới riêng |
| Đếm nhân viên, từng thuê bao hủy hoặc từng chỗ ngồi giảm là khách hàng churn | Nhầm đơn vị quan hệ thương mại; một tổ chức còn trả phí có thể bị báo là đã rời đi | Gộp theo định danh tổ chức; chỉ churn khi toàn bộ quyền trả phí kết thúc. Bỏ một thuê bao nhưng còn thuê bao khác chỉ tạo contraction nếu tổng MRR giảm |
| Ghi tổ chức có MRR từ 10 xuống 0 vào cả L = 10 và D = 10 | Trộn mất toàn bộ với giảm một phần, khiến cầu nối âm sai và GRR bị giảm quá mức | Phân loại đầu-cuối loại trừ nhau: cuối kỳ bằng 0 thì chỉ vào L; D chỉ nhận chênh lệch khi cuối kỳ vẫn dương |
| Cộng 15 triệu MRR từ khách hàng mới vào E để tính NRR | Nhầm thu hút với giữ chân; trong sản phẩm mẫu NRR bị thổi từ 92% thành 107% | Chỉ tính E từ định danh thuộc cohort đầu kỳ; đưa 15 triệu vào cầu nối tổng MRR, không đưa vào NRR |
| Dùng tiền thu 120 triệu của hợp đồng năm làm MRR tháng đó | Dòng tiền bị nhầm với doanh thu định kỳ chuẩn hóa; tháng sau dễ xuất hiện churn giả | Với hợp đồng phân bổ đều 12 tháng, dùng MRR 10 triệu; theo dõi tiền thực thu và phí một lần riêng |
| So tổng sự kiện tháng 31 ngày với tháng 28 ngày rồi kết luận mức dùng giảm | Khác thời gian tiếp xúc và ngày làm việc tạo biến động không do giá trị sản phẩm | Dùng hai cửa sổ 28 ngày tương đương như ví dụ; ghi thêm ngày làm việc, mùa vụ và quy mô nhóm khi cần |
| Biến dữ liệu sự kiện bị thiếu thành 0 rồi gắn nhãn “đã churn” | Không phân biệt thiếu quan sát, giảm hành vi và chấm dứt trả phí; dẫn đến ưu đãi hoặc cảnh báo sai | Kiểm tra tracking; gắn trạng thái chưa đủ dữ liệu cho phần hành vi; chỉ dùng dữ liệu quyền trả phí để kết luận churn thương mại |
| Kết luận không còn vấn đề giữ chân vì NRR trên 100% | Expansion có thể bù tổn thất ở nhóm khác mà không khôi phục các khách hàng đã rời đi | Đọc thêm churn khách hàng, GRR và phân đoạn đầu kỳ; nêu cả số lượng rời đi và số tiền mất gộp trước khi ưu tiên |

## Bài thực hành

Bốn bài dưới đây dùng dữ liệu giả định độc lập; không cộng các cohort giữa các bài. Đầu ra cần ghi công thức, kết quả và một câu diễn giải, không chỉ ghi con số.

### Bài 1. Phân loại từ hai ảnh chụp

Một dịch vụ có đúng 5 tổ chức trả phí ở đầu kỳ, không có khách hàng mới, tái kích hoạt hoặc thay đổi giá. MRR tính bằng triệu đồng; dự án là số dự án hoàn thành thành công trong hai cửa sổ 28 ngày có dữ liệu đầy đủ.

| Tổ chức | MRR đầu | MRR cuối | Dự án trước | Dự án sau |
|---|---:|---:|---:|---:|
| A | 4 | 0 | 10 | 0 |
| B | 6 | 4 | 20 | 10 |
| C | 5 | 8 | 10 | 12 |
| D | 3 | 3 | 6 | 2 |
| E | 2 | 2 | 4 | 4 |

**Yêu cầu:** Lập bảng phân loại từng tổ chức theo quan hệ khách hàng, thay đổi MRR và thay đổi hành vi; tính churn khách hàng, GRR, NRR. Chỉ ra tổ chức nào chứng minh giảm sử dụng không đồng nghĩa đã churn thương mại.

### Bài 2. Phân biệt tỷ lệ hoạt động và giữ chân hoạt động

Trong cohort cố định 100 tổ chức, có 80 tổ chức hoàn thành dự án ở cửa sổ trước, 75 ở cửa sổ sau; đúng 60 tổ chức xuất hiện trong cả hai tập. Tracking đầy đủ; hai cửa sổ đều 28 ngày.

**Yêu cầu:** Tính tỷ lệ giữ chân của tập 80 tổ chức hoạt động trước, tỷ lệ có hoạt động trong toàn cohort ở mỗi cửa sổ và chênh lệch điểm phần trăm. Tính số tổ chức mới hoạt động trở lại trong cửa sổ sau so với cửa sổ trước và số tổ chức hoạt động trước nhưng không hoạt động sau. Nêu vì sao không thể suy ra churn trả phí từ các số này.

### Bài 3. Xử lý biên và dữ liệu thiếu

Xử lý ba tình huống **độc lập**, không gộp số liệu:

1. Sản phẩm mới chưa có khách hàng đầu kỳ: số khách hàng đầu kỳ bằng 0 và MRR đầu kỳ bằng 0.
2. Một tổ chức đã trả 120 triệu đồng cho 12 tháng phân bổ đều, quyền trả phí còn hiệu lực đến hết 31/12. Họ yêu cầu không gia hạn vào 15/8; không có thay đổi gói hay giá giữa ảnh chụp 1/8 và 1/9.
3. Cohort có 20 tổ chức, MRR đầu kỳ 40 triệu. Có 2 tổ chức mất toàn bộ quyền trả phí làm mất 4 triệu MRR; các tổ chức khác giảm thêm 2 triệu; không mở rộng. Dữ liệu thanh toán đã khớp. Hệ thống ghi 2.000 dự án trong cửa sổ trước và 0 trong cửa sổ sau, nhưng luồng sự kiện cửa sổ sau bị gián đoạn 10 ngày, chưa phục hồi đầy đủ.

**Yêu cầu:** Với mỗi tình huống, viết nhãn hoặc giá trị có thể công bố cho chỉ số liên quan, nêu kết luận không được phép đưa ra và một bước xử lý tiếp theo. Với tình huống 3, tính cả churn khách hàng, GRR và NRR; quyết định có được công bố mức giảm dự án 100% như kết quả đã chốt hay không.

### Bài 4. Tổng hợp một báo cáo và kế hoạch kiểm chứng

Một dịch vụ B2B có 200 khách hàng và MRR đầu kỳ 120 triệu đồng. Trong kỳ:

- 15 khách hàng thuộc tập đầu kỳ rời đi hoàn toàn, làm mất 9 triệu đồng MRR.
- Một nhóm khách hàng còn lại giảm gói, làm giảm thêm 6 triệu đồng MRR.
- Một nhóm khách hàng cũ khác mở rộng, làm tăng 18 triệu đồng MRR.
- Có 30 khách hàng mới, tạo 20 triệu đồng MRR cuối kỳ.
- Trong đúng cohort 200 khách hàng đầu kỳ, số tổ chức có hành vi giá trị giảm từ 160 trong cửa sổ trước xuống 140 trong cửa sổ sau. Không có dữ liệu cho biết hai tập hoạt động giao nhau thế nào.

Giả định không có tái kích hoạt, chuyển đổi tiền tệ hoặc biến động khác; các khoản doanh thu không đếm trùng.

Hãy trả lời:

1. Churn khách hàng và giữ chân khách hàng là bao nhiêu?
2. GRR, NRR và churn doanh thu ròng là bao nhiêu?
3. Tổng số khách hàng và tổng MRR cuối kỳ là bao nhiêu?
4. Có thể nói cohort khách hàng cũ không có vấn đề giữ chân vì NRR vượt 100% không?
5. Mức giảm số khách hàng hoạt động là bao nhiêu? Có thể kết luận tỷ lệ giữ chân hoạt động của tập 160 khách hàng hoạt động ban đầu bằng 140/160 không?
6. Cần thêm dữ liệu nào trước khi ưu tiên một giải pháp cho hành vi giảm?

7. Viết phiếu tối thiểu 6 trường gồm đơn vị/cohort, hai mốc quan sát, quy tắc churn, quy tắc MRR, hành vi giá trị/cửa sổ và điều kiện chất lượng. Kèm hai quy tắc hành động: khi dữ liệu hành vi thiếu và khi doanh thu ròng tăng nhưng vẫn mất khách hàng; mỗi quy tắc nêu người phụ trách và bằng chứng cần có trước khi chọn can thiệp.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1

| Tổ chức | Quan hệ cuối kỳ | MRR | Hành vi |
|---|---|---|---|
| A | Churn | Mất toàn bộ 4 | Giảm về 0 |
| B | Còn trả phí | Contraction 2 | Giảm 50% |
| C | Còn trả phí | Expansion 3 | Tăng 20% |
| D | Còn trả phí | Không đổi | Giảm từ 6 xuống 2, khoảng 66,7% |
| E | Còn trả phí | Không đổi | Không đổi |

R₀ = 20, L = 4, D = 2, E = 3; MRR cuối = 17 triệu. Churn khách hàng = 1/5 = 20%; GRR = (20 − 4 − 2)/20 = 70%; NRR = 17/20 = 85%. B và D đều giảm sử dụng mà chưa churn; D cho thấy rõ hành vi có thể giảm ngay cả khi MRR không đổi. Các kết quả này phân loại hiện tượng, chưa nói được vì sao dự án giảm.

### Bài 2

Giữ chân của tập hoạt động trước = 60/80 = 75%, vì chỉ 60 trong đúng 80 tổ chức ban đầu quay lại. Tỷ lệ có hoạt động trong toàn cohort đi từ 80/100 = 80% xuống 75/100 = 75%, tức giảm 5 điểm phần trăm. Có 75 − 60 = 15 tổ chức hoạt động sau nhưng không hoạt động trước; có 80 − 60 = 20 tổ chức hoạt động trước nhưng không hoạt động sau. “Trở lại” ở đây chỉ là hành vi trong hai cửa sổ, không phải tái kích hoạt trả phí. Chưa biết trạng thái hợp đồng hay MRR nên không tính được churn thương mại.

### Bài 3

1. Hiển thị churn khách hàng, GRR và NRR là “không áp dụng”, kèm mẫu số 0; không ghi 0% hay 100%. Không có cơ sở so sánh giữ chân ở kỳ đầu; bước tiếp theo là lưu cohort trả phí đầu tiên làm mốc cho kỳ sau.
2. Ở ảnh 1/9, tổ chức vẫn còn quyền trả phí và MRR 10 triệu như ở ảnh 1/8: không churn trong kỳ này, không contraction. Lưu ý định không gia hạn riêng và kiểm tra lại quyền thực tế ở kỳ đến hạn; không dùng số tiền đã thu 120 triệu làm MRR và không ghi churn ngay 15/8.
3. Churn khách hàng = 2/20 = 10%; GRR = NRR = (40 − 4 − 2)/40 = 85%. Các chỉ số thương mại có thể chốt vì nguồn thanh toán đã khớp; báo cáo hành vi phải ghi “chưa đủ dữ liệu”, không công bố giảm dự án 100% như thay đổi sử dụng thật. Người phân tích phối hợp nhóm dữ liệu phục hồi luồng, kiểm tra độ phủ rồi tính lại cùng cửa sổ; không tự xóa các tổ chức bị thiếu khỏi cohort để làm đẹp tỷ lệ.

### Bài 4

```text
Churn khách hàng = 15 / 200 = 7,5%
Giữ chân khách hàng = 185 / 200 = 92,5%

GRR = (120 - 9 - 6) / 120 = 87,5%
NRR = (120 - 9 - 6 + 18) / 120 = 102,5%
Churn doanh thu ròng = (9 + 6 - 18) / 120 = -2,5%

Khách hàng cuối kỳ = 200 - 15 + 30 = 215
MRR khách hàng cũ cuối kỳ = 123 triệu đồng
Tổng MRR cuối kỳ = 123 + 20 = 143 triệu đồng

Mức giảm số khách hàng hoạt động = (160 - 140) / 160 = 12,5%
```

NRR 102,5% không xóa đi việc mất 15 khách hàng và mất gộp 15 triệu đồng MRR. Mở rộng ở các khách hàng khác đã bù lại tổn thất. Cần đọc thêm GRR, churn khách hàng và phân đoạn chịu ảnh hưởng.

Số khách hàng hoạt động trong cohort giảm từ 160 xuống 140, nhưng **chưa biết tỷ lệ giữ chân của chính 160 khách hàng hoạt động ban đầu**. Trong 140 khách hàng hoạt động cuối kỳ có thể có người trước đó không hoạt động. Muốn tính giữ chân hoạt động của tập 160 ban đầu, cần đếm giao của tập hoạt động trước và tập hoạt động sau.

Nếu dùng toàn bộ cohort 200 làm mẫu số, tỷ lệ có hoạt động đi từ 80% xuống 70%, tức giảm 10 điểm phần trăm. Đây là tỷ lệ có hoạt động trong cohort cố định, không phải tỷ lệ giữ chân của tập 160 ban đầu.

Trước khi chọn giải pháp, cần tối thiểu: định nghĩa hành vi giá trị; dữ liệu giao nhau giữa hai tập hoạt động; mức giảm theo phân khúc và tuổi khách hàng; nhịp nhu cầu; tình trạng tracking; mối liên hệ với giảm gói hoặc rời đi. Sau đó mới kiểm chứng nguyên nhân và lựa chọn can thiệp.

Phiếu cho yêu cầu 7 có thể chốt như sau; đây là một phương án thiết kế, không phải dữ kiện quan sát bổ sung:

| Trường | Quy tắc đề xuất |
|---|---|
| Đơn vị/cohort | Tổ chức thanh toán; khóa danh sách 200 tổ chức trả phí đầu kỳ |
| Hai mốc | Đầu tháng và ngay trước đầu tháng kế tiếp, cùng múi giờ đã chọn và ghi rõ trong báo cáo |
| Sự kiện churn | Mất toàn bộ quyền trả phí tại ảnh cuối, không chỉ có ý định hủy |
| MRR | Chuẩn hóa theo tháng; L = 9, D = 6, E = 18; tách 20 triệu từ khách hàng mới khỏi NRR |
| Hành vi/cửa sổ | Dùng một hành vi giá trị xác định, chẳng hạn dự án hoàn thành; chuẩn hóa hai cửa sổ 28 ngày và xác minh lại số 160/140 sau khi chốt cửa sổ |
| Chất lượng | Cầu nối MRR khớp 143; nhận dạng tổ chức và độ phủ sự kiện đã kiểm tra; nếu thiếu thì ghi trạng thái tạm thời, không thay bằng 0 |

- **Thiếu dữ liệu hành vi:** Người phân tích phụ trách kiểm tra độ phủ, lấy giao tập hoạt động và tính lại; PM không gắn nhãn nguyên nhân hay chọn ưu đãi khi chưa có nguồn sự kiện đủ và so sánh tương đương. Nếu chuẩn hóa cửa sổ làm đổi 160/140, cập nhật bản báo cáo chứ không giữ nguyên các kết quả cũ.
- **NRR trên 100% nhưng mất 15 khách hàng:** PM phụ trách ưu tiên điều tra phân đoạn đầu kỳ có tổn thất lớn, dựa trên GRR 87,5%, churn khách hàng 7,5% và 15 triệu mất gộp. Cần đối chiếu hành vi, phản hồi và thay đổi gói trước khi chọn một thử nghiệm; mở rộng 18 triệu không chứng minh các khách hàng rời đi đã được phục vụ tốt. Thử nghiệm phải đo cả giữ chân và MRR để tránh giữ số lượng bằng mức giảm giá quá lớn.

Các phần lần lượt trả lời yêu cầu 1–3 bằng phép tính, yêu cầu 4 bằng cách đọc NRR, yêu cầu 5 bằng phân biệt hai tập hoạt động, yêu cầu 6 bằng dữ liệu cần bổ sung và yêu cầu 7 bằng phiếu cùng hai quy tắc hành động.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao giảm 20 chỗ ngồi trong một tổ chức không mặc nhiên là 20 khách hàng churn?
2. Khi nào giữ chân khách hàng bằng 1 trừ churn khách hàng? Điều kiện nào khiến phép bù này mất ý nghĩa?
3. Churn doanh thu ròng âm cho biết điều gì, và không cho biết điều gì về số khách hàng rời đi?
4. Nếu tự động hóa làm số lần mở ứng dụng giảm nhưng số dự án hoàn tất tăng, nên đọc tín hiệu giữ chân thế nào?
5. Vì sao một mô hình dự báo churn dùng trạng thái hết hợp đồng biết được sau thời điểm dự báo có thể trông chính xác nhưng không hữu ích?
6. Vì sao không nên phân đoạn tổn thất hạ gói chỉ theo gói cuối kỳ? Với hợp đồng năm, mẫu số nào phù hợp để đọc tỷ lệ gia hạn?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Đơn vị khách hàng có thể là tổ chức chứ không phải chỗ ngồi. Nếu tổ chức còn quyền trả phí thì vẫn được giữ lại; việc giảm chỗ ngồi có thể làm giảm MRR hoặc mức dùng mà chưa chấm dứt quan hệ.
2. Chỉ đúng khi cùng cohort đầu kỳ, cùng cửa sổ, cùng đơn vị và hai trạng thái còn lại/rời đi bao phủ toàn bộ cohort không đếm trùng. Dùng mẫu số cuối kỳ cho churn hoặc gộp người mới vào giữ chân khiến hai tỷ lệ không còn bổ sung cho nhau.
3. Phần mở rộng lớn hơn phần MRR mất và giảm nên NRR trên 100% theo công thức của bài. Vẫn có thể mất nhiều khách hàng; chỉ số ròng không cho biết độ rộng hoặc nguyên nhân tổn thất.
4. Không kết luận giảm giá trị từ giảm lượt mở. Đối chiếu kết quả công việc, chất lượng hoàn thành và nhịp nhu cầu; tự động hóa có thể làm ít thao tác hơn nhưng nhiều giá trị hơn. Vẫn đọc chỉ số thương mại riêng để tránh suy ra mọi khía cạnh giữ chân đều tốt.
5. Đây là rò rỉ thông tin từ tương lai: lúc cần hành động, dữ liệu đó chưa tồn tại. Phải dùng đặc trưng có sẵn trước mốc dự báo và kiểm tra cảnh báo sớm theo thời gian thực tế; độ chính xác sau sự kiện không chứng minh khả năng phòng ngừa churn.
6. Khách hàng đã hạ gói bị chuyển sang nhóm gói mới nên phân đoạn cuối kỳ có thể giấu nguồn tổn thất ở nhóm cũ; dùng thuộc tính gói đầu kỳ để theo dõi. Tỷ lệ gia hạn hợp đồng năm dùng tập hợp đồng thực sự đến hạn trong kỳ theo quy tắc đã chốt, không dùng mọi hợp đồng đang có.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ đơn vị khách hàng và khóa danh sách cohort đầu kỳ; tổ chức nhiều thuê bao không bị đếm trùng.
- [ ] Chốt hai mốc, múi giờ và sự kiện mất toàn bộ quyền trả phí; phân biệt yêu cầu hủy với ngày kết thúc quyền.
- [ ] Ghi riêng số lượng đầu kỳ, số churn và số còn lại; kiểm tra tổng hai nhóm bằng cohort đầu kỳ.
- [ ] Chuẩn hóa MRR và loại khoản thu một lần; không dùng dòng tiền hợp đồng năm thay cho MRR tháng.
- [ ] Phân loại L, D, E không đếm trùng; kiểm tra R₀ − L − D + E bằng MRR cuối của cohort cũ.
- [ ] Tách khách hàng mới và tái kích hoạt ngoài cohort khỏi NRR của cohort cố định; ghi công thức bên cạnh tên chỉ số.
- [ ] Tính riêng churn khách hàng, GRR và NRR; không diễn giải tăng trưởng tổng thay cho giữ chân.
- [ ] Chốt hành vi giá trị và cửa sổ tương đương; đếm giao hai tập khi báo cáo giữ chân hoạt động.
- [ ] Kiểm tra tracking và độ trễ; phân biệt thiếu dữ liệu với 0 hoạt động, công bố trạng thái tạm thời khi chưa đủ.
- [ ] Trả “không áp dụng” cho mẫu số 0; lưu quy tắc hủy trước hạn, hợp đồng năm và cập nhật dữ liệu muộn.
- [ ] Phân đoạn theo thuộc tính đầu kỳ và ghi giả thuyết cần kiểm chứng; không tự coi tương quan hành vi là nguyên nhân churn.
- [ ] Gắn mỗi đề xuất với người phụ trách, bằng chứng cần có và chỉ số bảo vệ như MRR, chất lượng trải nghiệm hoặc phản hồi tiêu cực.

## 8. Những điều cần nhớ

- **Churn khách hàng** đo việc mất quan hệ khách hàng; không phản ánh đầy đủ giá trị doanh thu mất đi.
- **Churn doanh thu gộp và GRR** cho thấy tổn thất trước khi bù bằng mở rộng; **churn doanh thu ròng và NRR** cho thấy kết quả sau khi bù.
- **Giảm mức sử dụng** là thay đổi hành vi cần giải thích, không tự động là churn hay bằng chứng sản phẩm kém đi.
- Khách hàng mới không được làm thay đổi mẫu số hoặc doanh thu của cohort giữ chân đầu kỳ.
- Mọi tỷ lệ cần đi kèm đơn vị đo, cửa sổ, cohort và công thức. Những tỷ lệ cùng tên nhưng khác quy ước có thể trả lời các câu hỏi khác nhau.
- Quyết định sản phẩm tốt bắt đầu từ việc xác định đúng hiện tượng, tìm nguyên nhân có bằng chứng và đo tác động của can thiệp, thay vì chỉ tìm cách làm đẹp một con số.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu chính thức của nhà cung cấp phép đo. Quy ước cohort, reactivation và thời điểm ghi churn có thể khác giữa công cụ; luôn đối chiếu hợp đồng chỉ số của bài, không sao chép một cấu hình mặc định như chuẩn duy nhất.

1. [Stripe — Subscriber metrics](https://support.stripe.com/questions/subscriber-metrics?locale=en-GB)  
   Tra cứu khác biệt giữa đo theo khách hàng và theo thuê bao, đặc biệt khách hàng có nhiều thuê bao và cách theo dõi người quay lại.
2. [ChartMogul — Report: Gross MRR Retention](https://help.chartmogul.com/article/142-chart-gross-mrr-retention)  
   Tra cứu công thức giữ chân doanh thu gộp, phần mất do churn/contraction và các thành phần bị loại khỏi GRR.
3. [ChartMogul — Report: Net MRR Retention](https://help.chartmogul.com/article/143-chart-net-mrr-retention)  
   Tra cứu cầu nối doanh thu ròng và ảnh hưởng của tùy chọn reactivation; dùng để đối chiếu khác biệt với cohort cố định của bài.
4. [Amplitude — Build a retention analysis](https://www.amplitude.com/docs/analytics/charts/retention-analysis/retention-analysis-build)  
   Tra cứu sự kiện bắt đầu, sự kiện quay lại và tập người được phân tích khi thiết kế phép đo giữ chân theo hành vi.
