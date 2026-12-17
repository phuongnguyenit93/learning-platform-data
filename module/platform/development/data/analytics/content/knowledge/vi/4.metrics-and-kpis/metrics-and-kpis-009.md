# Lựa chọn KPI, chỉ số chẩn đoán và chỉ số bảo vệ

## Mục tiêu học tập

Trong **DATA_ANALYTICS**, việc lựa chọn chỉ số là bước nối giữa **quyết định kinh doanh** và **kế hoạch phân tích dữ liệu**. Một dashboard có nhiều con số không tự động trả lời câu hỏi “có nên triển khai thay đổi này không?”. Cần chọn rõ chỉ số để đánh giá thành công, chỉ số để hiểu điều gì đang xảy ra và chỉ số để phát hiện hậu quả bất lợi.

Sau bài học, bạn có thể:

1. Phân biệt **KPI/chỉ số kết quả chính**, **chỉ số chẩn đoán** và **chỉ số bảo vệ (guardrail)** theo vai trò trong một quyết định.
2. Dẫn xuất bộ chỉ số từ mục tiêu kinh doanh, hành trình người dùng và giả thuyết, không bắt đầu bằng danh sách dữ liệu sẵn có.
3. Đặc tả tử số, mẫu số, đơn vị quan sát, cửa sổ đo, nhóm đủ điều kiện, hướng kỳ vọng và điều kiện nghiệm thu của từng chỉ số.
4. Đọc kết quả thử nghiệm khi KPI chính và chỉ số bảo vệ đi theo hai hướng trái ngược; tránh suy luận nhân quả từ số liệu mô tả.
5. Thiết kế một bảng chỉ số đủ gọn để triển khai trong SQL, Python hoặc R và đủ rõ để kiểm chứng lại.

## 1. Vì sao một chỉ số “tăng” chưa chắc là thành công?

Giả sử nhóm sản phẩm của một nền tảng cho thuê chỉnh sửa quy trình đặt chỗ để người dùng hoàn tất giao dịch nhanh hơn. Sau khi ra mắt, số lượt nhấn nút **“Xác nhận”** tăng 20%. Có thể tuyên bố thành công chưa?

Chưa. Số lượt nhấn có thể tăng do người dùng phải nhấn lại khi lỗi, do số người truy cập tăng hoặc do cách ghi sự kiện thay đổi. Để đánh giá thay đổi, nhóm cần ít nhất ba loại góc nhìn:

- **Kết quả mong muốn:** Có thêm người hoàn tất đặt chỗ hợp lệ không?
- **Diễn biến trong hành trình:** Người dùng bắt đầu bước xác nhận nhiều hơn, ở lại lâu hơn hay bị rơi ở bước nào?
- **Tác dụng phụ:** Lỗi thanh toán, đơn hủy, khiếu nại hoặc chi phí hỗ trợ có tăng quá mức chấp nhận không?

Tương ứng, mỗi chỉ số có **vai trò** trong quyết định. Cùng một chỉ số có thể là KPI của một nhóm, chỉ số chẩn đoán của một nhóm khác hoặc chỉ số bảo vệ của một thử nghiệm. Phải ghi rõ **vai trò trong ngữ cảnh**, không phân loại cứng dựa vào tên chỉ số.

## 2. Phân biệt ba nhóm chỉ số

### 2.1. KPI và chỉ số kết quả chính: Đã tiến gần mục tiêu kinh doanh chưa?

**Key Performance Indicator (KPI)** là chỉ số trọng yếu dùng để đánh giá tiến độ đối với một **mục tiêu đã xác định**. Trong một phân tích hoặc thử nghiệm, nhóm thường chọn **một chỉ số kết quả chính (primary outcome/primary metric)** làm căn cứ trung tâm cho câu trả lời. Chỉ số đó có thể là KPI của đội sản phẩm, nhưng không phải mọi KPI đều là chỉ số chính của mọi thử nghiệm.

Ví dụ trên nền tảng cho thuê:

- Mục tiêu kinh doanh: giúp người dùng **hoàn tất giao dịch thuê hợp lệ**.
- KPI có thể dùng: **tỷ lệ người dùng đủ điều kiện có ít nhất một đơn hoàn tất trong vòng 7 ngày** kể từ khi bắt đầu luồng đặt chỗ.
- Kỳ vọng: phiên bản mới tăng tỷ lệ này mà không tạo chi phí hoặc rủi ro vượt ngưỡng chấp nhận.

Một KPI tốt nên **gần với giá trị thực** mà người dùng và doanh nghiệp nhận được; có định nghĩa đủ ổn định để so sánh; nhạy hợp lý với tác động cần đo; có thể thu thập và đối soát; và đi kèm quyết định cụ thể. Không có nghĩa chỉ số càng “cuối hành trình” càng tốt: nếu kết quả kinh doanh chỉ xuất hiện nhiều tháng sau, có thể cần một chỉ số chính trung gian được chứng minh là có ý nghĩa, đồng thời tiếp tục theo dõi kết quả dài hạn.

**Không đồng nhất các khái niệm sau:**

| Thuật ngữ | Vai trò thông dụng | Ví dụ |
|---|---|---|
| **Mục tiêu** | Điều tổ chức muốn cải thiện | Tăng số lượt thuê thành công bền vững. |
| **KPI** | Chỉ số then chốt theo dõi mục tiêu | Tỷ lệ người dùng hoàn tất thuê; biên lợi nhuận đóng góp. |
| **Chỉ số chính của phân tích/thử nghiệm** | Kết quả được ưu tiên để ra quyết định cụ thể | Tỷ lệ hoàn tất đơn trong 7 ngày của nhóm đủ điều kiện. |
| **Chỉ tiêu (target)** | Mức mục tiêu để đạt hoặc vượt | Tăng ít nhất 0,5 điểm phần trăm trong một kỳ đã xác định. |
| **North Star Metric** | Chỉ số dài hạn đại diện giá trị cốt lõi khi tổ chức lựa chọn áp dụng khung này | Số giao dịch thuê có giá trị thực được hoàn tất và duy trì chất lượng. |

Không nên tự đặt một North Star Metric hay target chung cho công ty từ một bài phân tích đơn lẻ. Đó là các quyết định quản trị cần được chủ sở hữu nghiệp vụ thống nhất.

