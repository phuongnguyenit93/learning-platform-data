# Sử dụng ROI, thời gian hoàn vốn và giá trị hiện tại khi phù hợp

Một phương án có thể có ROI cao nhưng thu lợi quá muộn, hoàn vốn sớm nhưng phát sinh khoản chi lớn về sau, hoặc có giá trị hiện tại ròng dương nhưng chưa có đủ tiền để triển khai. Ba chỉ số trả lời những câu hỏi khác nhau. Chúng hỗ trợ luận chứng kinh doanh khi dữ liệu, phạm vi và cách tính được làm rõ; không thay thế việc kiểm tra phương án có đáp ứng nhu cầu hay không.

Trong Business Analysis, BA giúp xác định cơ chế tạo lợi ích, phần chi phí liên quan, thời điểm phát sinh và bằng chứng cho từng giả định. Việc chọn cơ sở tài chính, tỷ lệ chiết khấu và thẩm quyền ra quyết định cần được xác nhận trong dự án. Bài học cung cấp cách lập và diễn giải mô hình, không đặt một mức ROI hoặc thời hạn hoàn vốn bắt buộc cho tổ chức.

Ví dụ chính là cải tiến quy trình duyệt phiếu. Toàn bộ dòng tiền, thời gian so sánh và tỷ lệ chiết khấu bổ sung là **giả định học tập**, không phải ngân sách, báo giá, kết quả đã đạt hoặc tỷ lệ được khuyến nghị cho một dự án thật. Những phép tính trong bài được kiểm tra về số học; chúng không chứng minh giải pháp đã được triển khai hay tạo lợi ích vận hành.

## 1. Chọn chỉ số từ câu hỏi cần trả lời

| Câu hỏi | Chỉ số có thể dùng | Điều cần công bố |
|---|---|---|
| Lợi ích ròng bằng bao nhiêu so với chi phí trong một giai đoạn? | ROI đơn giản theo quy ước đã chọn | Tử số, mẫu số, kỳ phân tích, loại lợi ích và chi phí |
| Bao lâu dòng tiền tích lũy bù được khoản bỏ ra ban đầu? | Thời gian hoàn vốn | Dòng tiền ròng, thời điểm, cách xử lý phần năm |
| Giá trị tại mốc đánh giá của một dòng tiền tương lai là bao nhiêu? | Giá trị hiện tại, PV | Dòng tiền, kỳ và tỷ lệ chiết khấu |
| Cộng tất cả dòng tiền thu và chi sau khi quy về cùng mốc thì còn bao nhiêu? | Giá trị hiện tại ròng, NPV | Toàn bộ lịch dòng tiền, tỷ lệ và phạm vi |
| Khi nào phần bỏ ra ban đầu được bù bởi dòng tiền đã chiết khấu? | Thời gian hoàn vốn có chiết khấu | Cách chiết khấu và giả định thời điểm |

Không cần dùng đủ mọi chỉ số trong mọi tài liệu. Nếu chưa đủ dữ liệu lợi ích tiền, có thể lập chi phí cùng phạm vi và đánh giá kết quả nghiệp vụ bằng thước đo phù hợp. Điền một ROI bằng lợi ích tự bịa không làm luận chứng đầy đủ hơn.

Nếu sự khác biệt thời điểm không đáng kể đối với câu hỏi sơ bộ, ROI đơn giản có thể giúp sàng lọc. Nếu thu và chi trải qua nhiều kỳ hoặc các phương án khác nhau về thời điểm, cần xem giá trị thời gian của tiền. Khi quan tâm đến việc thu hồi khoản chi ban đầu, hoàn vốn cung cấp một góc nhìn riêng nhưng không mô tả toàn bộ giá trị về sau.

## 2. Kiểm tra điều kiện nghiệp vụ trước khi tính lợi ích

Các quy tắc đã xác nhận của duyệt phiếu:

| Mã | Quy tắc |
|---|---|
| R1 | Trước tiên kiểm tra số tiền phải là số nguyên dương |
| R2 | Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung trước khi chọn cấp duyệt |
| R3 | Phiếu hợp lệ và đủ chứng từ, dưới 20.000.000 đồng, do trưởng bộ phận duyệt |
| R4 | Phiếu hợp lệ và đủ chứng từ, từ 20.000.000 đồng, do giám đốc duyệt |

Cần đo thời gian chờ và tỷ lệ sai cấp. Chưa có SLA, mục tiêu giảm, danh sách chứng từ, quyền ủy quyền, ngân sách hoặc yêu cầu lợi tức cụ thể.

Một phương án giao trưởng bộ phận ở đúng 20 triệu, khi phiếu hợp lệ và đủ chứng từ, vi phạm R4. Không thể dùng ROI cao để bù cho sai thẩm quyền. Một phương án trả phiếu thiếu chứng từ sau khi đã chọn cấp cũng chưa đáp ứng R2, dù phản hồi cuối trông đúng.

Với số tiền không nguyên hoặc không dương, cần dừng ở kiểm tra tiền trước. Trạng thái chứng từ chưa xác minh được khác với đã xác nhận thiếu; nếu chưa có quy tắc xử lý, ghi điểm cần làm rõ thay vì tự chọn cấp.

Tách hai bước:

1. Xác định phương án có đủ căn cứ đáp ứng điều kiện bắt buộc của phạm vi không.
2. So giá trị, chi phí, rủi ro và khả năng thực hiện giữa những phương án phù hợp.

Nếu thay đổi là cần thiết để đáp ứng nghĩa vụ đã xác nhận, NPV âm của một phương án không tự có nghĩa được tiếp tục hiện trạng sai. Có thể cần tìm phương án phù hợp khác, điều chỉnh phạm vi hoặc chọn cách đáp ứng với chi phí hợp lý, đồng thời trình bày giá trị không tiền đã biết.

## 3. Lập dòng tiền trước khi lập công thức

