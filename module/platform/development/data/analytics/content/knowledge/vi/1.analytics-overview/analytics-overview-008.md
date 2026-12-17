# Giới hạn của dữ liệu và trách nhiệm khi truyền đạt kết luận

Trong **phân tích dữ liệu (DATA_ANALYTICS)**, một bảng số liệu chính xác về mặt tính toán vẫn có thể dẫn đến quyết định sai nếu dữ liệu không phản ánh đúng đối tượng cần nghiên cứu hoặc kết luận vượt quá điều mà phương pháp cho phép. Phân tích dữ liệu có trách nhiệm là quá trình **chuyển câu hỏi kinh doanh thành kế hoạch phân tích**, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, đánh giá thử nghiệm, phân khúc và dự báo, rồi trình bày cả **bằng chứng, giới hạn và mức độ bất định** trước khi khuyến nghị hành động.

Bài học thuộc chương **Tổng quan phân tích**, tập trung vào việc nhận diện giới hạn của dữ liệu và truyền đạt kết luận sao cho người nhận có thể đánh giá mức độ tin cậy, điều kiện áp dụng và rủi ro của quyết định. Nguyên tắc xuyên suốt: **nói đúng điều dữ liệu cho thấy, nói rõ điều dữ liệu chưa cho phép khẳng định**.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt **số liệu quan sát được**, **ước lượng**, **diễn giải** và **khuyến nghị**.
2. Nhận diện các giới hạn liên quan đến phạm vi bao phủ, chất lượng đo lường, dữ liệu thiếu, chọn mẫu, thời gian, yếu tố nhiễu và sai số thống kê.
3. Giải thích vì sao tương quan hoặc chênh lệch trước–sau **không tự chứng minh quan hệ nhân quả**.
4. Diễn đạt kết quả phân tích kèm mẫu số, thời gian, giả định, bất định và tác động đến quyết định.
5. Áp dụng các nguyên tắc bảo mật, công bằng và khả năng truy vết khi công bố kết quả.

## 2. Một con số có thể đúng nhưng câu chuyện đi kèm lại sai

Giả sử nhóm sản phẩm hỏi: **“Giao diện mới có giúp tăng tỷ lệ phiên truy cập tạo được đặt chỗ không?”** Một báo cáo cho thấy tỷ lệ tăng từ 8% lên 16% sau khi giao diện mới xuất hiện. Phép chia có thể hoàn toàn đúng, nhưng chưa đủ để nói **“giao diện mới làm tỷ lệ chuyển đổi tăng gấp đôi”**.

Trước khi diễn giải, cần làm rõ bốn tầng thông tin:

| Tầng | Ví dụ phát biểu | Điều phải kiểm tra |
| --- | --- | --- |
| **Quan sát** | “Ở giai đoạn sau, 160/1.000 phiên có ít nhất một đặt chỗ.” | Phiên là gì? Dữ liệu có đủ và đúng không? Có phiên bị ghi lặp không? |
| **Ước lượng** | “Tỷ lệ chuyển đổi quan sát được là 16%.” | Mẫu số, phạm vi, mức bất định, đại diện cho nhóm nào? |
| **Diễn giải** | “Tỷ lệ cao hơn có thể liên quan đến thay đổi giao diện.” | Có yếu tố cùng thay đổi: kênh truy cập, mùa vụ, giá, chiến dịch? |
| **Khuyến nghị** | “Nên thử nghiệm ngẫu nhiên trước khi triển khai rộng.” | Chi phí, lợi ích, rủi ro và bằng chứng còn thiếu là gì? |

**Tỷ lệ, số tuyệt đối và đơn vị phân tích phải đi cùng nhau.** “Tăng 8 điểm phần trăm” là chênh lệch từ 8% lên 16%; “tăng tương đối 100%” là lấy 8 điểm chia cho mức gốc 8%. Hai cách diễn đạt này đúng về toán học nhưng trả lời những câu hỏi khác nhau. Không nên dùng riêng từ “tăng 100%” khi chưa giải thích nền so sánh.

## 3. Những giới hạn cần kiểm tra trước khi phân tích

### 3.1. Đối tượng đích và phạm vi bao phủ