### 2.2. Chỉ số chẩn đoán: Biến động xuất hiện ở đâu, theo cơ chế nào?

**Diagnostic metrics (chỉ số chẩn đoán)** giúp **phân rã, giải thích về mặt mô tả và định hướng kiểm tra giả thuyết** đối với KPI. Chúng thường phản ánh từng bước của phễu, hành vi trung gian, nhóm người dùng, hoặc cấu phần của một kết quả tổng hợp.

Ví dụ, khi tỷ lệ hoàn tất đơn tăng, có thể theo dõi:

- Tỷ lệ người dùng bắt đầu bước xác nhận đặt chỗ.
- Tỷ lệ người bắt đầu bước xác nhận rồi hoàn tất đơn.
- Thời gian từ bắt đầu đặt chỗ đến hoàn tất.
- Tỷ lệ chuyển đổi theo kênh, thiết bị và phiên bản ứng dụng.
- Tỷ lệ đơn bị từ chối do hết chỗ, thất bại xử lý hoặc người dùng tự rời đi.

Chỉ số chẩn đoán trả lời **“cần nhìn sâu vào đâu?”**, đôi khi giúp bác bỏ một giả thuyết. Nhưng không nên tự động biến mọi biến động của chỉ số trung gian thành **nguyên nhân**. Ví dụ, nhóm người bắt đầu thanh toán trong phiên bản B có thể khác về đặc điểm so với nhóm bắt đầu trong A; so sánh tỷ lệ hoàn tất **chỉ trong số người đã bắt đầu** có thể chịu **thiên lệch chọn mẫu sau phân nhóm**.

### 2.3. Chỉ số bảo vệ: Thành công có gây tổn hại không?

**Guardrail metrics (chỉ số bảo vệ)** theo dõi các hậu quả không mong muốn mà quyết định hoặc thử nghiệm **không được phép làm xấu đi vượt giới hạn**. Chúng giữ cho việc tối ưu KPI chính không đánh đổi sức khỏe sản phẩm, trải nghiệm người dùng, chi phí hoặc sự tin cậy một cách khó nhận thấy.

Ví dụ:

- **Độ ổn định sản phẩm:** Tỷ lệ người dùng gặp lỗi thanh toán, tỷ lệ crash, độ trễ ở một bước trọng yếu.
- **Chất lượng giao dịch:** Tỷ lệ hủy/hoàn tiền, giao dịch bị khiếu nại, sự cố xử lý đơn.
- **Trải nghiệm:** Tỷ lệ liên hệ hỗ trợ, khiếu nại, thời gian chờ bất thường.
- **Hiệu quả kinh tế:** Chi phí trợ giá, biên lợi nhuận đóng góp, chi phí xử lý mỗi giao dịch thành công.
- **Công bằng và độ phủ:** Tác động bất lợi lên nhóm người dùng quan trọng, khi có cơ sở nghiệp vụ và quyền đo lường phù hợp.

Một guardrail cần có **hướng xấu đi**, **mốc so sánh**, **ngưỡng cần can thiệp**, **cửa sổ theo dõi**, **người chịu trách nhiệm** và **cách xử lý khi bị vi phạm**. Chẳng hạn “tỷ lệ người gặp lỗi thanh toán không được tăng quá 0,5 điểm phần trăm so với nhóm đối chứng” là quy tắc có thể kiểm tra. Con số 0,5 ở đây **chỉ là giả định cho tình huống học tập**, không phải chuẩn ngành.

Không thể coi **“guardrail không báo lỗi”** là bằng chứng an toàn nếu event đo lỗi bị mất hoặc dữ liệu chưa đủ thời gian. Chất lượng đo lường và độ trễ cần được theo dõi song song với chỉ số sản phẩm.

### 2.4. Bảng so sánh ba vai trò

| Tiêu chí | KPI/chỉ số kết quả chính | Chỉ số chẩn đoán | Chỉ số bảo vệ |
|---|---|---|---|
| **Câu hỏi** | Mục tiêu quan trọng đã cải thiện chưa? | KPI thay đổi ở đâu, kèm hành vi hoặc cấu phần nào? | Tác dụng phụ nào vượt giới hạn? |
| **Đầu ra** | Một hoặc vài chỉ số ưu tiên, có hướng kỳ vọng | Bản đồ phễu, phân rã, phân khúc, giả thuyết | Chỉ số rủi ro và quy tắc dừng/điều tra |
| **Cách dùng** | Là căn cứ trung tâm của quyết định | Giải thích và chọn hướng phân tích sâu | Điều kiện ràng buộc quyết định, kể cả khi KPI chính tăng |
| **Ví dụ** | Tỷ lệ người có đơn hoàn tất trong 7 ngày | Bắt đầu xác nhận, rơi ở bước thanh toán, theo thiết bị | Người gặp lỗi thanh toán, hủy đơn, chi phí hỗ trợ |
| **Sai lầm thường gặp** | Chọn lượt click dễ tăng hơn giá trị thật | Diễn giải tương quan như nhân quả | Chọn quá nhiều chỉ số, không đặt ngưỡng hoặc không đo đủ cửa sổ |

Ngoài ba nhóm trên, kế hoạch nên có **chỉ số kiểm soát chất lượng dữ liệu** như độ thiếu event, tỷ lệ bản ghi không khớp, độ trễ nạp dữ liệu và độ cân bằng phân nhóm. Chúng hỗ trợ đánh giá **có đáng tin kết quả hay không**, không thay thế KPI hay guardrail nghiệp vụ.

## 3. Quy trình lựa chọn bộ chỉ số từ quyết định kinh doanh

### Bước 1. Viết quyết định bằng một câu cụ thể

Thay vì bắt đầu với yêu cầu “Tăng chuyển đổi”, hãy viết:

> “Có nên triển khai luồng xác nhận đặt chỗ B cho toàn bộ người dùng đủ điều kiện, xét cả tỷ lệ hoàn tất đơn và rủi ro lỗi thanh toán?”

Từ quyết định này, đặt ba câu hỏi:

1. **Thành công là gì?** Người dùng hoàn tất đơn thực sự, không chỉ nhấn nút.
2. **Cơ chế thay đổi kỳ vọng là gì?** Luồng B giúp nhiều người bắt đầu bước xác nhận hơn hoặc giảm số bước thao tác.
3. **Điều gì không được xấu đi?** Lỗi thanh toán, hủy đơn hoặc chất lượng hỗ trợ.