Dòng tiền của phương án cần gắn với một mốc so sánh, chẳng hạn so với tiếp tục hiện trạng. Phân tích thẩm định đầu tư thường tập trung vào dòng tiền tương lai tăng thêm do lựa chọn; khoản đã chi và không thay đổi giữa các lựa chọn không được tự đưa vào như một khoản mới. Cũng cần nhất quán giữa dòng tiền theo giá danh nghĩa/giá thực và tỷ lệ tương ứng. [ACCA — Investment appraisal](https://www.accaglobal.com/gb/en/student/exam-support-resources/prodipsust-study-resources/technical-articles/investment-appraisal.html)

Một bảng đầu vào nên ghi:

| Thành phần | Nội dung |
|---|---|
| Mốc so sánh | Điều gì xảy ra nếu không chọn thay đổi |
| Phạm vi | Các kênh, hệ thống, con người và phần việc được tính |
| Chi phí ban đầu/chuyển đổi | Khoản tạo năng lực, tích hợp, dữ liệu, kiểm thử và áp dụng |
| Chi phí vận hành | Phí, hạ tầng, hỗ trợ và thay đổi trong các kỳ |
| Lợi ích tiền | Khoản thu tăng thêm hoặc chi có thể tránh, có cơ chế và căn cứ |
| Phần không phải tiền | Giờ được giải phóng, chất lượng, quyền truy cập, khả năng truy nguyên |
| Thời điểm | Trả/nhận ngay, cuối kỳ hay phân bố trong kỳ |
| Đơn vị và tỷ lệ | Đồng hoặc triệu đồng, kỳ năm/tháng và tỷ lệ tương ứng |
| Cuối giai đoạn | Chi phí chuyển đi, nghĩa vụ còn lại, giá trị còn lại nếu có căn cứ |
| Giới hạn | Thuế, mức giá, khối lượng và các khoản chưa xác minh |

Không gán 0 cho khoản chưa biết. Nếu biết có thể cần chi phí xuất dữ liệu nhưng chưa có giá, giữ mục chưa định lượng; không gọi tổng hiện tại là đầy đủ.

### Phân biệt tiền, lợi nhuận và nguồn lực

Dòng tiền không tự bằng lợi nhuận kế toán. Thời điểm ghi nhận và thời điểm trả/nhận tiền có thể khác nhau. Khi dùng hoàn vốn hoặc NPV theo dòng tiền, phải dùng đầu vào cùng cơ sở, không lấy một con số lợi nhuận rồi coi là tiền có sẵn.

Giảm giờ thao tác của người hưởng lương cố định chưa chắc làm chi tiền giảm. Có thể trình bày giá trị nguồn lực theo một đơn giá được thống nhất, nhưng không âm thầm cộng nó vào “tiết kiệm tiền”.

Nếu giờ được giải phóng dùng cho việc khác, cần chỉ ra việc đó có khả thi và tạo giá trị gì. Không cộng cả “giảm toàn bộ tiền lương” lẫn “giá trị công việc mới” cho cùng giờ khi chưa có căn cứ.

Với doanh thu tăng thêm, cần xác định khoản chi liên quan trước khi đưa thành lợi ích ròng. Không dùng toàn bộ doanh thu làm dòng tiền ròng nếu phương án vẫn cần chi để tạo doanh thu đó.

### Giữ cơ sở trước thuế/sau thuế và tỷ lệ đồng nhất

Bài tính dưới đây đơn giản hóa bằng cách không đưa thuế, lạm phát, khoản vay, vốn lưu động hay giá trị còn lại vào mô hình. Đây là giới hạn bài học, không phải hướng dẫn bỏ các phần đó ở dự án thực tế.

Nếu các phần này có liên quan, cần bổ sung dòng tiền và chọn tỷ lệ phù hợp với cùng cơ sở. Không tự dùng lãi suất vay như tỷ lệ chiết khấu cho mọi dự án. Cách xử lý dòng tiền tài trợ và tỷ lệ phải nhất quán để không tính cùng chi phí tài trợ hai lần.

## 4. ROI đơn giản: phải công bố quy ước

Trong bài, ROI được định nghĩa cho toàn giai đoạn:

```text
ROI = (Tổng lợi ích tiền - Tổng chi phí tiền)
      / Tổng chi phí tiền × 100%.
```

Tổng chi phí bao gồm chi phí ban đầu và những khoản vận hành/chuyển đổi thuộc giai đoạn được chọn. Đây là dạng ROI đơn giản so lợi ích tiền dự kiến với chi phí của dự án. [MLA — Building a Business Case, phần ROI](https://www.mla.com.au/globalassets/mla-corporate/research-and-development/program-areas/business-management/business-case-presentation-final.pdf#page=16)

Tên ROI có nhiều cách sử dụng. Một tài liệu có thể dùng khoản đầu tư ban đầu làm mẫu số; tài liệu khác dùng tổng chi phí hoặc một cơ sở lợi nhuận/đầu tư khác. Không so hai tỷ lệ nếu chưa kiểm tra tử số, mẫu số và kỳ của chúng.

Trong quy ước của bài:

- ROI bằng 0% nghĩa lợi ích tiền bằng chi phí tiền, chưa xét thời điểm.
- ROI dương nghĩa tổng lợi ích tiền lớn hơn tổng chi phí tiền đã tính.
- ROI âm nghĩa tổng lợi ích tiền nhỏ hơn tổng chi phí tiền đã tính.
- Mẫu số phải xác định và lớn hơn 0; không chia cho 0 hoặc tự báo vô hạn.

Đây là tỷ lệ của toàn giai đoạn, không phải tỷ lệ mỗi năm. Không lấy ROI ba năm chia ba để tuyên bố một mức lợi tức hàng năm tương đương; thời điểm và cách tái đầu tư chưa được mô tả trong phép tính này.

### Những giới hạn phải giữ nhìn thấy được

ROI đơn giản không phân biệt lợi ích đến năm 1 hay năm 3 nếu tổng bằng nhau. Nó cũng không cho biết quy mô lợi ích ròng tuyệt đối. Một phương án nhỏ có tỷ lệ cao vẫn có thể tạo ít giá trị tiền hơn phương án lớn.

Không dùng ROI đơn lẻ để xếp mọi phương án có phạm vi, thời gian hoặc điều kiện khác nhau. Cần đưa chúng về cơ sở so sánh có lý do hoặc giải thích khác biệt.

Nếu chưa xác minh được lợi ích tiền, có thể ghi “chưa đủ căn cứ tính ROI tiền” và trình bày những thước đo khác. Điểm chất lượng, tỷ lệ sai cấp và phút chờ không được cộng trực tiếp với triệu đồng.

## 5. Thời gian hoàn vốn: khi nào khoản bỏ ra được bù?

Hoàn vốn dùng dòng tiền ròng tích lũy để tìm lúc bù được khoản ban đầu. Phải biết dòng tiền đến cuối kỳ hay phân bố trong kỳ; hoàn vốn đơn giản bỏ qua giá trị thời gian của tiền và không phản ánh đầy đủ các dòng tiền sau điểm hoàn vốn. [ACCA — Payback and discounted payback](https://www.accaglobal.com/gb/en/student/exam-support-resources/foundation-level-study-resources/ffm/ffm-technical-articles/discounted-payback.html)

Cách làm:

```text
CF_t = lợi ích tiền trong kỳ t - chi phí tiền trong kỳ t.
Tích lũy tại kỳ t = tổng CF từ kỳ 0 đến kỳ t.
```

Nếu có một khoản âm ban đầu rồi các dòng tiền dương về sau, tìm mốc đầu tiên tích lũy đạt hoặc vượt 0. Nếu không đạt trong giai đoạn, báo chưa hoàn vốn trong giai đoạn quan sát, không tự kéo lợi ích sang những năm chưa có dữ liệu.

### Không tự nội suy phần năm

Nếu dòng tiền chỉ đến cuối năm 3 thì khoản thiếu cuối năm 2 chưa được bù giữa năm 3. Phải ghi hoàn vốn ở cuối năm 3.

Chỉ khi có giả định phù hợp về dòng tiền trong kỳ mới nội suy. Ví dụ giả lập riêng: thiếu 10 triệu đầu một năm, dòng tiền ròng 60 triệu phát sinh đều trong năm, không có khoản chi cục bộ khác ảnh hưởng thì thời gian trong năm là:

```text
10 / 60 = 1/6 năm ≈ 2 tháng.
```

Không áp cách tính này cho một khoản thu chỉ nhận cuối năm. Nếu có chi phí lớn ở một mốc cụ thể, cần dùng lịch đủ chi tiết thay vì trải đều mọi thứ để có một số tháng thuận lợi.

### Kiểm tra phần chi sau hoàn vốn

Hoàn vốn không chứng minh toàn bộ dự án có lợi. Ví dụ giả lập độc lập:

| Mốc | Dòng tiền ròng, triệu đồng | Tích lũy |
|---|---:|---:|
| 0 | -100 | -100 |
| Cuối năm 1 | +120 | +20 |
| Cuối năm 2 | -60 | -40 |

Điểm bù khoản đầu tiên là cuối năm 1. Tuy nhiên, sau nghĩa vụ năm 2, tổng lại âm 40 triệu. Không ghi “hoàn vốn một năm nên phương án tốt” mà bỏ khoản chi về sau.

Khi dòng tiền đổi dấu nhiều lần, cần chỉ rõ điểm nào đang gọi là hoàn vốn và xem toàn bộ lịch dòng tiền. NPV và phần giải thích nghĩa vụ cuối kỳ giúp bổ sung góc nhìn mà một mốc hoàn vốn không có.

## 6. PV và NPV: đưa các dòng tiền về cùng một mốc

Với tỷ lệ chiết khấu r cho một kỳ và dòng tiền ròng CF_t tại cuối kỳ t:

```text
PV_t = CF_t / (1 + r)^t

NPV = CF_0
      + CF_1/(1+r)
      + CF_2/(1+r)^2
      + ...
      + CF_n/(1+r)^n.
```

CF_0 ở mốc đánh giá nên không chiết khấu thêm. Nếu CF_0 là khoản chi 100 triệu, ghi -100; không trừ khoản đó một lần nữa sau khi đã cộng trong công thức.

PV là giá trị hiện tại của một dòng tiền hoặc một nhóm dòng tiền được chỉ rõ. NPV là tổng giá trị hiện tại ròng của các dòng thu và chi trong mô hình. Không chỉ tính PV lợi ích rồi gọi đó là NPV.

Trong mô hình có tỷ lệ cố định, các khoản cùng số tiền đến muộn hơn có PV thấp hơn khi r dương. Tỷ lệ và kỳ phải khớp: tỷ lệ mỗi năm đi với số kỳ năm. Nếu có tỷ lệ hiệu dụng năm, không tự chia cho 12 rồi coi đó là tỷ lệ tháng tương đương; cần cơ sở chuyển đổi được xác nhận.

### Diễn giải kết quả có điều kiện

Với dòng tiền và tỷ lệ đã chọn:

| Kết quả | Cách diễn giải |
|---|---|
| NPV > 0 | Mô hình tạo phần giá trị hiện tại vượt khoản thu hồi theo tỷ lệ đang dùng |
| NPV = 0 | Các dòng tiền cân bằng theo tỷ lệ và phạm vi đó |
| NPV < 0 | Mô hình chưa tạo đủ giá trị hiện tại theo tỷ lệ đó |

Không viết NPV dương là lợi nhuận chắc chắn, xác suất thành công hoặc số dư tài khoản. Nó là kết quả có điều kiện của dự báo và cơ sở chiết khấu.

Nếu so các phương án loại trừ nhau, cần cùng phạm vi, mốc và cơ sở đánh giá; xem cả nguồn lực, thời gian sử dụng và điều kiện bắt buộc. Không chọn bằng một NPV lớn hơn khi các phương án chưa được đưa về cơ sở so sánh hợp lý.

### Chọn tỷ lệ từ cơ sở, không chọn để làm kết quả đẹp

Bài dùng 10%/năm để minh họa số học, không coi đó là tỷ lệ chuẩn cho dự án BA. Trong dự án thực tế cần nguồn xác nhận, mục đích và cơ sở phù hợp.

Không hạ tỷ lệ chỉ vì NPV đang âm. Nếu thay tỷ lệ để kiểm tra độ nhạy, giữ kết quả từng kịch bản và giải thích. Cũng không tự vừa giảm dòng tiền vì cùng một rủi ro, vừa tăng tỷ lệ vì rủi ro đó mà không làm rõ, vì có thể tính tác động hai lần.

## 7. Dữ liệu giả lập dùng chung cho ba chỉ số

Phương án A là một cách cải tiến duyệt phiếu đang được nghiên cứu. **Chưa có bằng chứng tiền vận hành để tạo các giá trị dưới đây**; số liệu được đặt ra để luyện lập luận.

Giả định mô hình:

- So với mốc hiện trạng đã chọn, dòng tiền của bảng là phần tăng thêm.
- Chi phí ban đầu 100 triệu gồm toàn bộ khoản ban đầu/chuyển đổi nằm trong phạm vi bài tính.
- Mỗi năm vận hành chi thêm 20 triệu.
- Lợi ích tiền là khoản thu tăng hoặc chi tránh được, đã trừ chi phí liên quan ngoài ba khoản 20 triệu được trình bày riêng; không trừ lại chúng trong lợi ích.
- Ba năm có lợi ích tiền giả định lần lượt 60, 70, 80 triệu.
- Mọi dòng tiền năm 1–3 phát sinh cuối năm; không nội suy giữa năm.
- Ngoài bảng chưa có thuế, lạm phát, khoản vay, vốn lưu động, chi phí chuyển đi hoặc giá trị còn lại. Để áp dụng thực tế phải xác định những phần có liên quan.
- Tỷ lệ chiết khấu 10%/năm là giả định học tập.
- Chưa có mức ROI hay thời hạn hoàn vốn bắt buộc.

| Mốc | Lợi ích tiền | Chi phí tiền | Dòng tiền ròng CF | Tích lũy chưa chiết khấu |
|---|---:|---:|---:|---:|
| 0 | 0 | 100 | -100 | -100 |
| Cuối năm 1 | 60 | 20 | +40 | -60 |
| Cuối năm 2 | 70 | 20 | +50 | -10 |
| Cuối năm 3 | 80 | 20 | +60 | +50 |

Đơn vị tất cả các cột tiền là triệu đồng. Dấu dương/âm thể hiện thu ròng/chi ròng trong mô hình; cột chi phí được ghi số dương và trừ một lần để tạo CF.

Trước khi xem phần tự đối chiếu, hãy tính ROI theo quy ước của bài, hoàn vốn và NPV. Sau đó giải thích điều gì thay đổi nếu lợi ích bị đẩy muộn hơn hoặc chỉ là giờ nhân sự được giải phóng.

## 8. Tự đối chiếu: tính ba chỉ số từ cùng dữ liệu

### 8.1. ROI ba năm

```text
Tổng lợi ích = 60 + 70 + 80 = 210 triệu đồng.
Tổng chi phí = 100 + 20 + 20 + 20 = 160 triệu đồng.
Chênh lệch chưa chiết khấu = 210 - 160 = 50 triệu đồng.

ROI = 50 / 160 × 100% = 31,25%.
```

31,25% là ROI đơn giản của cả ba năm theo mẫu số tổng chi phí tiền, không phải 31,25%/năm.

Nếu dùng 100 triệu đầu kỳ làm mẫu số, phép tính `50/100 = 50%` sẽ tạo một chỉ số theo quy ước khác. Không được viết 50% và 31,25% cạnh nhau như hai kết quả của cùng định nghĩa. Bài dùng 31,25% để giữ nhất quán với tổng chi phí 160 triệu.

Tỷ số lợi ích/chi phí là `210/160 = 1,3125`. Nó không phải ROI 131,25% theo công thức của bài; cần trừ phần chi phí trước khi tính ROI.

### 8.2. Hoàn vốn đơn giản

Cuối năm 2, tích lũy vẫn âm 10 triệu. Cuối năm 3, nhận dòng tiền ròng 60 triệu và tích lũy thành dương 50 triệu. Theo giả định tất cả tiền đến cuối năm, hoàn vốn là **cuối năm 3**.

Không dùng `2 + 10/60 = 2,1667 năm` cho bảng này. Phép chia chỉ hợp với một giả định dòng tiền trong năm khác đã được nêu riêng; ở đây chưa có khoản tiền giữa năm để bù số thiếu.

Thời gian hoàn vốn không phải ba năm cộng thêm giai đoạn chuẩn bị chưa được định lượng. Mốc 0 của bài đã được xác định là thời điểm khoản 100 triệu phát sinh. Nếu cần tính từ ngày dự án bắt đầu sớm hơn, phải lập lại lịch tương ứng.

### 8.3. NPV ở 10%/năm

```text
NPV = -100
      + 40/1,10
      + 50/(1,10)^2
      + 60/(1,10)^3.

PV năm 1 ≈ 36,36 triệu đồng.
PV năm 2 ≈ 41,32 triệu đồng.
PV năm 3 ≈ 45,08 triệu đồng.

NPV ≈ -100 + 36,36 + 41,32 + 45,08
    ≈ 22,76 triệu đồng.
```

| Mốc | CF | Hệ số chiết khấu ở 10% | PV xấp xỉ | Tích lũy PV xấp xỉ |
|---|---:|---:|---:|---:|
| 0 | -100 | 1 | -100,00 | -100,00 |
| 1 | +40 | 0,909091 | +36,36 | -63,64 |
| 2 | +50 | 0,826446 | +41,32 | -22,31 |
| 3 | +60 | 0,751315 | +45,08 | +22,76 |

Tiền trong bảng vẫn tính bằng triệu đồng. Các cột hiển thị được làm tròn; phép tính dùng giá trị chưa làm tròn để tránh lệch tích lũy.

Tổng PV của ba dòng dương là khoảng 122,76 triệu; đó chưa phải NPV. NPV còn phải tính khoản chi 100 triệu ở mốc 0, đúng một lần.

Dòng tích lũy đã chiết khấu chuyển từ âm sang dương tại cuối năm 3. Vì vậy hoàn vốn có chiết khấu cũng là cuối năm 3 trong mô hình này. Hai cách hoàn vốn trùng năm không có nghĩa chúng cùng cơ sở hoặc luôn bằng nhau.

### 8.4. Kết luận đúng phạm vi

> Theo giả định dòng tiền cuối năm và tỷ lệ 10%/năm, phương án A có ROI ba năm 31,25%, hoàn vốn cuối năm 3 và NPV khoảng 22,76 triệu đồng. Kết quả phụ thuộc vào việc lợi ích thực sự là tiền tăng thêm hoặc khoản chi tránh được, phạm vi chi phí đầy đủ và thời điểm đã chọn. Các số này chưa chứng minh phương án đáp ứng R1–R4 hoặc lợi ích đã xảy ra.

Không nên kết luận “chắc chắn lãi 22,76 triệu” hoặc “đã tiết kiệm 210 triệu”. 210 là lợi ích tiền giả định trước các khoản chi trong mô hình; 22,76 là giá trị hiện tại ròng có điều kiện, không phải kết quả đã quan sát.

## 9. Cùng ROI nhưng thời điểm khác nhau

Xét **phương án B giả lập riêng**, với cùng khoản chi 100 triệu ở mốc 0 và 20 triệu cuối mỗi năm. Lợi ích tiền đến sớm hơn: 80, 70, 60 triệu ở cuối năm 1–3. Giả định A và B cùng đáp ứng điều kiện nghiệp vụ và có cùng phạm vi; đây chưa phải kết luận từ thử nghiệm thật.

| Mốc | CF của A | CF của B |
|---|---:|---:|
| 0 | -100 | -100 |
| 1 | +40 | +60 |
| 2 | +50 | +50 |
| 3 | +60 | +40 |

Cả hai có tổng lợi ích 210, tổng chi phí 160, ROI đơn giản 31,25%. Dòng tiền tích lũy B:

```text
Mốc 0: -100.
Cuối năm 1: -40.
Cuối năm 2: +10.
Cuối năm 3: +50.
```

B hoàn vốn đơn giản cuối năm 2. Ở 10%:

```text
NPV_B = -100 + 60/1,10 + 50/(1,10)^2 + 40/(1,10)^3
      ≈ 25,92 triệu đồng.
```

| Chỉ số | A | B |
|---|---:|---:|
| ROI đơn giản ba năm | 31,25% | 31,25% |
| Hoàn vốn đơn giản | Cuối năm 3 | Cuối năm 2 |
| NPV ở 10% | 22,76 triệu | 25,92 triệu |
| Hoàn vốn có chiết khấu | Cuối năm 3 | Cuối năm 3 |

B thu hồi sớm hơn theo hoàn vốn đơn giản và có NPV cao hơn trong cùng mô hình. Nhưng điểm này không tự xác nhận khả năng đạt dòng tiền B. Cần kiểm tra cơ chế nào đưa lợi ích đến sớm hơn, công việc chuyển đổi có bị bỏ sót hay không và hai phương án có thực sự cùng điều kiện.

Với B, tích lũy PV cuối năm 2 vẫn khoảng âm 4,13 triệu nên chưa hoàn vốn có chiết khấu ở năm 2. Đây là ví dụ vì sao cần ghi rõ loại hoàn vốn.

Không chọn B nếu việc có lợi ích sớm là do bỏ kiểm tra tiền, tự chọn cấp trước khi xác minh hồ sơ hoặc không ghi lịch sử. Những điều đó thay đổi nghĩa vụ, làm phép so sánh không còn tương đương.

## 10. Kiểm tra độ nhạy trước khi tin một số tổng

### 10.1. Lợi ích chỉ bằng 80% dự kiến

Giữ chi phí A và thời điểm như cũ, nhưng lợi ích tiền năm 1–3 chỉ đạt 48, 56, 64 triệu.

| Mốc | Lợi ích | Chi phí | CF |
|---|---:|---:|---:|
| 0 | 0 | 100 | -100 |
| 1 | 48 | 20 | +28 |
| 2 | 56 | 20 | +36 |
| 3 | 64 | 20 | +44 |

```text
Tổng lợi ích = 168.
Tổng chi phí = 160.
ROI = (168 - 160)/160 × 100% = 5%.

Tích lũy: -100, -72, -36, +8.
Hoàn vốn đơn giản: cuối năm 3.

NPV_10% = -100 + 28/1,10 + 36/(1,10)^2 + 44/(1,10)^3
        ≈ -11,74 triệu đồng.
```

Đây là trường hợp **ROI dương và đã hoàn vốn đơn giản trong kỳ nhưng NPV âm** ở tỷ lệ 10%. Không có mâu thuẫn: ROI và hoàn vốn đơn giản chưa xét giá trị thời gian như NPV.

80% là kịch bản học tập, không phải xác suất đạt lợi ích. Không tự lấy 80% nhân NPV cơ sở; phải điều chỉnh đúng các dòng lợi ích rồi tính lại, vì chi phí không cùng giảm theo giả định.

### 10.2. Tỷ lệ chiết khấu thay đổi

Giữ nguyên dòng tiền A:

| Tỷ lệ mỗi năm, chỉ dùng để thử nhạy cảm | NPV xấp xỉ, triệu đồng |
|---:|---:|
| 5% | 35,28 |
| 10% | 22,76 |
| 15% | 12,04 |

Bảng cho thấy kết quả phụ thuộc tỷ lệ trong dòng tiền này. Nó không xác định tỷ lệ nào đúng cho dự án, cũng không cho phép chọn tỷ lệ thấp nhất để làm NPV lớn hơn.

Nếu chưa có tỷ lệ được xác nhận, có thể trình bày các kịch bản và nêu quyết định còn thiếu cơ sở. Không ghi một NPV có điều kiện thành kết luận tài chính chính thức.

### 10.3. Các biến khác cần kiểm tra

- Lợi ích bắt đầu muộn vì tích hợp hoặc người dùng chưa áp dụng.
- Có chi phí chuyển đổi, hỗ trợ hoặc chuyển đi chưa nằm trong bảng.
- Phí theo mức dùng tăng do số lần đánh giá/gửi lại khác số phiếu.
- Phần tiết kiệm chỉ là giờ nhân sự có thể phân bổ lại.
- Thời gian sử dụng ngắn hơn giả định hoặc cuối kỳ còn nghĩa vụ.
- Phạm vi, tập người dùng hoặc chất lượng dữ liệu thay đổi.

Với mỗi biến, ghi cơ chế, phần dòng tiền chịu tác động và căn cứ. Khi một thay đổi làm nhiều phần liên quan đổi, cần cập nhật đồng thời thay vì giữ những giả định thuận lợi còn lại.

Một bảng nhạy cảm giúp tìm điều cần xác minh trước. Nó không thay thế bằng chứng về chi phí, lợi ích và khả năng đáp ứng nghiệp vụ.

## 11. Kiểm chứng lợi ích bằng kết quả nghiệp vụ

Một chuỗi lập luận cần có:

```text
Thay đổi được thực hiện
    -> hành vi/quy trình khác đi
    -> kết quả quan sát được
    -> khoản thu tăng hoặc chi tránh được có căn cứ
    -> dòng tiền theo thời điểm.
```

Ví dụ, sửa định tuyến có thể giảm sai cấp. Muốn biến giảm sai cấp thành lợi ích tiền, cần biết ai đang làm lại, công việc đó tốn nguồn lực nào, phần chi nào thực sự tránh được và vào kỳ nào.

Không lấy tỷ lệ sai cấp giảm 10 điểm phần trăm rồi nhân với toàn bộ ngân sách dự án để ra tiền tiết kiệm. Hai đại lượng không có quan hệ quy đổi được xác nhận.

### Bộ dữ liệu vận hành giả lập độc lập

Dữ liệu này không tạo ra các khoản 60, 70, 80 triệu của A. Nó chỉ giúp kiểm tra cách đo kết quả nghiệp vụ. Tất cả thời điểm cùng ngày 15/12/2026, múi giờ `+07:00`; mốc chốt là 10:00.

| Phiếu | Số tiền, đồng | Chứng từ | Cấp giao lần đầu hoặc hành vi | Giao lần đầu | Người nhận lần đầu bắt đầu |
|---|---:|---|---|---|---|
| V01 | 19.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 |
| V02 | 20.000.000 | Đủ | Trưởng bộ phận; sau đó sửa sang giám đốc | 09:05 | 09:25 |
| V03 | 25.000.000 | Đủ | Giám đốc | 09:10 | 09:40 |
| V04 | 18.000.000 | Đủ | Trưởng bộ phận; xác nhận chưa bắt đầu tại 10:00 | 09:20 | Chưa bắt đầu |
| V05 | 19.000.000 | Đủ | Trưởng bộ phận; nguồn bắt đầu chưa xác minh | 09:30 | Chưa biết |
| V06 | 0 | Thiếu | Dừng ở kiểm tra tiền; chưa chọn cấp | — | — |
| V07 | 25.000.000 | Thiếu | Trả lại bổ sung trước chọn cấp; không tạo công việc duyệt | — | — |
| V08 | 20.000.000,5 | Đủ | Đã chọn giám đốc và tạo công việc | — | — |

Số tiền, chứng từ và cấp đầu đã được xác minh như bảng. Chưa có thời điểm người nhận đúng cấp bắt đầu sau sửa V02, chưa có phê duyệt cuối hoặc SLA. Cấp đầu V05 đã rõ dù mốc bắt đầu chưa rõ. Dấu gạch không phải khoảng chờ bằng 0.

### Định nghĩa và đáp án chỉ số

Tỷ lệ sai cấp lần đầu dùng mẫu số phiếu có tiền nguyên dương, chứng từ đủ và cấp đầu đã xác minh; tử số là phiếu trong tập được giao khác R3/R4.

V01–V05 thuộc mẫu số. V02 sai cấp tại đúng 20 triệu.

```text
Sai cấp lần đầu = 1 / 5 × 100% = 20%.
```

Việc sửa V02 không xóa lỗi lần đầu. V06–V08 không thuộc mẫu số đủ điều kiện này. V06, V07 đang đúng nhánh theo bằng chứng; V08 có vi phạm điều kiện số nguyên phải báo riêng, không được bỏ qua vì nằm ngoài chỉ số sai cấp.

Khoảng chờ hoàn tất của lần giao đầu được tính từ giao đến lúc người nhận lần đầu bắt đầu:

```text
V01 = 10 phút.
V02 = 20 phút.
V03 = 30 phút.
Trung bình của 3 khoảng đã hoàn tất = 20 phút.
```

V04 có tuổi chờ đang mở được xác nhận 40 phút tại mốc chốt, báo riêng. V05 chưa xác minh bắt đầu; không gán 0 và không tự khẳng định đang mở 30 phút.

Khoảng 20 phút của V02 là chờ ở người nhận lần đầu, không phải thời gian đến giám đốc bắt đầu. Chưa đủ dữ liệu để tính chỉ số sau, phê duyệt cuối hoặc SLA.

### Điều chưa thể quy đổi

Không có dữ liệu về thời gian thao tác, đơn giá, khoản tiền tránh được, số phiếu toàn kỳ hoặc đường cơ sở. Vì vậy không thể từ bảng này suy ra ROI, lợi ích tiền hàng năm hay mức cải thiện do phương án gây ra.

Một phiếu chờ 40 phút không có nghĩa một người làm việc liên tục 40 phút. Trung bình chờ 20 phút không phải 20 phút lao động có thể nhân với lương cho mỗi phiếu.

Nếu cần đo khả năng giảm làm lại, hãy bổ sung đúng hoạt động: phát hiện sai cấp, liên hệ, chuyển công việc, kiểm tra lại và xử lý ảnh hưởng. Sau đó xác minh phần nguồn lực hoặc tiền nào có thể tránh, không chỉ phần thời gian quy trình ngắn hơn.

## 12. Hai ví dụ độc lập về lợi ích không được ghi quá bằng chứng

### 12.1. Hoàn tiền và bản gửi lại

Dữ kiện: đơn hàng 900.000 đồng có hai lần hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng.

Nếu hai yêu cầu được thực hiện thành công đúng một lần mỗi yêu cầu:

```text
Tổng hoàn = 300000 + 200000 = 500000 đồng.
Giá trị đơn hàng còn lại sau hai lần hoàn = 400000 đồng.
```

Không coi bản gửi lại là lần hoàn mới để ra tổng 700.000 đồng. Nhưng sự tồn tại của bản gửi lại cũng chưa chứng minh đã có một khoản hoàn lặp thực tế hoặc đã tránh được thiệt hại 200.000 đồng nhờ phương án.

Muốn đưa ngăn hoàn trùng thành lợi ích tiền, cần đối soát phản hồi, yêu cầu nghiệp vụ, bút toán và căn cứ của tình huống so sánh. Không lấy toàn bộ giá trị đơn 900.000 đồng làm lợi ích của việc chặn một bản gửi lại.

Khóa nhận diện yêu cầu và cách xử lý trạng thái chưa rõ phải dựa trên hợp đồng thực tế. Không dùng riêng số tiền làm khóa vì hai yêu cầu độc lập có thể cùng số tiền. Bài không thêm chính sách hoàn hoặc quyền hủy/bù giao dịch.

### 12.2. Sự kiện API giao hàng

Dữ kiện: sự kiện giao hàng có thể đến sai thứ tự, gửi trùng hoặc thất lạc; đối soát theo mã vận đơn và mã sự kiện.

Chặn áp dụng lặp, giữ thứ tự đúng và phát hiện thiếu có thể bảo vệ chất lượng dịch vụ. Tuy nhiên, muốn quy thành tiền cần có căn cứ cho chi phí hỗ trợ, thông báo, làm lại hoặc tác động khác trong phạm vi cụ thể.

Không mặc định mỗi bản gửi lại đều tạo một thông báo sai hoặc một khoản bồi thường. Không tự đặt số tiền thiệt hại, SLA hoặc chính sách giao hàng. Không coi bản nhận sau cùng là sự kiện nghiệp vụ mới nhất; thiếu bản ghi chưa chứng minh hoạt động chưa xảy ra.

Hai ví dụ độc lập cho thấy chất lượng có giá trị ngay cả khi chưa quy được thành tiền. Có thể giữ chúng trong luận chứng như kết quả cần bảo vệ, cùng cách kiểm chứng, thay vì tạo số tiền thiếu căn cứ để làm ROI đẹp.

## 13. Thực hành: kiểm tra và sửa kết luận tài chính

### Đề bài

Dùng dòng tiền A, B và kịch bản lợi ích A đạt 80% đã nêu. Đây là các bộ số liệu giả lập để luyện tính toán; không coi V01–V08 là nguồn đã chứng minh lợi ích của A hoặc B.

Thực hiện:

1. Tính ROI A theo quy ước tổng chi phí; giải thích vì sao nó không phải tỷ lệ mỗi năm.
2. Tính hoàn vốn A theo giả định tiền đến cuối năm; chỉ ra khi nào mới dùng nội suy phần năm.
3. Tính NPV A ở 10% và kiểm tra khoản mốc 0 chỉ được tính một lần.
4. So A với B, giữ cùng tổng lợi ích/chi phí và phạm vi; giải thích khác biệt thời điểm.
5. Tính lại khi lợi ích A chỉ còn 80%; giải thích vì sao ROI dương nhưng NPV âm.
6. Phân loại các phát biểu dưới đây: phù hợp, sai công thức hoặc vượt bằng chứng.
7. Viết khuyến nghị có điều kiện và danh sách bằng chứng còn thiếu trước khi sử dụng mô hình cho quyết định.

Các phát biểu cố ý viết có vấn đề:

| Mã | Phát biểu |
|---|---|
| S01 | A tạo ROI 31,25% mỗi năm |
| S02 | A hoàn vốn sau 2 năm 2 tháng dù chỉ nhận tiền cuối năm |
| S03 | PV của ba dòng dương là 122,76 nên NPV bằng 122,76 triệu |
| S04 | Kịch bản 80% vẫn ROI 5% nên chắc chắn đạt yêu cầu lợi tức 10% |
| S05 | Mô hình B có NPV cao hơn ở 10% nếu các giả định cùng phạm vi đúng |
| S06 | V05 thiếu mốc bắt đầu nên có thời gian chờ bằng 0 |
| S07 | Có ba bản nhận hoàn tiền nên chắc chắn đã hoàn thừa 200.000 đồng |
| S08 | Phương án vi phạm R2 vẫn nên chọn nếu ROI cao nhất |
| S09 | Nếu lợi ích chỉ là giờ lương cố định được giải phóng, cần báo riêng giá trị nguồn lực và dựng lại mô hình tiền |
| S10 | NPV dương chứng minh đã có tiền trong tài khoản để triển khai |

### Tự đối chiếu

| Mã | Kết luận | Cách sửa hoặc điều kiện |
|---|---|---|
| S01 | Sai kỳ diễn giải | 31,25% cho toàn ba năm theo công thức đã chốt |
| S02 | Sai giả định thời điểm | Hoàn vốn cuối năm 3; chỉ nội suy với lịch tiền trong năm phù hợp |
| S03 | Sai phạm vi NPV | Trừ khoản mốc 0 một lần, còn khoảng 22,76 triệu |
| S04 | Vượt ý nghĩa ROI | NPV của kịch bản tại 10% khoảng âm 11,74 triệu; ROI đơn giản không phải lợi tức hàng năm |
| S05 | Phù hợp trong điều kiện đã nêu | B khoảng 25,92 triệu, A khoảng 22,76 triệu; vẫn phải chứng minh khả năng tạo dòng tiền |
| S06 | Sai cách xử lý dữ liệu thiếu | V05 chưa rõ, không gán 0 hoặc tự coi đang mở |
| S07 | Vượt bằng chứng | Đối soát bút toán và định danh; số lần nhận không bằng số lần thực hiện |
| S08 | Sai cách dùng chỉ số | Điều kiện bắt buộc phải đáp ứng trước đánh đổi tài chính |
| S09 | Phù hợp | Giữ riêng tiền, năng lực được giải phóng và cơ hội tạo giá trị |
| S10 | Vượt ý nghĩa NPV | NPV không thay lịch tiền, khả năng bố trí nguồn và quyết định tài trợ |

Không có mức lợi tức bắt buộc 10% được xác nhận trong bài. 10% chỉ là tỷ lệ chiết khấu giả lập. S04 còn không được phép biến giả định này thành chính sách của tổ chức.

Các đáp án số chính:

```text
A:
  Tổng lợi ích 210; tổng chi phí 160; ROI 31,25%.
  Hoàn vốn đơn giản cuối năm 3.
  NPV_10% ≈ 22,76.
  Hoàn vốn có chiết khấu cuối năm 3.

B:
  ROI 31,25%.
  Hoàn vốn đơn giản cuối năm 2.
  NPV_10% ≈ 25,92.
  Hoàn vốn có chiết khấu cuối năm 3.

A với lợi ích bằng 80%:
  Tổng lợi ích 168; chi phí 160; ROI 5%.
  Hoàn vốn đơn giản cuối năm 3.
  NPV_10% ≈ -11,74.
```

Đơn vị tiền trong toàn bộ đáp án số trên là triệu đồng. Không cộng kết quả A với B như thể đó là hai phần của một dự án; đây là hai phương án để so sánh.

Một khuyến nghị phù hợp:

> Trong mô hình giả lập ba năm, A và B có cùng ROI 31,25%; B thu lợi sớm hơn nên hoàn vốn đơn giản sớm hơn và có NPV cao hơn tại 10%. Chưa đủ căn cứ chọn triển khai vì dòng lợi ích tiền, toàn bộ chi phí và khả năng đáp ứng R1–R4 cần được xác minh. Kịch bản lợi ích A giảm 20% làm NPV âm dù ROI còn dương, nên việc kiểm chứng lợi ích và thời điểm có thể thay đổi kết luận. Cần xác nhận cơ sở chiết khấu, lịch tiền và nguồn lực thực hiện trước bước cam kết.

Không biến khuyến nghị “xác minh B tiếp” thành “B đã được chọn”, hoặc biến các số giả định thành lợi ích đã nghiệm thu.

## 14. Giữ mô hình cùng bằng chứng và cách đo sau thay đổi

Một hồ sơ gọn nên lưu:

| Thành phần | Nội dung cần truy lại |
|---|---|
| Quyết định | Phương án, mốc so sánh và phạm vi đang xem |
| Quy tắc | Điều kiện bắt buộc và bằng chứng đáp ứng |
| Dòng tiền | Lợi ích, chi phí, thời điểm, đơn vị và cách tránh tính trùng |
| Cơ sở tính | Công thức ROI, loại hoàn vốn, tỷ lệ chiết khấu và kỳ |
| Nguồn | Báo giá, dữ liệu thao tác, số liệu vận hành hoặc giả định |
| Giới hạn | Khoản chưa định lượng, thuế/lạm phát hoặc phần chưa có trong mô hình |
| Nhạy cảm | Kịch bản nào làm đổi kết luận và bằng chứng cần ưu tiên |
| Theo dõi | Ai xác minh lợi ích, dữ liệu nào được thu, cách tách tiền khỏi giờ công |
| Cập nhật | Phiên bản, lý do thay đổi, dự báo còn lại và kết quả thực tế đến mốc |

Sau triển khai, tách giá trị đã quan sát với phần còn dự báo. Nếu lợi ích thực tế thấp hoặc đến muộn, cập nhật đúng kỳ và nêu nguyên nhân có căn cứ; không chuyển khoản chưa xảy ra thành đã đạt.

Khi dự báo thay đổi, cũng xem lại việc tuân thủ, dữ liệu chất lượng và tác động ngoài tiền. Một tỷ lệ đẹp không đủ nếu hệ thống đang phân cấp sai hoặc làm mất bằng chứng.

ROI giúp nhìn tỷ lệ theo một quy ước, hoàn vốn giúp nhìn thời điểm thu hồi và NPV giúp nhìn giá trị của toàn lịch tiền tại cùng mốc. Dùng chúng khi câu hỏi và dữ liệu phù hợp, đồng thời giữ rõ giả định, nghĩa vụ nghiệp vụ và điều chưa được chứng minh.