Một nguồn dữ liệu thường chỉ mô tả **những gì hệ thống ghi nhận được**, không nhất thiết toàn bộ khách hàng hay thị trường. Chẳng hạn, nhật ký ứng dụng có thể không ghi được người chặn theo dõi, người chưa đăng nhập, phiên ngoại tuyến hoặc người từ một phiên bản cũ. Khảo sát tự nguyện có thể nhận nhiều câu trả lời từ nhóm quan tâm mạnh đến sản phẩm hơn nhóm ít sử dụng.

Trước khi suy rộng, hãy xác định:

- **Quần thể đích:** quyết định áp dụng cho ai (mọi khách hàng, khách mới, người sử dụng tại một khu vực…)?
- **Khung quan sát:** nguồn dữ liệu thực tế bao gồm ai, từ nền tảng và thời điểm nào?
- **Đơn vị:** người dùng, phiên, giao dịch, tài khoản hay ngày? Một người có thể tạo nhiều phiên; các quan sát khi đó không tự động độc lập.
- **Điều kiện loại trừ:** loại bot, giao dịch hủy, dữ liệu thử nghiệm, đơn bất thường bằng quy tắc nào?

Nếu mẫu chỉ có người dùng iOS đăng nhập, kết luận không được tự động viết thành “tất cả người dùng”. Nếu thiếu một nhóm đủ lớn, cần nêu giới hạn áp dụng và tìm nguồn bổ sung khi phù hợp.

### 3.2. Chất lượng đo lường và định nghĩa chỉ số

Dữ liệu lớn không bù được cho chỉ số đo sai. Một sự kiện `booking_success` có thể được ghi hai lần sau khi ứng dụng gửi lại yêu cầu; một bản ghi thanh toán có thể thành công nhưng đặt chỗ bị hủy; dấu thời gian có thể thuộc các múi giờ khác nhau.

Với mỗi chỉ số cần có **định nghĩa vận hành**: công thức, tử số, mẫu số, đơn vị phân tích, khoảng thời gian, múi giờ, điều kiện đủ tư cách, quy tắc khử trùng lặp và nguồn dữ liệu. Ví dụ:

> **Tỷ lệ chuyển đổi phiên sang đặt chỗ** = số phiên hợp lệ có **ít nhất một** đặt chỗ thành công / tổng số phiên hợp lệ trong cùng khoảng thời gian; đếm mỗi phiên đúng một lần, theo múi giờ và quy tắc loại trừ đã công bố.

Cần kiểm tra tính hợp lệ của mã sự kiện, sự nhất quán khi nối bảng, độ trễ đồng bộ, số bản ghi thiếu khóa và thay đổi cách gắn tracking qua các phiên bản. Khi một KPI đổi định nghĩa, số của hai thời kỳ có thể **không so sánh trực tiếp được**, dù biểu đồ có đường liên tục.

### 3.3. Dữ liệu thiếu không nhất thiết thiếu ngẫu nhiên

Ba cơ chế thường được dùng để suy nghĩ về dữ liệu thiếu:

| Cơ chế | Ý nghĩa | Ví dụ và hệ quả |
| --- | --- | --- |
| **MCAR** (thiếu hoàn toàn ngẫu nhiên) | Xác suất thiếu không phụ thuộc vào giá trị quan sát được hay không quan sát được. | Một lỗi ngẫu nhiên làm mất một số bản ghi; số mẫu giảm nhưng thiên lệch do mất dữ liệu có thể nhỏ nếu giả định thực sự đúng. |
| **MAR** (thiếu ngẫu nhiên có điều kiện) | Sau khi xét các biến đã quan sát, xác suất thiếu không còn phụ thuộc vào giá trị đang thiếu. | Khách ở một số phiên bản ứng dụng ít trả lời khảo sát hơn; có thể hiệu chỉnh nếu có thông tin phiên bản phù hợp và giả định hợp lý. |
| **MNAR** (thiếu không ngẫu nhiên) | Xác suất thiếu vẫn liên quan đến giá trị bị thiếu sau khi xét các biến quan sát. | Khách rất không hài lòng chủ động tránh trả lời câu hỏi mức hài lòng; kết quả từ người trả lời dễ quá lạc quan. |

Không thể suy ra cơ chế thiếu chỉ bằng việc nhìn số ô trống. Hãy báo cáo **tỷ lệ thiếu theo nhóm, theo thời gian, theo trường dữ liệu**, so sánh với nguồn khác và phân tích độ nhạy dưới vài giả định hợp lý. Điền giá trị trung bình hoặc loại toàn bộ hàng thiếu là một quyết định phân tích cần biện minh; cách đó có thể làm méo phân phối hoặc gây thiên lệch.