Trong dự án thực, còn phải hỏi **ai có quyền quyết định, hạn đưa ra quyết định, mức lợi ích tối thiểu đáng triển khai và chi phí/khả năng đảo ngược**.

### Bước 2. Chọn chỉ số kết quả gần giá trị thực và có thể đo được

So sánh các ứng viên:

| Ứng viên | Ưu điểm | Giới hạn khi dùng làm KPI chính |
|---|---|---|
| Lượt nhấn nút “Đặt chỗ” | Dễ thu thập, phản hồi sớm | Một người có thể nhấn nhiều lần; không bảo đảm đơn hoàn tất. |
| Số đơn hoàn tất | Gắn với giao dịch thật | Phụ thuộc lượng người tiếp cận; người đặt nhiều đơn có thể chi phối số đếm. |
| **Tỷ lệ người dùng đủ điều kiện có ít nhất một đơn hoàn tất trong 7 ngày** | Phản ánh kết quả trên một mẫu số có định nghĩa; phù hợp thử nghiệm theo người | Cần khóa người dùng đáng tin, theo dõi đủ 7 ngày và định nghĩa `completed`. |
| Doanh thu ròng hoặc lợi nhuận đóng góp | Gần kết quả tài chính | Phụ thuộc giá trị đơn, hủy/hoàn, trợ giá, thời gian ghi nhận; có thể cần cửa sổ dài. |

Trong ví dụ, chọn **tỷ lệ người hoàn tất đơn trong 7 ngày** làm chỉ số chính; tiếp tục theo dõi **chất lượng giao dịch và hiệu quả kinh tế** ở vai trò bổ trợ/bảo vệ. Nếu mục tiêu kinh doanh thực tế là lợi nhuận ròng, KPI chính có thể phải đổi; không áp đặt tỷ lệ chuyển đổi cho mọi mục tiêu.

### Bước 3. Vẽ cây chỉ số để chọn chẩn đoán có ích

Với cùng tập người dùng đủ điều kiện, một quan hệ đếm cơ bản là:

\[
\text{Số người hoàn tất đơn} =
\text{Số người đủ điều kiện}\times\text{Tỷ lệ hoàn tất đơn}.
\]

Trong hành trình giả định mọi đơn hoàn tất đều đi qua bước bắt đầu xác nhận, tỷ lệ hoàn tất còn có thể phân rã:

\[
\begin{aligned}
\text{Tỷ lệ hoàn tất đơn} ={}&
\text{Tỷ lệ bắt đầu xác nhận}\\
&\times\text{Tỷ lệ hoàn tất trong số người đã bắt đầu xác nhận}.
\end{aligned}
\]

Phương trình trên đúng khi **cùng một tập người đủ điều kiện, cùng cửa sổ quan sát**, và nhóm hoàn tất là **tập con của nhóm bắt đầu xác nhận**. Nếu sản phẩm có luồng đặt chỗ bỏ qua bước xác nhận hoặc event bị mất, phải sửa cây chỉ số trước khi dùng. Sự phân rã này là **đẳng thức mô tả**, không tự chỉ ra nguyên nhân nhân quả.

```mermaid
flowchart TD
    A["Mục tiêu: tăng hoàn tất đặt chỗ có chất lượng"] --> B["KPI chính: tỷ lệ người có đơn hoàn tất trong 7 ngày"]
    B --> C["Chẩn đoán: tỷ lệ bắt đầu bước xác nhận"]
    B --> D["Chẩn đoán: tỷ lệ hoàn tất trong nhóm đã bắt đầu"]
    B --> E["Chẩn đoán: kênh, thiết bị, phiên bản, thời gian"]
    A --> F["Bảo vệ: người gặp lỗi thanh toán"]
    A --> G["Bảo vệ: hủy/hoàn, chi phí, hỗ trợ"]
    A --> H["Tin cậy đo lường: coverage, event trễ, phân nhóm"]
```

Chọn một số nhánh **có liên quan đến giả thuyết của thay đổi**. Ví dụ, nếu thử nghiệm chỉ thay cách trình bày bước xác nhận, tỷ lệ bắt đầu và tỷ lệ lỗi thanh toán thường đáng theo dõi hơn số lượt thích tin đăng. Đừng đưa mọi chỉ số trong công ty vào cùng một thử nghiệm.

### Bước 4. Thiết kế guardrail theo rủi ro dự đoán trước

Hãy hỏi “Nếu KPI tăng, điều gì vẫn khiến quyết định triển khai là sai?”. Với luồng B, câu trả lời có thể là:

- Người dùng gặp lỗi thanh toán nhiều hơn.
- Tỷ lệ đơn bị hủy hoặc hoàn tiền tăng.
- Đội chăm sóc nhận thêm nhiều yêu cầu hỗ trợ, chi phí xử lý tăng.
- Một nền tảng/nhóm khách quan trọng gặp lỗi dù trung bình chung có vẻ tốt.

Với mỗi rủi ro, chọn phép đo có thể truy xuất và **ngưỡng phản ứng đã được thống nhất trước khi nhìn kết quả**. Phân biệt: **ngưỡng cảnh báo để điều tra**, **ngưỡng dừng khẩn cấp**, **ngưỡng chấp nhận triển khai**; chúng có thể khác nhau tùy mức nghiêm trọng và độ chắc chắn của dữ liệu.

Đừng đặt ngưỡng chỉ để kết quả sau thử nghiệm “đạt”. Nếu dữ liệu guardrail ít sự kiện, cần tính toán cỡ mẫu và độ bất định đủ để loại trừ mức rủi ro không thể chấp nhận, hoặc chọn một cơ chế giám sát thận trọng hơn.

### Bước 5. Viết từ điển chỉ số và xác minh tính khả thi

Mỗi chỉ số quan trọng cần định nghĩa đến mức **người khác có thể độc lập truy vấn ra cùng một kết quả**. Trường dữ liệu tối thiểu:

| Thuộc tính | Cần ghi gì? |
|---|---|
| Tên và vai trò | KPI chính, chẩn đoán, guardrail hoặc chất lượng đo lường. |
| Đối tượng và đơn vị | Người dùng, phiên, đơn, ngày? Mỗi đối tượng được tính mấy lần? |
| Tử số/mẫu số | Điều kiện lọc và quy tắc xác định thành công/thất bại. |
| Thời gian | Mốc bắt đầu, độ dài cửa sổ, múi giờ và thời điểm đủ dữ liệu. |
| Nguồn và grain | Bảng/event, khóa liên kết, quy tắc xử lý trùng và dữ liệu đến muộn. |
| Phân khúc | Thiết bị, thị trường, kênh và phân khúc ưu tiên; cách xử lý `unknown`. |
| Hướng tốt/xấu | Tăng là tốt hay xấu; có trường hợp cần tối ưu theo khoảng không? |
| Ngưỡng/tiêu chí quyết định | Mức kỳ vọng, ngưỡng guardrail và cách tính độ bất định. |
| Chủ sở hữu | Ai duyệt định nghĩa, ai kiểm tra tracking và ai quyết định hành động? |

Đặc biệt, phải thống nhất **đơn vị ngẫu nhiên hóa** trong thử nghiệm A/B với **đơn vị phân tích**. Nếu phân nhóm theo người nhưng đếm nhiều phiên của cùng người như các quan sát độc lập, sai số chuẩn có thể bị ước lượng thấp. Một cách trực tiếp trong ví dụ là **tính các chỉ số chính ở cấp người**.

### Bước 6. Chốt cách đánh giá trước khi đọc kết quả

Với thử nghiệm, cần quyết định trước: giả thuyết chính, mục tiêu tối thiểu có ý nghĩa kinh doanh, số mẫu/thời gian cần thiết, cửa sổ kết quả, cách xử lý các trường hợp đủ điều kiện và thiếu dữ liệu, kiểm định hoặc khoảng tin cậy, quy tắc dừng và cách xử lý nhiều phép kiểm tra.

Điều này giúp hạn chế việc đổi chỉ số chính sau khi thấy kết quả, dừng sớm khi có dấu hiệu thuận lợi hoặc lựa chọn duy nhất phân khúc “đẹp” để kể thành câu chuyện thành công. Chỉ số chẩn đoán có thể mở ra giả thuyết mới, nhưng **kết quả khám phá sau khi nhìn dữ liệu cần được gắn nhãn khám phá**, thường phải kiểm chứng bằng dữ liệu/thử nghiệm tiếp theo.

## 4. Bộ chỉ số hoàn chỉnh cho thử nghiệm đặt chỗ

### 4.1. Bối cảnh và định nghĩa

**Tình huống và số liệu trong phần này hoàn toàn giả định để học tập**, không phải kết quả của một doanh nghiệp thực tế.

Nhóm sản phẩm muốn so sánh **luồng xác nhận đặt chỗ A (đang dùng)** với **B (đề xuất)**. Người dùng lần đầu bước vào luồng đủ điều kiện trong kỳ thử nghiệm được phân ngẫu nhiên **theo `user_id`** vào đúng một nhóm; mỗi người được tính một lần, kể cả khi quay lại nhiều lần. Giả sử quá trình phân nhóm và hiển thị luồng không gây lựa chọn lệch khác nhau giữa hai nhóm và các sự kiện tracking đã được kiểm chứng.

Các quy tắc giả định chung:

1. **Mẫu số:** Số `user_id` đủ điều kiện được phân nhóm khi lần đầu bước vào luồng thử nghiệm; các quy tắc loại trừ bot, tài khoản thử nghiệm hoặc lỗi kỹ thuật đã chốt **trước khi phân nhóm**. Một người chỉ thuộc A hoặc B.
2. **Mốc thời gian:** `first_exposure_at` của người dùng. Mọi kết quả được đo từ mốc này đến trước `first_exposure_at + 7 × 24 giờ`, cùng múi giờ/quy ước thời gian cho hai nhóm.
3. **KPI chính:** Người có ít nhất một đơn với `booking_status = completed` trong cửa sổ 7 ngày, chia cho tổng người đủ điều kiện. Trạng thái `completed` phải được chủ dữ liệu xác nhận là giao dịch thực, không phải chỉ nhấn nút.
4. **Chẩn đoán 1:** Người có ít nhất một sự kiện bắt đầu xác nhận (`checkout_started`) trong cửa sổ, chia cho tổng người đủ điều kiện.
5. **Chẩn đoán 2:** Trong số người đã bắt đầu xác nhận, tỷ lệ có đơn hoàn tất trong cùng cửa sổ. Giả sử mọi người hoàn tất đều có sự kiện bắt đầu xác nhận hợp lệ; nếu không, phải điều tra đo lường và sửa định nghĩa.
6. **Guardrail chính:** Người có ít nhất một sự kiện lỗi thanh toán xác thực (`payment_error`) trong cửa sổ 7 ngày, chia cho tổng người đủ điều kiện. Một người lỗi nhiều lần vẫn chỉ được tính một lần.
7. **Mức giới hạn giả định:** Mức tăng tuyệt đối của guardrail B so với A **không quá 0,5 điểm phần trăm**. Đây là ràng buộc minh họa được giả định đã thống nhất trước thử nghiệm.
8. **Độ trưởng thành:** Mỗi người được đưa vào phân tích khi đã hoàn tất 7 ngày theo dõi và dữ liệu đã qua thời gian nạp trễ được xác minh. Không coi người chưa đủ cửa sổ là không chuyển đổi.

**Lưu ý về diễn giải:** Guardrail “người gặp lỗi” có mẫu số là **tất cả người dùng đủ điều kiện**; nếu tính “số lỗi trên mỗi lần thanh toán”, đó là chỉ số khác, có thể đổi do số lần thử thay đổi. Cả hai có thể hữu ích nhưng không được thay thế nhau khi chưa thảo luận.

### 4.2. Từ điển chỉ số rút gọn

| Chỉ số | Vai trò | Tử số | Mẫu số | Hướng kỳ vọng |
|---|---|---|---|---|
| Người có đơn hoàn tất trong 7 ngày | **KPI chính** | Người có ≥1 đơn `completed` trong 7 ngày | Người đủ điều kiện được phân nhóm | Tăng |
| Người bắt đầu xác nhận trong 7 ngày | **Chẩn đoán** | Người có ≥1 `checkout_started` | Người đủ điều kiện được phân nhóm | Có thể tăng theo giả thuyết; cần xem KPI |
| Hoàn tất trong số người bắt đầu xác nhận | **Chẩn đoán** | Người bắt đầu và có ≥1 đơn `completed` | Người có ≥1 `checkout_started` | Theo dõi, không kết luận nhân quả từ tỷ lệ có điều kiện |
| Người gặp lỗi thanh toán trong 7 ngày | **Guardrail** | Người có ≥1 `payment_error` | Người đủ điều kiện được phân nhóm | Không tăng quá ngưỡng đã chốt |
| Sự kiện bị thiếu, đến muộn hoặc không khớp `user_id` | **Kiểm soát chất lượng** | Bản ghi nghi vấn theo loại lỗi | Tổng bản ghi/phạm vi tương ứng | Đủ độ tin cậy để so sánh A/B |

### 4.3. Bảng dữ liệu minh họa

Giả sử dữ liệu sau khi đã làm sạch, khử trùng lặp theo người và xác nhận cửa sổ đủ trưởng thành như sau:

| Đại lượng | Nhóm A | Nhóm B |
|---|---:|---:|
| Người đủ điều kiện được phân nhóm | 10.000 | 10.000 |
| Người bắt đầu xác nhận trong 7 ngày | 2.500 | 2.800 |
| Người có ≥1 đơn hoàn tất trong 7 ngày | 1.000 | 1.100 |
| Người gặp ≥1 lỗi thanh toán trong 7 ngày | 200 | 350 |

Từ các số đếm trên:

| Chỉ số | A | B | Chênh lệch B − A |
|---|---:|---:|---:|
| **KPI chính – hoàn tất đơn** | 10,0% | 11,0% | **+1,0 điểm phần trăm** |
| Chẩn đoán – bắt đầu xác nhận | 25,0% | 28,0% | +3,0 điểm phần trăm |
| Chẩn đoán – hoàn tất trong nhóm bắt đầu | 40,0% | ≈39,3% | ≈−0,7 điểm phần trăm |
| **Guardrail – gặp lỗi thanh toán** | 2,0% | 3,5% | **+1,5 điểm phần trăm** |

Kiểm tra phép tính:

\[
\begin{aligned}
\text{KPI}_A &= 1000/10000 = 10,0\%,\\
\text{KPI}_B &= 1100/10000 = 11,0\%,\\
\Delta\text{KPI} &= 11,0\%-10,0\%=+1,0\text{ điểm phần trăm}. 
\end{aligned}
\]

KPI chính tăng **10% tương đối** so với mức 10% ban đầu: `(11% − 10%)/10% = 10%`. Đừng nhầm mức tăng **1,0 điểm phần trăm** với tăng **1% tương đối**.

Chỉ số chẩn đoán bắt đầu xác nhận tăng từ `2.500/10.000 = 25%` lên `2.800/10.000 = 28%`. Trong số người bắt đầu, A có `1.000/2.500 = 40%` hoàn tất, B có `1.100/2.800 ≈ 39,3%`. Tỷ lệ có điều kiện này **giảm khoảng 0,7 điểm phần trăm** nhưng không chứng minh riêng bước xác nhận trở nên tệ hơn: nhóm đã bắt đầu là một tập con được chọn **sau khi chịu tác động của phiên bản**, nên thành phần hai tập có thể khác nhau.

Guardrail gặp lỗi thanh toán tăng từ `200/10.000 = 2,0%` lên `350/10.000 = 3,5%`, tương đương tăng **1,5 điểm phần trăm** hay **75% tương đối** so với A. Mức chênh lệch quan sát vượt ngưỡng minh họa **+0,5 điểm phần trăm**.

### 4.4. Độ bất định và quyết định triển khai

Nếu xem đây là thử nghiệm ngẫu nhiên hợp lệ ở cấp người, các người dùng đủ điều kiện độc lập giữa hai nhóm, không có sai lệch phân nhóm hoặc đo lường và các quan sát đã trưởng thành, ta có thể ước lượng khoảng tin cậy xấp xỉ bằng mô hình nhị thức:

\[
SE(\hat p_B-\hat p_A)=
\sqrt{\frac{\hat p_A(1-\hat p_A)}{n_A}
+\frac{\hat p_B(1-\hat p_B)}{n_B}}.
\]

Áp dụng công thức gần đúng `chênh lệch ± 1,96 × SE` để **minh họa**:

- Với KPI chính **11% − 10% = +1,0 điểm phần trăm**, khoảng tin cậy 95% xấp xỉ **+0,15 đến +1,85 điểm phần trăm**.
- Với guardrail lỗi thanh toán **3,5% − 2,0% = +1,5 điểm phần trăm**, khoảng tin cậy 95% xấp xỉ **+1,05 đến +1,95 điểm phần trăm**.

Đây là phép xấp xỉ cho dữ liệu giả định, **chưa thay thế kế hoạch kiểm định, cỡ mẫu, quy tắc dừng hay hiệu chỉnh khi có nhiều phép kiểm tra**. Nếu dữ liệu có người dùng liên quan theo cụm, nhiều lần phân nhóm, sai lệch chọn mẫu hoặc kiểm tra nhiều lần trong quá trình chạy, cần dùng phương pháp đánh giá phù hợp thay vì mặc nhiên áp dụng công thức đơn giản.

**Diễn giải theo quyết định đã đặt trước:** KPI chính có dấu hiệu cải thiện, nhưng guardrail lỗi thanh toán **xấu đi rõ rệt** và vượt mức tối đa chấp nhận theo giả định. Vì vậy **không nên triển khai đại trà B trên cơ sở các số liệu này**. Cần xác minh logging lỗi, điều tra phiên bản/thiết bị và sửa nguyên nhân; sau đó kiểm chứng lại theo kế hoạch đã thống nhất. Quyết định không thể chỉ dựa vào câu “KPI đã tăng 10%”.

Một guardrail bị vi phạm nghiêm trọng có thể dẫn đến **dừng thử nghiệm ngay** theo quy trình an toàn đã phê duyệt; việc chờ đủ cỡ mẫu cho KPI chính không phải lý do để bỏ qua rủi ro đã biết. Ngược lại, một thay đổi guardrail nhỏ với khoảng tin cậy rộng chưa phải bằng chứng “an toàn tuyệt đối”; cần đối chiếu giới hạn rủi ro và sức mạnh thống kê.