### 3.4. Chọn mẫu, yếu tố nhiễu và khả năng so sánh

**Thiên lệch chọn mẫu** xuất hiện khi cơ chế vào bộ dữ liệu liên quan đến kết quả. Ví dụ, chỉ khảo sát những người hoàn tất đặt chỗ sẽ bỏ sót trải nghiệm của người thất bại ở bước thanh toán.

**Yếu tố nhiễu** là biến có liên quan cả đến yếu tố đang nghiên cứu và kết quả. Khi xem xét giao diện mới, các biến như nguồn truy cập, ngày trong tuần, giá, chương trình ưu đãi hoặc nhu cầu theo mùa có thể tạo ra chênh lệch quan sát. **Phân khúc** là một cách kiểm tra, nhưng chia nhỏ dữ liệu cũng tạo nhiều so sánh và tăng bất định; không phải cứ “kiểm soát thêm thật nhiều biến” là giải quyết được mọi thiên lệch.

Khi phân tích **thử nghiệm A/B**, kiểm tra đơn vị ngẫu nhiên hóa, tính cân bằng nhóm, khả năng một người bị phân vào hai biến thể, sự kiện đo lường và hiện tượng can thiệp chéo. Với dữ liệu **quan sát**, cần nói rõ thiết kế, giả định và phương án kiểm tra độ nhạy trước khi đưa ra kết luận nhân quả.

### 3.5. Thời gian, sự lỗi thời và thay đổi môi trường

Một quan hệ trong dữ liệu quá khứ có thể thay đổi sau khi chính sách giá, hành vi khách hàng, sản phẩm hay quy trình ghi dữ liệu thay đổi. Cần phân biệt **thời điểm phát sinh sự kiện** với **thời điểm dữ liệu được ghi nhận/cập nhật**; một báo cáo gần ngày hiện tại vẫn có thể chưa đủ giao dịch hoàn tất do độ trễ.

Trong **dự báo**, cần xem xét thay đổi mùa vụ, xu hướng, ngoại lệ, khoảng thời gian huấn luyện và đánh giá trên giai đoạn *sau* thời điểm huấn luyện. Tránh **rò rỉ dữ liệu** (data leakage), chẳng hạn dùng trạng thái hủy đặt chỗ xảy ra sau thời điểm dự báo để dự đoán khả năng hủy tại thời điểm ban đầu. Dự báo là một ước lượng phụ thuộc giả định, không phải lời hứa về tương lai.

## 4. Ví dụ đầy đủ: khi tỷ lệ tổng tăng nhưng từng phân khúc đều giảm

Xét bộ dữ liệu **giả định để học tập** sau, trong đó “đặt chỗ” là số phiên có ít nhất một đặt chỗ thành công. Hai giai đoạn “Trước” và “Sau” **không được phân nhóm ngẫu nhiên**; chúng có cơ cấu kênh truy cập khác nhau.

| Kênh truy cập | Trước: phiên | Trước: phiên đặt chỗ | Trước: tỷ lệ | Sau: phiên | Sau: phiên đặt chỗ | Sau: tỷ lệ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Tự nhiên | 200 | 40 | 20% | 800 | 152 | 19% |
| Quảng cáo | 800 | 40 | 5% | 200 | 8 | 4% |
| **Tổng** | **1.000** | **80** | **8%** | **1.000** | **160** | **16%** |

**Nếu chỉ nhìn tổng**, tỷ lệ tăng từ 8% lên 16%, tức tăng **8 điểm phần trăm**. **Nếu nhìn từng kênh**, tỷ lệ của kênh tự nhiên giảm từ 20% xuống 19%; tỷ lệ của kênh quảng cáo giảm từ 5% xuống 4%. Kênh tự nhiên vốn có tỷ lệ chuyển đổi cao hơn, đồng thời tỷ trọng phiên của nó tăng từ 20% lên 80%. Sự thay đổi cơ cấu giải thích vì sao tỷ lệ tổng tăng dù tỷ lệ trong cả hai nhóm đều giảm. Đây là một ví dụ của **nghịch lý Simpson**.