### 4.5. Minh họa phép tính bằng Python

Đoạn mã sau dùng dữ liệu **đã tổng hợp giả định** ở trên. Trong dự án thực, dữ liệu gốc cần được kiểm tra tính hợp lệ của phân nhóm, khử trùng lặp người dùng, thời gian theo dõi, event bị mất và trạng thái đơn trước khi tổng hợp.

```python
import pandas as pd

summary = pd.DataFrame([
    {"variant": "A", "users": 10000, "started": 2500,
     "completed": 1000, "payment_error_users": 200},
    {"variant": "B", "users": 10000, "started": 2800,
     "completed": 1100, "payment_error_users": 350},
]).set_index("variant")

assert (summary[["started", "completed", "payment_error_users"]] >= 0).all().all()
assert (summary["completed"] <= summary["started"]).all()
assert (summary[["started", "payment_error_users"]].le(summary["users"], axis=0)).all().all()

summary["booking_rate"] = summary["completed"] / summary["users"]
summary["start_rate"] = summary["started"] / summary["users"]
summary["completion_given_start"] = summary["completed"] / summary["started"]
summary["error_rate"] = summary["payment_error_users"] / summary["users"]

kpi_delta_pp = 100 * (summary.loc["B", "booking_rate"]
                      - summary.loc["A", "booking_rate"])
error_delta_pp = 100 * (summary.loc["B", "error_rate"]
                        - summary.loc["A", "error_rate"])

# Ngưỡng giả định đã được thống nhất trước khi xem kết quả.
max_acceptable_error_increase_pp = 0.5
guardrail_breached_point_estimate = (
    error_delta_pp > max_acceptable_error_increase_pp
)

print(summary[["booking_rate", "start_rate",
               "completion_given_start", "error_rate"]].round(4))
print(f"KPI B - A: {kpi_delta_pp:+.1f} điểm phần trăm")       # +1.0
print(f"Guardrail B - A: {error_delta_pp:+.1f} điểm phần trăm") # +1.5
print("Guardrail vượt ngưỡng theo ước lượng điểm:",
      guardrail_breached_point_estimate)  # True
```

`guardrail_breached_point_estimate` **chỉ so sánh số điểm ước lượng**, không tính khoảng tin cậy, kiểm tra tracking hay thay thế một quy tắc quyết định thử nghiệm đã định trước. Có thể dùng R với các phép nhóm và tính tỷ lệ tương đương. Tính đúng công thức là cần thiết nhưng chưa bảo đảm dữ liệu và suy luận đúng.

## 5. Chọn mẫu số, cửa sổ và cách tổng hợp để tránh sai KPI

### 5.1. Số đếm và tỷ lệ trả lời các câu hỏi khác nhau

Nếu lượt đặt chỗ tăng từ 1.000 lên 1.100 nhưng số người đủ điều kiện tăng từ 10.000 lên 15.000, **số hoàn tất tăng** còn **tỷ lệ hoàn tất giảm** từ 10,0% xuống khoảng 7,3%. Vì vậy luôn báo **tử số, mẫu số, tỷ lệ và phạm vi** thay vì chỉ đưa phần trăm.

Khi tổng hợp các phân khúc, phải dùng **bình quân có trọng số theo mẫu số**, không lấy trung bình đơn giản của các tỷ lệ nhóm có quy mô khác nhau:

\[
\text{Tỷ lệ chung}=
\frac{\sum_g\text{Số người hoàn tất trong nhóm }g}
{\sum_g\text{Số người đủ điều kiện trong nhóm }g}.
\]

Một thay đổi cơ cấu kênh có thể làm KPI tổng biến động dù tỷ lệ trong từng kênh ổn định. Cần phân biệt phần do **tỷ trọng nhóm** và phần do **hiệu quả trong nhóm**, đồng thời xem cỡ mẫu và yếu tố gây nhiễu trước khi diễn giải nguyên nhân.

### 5.2. Theo người, theo phiên và theo đơn không thay thế nhau

- `1.000 người hoàn tất / 10.000 người đủ điều kiện` là tỷ lệ theo **người**.
- `1.200 phiên có đơn / 20.000 phiên` là tỷ lệ theo **phiên**.
- `1.100 đơn hoàn tất / 1.500 đơn đã tạo` là tỷ lệ theo **đơn**.

Ba tỷ lệ đo các bước khác nhau. Không được so sánh trực tiếp nếu mẫu số thay đổi hoặc dùng `COUNT(*)` trên bảng JOIN một người có nhiều phiên/đơn. Với thử nghiệm phân nhóm theo người, chỉ số chính theo **người dùng** thường đơn giản hơn cho suy luận; nếu chọn theo phiên, cần xử lý các phiên lặp của cùng người.

### 5.3. Chỉ số trung gian có thể tăng trong khi giá trị giảm

Một luồng yêu cầu người dùng nhấn lại nút xác nhận có thể tăng số click mà không tăng số người hoàn tất. Một chương trình trợ giá có thể tăng số đơn nhưng giảm lợi nhuận đóng góp sau khi trừ chi phí. Tỷ lệ hoàn tất trong số người bắt đầu có thể thay đổi do cơ cấu những người bắt đầu khác nhau. Vì vậy KPI chính phải gắn với **giá trị cần tạo**, còn chẩn đoán giúp hiểu hành trình, guardrail giúp bảo vệ chất lượng.

### 5.4. Cửa sổ đo và độ trễ dữ liệu phải nhất quán

Trong ví dụ thử nghiệm, “trong vòng 7 ngày” được quy định là **7 × 24 giờ kể từ lần phân nhóm đầu tiên**. Nếu nhóm A theo dõi 7 ngày nhưng nhóm B mới được theo dõi 3 ngày, B có thể trông kém chỉ vì dữ liệu chưa trưởng thành. Cần chờ đủ cửa sổ cho tất cả đối tượng được đưa vào phân tích hoặc sử dụng phương pháp xử lý dữ liệu chưa đủ thời gian có cơ sở thống kê.

Chỉ số **hủy đơn trong 14 ngày sau hoàn tất** có thể là guardrail bổ sung, nhưng cần cửa sổ dài hơn chỉ số hoàn tất 7 ngày. Nếu một người hoàn tất vào ngày thứ 7 sau lần phân nhóm, kết quả hủy có thể chỉ trưởng thành **21 ngày sau lần phân nhóm** cộng độ trễ xử lý. Không được diễn giải “chưa thấy hủy” thành “không có hủy” khi chưa đủ cửa sổ.

### 5.5. Kiểm tra đo lường trước khi diễn giải chênh lệch

Đối với A/B test, cần tối thiểu:

- Phân nhóm ổn định theo định danh và không bị lẫn A/B, người thuộc hai nhóm không được tính trùng.
- Đối soát số người được gán và số người đủ điều kiện theo thiết kế; kiểm tra **sample ratio mismatch (SRM)** khi tỷ lệ chia nhóm thực tế lệch bất thường so với tỷ lệ dự kiến.
- Xác minh `completed`, `checkout_started`, `payment_error` được ghi **nhất quán giữa hai phiên bản**; nếu B phát thêm event lỗi chi tiết mà A không có, mức tăng guardrail có thể là thay đổi logging.
- Chốt mốc phân nhóm, múi giờ và độ trễ nạp dữ liệu; loại bỏ tài khoản thử nghiệm theo quy tắc đã thống nhất.
- Kiểm tra phân khúc và nhóm `unknown`; không dùng các loại trừ phát sinh sau thử nghiệm để chọn ra kết quả đẹp hơn.

Nếu tracking hoặc phân nhóm có lỗi lớn, trạng thái đúng có thể là **“chưa đủ dữ liệu đáng tin để kết luận”**, ngay cả khi công thức tính KPI có vẻ nhất quán.

## 6. Thiết kế dashboard hoặc báo cáo phục vụ quyết định

Không cần đưa hàng chục biểu đồ lên trang đầu. Một báo cáo thử nghiệm hoặc đánh giá thay đổi có thể sắp xếp theo trình tự đọc:

1. **Quyết định, đối tượng và khoảng thời gian:** Có nên triển khai B? Ai được phân nhóm, theo dõi đến thời điểm nào?
2. **KPI chính:** Số người, tỷ lệ A/B, chênh lệch tuyệt đối và tương đối, khoảng tin cậy hoặc bằng chứng thống kê phù hợp.
3. **Guardrail ưu tiên:** Cùng một cấu trúc A/B, ngưỡng đã chốt và trạng thái rủi ro, đặc biệt các vấn đề cần dừng hoặc điều tra.
4. **Chẩn đoán:** Cây phễu và một số phân khúc liên quan đến giả thuyết; tách kết quả khám phá với kết quả đã dự kiến.
5. **Chất lượng dữ liệu và giới hạn:** Sample ratio, event missing, độ trễ, cửa sổ trưởng thành, các khả năng gây thiên lệch.
6. **Khuyến nghị hành động:** Tiếp tục, tạm dừng, sửa lỗi, kiểm chứng lại hay thu hẹp phạm vi; lý do dựa trên bộ chỉ số.

Với kết quả minh họa, câu kết luận phù hợp là:

> “Phiên bản B tăng tỷ lệ người có đơn hoàn tất trong 7 ngày từ 10,0% lên 11,0% (+1,0 điểm phần trăm). Tuy nhiên, tỷ lệ người gặp lỗi thanh toán tăng từ 2,0% lên 3,5% (+1,5 điểm phần trăm), vượt giới hạn giả định +0,5 điểm phần trăm. Cần xác minh tracking, điều tra và xử lý lỗi trước khi cân nhắc triển khai đại trà; chỉ số chẩn đoán gợi ý nhiều người bắt đầu xác nhận hơn nhưng chưa chứng minh nguyên nhân.”

Phần đầu của kết luận dựa trên **chênh lệch số liệu**, phần sau là **quyết định có điều kiện theo guardrail**. Nếu không có phân nhóm ngẫu nhiên hợp lệ, phải thay lời diễn giải “phiên bản B tăng...” bằng cách nói thận trọng hơn như “nhóm sử dụng B có tỷ lệ cao hơn” và làm rõ giới hạn suy luận nhân quả.

## 7. Những sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách xử lý |
|---|---|---|
| Chọn lượt click làm KPI vì dữ liệu có sẵn | Click tăng có thể không tạo giao dịch thành công. | Chọn outcome gắn với giá trị, dùng click để chẩn đoán. |
| Tối đa hóa tỷ lệ chuyển đổi mà không có guardrail | Có thể tăng lỗi, hủy, chi phí hoặc khiếu nại. | Xác định rủi ro và ngưỡng chấp nhận trước khi thử nghiệm. |
| Dùng số đơn và tỷ lệ người dùng như một KPI | Khác đơn vị và mẫu số; thay đổi hành vi lặp làm lệch so sánh. | Định nghĩa grain/tử số/mẫu số và báo số đếm đi kèm. |
| Xem tỷ lệ hoàn tất trong nhóm bắt đầu là bằng chứng nhân quả | Tập người bắt đầu được chọn sau tác động và có thể khác giữa nhóm. | Dùng để chẩn đoán, kiểm chứng cơ chế bằng thiết kế phù hợp. |
| Đổi ngưỡng guardrail sau khi xem kết quả | Dẫn đến quyết định thiên lệch, khó tái lập. | Chốt ngưỡng, quy tắc dừng và chủ sở hữu trước khi chạy. |
| Chỉ báo giá trị p cho một chỉ số | Bỏ qua độ lớn hiệu ứng, độ bất định, chi phí và tác dụng phụ. | Báo chênh lệch, khoảng tin cậy và ngưỡng ý nghĩa kinh doanh. |
| Đo hàng trăm chỉ số rồi tìm nhóm thắng | Tăng cơ hội phát hiện ngẫu nhiên. | Giới hạn chỉ số xác nhận chính, ghi nhãn phân tích khám phá, kiểm chứng lại. |
| Coi guardrail không phát cảnh báo là an toàn | Có thể thiếu event, chưa đủ cửa sổ hoặc cỡ mẫu. | Audit chất lượng dữ liệu, theo dõi độ trễ và độ bất định. |
| Lấy trung bình các tỷ lệ phân khúc mà quên trọng số | Sai tỷ lệ chung khi quy mô nhóm khác nhau. | Tổng tử số và tổng mẫu số cùng định nghĩa. |
| Đánh giá chỉ số phụ sau vài ngày nhưng chỉ số chính cần 7 ngày | Kết quả không cùng mức trưởng thành. | Chốt cửa sổ và ngày đủ dữ liệu cho từng chỉ số. |