Để so sánh công bằng hơn theo **cùng cơ cấu kênh**, có thể chuẩn hóa hai giai đoạn về tỷ trọng kênh ở giai đoạn “Trước” (20% tự nhiên, 80% quảng cáo):

\[
\begin{aligned}
p_{\text{Trước, chuẩn hóa}} &= 0{,}2\times 20\% + 0{,}8\times 5\% = 8\%,\\
p_{\text{Sau, chuẩn hóa}} &= 0{,}2\times 19\% + 0{,}8\times 4\% = 7\%.
\end{aligned}
\]

Theo cơ cấu tham chiếu này, tỷ lệ giảm **1 điểm phần trăm**. Chuẩn hóa giải quyết **một khác biệt đo được là cơ cấu kênh**; nó không loại trừ các yếu tố khác như mùa vụ, giá hay khác biệt trong chính người dùng của từng kênh.

Đoạn Python sau tính lại tỷ lệ quan sát và tỷ lệ chuẩn hóa từ đúng bảng trên:

```python
import pandas as pd

# Mỗi lượt đặt chỗ ở đây là một phiên có >= 1 đặt chỗ thành công.
data = pd.DataFrame([
    {"period": "Trước", "channel": "Tự nhiên", "sessions": 200, "converted": 40},
    {"period": "Trước", "channel": "Quảng cáo", "sessions": 800, "converted": 40},
    {"period": "Sau", "channel": "Tự nhiên", "sessions": 800, "converted": 152},
    {"period": "Sau", "channel": "Quảng cáo", "sessions": 200, "converted": 8},
])

data["rate"] = data["converted"] / data["sessions"]

# Tỷ lệ tổng quan sát được (weighted by số phiên thực tế mỗi kỳ).
totals = data.groupby("period")[['sessions', 'converted']].sum()
totals["rate"] = totals["converted"] / totals["sessions"]

# Cố định tỷ trọng kênh theo giai đoạn Trước.
reference = data.loc[data["period"] == "Trước"].set_index("channel")
weights = reference["sessions"] / reference["sessions"].sum()
by_channel = data.pivot(index="channel", columns="period", values="rate")
standardized = by_channel.mul(weights, axis="index").sum(axis="index")

print("Tỷ lệ quan sát:", totals["rate"].to_dict())
print("Tỷ lệ chuẩn hóa:", standardized.to_dict())
# Tỷ lệ quan sát: {'Sau': 0.16, 'Trước': 0.08}
# Tỷ lệ chuẩn hóa: {'Sau': 0.07, 'Trước': 0.08}
```

Trong R, có thể thực hiện cùng cách tính bằng cách tổng hợp `converted` và `sessions` theo kỳ, tính tỷ lệ theo từng kênh, sau đó nhân tỷ lệ của từng kỳ với **cùng bộ trọng số kênh tham chiếu** và cộng lại. Điều quan trọng là logic so sánh và giả định, không phải ngôn ngữ lập trình.

**Cách báo cáo có trách nhiệm:**

> “Tỷ lệ phiên tạo đặt chỗ quan sát được tăng từ 8% lên 16% trong hai giai đoạn. Tuy nhiên, tỷ trọng lưu lượng tự nhiên tăng từ 20% lên 80%. Trong từng kênh, tỷ lệ đều giảm 1 điểm phần trăm; khi chuẩn hóa theo cơ cấu kênh giai đoạn trước, tỷ lệ giảm từ 8% xuống 7%. Vì đây là so sánh trước–sau không ngẫu nhiên, dữ liệu chưa chứng minh giao diện mới gây ra thay đổi. Cần kiểm tra thêm tracking, các thay đổi đồng thời và cân nhắc A/B test trước khi quyết định triển khai.”

Đây là mô tả vững hơn câu “giao diện mới tăng chuyển đổi 100%”, vì người ra quyết định biết **sự khác nhau giữa tỷ lệ gộp và kết quả có điều kiện**, đồng thời hiểu bằng chứng còn thiếu.

## 5. Truyền đạt bất định mà không làm mờ kết luận

Không phải mọi số liệu đều có độ chính xác và ý nghĩa suy luận như nhau. Ít nhất cần phân biệt:

- **Bất định do lấy mẫu:** kết quả có thể thay đổi nếu lấy một mẫu khác. Khoảng tin cậy và sai số chuẩn chỉ có ý nghĩa trong điều kiện mô hình và thiết kế mẫu tương ứng; số quan sát lớn không loại bỏ thiên lệch chọn mẫu.
- **Bất định do đo lường:** lỗi ghi sự kiện, cách xác định người dùng, dữ liệu thiếu và cách xử lý hủy/hoàn tiền.
- **Bất định do mô hình và giả định:** chọn biến, dạng mô hình, cách xử lý ngoại lệ, giả định về cơ chế dữ liệu thiếu hay xu hướng song song trong phân tích nhân quả.
- **Bất định do môi trường:** biến động nhu cầu, thay đổi hành vi hoặc chính sách có thể khiến kết quả cũ không còn áp dụng nguyên trạng.

Các quy tắc diễn đạt thường gặp:

| Kết quả | Cách hiểu thận trọng |
| --- | --- |
| `p = 0,03` trong kiểm định được xác định trước | Nếu giả thuyết không và các giả định kiểm định đúng, xác suất quan sát thống kê ít nhất cực đoan như dữ liệu là 3%. **Không** có nghĩa là “giả thuyết không chỉ có 3% khả năng đúng”. |
| Khoảng tin cậy 95% cho hiệu ứng | Theo phương pháp xây dựng khoảng, nếu lặp lại quy trình lấy mẫu dưới các giả định đã nêu, khoảng tạo ra sẽ chứa tham số thật khoảng 95% số lần. **Không** tự khẳng định có 95% xác suất tham số cố định nằm trong khoảng đã tính. |
| Kết quả “không có ý nghĩa thống kê” | Không đủ bằng chứng bác bỏ giả thuyết không ở ngưỡng chọn; **không** chứng minh hiệu ứng bằng 0 hay hai phương án tương đương. |
| Dự báo doanh thu 1,2 tỷ đồng tháng tới | Là một dự báo có điều kiện theo dữ liệu và mô hình; cần nêu thời điểm dự báo, đơn vị tiền, giả định và khoảng dự báo/độ nhạy phù hợp. |

Khi đưa số liệu cho người ra quyết định, ưu tiên **quy mô tác động và độ bất định** (ví dụ chênh lệch điểm phần trăm và khoảng tin cậy) cùng ý nghĩa kinh doanh, thay vì chỉ một dấu sao “có ý nghĩa”. Khi kiểm tra nhiều phân khúc hoặc nhiều chỉ số, cần chỉ rõ đâu là phân tích đã định trước, đâu là phân tích khám phá, và cân nhắc rủi ro phát hiện dương tính giả do nhiều phép kiểm định.

Đặc biệt, **khoảng tin cậy hẹp không khắc phục được thiên lệch**. Một triệu bản ghi bị chọn sai vẫn có thể cho một ước lượng sai rất “chắc chắn”. Nếu dữ liệu là các phiên lặp lại của cùng người dùng, công thức giả định các phiên độc lập có thể đánh giá thấp sai số; thiết kế suy luận cần phản ánh đơn vị thực sự độc lập.

## 6. Phân biệt tương quan, dự đoán và nhân quả

Ba loại câu hỏi yêu cầu ba cấp độ bằng chứng khác nhau:

| Câu hỏi | Điều phân tích có thể cung cấp | Điều không được suy ra tự động |
| --- | --- | --- |
| **Mô tả:** “Nhóm nào có tỷ lệ hủy cao?” | Tỷ lệ, phân bố, xu hướng của nhóm trong dữ liệu. | “Thuộc nhóm đó làm khách hủy.” |
| **Dự đoán:** “Đặt chỗ nào có nguy cơ hủy?” | Xác suất dự báo, độ hiệu chỉnh và hiệu năng trên dữ liệu kiểm tra phù hợp. | “Can thiệp vào biến dự báo sẽ giảm hủy.” |
| **Nhân quả:** “Miễn phí đổi lịch có làm giảm hủy?” | Ước lượng tác động nếu thiết kế nghiên cứu và giả định nhận dạng đáp ứng yêu cầu. | “Mọi thay đổi quan sát sau chính sách đều do chính sách.” |

**Thử nghiệm ngẫu nhiên** được thiết kế đúng thường hỗ trợ suy luận nhân quả tốt hơn một so sánh trước–sau, nhưng vẫn có thể gặp lỗi triển khai, rò rỉ giữa các nhóm, thiếu dữ liệu hoặc vấn đề khi suy rộng sang quần thể khác. Trong trường hợp không thể thử nghiệm, những thiết kế như chuỗi thời gian gián đoạn hoặc khác biệt-trong-khác biệt có thể hữu ích **nếu giả định tương ứng được kiểm tra và nêu rõ**.

Ngôn ngữ báo cáo cần tương xứng bằng chứng:

- **Mô tả:** “Trong tập dữ liệu quan sát, nhóm A có tỷ lệ cao hơn nhóm B.”
- **Liên hệ:** “Sau khi điều chỉnh các biến đo được X và Y, tỷ lệ cao hơn vẫn xuất hiện; còn khả năng nhiễu chưa đo được.”
- **Nhân quả có điều kiện:** “Trong thử nghiệm ngẫu nhiên với đối tượng và khoảng thời gian đã nêu, biến thể A làm thay đổi chỉ số chính một lượng ước tính là …, với khoảng bất định …; kết quả chỉ áp dụng trong phạm vi nghiên cứu.”

Không thay “có liên quan” bằng “gây ra” chỉ để thông điệp nghe dứt khoát hơn.

## 7. Trách nhiệm với người bị ảnh hưởng bởi kết luận

Kết luận phân tích có thể ảnh hưởng đến giá, quyền tiếp cận dịch vụ, trải nghiệm khách hàng, đánh giá nhân viên hoặc phân bổ nguồn lực. Vì vậy, trách nhiệm không dừng ở việc tính đúng.

### Quyền riêng tư và bảo vệ dữ liệu

Chỉ sử dụng dữ liệu cần thiết cho mục đích đã được xác định và có cơ sở xử lý phù hợp; quản lý quyền truy cập, thời hạn lưu trữ, dữ liệu định danh, khóa nối và nhật ký truy cập theo chính sách áp dụng. Khi trình bày, ưu tiên số liệu tổng hợp, tránh xuất thông tin cá nhân hoặc ví dụ chứa người thật nếu không cần. Ẩn tên hoặc xóa một cột định danh **không đủ bảo đảm ẩn danh**, nhất là khi kết hợp nhiều trường có thể tái nhận diện.

Với những phân khúc có rất ít người, cân nhắc gộp nhóm, hạn chế công bố và áp dụng quy tắc giảm rủi ro tái nhận diện do tổ chức quy định. Không trình bày danh sách người dùng chi tiết chỉ để minh họa một xu hướng tổng thể.

### Công bằng, tác động ngoài dự kiến và giám sát

Một mô hình hoặc chính sách có thể cải thiện KPI trung bình nhưng gây tác động bất lợi cho một nhóm khách hàng. Nếu có căn cứ và được phép dùng dữ liệu, nên đánh giá độ phủ, sai số, chất lượng dịch vụ và kết quả theo các nhóm liên quan. Tránh diễn giải khác biệt nhóm thành đặc tính bẩm sinh hay nguyên nhân khi chưa có bằng chứng. Những phân khúc nhỏ cũng có sai số lớn; cần nói rõ giới hạn thay vì công bố bảng xếp hạng chắc chắn.

Nếu khuyến nghị dựa trên mô hình dự báo, cần chỉ ra người chịu trách nhiệm ra quyết định, cơ chế giám sát sau triển khai, chỉ số an toàn, cách nhận biết kết quả xấu và điều kiện dừng hoặc đánh giá lại. **Dữ liệu là đầu vào cho quyết định có trách nhiệm, không thay thế việc cân nhắc tác động đến con người.**

### Trung thực khi trực quan hóa

Biểu đồ cũng là một phát biểu. Khi dùng biểu đồ cột, nên để trục giá trị bắt đầu từ 0 nếu chiều dài cột biểu diễn độ lớn; nếu cắt trục vì lý do phân tích, phải đánh dấu và giải thích rõ. Với đường xu hướng, ghi đúng độ dài các khoảng thời gian, tránh chọn một cửa sổ thời gian khiến biến động nhất thời trông như xu thế lâu dài. Với tỷ lệ, luôn gắn **mẫu số**; 30% từ 10 quan sát mang ý nghĩa khác 30% từ 100.000 quan sát.