## 8. Bài tập tự luyện

### Bài 1 — Phân vai trò chỉ số

Một đội muốn rút ngắn quy trình thuê để tăng số người hoàn tất giao dịch. Họ đề xuất bốn chỉ số: (a) số lượt nhấn “Tiếp tục”; (b) tỷ lệ người có đơn hoàn tất trong 7 ngày; (c) tỷ lệ người gặp lỗi xác thực thanh toán; (d) tỷ lệ người bắt đầu nhập thông tin thuê.

Hãy chọn **một chỉ số kết quả chính**, **hai chỉ số chẩn đoán** và **một chỉ số bảo vệ**. Nêu lý do và cho biết chỉ số nào cần ngưỡng rủi ro đã chốt.

### Bài 2 — Phân biệt điểm phần trăm với thay đổi tương đối

Nhóm A có 800 người hoàn tất trên 8.000 người đủ điều kiện; nhóm B có 990 người hoàn tất trên 9.000 người đủ điều kiện. Tính tỷ lệ từng nhóm, chênh lệch theo **điểm phần trăm** và tăng trưởng tương đối của B so với A. Vì sao chỉ báo “B có nhiều hơn 190 người hoàn tất” chưa đủ để quyết định?

### Bài 3 — Xử lý xung đột KPI và guardrail

Giữ nguyên bảng số liệu A/B ở mục 4.3. Một người quản lý muốn triển khai B vì KPI hoàn tất đơn tăng +1,0 điểm phần trăm. Hãy viết **khuyến nghị hai đến ba câu** dựa trên guardrail tăng +1,5 điểm phần trăm và ngưỡng giả định +0,5 điểm phần trăm.

### Bài 4 — Mẫu số và cửa sổ

Một dashboard dùng mẫu số “người đã bắt đầu thanh toán” để tính tỷ lệ chuyển đổi, trong khi tài liệu thử nghiệm định nghĩa mẫu số là “mọi người đủ điều kiện được phân nhóm”. Một nhóm khác tính lỗi thanh toán theo số lần xảy ra lỗi, không phải số người gặp lỗi. Nêu hai rủi ro nếu các tỷ lệ này được so sánh như cùng chỉ số. Cần bổ sung trường gì vào từ điển chỉ số?

### Bài 5 — Chọn guardrail dài hạn

Một thử nghiệm tăng số đơn hoàn tất trong 7 ngày nhưng nhóm sản phẩm lo tăng hủy/hoàn tiền trong 14 ngày sau khi hoàn tất. Nếu một người có thể hoàn tất đơn vào gần cuối ngày thứ 7 sau phân nhóm, cần quan sát kết quả hủy tối thiểu đến khi nào (bỏ qua độ trễ dữ liệu)? Vì sao không dùng dữ liệu chỉ đến ngày thứ 7 để khẳng định guardrail đạt?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** (b) là KPI chính do gắn với kết quả hoàn tất. (a) và (d) là chỉ số chẩn đoán trong phễu; cần định nghĩa lượt nhấn theo số lần hay theo người để tránh đếm lặp. (c) là guardrail vì lỗi thanh toán có thể làm xấu trải nghiệm; cần ngưỡng và hành động khi vượt ngưỡng. Đây là lựa chọn theo mục tiêu giả định của bài, có thể khác nếu quyết định nghiệp vụ thay đổi.

**Bài 2.** A = `800/8.000 = 10,0%`; B = `990/9.000 = 11,0%`. Chênh lệch **+1,0 điểm phần trăm**, tăng **10% tương đối** so với A. Chỉ nhìn số người hoàn tất tăng 190 không tính đến việc nhóm B có mẫu số lớn hơn 1.000 người; ngoài ra còn phải kiểm tra tính so sánh và guardrail trước khi quyết định.

**Bài 3.** Ví dụ: “Tỷ lệ hoàn tất B cao hơn A +1,0 điểm phần trăm, nhưng tỷ lệ người gặp lỗi thanh toán cũng tăng +1,5 điểm phần trăm, vượt giới hạn chấp nhận giả định +0,5 điểm phần trăm. Chưa triển khai đại trà B; ưu tiên kiểm tra ghi nhận lỗi, xác định nguyên nhân và thử nghiệm lại sau khi khắc phục.” Nếu event hoặc phân nhóm sai, cần sửa đo lường trước khi suy luận.

**Bài 4.** Mẫu số “đã bắt đầu” chọn một tập con sau tác động, dễ thay đổi cơ cấu và không trả lời tỷ lệ trên toàn bộ người đủ điều kiện. Đếm **số lần lỗi** khác với **số người gặp lỗi**, một người có thể có nhiều lỗi. Từ điển phải ghi đơn vị quan sát, điều kiện mẫu, tử số, mẫu số, quy tắc đếm trùng, cửa sổ thời gian và nguồn event.

**Bài 5.** Cần dữ liệu đến gần **ngày thứ 21 sau phân nhóm** (7 ngày để có thể hoàn tất và thêm 14 ngày theo dõi hủy sau hoàn tất), cộng thêm độ trễ nguồn nếu có. Dữ liệu đến ngày thứ 7 chưa quan sát đủ thời gian để biết hủy về sau; vắng sự kiện hủy lúc đó không chứng minh đơn không bị hủy.

</details>

## Ghi nhớ

**KPI/chỉ số kết quả chính** cho biết mục tiêu quan trọng đã được cải thiện đến đâu; **chỉ số chẩn đoán** cho biết nên điều tra những bước hoặc phân khúc nào; **chỉ số bảo vệ** cho biết có rủi ro hoặc tác dụng phụ vượt giới hạn hay không. Chọn bộ chỉ số từ **quyết định kinh doanh**, định nghĩa đúng tử số, mẫu số, grain và thời gian, kiểm tra dữ liệu và chốt ngưỡng trước khi xem kết quả. Một thay đổi chỉ đáng triển khai khi **lợi ích có bằng chứng phù hợp và rủi ro trong giới hạn chấp nhận**.