Tránh chọn riêng phân khúc, chỉ số hoặc giai đoạn có kết quả thuận ý mà giấu những kết quả quan trọng khác. Cần phân biệt biểu đồ khám phá với biểu đồ xác nhận giả thuyết đã định trước.

## 8. Cách viết một kết luận phân tích có thể ra quyết định

Một thông điệp tốt nên đưa người đọc đi từ câu hỏi đến hành động theo trình tự:

1. **Câu hỏi và quyết định:** ai cần quyết định điều gì, trước thời điểm nào?
2. **Phạm vi số liệu:** nguồn, khoảng thời gian, đối tượng, đơn vị và định nghĩa KPI.
3. **Phát hiện chính:** cả số tuyệt đối lẫn tỷ lệ, nhóm đối chứng hoặc cơ sở so sánh khi có.
4. **Độ tin cậy:** độ lớn hiệu ứng, bất định và giới hạn quan trọng nhất; nói rõ bằng chứng mô tả, dự đoán hay nhân quả.
5. **Tác động kinh doanh:** điều gì có thể thay đổi, chi phí hoặc rủi ro nào cần cân nhắc.
6. **Khuyến nghị và điều kiện:** hành động cụ thể; dữ liệu, thử nghiệm hoặc kiểm tra cần có trước khi quyết định mạnh hơn.

Mẫu ngắn có thể áp dụng vào một bản ghi nhớ:

> **Câu hỏi:** [Quyết định đang cân nhắc].  
> **Dữ liệu:** [Nguồn, kỳ quan sát, nhóm, đơn vị, tử số/mẫu số].  
> **Kết quả:** [Giá trị gốc, giá trị so sánh, chênh lệch tuyệt đối/tương đối].  
> **Giới hạn:** [Các rủi ro chọn mẫu, đo lường, yếu tố nhiễu và độ bất định quan trọng].  
> **Mức khẳng định:** [Mô tả / liên hệ / dự đoán / nhân quả trong điều kiện nào].  
> **Đề xuất:** [Hành động, điều kiện kiểm chứng và người chịu trách nhiệm].

Ở ví dụ chuyển đổi, một quyết định hợp lý là **kiểm tra lại định nghĩa và dữ liệu tracking, phân tích các thay đổi đồng thời, rồi thiết kế A/B test theo đơn vị người dùng** nếu mục tiêu thực sự là đo tác động của giao diện mới. Chỉ số chính nên được xác định trước, cùng các chỉ số bảo vệ như tỷ lệ lỗi thanh toán hoặc hủy đặt chỗ. Lựa chọn đơn vị ngẫu nhiên hóa, quy mô mẫu và thời lượng thử nghiệm cần dựa trên bối cảnh thực tế, không lấy từ ví dụ giả định này.

## 9. Quy trình kiểm tra trước khi gửi kết quả

| Câu hỏi tự kiểm tra | Dấu hiệu cần sửa trước khi công bố |
| --- | --- |
| **Chúng ta đang nói về ai?** | Không ghi quần thể đích hoặc suy rộng từ một kênh sang mọi khách hàng. |
| **Số liệu có thể tái tạo không?** | Không lưu phiên bản truy vấn/mã, nguồn, thời gian trích xuất và định nghĩa KPI. |
| **Mẫu số và đơn vị có rõ không?** | Gọi 160 giao dịch là 160 người dùng hoặc trộn phiên với tài khoản. |
| **Có thay đổi về cơ cấu/đo lường không?** | Chỉ so sánh tổng mà không xem kênh, sản phẩm, thời gian và thay đổi tracking. |
| **Thiếu dữ liệu có làm lệch kết quả không?** | Loại hàng thiếu không giải thích hoặc coi người không phản hồi là người hài lòng. |
| **Kết luận có vượt mức bằng chứng không?** | Dùng “làm tăng”, “chứng minh” cho quan sát trước–sau chưa kiểm soát nhiễu. |
| **Bất định có được truyền đạt không?** | Chỉ đưa một con số hoặc `p-value`, không có quy mô tác động và giới hạn. |
| **Có gây hại khi công bố không?** | Lộ dữ liệu cá nhân, phân khúc quá nhỏ, nhận định gây định kiến hoặc thiếu kiểm soát truy cập. |
| **Người nhận biết phải làm gì tiếp không?** | Báo cáo chỉ có biểu đồ mà không nói điều kiện áp dụng, lựa chọn và bước xác minh. |

Nên lưu dấu vết để người khác tái tạo: phiên bản dữ liệu, quy tắc làm sạch, mã Python/R hoặc truy vấn SQL, giả định thống kê, cách tính chỉ số và thời điểm xuất báo cáo. Việc truy vết cũng giúp sửa sai minh bạch khi phát hiện nguồn thay đổi hoặc lỗi đo lường.

## 10. Tự luyện tập và đối chiếu

**Tình huống 1.** Một nhóm báo cáo: “Sau khi đổi giao diện, tỷ lệ chuyển đổi tăng từ 8% lên 16%, nên giao diện mới gây ra tăng trưởng.” Dùng bảng ở mục 4 để trả lời: (a) kết luận nào được hỗ trợ trực tiếp, (b) điều gì tạo ra chênh lệch tổng, (c) cần làm gì trước khi nói về tác động nhân quả?

**Tình huống 2.** Khảo sát mức hài lòng được gửi đến 10.000 người, nhưng chỉ 400 người trả lời. Trong số người trả lời, 320 người hài lòng. Một báo cáo viết: “80% khách hàng hài lòng.” Hãy nêu ít nhất hai giới hạn của phát biểu và viết lại câu kết luận.

**Tình huống 3.** Một mô hình dự báo tỷ lệ hủy được đánh giá bằng cách chia dữ liệu ngẫu nhiên theo hàng, trong khi mỗi khách hàng có nhiều đặt chỗ và các biến có chứa thông tin được cập nhật sau khi đơn đã hủy. Hãy nhận diện hai rủi ro và đề xuất cách kiểm tra thực tế hơn.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. **Tình huống 1:** Kết luận mô tả là tỷ lệ tổng quan sát tăng 8 điểm phần trăm. Cơ cấu kênh tự nhiên tăng mạnh và từng kênh đều giảm 1 điểm phần trăm; tỷ lệ sau khi chuẩn hóa theo cơ cấu ban đầu là 7%. Cần kiểm tra tracking, khác biệt về mùa vụ/giá/chiến dịch và, nếu khả thi, thực hiện thử nghiệm ngẫu nhiên đúng thiết kế.
2. **Tình huống 2:** 320/400 = 80% **người trả lời**, không phải chắc chắn 80% toàn bộ 10.000 người được mời hay toàn bộ khách hàng. Tỷ lệ phản hồi chỉ 4%; thiên lệch không phản hồi có thể lớn và chưa biết. Viết lại: “Trong 400 người phản hồi (4% số người được mời), 320 người, tương đương 80%, cho biết hài lòng; chưa đủ cơ sở suy rộng tỷ lệ này cho toàn bộ khách hàng nếu chưa đánh giá cơ chế không phản hồi.”
3. **Tình huống 3:** Có nguy cơ các hàng của cùng khách hàng xuất hiện cả ở huấn luyện và kiểm tra, khiến hiệu năng ước lượng lạc quan; có cả rò rỉ thông tin tương lai qua biến cập nhật sau hủy. Cần định nghĩa rõ **thời điểm dự báo**, chỉ dùng biến đã có ở thời điểm đó, chọn cách tách dữ liệu theo thời gian và/hoặc theo khách hàng phù hợp với cách mô hình sẽ được dùng thực tế; đánh giá trên tập giữ lại và kiểm tra độ hiệu chỉnh.

</details>

## 11. Ghi nhớ để áp dụng

Một phân tích hữu ích kết nối **câu hỏi kinh doanh → kế hoạch thu thập và kiểm tra dữ liệu → phương pháp phù hợp → kết quả → giới hạn → quyết định có điều kiện**. Python hoặc R giúp thực hiện các bước tính toán và tái tạo, nhưng không tự quyết định quần thể nào được đại diện, giả định nhân quả nào đáng tin hay hệ quả đạo đức nào chấp nhận được.

Khi báo cáo, hãy tự hỏi: **“Nếu người đọc chỉ nhớ một câu của mình và đưa ra hành động theo câu đó, họ có hiểu đúng điều dữ liệu chứng minh và điều vẫn chưa biết không?”** Trả lời tốt câu hỏi này chính là một phần cốt lõi của trách nhiệm nghề nghiệp trong phân tích dữ liệu.
