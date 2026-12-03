# Annual loss expectancy

Annual loss expectancy (ALE, mức tổn thất kỳ vọng hằng năm) là ước lượng giá trị tổn thất trung bình mà một kịch bản rủi ro có thể gây ra trong một năm. ALE giúp tổ chức chuyển một kịch bản an toàn thông tin thành con số tiền tệ có thể so sánh, theo dõi và dùng để thảo luận về ưu tiên kiểm soát. Phương pháp thường kết hợp ba thành phần: tổn thất của một lần xảy ra, tần suất xảy ra hằng năm và mối quan hệ giữa chúng.

Trong module **SECURITY_GOVERNANCE_RISK**, ALE hỗ trợ đánh giá tác động tài chính của rủi ro, so sánh phương án xử lý và giải thích quyết định phân bổ nguồn lực. ALE là mô hình ước lượng dựa trên dữ liệu và giả định; kết quả không phải lời tiên đoán chính xác về số tiền chắc chắn sẽ mất trong năm tới. Người sử dụng cần ghi rõ kịch bản, phạm vi, nguồn dữ liệu, thời kỳ, giả định và giới hạn để lãnh đạo hiểu con số đang phản ánh điều gì.

## 1. ALE dùng để trả lời câu hỏi nào?

Một tổ chức có thể gặp nhiều kịch bản rủi ro: ransomware làm gián đoạn dịch vụ, tài khoản quản trị bị chiếm quyền, dữ liệu khách hàng bị lộ, nhà cung cấp ngừng hoạt động hoặc thiết bị bị mất. Mỗi kịch bản có khả năng xảy ra và hậu quả tài chính khác nhau.

ALE giúp trả lời những câu hỏi như:

- Một kịch bản có thể gây tổn thất bao nhiêu cho mỗi lần xảy ra?
- Kịch bản đó có thể xảy ra bao nhiêu lần trong một năm?
- Mức tổn thất kỳ vọng trong một năm là bao nhiêu?
- Sau khi triển khai kiểm soát, tổn thất kỳ vọng có thể giảm bao nhiêu?
- Chi phí vận hành kiểm soát có tương xứng với mức giảm tổn thất ước lượng không?
- Kịch bản nào nên được ưu tiên phân tích hoặc trình cấp quản trị?

ALE đặc biệt hữu ích khi cần so sánh các kịch bản có đặc điểm khác nhau. Một sự cố ít xảy ra nhưng gây tổn thất lớn có thể có ALE tương đương với sự cố thường xuyên nhưng tác động nhỏ. Tuy nhiên, chỉ nhìn vào ALE có thể che khuất một sự kiện có hậu quả cực lớn hoặc nghĩa vụ bắt buộc. Vì vậy, ALE cần được xem cùng mức tác động nghiêm trọng, khẩu vị rủi ro, nghĩa vụ pháp lý và khả năng chịu đựng của tổ chức.

## 2. Công thức cơ bản

Mô hình định lượng thường dùng ba đại lượng:

- **SLE (Single Loss Expectancy):** tổn thất ước tính cho một lần xảy ra của kịch bản.
- **ARO (Annualized Rate of Occurrence):** tần suất xảy ra được quy đổi theo năm.
- **ALE (Annual Loss Expectancy):** tổn thất kỳ vọng trong một năm.

Công thức:

\[
\text{ALE} = \text{SLE} \times \text{ARO}
\]

Trong mô hình SLE truyền thống, tổn thất một lần được ước lượng bằng:

\[
\text{SLE} = \text{AV} \times \text{EF}
\]

Trong đó:

- **AV (Asset Value):** giá trị kinh tế của tài sản hoặc hoạt động chịu ảnh hưởng.
- **EF (Exposure Factor):** tỷ lệ tổn thất của tài sản hoặc giá trị đang xét trong một lần xảy ra.

Kết hợp hai công thức:

\[
\text{ALE} = \text{AV} \times \text{EF} \times \text{ARO}
\]

Đơn vị cần nhất quán. Nếu AV và SLE được tính bằng đồng Việt Nam, ALE cũng có đơn vị đồng Việt Nam mỗi năm. ARO có đơn vị số lần xảy ra mỗi năm.

Công thức là mô hình đơn giản hóa. Với một số kịch bản, việc ước lượng trực tiếp các khoản chi phí của một sự cố sẽ phù hợp hơn việc gán một giá trị tài sản duy nhất rồi nhân với EF. Dù chọn cách nào, cần tránh tính trùng cùng một khoản tổn thất.

## 3. Xác định Asset Value (AV)

AV là giá trị kinh tế liên quan đến tài sản hoặc hoạt động bị ảnh hưởng trong kịch bản. Không nên mặc định AV bằng giá mua, giá trị sổ sách hoặc chi phí thay thế thiết bị. Một hệ thống có thể có giá trị phần cứng thấp nhưng hỗ trợ quy trình tạo doanh thu lớn hoặc lưu trữ dữ liệu có hậu quả nghiêm trọng nếu bị lộ.

Tùy kịch bản, AV có thể phản ánh:

- Chi phí thay thế hoặc tái tạo tài sản.
- Chi phí phục hồi dữ liệu, ứng dụng hoặc cấu hình.
- Giá trị hoạt động bị gián đoạn.
- Doanh thu hoặc biên lợi nhuận có thể bị mất.
- Chi phí nhân sự, điều tra, ứng phó và khôi phục.
- Chi phí hỗ trợ khách hàng, thông báo hoặc khắc phục hậu quả.
- Nghĩa vụ bồi thường, chế tài hoặc chi phí pháp lý có căn cứ.
- Tác động đến các quy trình và tài sản phụ thuộc.

Không nhất thiết cộng tất cả các khoản trên vào AV. Có thể ước lượng tổn thất từng lần trực tiếp từ các khoản chi phí. Nếu dùng AV, cần định nghĩa AV đại diện cho giá trị nào và khoản tổn thất nào đã được phản ánh ở EF. Nếu AV đã bao gồm chi phí gián đoạn, không cộng lại cùng chi phí đó trong SLE.

Ví dụ, giá mua một máy chủ là 200 triệu đồng nhưng máy chủ hỗ trợ hệ thống xử lý đơn hàng. Một ngày ngừng hoạt động có thể làm mất doanh thu, phát sinh chi phí xử lý thủ công và vi phạm cam kết dịch vụ. Giá mua máy chủ không phản ánh đầy đủ tổn thất trong kịch bản ngừng dịch vụ.

## 4. Ước lượng Exposure Factor (EF)

EF là tỷ lệ phần giá trị đang xét có thể bị tổn thất trong một lần xảy ra. EF thường được biểu diễn dưới dạng tỷ lệ hoặc phần trăm từ 0 đến 1 (hoặc 0% đến 100%) trong mô hình đơn giản.

\[
\text{EF} = \frac{\text{SLE}}{\text{AV}}
\]

Ví dụ:

- AV của tài sản và hoạt động được xác định là 1 tỷ đồng.
- Một sự cố dự kiến gây tổn thất tương đương 25% giá trị này.
- EF = 0,25.
- SLE = 1 tỷ × 0,25 = 250 triệu đồng.

EF phụ thuộc vào kịch bản. Cùng một tài sản có thể có EF khác nhau khi bị mất thiết bị, bị mã hóa dữ liệu, bị lộ thông tin hoặc bị gián đoạn dịch vụ. Không nên gán một EF chung cho mọi mối đe dọa.

Khi ước lượng EF, hãy xem xét:

- Phạm vi tài sản hoặc dữ liệu bị ảnh hưởng.
- Mức độ và thời gian gián đoạn.
- Khả năng khôi phục hoặc thay thế.
- Phần dữ liệu có thể bị mất, tiết lộ hoặc sửa đổi.
- Khả năng kiểm soát lan rộng sang hệ thống khác.
- Biện pháp phục hồi và chi phí khắc phục.
- Nghĩa vụ và chi phí phát sinh sau sự cố.

Nếu không có dữ liệu đủ tốt để ước lượng EF, có thể dùng khoảng thấp, cơ sở và cao; ghi rõ căn cứ và người xác nhận. Không nên trình bày một con số chính xác đến hàng đơn vị khi dữ liệu chỉ hỗ trợ ước lượng sơ bộ.

## 5. Ước lượng Single Loss Expectancy (SLE)

SLE là tổn thất ước tính cho một lần xảy ra của kịch bản. Có hai cách phổ biến để ước lượng:

**Cách 1: AV × EF**

Dùng khi tổ chức có thể xác định giá trị tài sản hoặc hoạt động và ước lượng tỷ lệ tổn thất.

**Cách 2: Cộng các khoản tổn thất theo kịch bản**

Dùng khi tổn thất được mô tả tốt hơn bằng các thành phần chi phí cụ thể, ví dụ:

| Khoản tổn thất một lần | Ước lượng |
|---|---:|
| Điều tra và ứng phó sự cố | 40 triệu đồng |
| Phục hồi dữ liệu và hệ thống | 70 triệu đồng |
| Nhân sự làm thêm và xử lý thủ công | 25 triệu đồng |
| Hỗ trợ khách hàng và khắc phục dịch vụ | 35 triệu đồng |
| Bồi thường hoặc chi phí hợp đồng có căn cứ | 30 triệu đồng |
| **Tổng SLE** | **200 triệu đồng** |

Các khoản chỉ là ví dụ. Tổ chức cần xác định chi phí trực tiếp, gián tiếp và khoản có thể phát sinh; tránh cộng một tổn thất vào nhiều dòng. Những tác động khó định lượng như mất niềm tin hoặc ảnh hưởng lâu dài đến thương hiệu có thể được mô tả riêng nếu chưa có cơ sở tiền tệ đáng tin cậy.

SLE không nhất thiết là toàn bộ giá trị tài sản. Nếu một sự cố chỉ ảnh hưởng một phần dữ liệu hoặc một số giờ dịch vụ, tổn thất có thể nhỏ hơn giá trị toàn bộ tài sản. Ngược lại, tổn thất gián tiếp có thể vượt xa chi phí thay thế tài sản vật lý.

## 6. Ước lượng Annualized Rate of Occurrence (ARO)

ARO là tần suất xảy ra được quy đổi theo năm. Đây là số lần xảy ra trung bình trong một năm theo mô hình hoặc dữ liệu đã chọn, không nhất thiết là xác suất có hoặc không có sự cố trong năm.

Cách ước lượng đơn giản từ dữ liệu lịch sử:

\[
\text{ARO} = \frac{\text{Số lần xảy ra trong kỳ quan sát}}{\text{Số năm quan sát}}
\]

Ví dụ:

- Trong 5 năm, tổ chức ghi nhận 2 sự cố cùng loại.
- ARO ước lượng = 2 ÷ 5 = 0,4 lần mỗi năm.
- Có thể diễn giải là trung bình 0,4 sự cố mỗi năm, tương đương khoảng một sự cố trong 2,5 năm nếu tần suất ổn định.

ARO có thể lớn hơn 1. Ví dụ ARO = 3 nghĩa là trung bình 3 lần xảy ra mỗi năm, không phải xác suất 300%.

Khi ước lượng ARO, cần xem xét:

- Số sự cố trong dữ liệu lịch sử và mức độ đầy đủ của dữ liệu.
- Thời gian quan sát và số lượng tài sản hoặc hệ thống phơi lộ.
- Thay đổi về quy mô, công nghệ, cấu hình và biện pháp bảo vệ.
- Mức độ hoạt động của tổ chức, chẳng hạn số giao dịch hoặc số người dùng.
- Thông tin ngành, dữ liệu bên ngoài và đánh giá chuyên gia.
- Sự khác biệt giữa sự cố được phát hiện, sự cố được báo cáo và sự cố thực tế.

Không nên dùng số sự cố lịch sử một cách máy móc nếu tổ chức đã thay đổi đáng kể. Năm năm trước có thể có ít người dùng, kiến trúc khác hoặc kiểm soát yếu hơn hiện tại. Ngược lại, dữ liệu nội bộ ít sự cố không chứng minh ARO thấp nếu khả năng phát hiện và báo cáo còn hạn chế.

## 7. Phân biệt ARO với xác suất xảy ra trong năm

ARO biểu diễn tần suất trung bình theo năm. Nó khác với xác suất có ít nhất một sự kiện trong một năm.

Nếu dùng mô hình Poisson với giả định tần suất không đổi và các lần xảy ra độc lập theo thời gian, xác suất có ít nhất một sự kiện trong một năm có thể ước lượng:

\[
P(N \geq 1) = 1 - e^{-\text{ARO}}
\]

Ví dụ ARO = 0,2 thì xác suất có ít nhất một sự kiện trong năm theo giả định Poisson xấp xỉ 18,1%, không phải 20% một cách chính xác. Đây là phép chuyển đổi chỉ phù hợp khi giả định mô hình hợp lý; không cần dùng nếu dữ liệu không hỗ trợ giả định đó.

Trong thực hành ALE cơ bản, có thể sử dụng ARO trực tiếp để tính tổn thất kỳ vọng. Không nên gọi ARO là “xác suất” khi nó có thể lớn hơn 1 hoặc biểu diễn nhiều lần xảy ra trong một năm.

## 8. Ví dụ tính ALE từ đầu

Một công ty cung cấp dịch vụ trực tuyến muốn ước lượng tổn thất hằng năm từ kịch bản hệ thống xử lý đơn hàng bị ransomware làm gián đoạn.

Nhóm đánh giá xác định:

- AV của hoạt động và tài sản liên quan: 1,2 tỷ đồng.
- EF ước lượng cho một sự cố: 20% (0,20).
- ARO ước lượng: 0,4 lần mỗi năm.

Tính SLE:

\[
\text{SLE} = 1.200.000.000 \times 0,20
= 240.000.000 \text{ đồng}
\]

Tính ALE:

\[
\text{ALE} = 240.000.000 \times 0,4
= 96.000.000 \text{ đồng/năm}
\]

Kết quả ALE là 96 triệu đồng mỗi năm. Cách diễn giải phù hợp là: với các giả định hiện tại, tổn thất trung bình kỳ vọng từ kịch bản này được ước lượng khoảng 96 triệu đồng mỗi năm.

Không nên diễn giải rằng công ty chắc chắn mất 96 triệu đồng trong năm tới. Tổn thất thực tế có thể bằng 0 trong một năm, hoặc cao hơn nhiều nếu sự cố nghiêm trọng xảy ra. ALE là giá trị kỳ vọng dài hạn theo mô hình, không phải giới hạn tổn thất tối đa.

## 9. Bóc tách SLE bằng các khoản chi phí

Nếu AV và EF khó xác định, nhóm đánh giá có thể ước lượng SLE từ các khoản chi phí của kịch bản. Ví dụ sự cố làm gián đoạn hệ thống trong một ngày:

| Thành phần | Cách ước lượng | Tổn thất |
|---|---|---:|
| Khôi phục máy chủ và dữ liệu | Nhân công, dịch vụ phục hồi, thiết bị | 65 triệu đồng |
| Gián đoạn hoạt động | Biên lợi nhuận mất đi trong thời gian ngừng dịch vụ | 80 triệu đồng |
| Xử lý thủ công | Nhân sự xử lý đơn hàng ngoài hệ thống | 20 triệu đồng |
| Ứng phó và điều tra | Chuyên gia, phân tích và hỗ trợ kỹ thuật | 35 triệu đồng |
| Hỗ trợ khách hàng | Tiếp nhận khiếu nại và xử lý yêu cầu | 15 triệu đồng |
| **Tổng** |  | **215 triệu đồng** |

Nếu ARO được ước lượng là 0,3 lần mỗi năm:

\[
\text{ALE} = 215.000.000 \times 0,3
= 64.500.000 \text{ đồng/năm}
\]

Khi bóc tách chi phí, cần xác định rõ khoản nào là chi phí tăng thêm do sự cố, khoản nào là doanh thu mất đi và khoản nào chỉ là chuyển dịch nội bộ. Không nên cộng toàn bộ doanh thu bị mất nếu một phần đơn hàng có thể được thực hiện bù sau khi dịch vụ phục hồi. Có thể dùng biên lợi nhuận bị mất thay vì doanh thu gộp để tránh phóng đại tác động.

## 10. Dữ liệu và nguồn thông tin để ước lượng

Chất lượng ALE phụ thuộc nhiều vào dữ liệu đầu vào. Nên kết hợp dữ liệu nội bộ, dữ liệu bên ngoài và ý kiến chuyên gia.

| Thành phần | Nguồn dữ liệu có thể dùng |
|---|---|
| AV | Danh mục tài sản, tài chính, chi phí thay thế, phân tích tác động nghiệp vụ |
| EF | Hồ sơ sự cố, chi phí phục hồi, phạm vi dữ liệu, thời gian gián đoạn, đánh giá chuyên gia |
| ARO | Lịch sử sự cố, ticket, báo cáo SOC, dữ liệu ngành, dữ liệu nhà cung cấp |
| Chi phí kiểm soát | Ngân sách, báo giá, chi phí nhân sự, vận hành, bảo trì và đào tạo |
| Hiệu quả kiểm soát | Kết quả kiểm thử, nhật ký, báo cáo giám sát, kiểm tra mẫu và dữ liệu sự cố sau triển khai |

Khi dùng dữ liệu nội bộ, cần kiểm tra định nghĩa “sự cố”, cách ghi nhận sự cố lặp lại, thời gian quan sát và mức độ đầy đủ. Nếu một sự kiện kéo dài nhiều ngày được ghi thành nhiều ticket, cần xác định đó là một sự cố hay nhiều lần xảy ra theo định nghĩa của mô hình.

Dữ liệu bên ngoài cần được xem xét về ngành, quy mô tổ chức, công nghệ, địa lý, thời kỳ và định nghĩa sự cố. Không nên lấy tỷ lệ của một ngành hoặc quốc gia rồi áp dụng trực tiếp cho tổ chức mà không điều chỉnh.

Ý kiến chuyên gia hữu ích khi dữ liệu khan hiếm, nhưng cần ghi người tham gia, vai trò, giả định, căn cứ và mức độ bất định. Có thể tổ chức hội thảo ước lượng để thống nhất khoảng giá trị thay vì ép mọi người chọn một con số duy nhất.

## 11. Ước lượng khi thiếu dữ liệu lịch sử

Tổ chức mới, hệ thống mới hoặc loại tấn công mới có thể không có đủ dữ liệu để tính ARO đáng tin cậy. Khi đó, không nên tạo số liệu giả hoặc coi “chưa từng xảy ra” là ARO bằng 0.

Có thể thực hiện theo các bước:

1. Xác định chính xác sự kiện và phạm vi phơi lộ.
2. Thu thập dữ liệu từ hệ thống tương tự, ngành hoặc nhà cung cấp.
3. Hỏi ý kiến nhiều chuyên gia độc lập về khoảng tần suất có thể xảy ra.
4. Xem xét mức độ phơi lộ, điểm yếu, năng lực đe dọa và hiệu quả kiểm soát.
5. Xây dựng kịch bản thấp, cơ sở và cao.
6. Ghi rõ giả định, nguồn, mức tin cậy và thời điểm cần cập nhật.
7. Theo dõi dữ liệu thực tế sau khi hệ thống vận hành.

Ví dụ, nếu chưa có dữ liệu nội bộ về ransomware, nhóm có thể ước lượng ARO trong một khoảng, chẳng hạn 0,1 đến 0,5 lần mỗi năm, dựa trên dữ liệu tham chiếu và đánh giá mức phơi lộ. Khoảng này chỉ là giả định minh họa; tổ chức phải xác định phạm vi và căn cứ cụ thể trước khi dùng.

Nếu bất định quá lớn, có thể trình bày kết quả định tính song song với khoảng ALE và nêu rõ quyết định không nên dựa vào một điểm ước lượng đơn lẻ.

## 12. Tính ALE cho nhiều kịch bản

Một tổ chức thường có nhiều kịch bản rủi ro. Có thể tính ALE riêng cho từng kịch bản rồi tổng hợp để hỗ trợ nhìn nhận mức tổn thất kỳ vọng.

Ví dụ:

| Kịch bản | SLE | ARO | ALE |
|---|---:|---:|---:|
| Gián đoạn hệ thống bán hàng | 240 triệu | 0,4 | 96 triệu/năm |
| Mất thiết bị chứa dữ liệu | 80 triệu | 0,3 | 24 triệu/năm |
| Tài khoản nhà cung cấp bị chiếm quyền | 500 triệu | 0,1 | 50 triệu/năm |
| **Tổng minh họa** |  |  | **170 triệu/năm** |

Đơn vị tiền tệ trong bảng là đồng Việt Nam; ARO là số lần mỗi năm.

Có thể cộng các giá trị kỳ vọng nếu mỗi kịch bản được định nghĩa rõ và tổn thất không bị đếm trùng. Nếu một sự cố gốc có thể tạo ra nhiều hậu quả, cần xác định đó là một kịch bản tổng hợp hay các kịch bản riêng có phần tổn thất chồng lấn. Không cộng trùng chi phí ứng phó, gián đoạn hoặc bồi thường.

Tổng ALE không cho biết phân phối tổn thất tổng thể, mức tổn thất cực đại hoặc khả năng nhiều sự kiện xảy ra đồng thời. Nếu các kịch bản có tương quan, tổ chức cần phân tích thêm kịch bản kết hợp và khả năng rủi ro tập trung.

## 13. Phân tích độ nhạy và khoảng ước lượng

Một kết quả ALE thay đổi khi AV, EF hoặc ARO thay đổi. Vì các đầu vào thường không chắc chắn, nên cần xem mức nhạy của kết quả đối với từng giả định.

Giả sử SLE là 240 triệu đồng:

| ARO | ALE |
|---:|---:|
| 0,1 lần/năm | 24 triệu đồng/năm |
| 0,2 lần/năm | 48 triệu đồng/năm |
| 0,4 lần/năm | 96 triệu đồng/năm |
| 0,6 lần/năm | 144 triệu đồng/năm |
| 1 lần/năm | 240 triệu đồng/năm |

Bảng cho thấy ALE tăng tuyến tính theo ARO khi SLE giữ nguyên. Tương tự, nếu ARO giữ nguyên, ALE tăng tuyến tính theo SLE.

Có thể xây dựng ba kịch bản:

- **Thấp:** giả định tổn thất và tần suất thuận lợi nhưng vẫn có căn cứ.
- **Cơ sở:** giả định được xem là hợp lý nhất dựa trên dữ liệu hiện có.
- **Cao:** giả định bất lợi nhưng có thể xảy ra và cần được cân nhắc.

Không nên chọn kịch bản thấp để làm đẹp hiệu quả đầu tư hoặc chọn kịch bản cao mà không giải thích căn cứ. Hãy nêu rõ yếu tố nào làm kết quả thay đổi và quyết định nào nhạy cảm nhất với giả định đó.

## 14. Dùng ALE để so sánh phương án kiểm soát

ALE có thể hỗ trợ so sánh mức tổn thất kỳ vọng trước và sau kiểm soát. Cần đánh giá lại SLE hoặc ARO sau khi xác định kiểm soát có thể giảm phần nào của kịch bản.

Ví dụ trước khi triển khai kiểm soát:

- SLE = 240 triệu đồng.
- ARO = 0,4 lần mỗi năm.
- ALE trước kiểm soát = 240 triệu × 0,4 = 96 triệu đồng/năm.

Sau khi triển khai phân đoạn mạng, sao lưu độc lập và giám sát:

- SLE ước lượng giảm còn 180 triệu đồng do phạm vi và thời gian phục hồi giảm.
- ARO ước lượng giảm còn 0,2 lần mỗi năm.
- ALE sau kiểm soát = 180 triệu × 0,2 = 36 triệu đồng/năm.

Mức giảm tổn thất kỳ vọng:

\[
\Delta \text{ALE} = 96 - 36 = 60 \text{ triệu đồng/năm}
\]

Đây là lợi ích giảm tổn thất kỳ vọng theo mô hình. Cần xác minh kiểm soát thực sự ảnh hưởng đến EF/SLE hoặc ARO như giả định và không được tính lợi ích trước khi triển khai, kiểm thử và có bằng chứng.

## 15. So sánh lợi ích với chi phí kiểm soát

Để hỗ trợ quyết định đầu tư, có thể so sánh mức giảm ALE với chi phí kiểm soát được quy đổi theo năm.

Chi phí hằng năm nên tính đến:

- Chi phí mua sắm hoặc triển khai được phân bổ theo thời gian sử dụng.
- Phí bản quyền, thuê bao hoặc dịch vụ.
- Nhân sự vận hành, giám sát và hỗ trợ.
- Bảo trì, cập nhật, kiểm thử và đào tạo.
- Chi phí tích hợp, quản lý nhà cung cấp và chi phí phát sinh.
- Tác động vận hành hoặc chi phí cơ hội khi triển khai.

Một chỉ số tham khảo:

\[
\text{Lợi ích ròng ước lượng hằng năm}
= \Delta \text{ALE} - \text{Chi phí kiểm soát hằng năm}
\]

Trong ví dụ trước, nếu kiểm soát có chi phí thường niên 42 triệu đồng:

\[
60 - 42 = 18 \text{ triệu đồng/năm}
\]

Theo các giả định của ví dụ, lợi ích giảm tổn thất kỳ vọng vượt chi phí thường niên khoảng 18 triệu đồng. Đây không phải khoản tiết kiệm chắc chắn và cũng chưa phải phân tích tài chính đầy đủ. Cần xem thêm thời gian đầu tư, vòng đời, dòng tiền, bất định, chi phí chuyển đổi và lợi ích phi tài chính.

Không nên loại bỏ một kiểm soát chỉ vì chi phí cao hơn mức giảm ALE. Kiểm soát có thể cần thiết để đáp ứng nghĩa vụ pháp lý, hợp đồng, khẩu vị rủi ro, bảo vệ con người hoặc duy trì giấy phép. ALE là một đầu vào cho quyết định, không thay thế thẩm quyền quản trị.

## 16. Phân biệt ALE gộp và tổn thất ròng

Một số tổ chức có bảo hiểm, bồi thường hợp đồng hoặc cơ chế chia sẻ tổn thất. Cần phân biệt:

- **Tổn thất gộp:** tổng tổn thất trước khi tính khoản thu hồi hoặc chuyển giao.
- **Tổn thất ròng:** phần tổ chức dự kiến tự chịu sau khi tính các khoản thu hồi có căn cứ, điều kiện và giới hạn áp dụng.

Bảo hiểm không nhất thiết làm giảm xác suất sự cố hoặc tổng thiệt hại. Nó có thể giảm phần tổ chức phải tự chi trả nếu sự kiện thuộc phạm vi bảo hiểm và đáp ứng điều kiện hợp đồng. Phí bảo hiểm, mức khấu trừ, giới hạn bồi thường, loại trừ và thời gian xử lý yêu cầu cần được tính đến riêng.

Tương tự, hợp đồng với nhà cung cấp có điều khoản bồi thường không bảo đảm tổ chức sẽ thu hồi đầy đủ tổn thất. Khả năng thu hồi phụ thuộc điều khoản, giới hạn trách nhiệm, khả năng tài chính của bên kia và bằng chứng.

Khi báo cáo ALE, cần ghi rõ đang trình bày tổn thất gộp hay ròng và các giả định về bảo hiểm hoặc khoản thu hồi. Không nên trừ khoản thu hồi chưa chắc chắn như thể tiền đã nhận.

## 17. Những giới hạn của ALE

ALE là mô hình hữu ích nhưng có các giới hạn cần hiểu trước khi dùng:

- **Dữ liệu không đầy đủ:** sự cố ít được báo cáo hoặc cách ghi nhận thay đổi làm ARO sai lệch.
- **Tổn thất khó định lượng:** uy tín, niềm tin, tác động đến cá nhân và cơ hội kinh doanh khó quy thành tiền.
- **Tần suất thay đổi:** công nghệ, hành vi tấn công, quy mô và kiểm soát thay đổi theo thời gian.
- **Tổn thất không đồng nhất:** các sự cố cùng loại có thể có hậu quả rất khác nhau.
- **Sự kiện cực đoan:** một số sự kiện hiếm có thể gây tổn thất vượt xa mức trung bình.
- **Tương quan giữa kịch bản:** một sự cố chung có thể kích hoạt nhiều hệ quả cùng lúc.
- **Giả định mô hình:** một con số điểm có thể tạo cảm giác chính xác hơn dữ liệu thực tế.
- **Tác động phi tuyến:** tổn thất có thể tăng đột biến khi vượt một ngưỡng, ví dụ gián đoạn kéo dài gây mất khách hàng hoặc vi phạm điều khoản quan trọng.

ALE không thay thế đánh giá định tính, phân tích kịch bản nghiêm trọng, BIA, kiểm thử khôi phục hay phân tích rủi ro tuân thủ. Với rủi ro có hậu quả cực lớn nhưng dữ liệu tần suất yếu, cần trình bày riêng kịch bản nghiêm trọng và giới hạn của ước lượng trung bình.

## 18. Khi nào nên dùng phương pháp định lượng sâu hơn?

Nếu tổ chức có dữ liệu đủ tốt và cần hiểu phân phối tổn thất, có thể bổ sung phương pháp định lượng sâu hơn, chẳng hạn phân tích kịch bản nhiều mức, mô phỏng Monte Carlo hoặc phân tích tổn thất theo phân phối xác suất.

Các phương pháp này có thể hỗ trợ trả lời:

- Khoảng tổn thất nào có khả năng xuất hiện trong một năm?
- Xác suất vượt một ngưỡng tổn thất cụ thể là bao nhiêu?
- Những kịch bản nào đóng góp nhiều nhất vào phần đuôi phân phối?
- Tác động của sự kiện tương quan hoặc nhiều sự cố đồng thời ra sao?

Tuy nhiên, mô hình phức tạp không tự động chính xác hơn. Nếu dữ liệu đầu vào yếu, mô phỏng có thể chỉ tạo ra nhiều con số từ những giả định không chắc chắn. Cần ghi rõ phân phối, tham số, nguồn dữ liệu, cách kiểm định và người chịu trách nhiệm mô hình.

Với nhiều tổ chức, ALE theo kịch bản kết hợp phân tích thấp/cơ sở/cao đã đủ hỗ trợ ưu tiên ban đầu. Chỉ tăng độ phức tạp khi quyết định cần đưa ra thực sự phụ thuộc vào thông tin bổ sung.

## 19. Tích hợp ALE vào quy trình quản lý rủi ro

ALE cần được đặt trong quy trình quản lý rủi ro chung, không phải một bảng tính độc lập không có chủ sở hữu.

Một luồng công việc tham khảo:

1. Xác định mục tiêu, tài sản và phạm vi đánh giá.
2. Viết kịch bản rủi ro cụ thể.
3. Ước lượng AV hoặc trực tiếp bóc tách các khoản tổn thất.
4. Ước lượng EF và tính SLE.
5. Ước lượng ARO từ dữ liệu, nguồn tham chiếu hoặc chuyên gia.
6. Tính ALE và ghi giả định.
7. Phân tích độ nhạy và các kịch bản bất lợi.
8. Xác định kiểm soát hiện hữu và ALE sau kiểm soát nếu có căn cứ.
9. So sánh mức giảm ALE với chi phí kiểm soát và các nghĩa vụ khác.
10. Trình Risk owner và cấp có thẩm quyền quyết định phương án.
11. Theo dõi sự cố, kiểm soát và thay đổi để cập nhật mô hình.

~~~mermaid
flowchart TD
    A[Xác định mục tiêu và kịch bản] --> B[Ước lượng AV và EF]
    B --> C[Tính SLE = AV x EF]
    C --> D[Ước lượng ARO]
    D --> E[Tính ALE = SLE x ARO]
    E --> F[Phân tích giả định và độ nhạy]
    F --> G[Đánh giá phương án kiểm soát]
    G --> H[Ước lượng ALE sau kiểm soát]
    H --> I[So sánh giảm ALE với chi phí và nghĩa vụ]
    I --> J[Quyết định xử lý theo thẩm quyền]
    J --> K[Theo dõi dữ liệu và cập nhật]
    K --> A
~~~

Mỗi bước cần có người chịu trách nhiệm, nguồn dữ liệu và đầu ra. Nếu ARO hoặc EF chỉ là ước lượng sơ bộ, hồ sơ phải ghi rõ để người phê duyệt không hiểu nhầm độ tin cậy.

## 20. Mẫu bảng tính ALE

Có thể sử dụng bảng sau để tính một kịch bản. Các con số trong ví dụ chỉ minh họa cách tính.

| Trường | Giá trị ví dụ | Ghi chú |
|---|---:|---|
| Kịch bản | Ransomware làm gián đoạn hệ thống đơn hàng | Mô tả sự kiện và phạm vi |
| AV | 1.200.000.000 đồng | Giá trị kinh tế được xác định cho kịch bản |
| EF | 20% | Tỷ lệ tổn thất mỗi lần |
| SLE | 240.000.000 đồng | AV × EF |
| ARO | 0,4 lần/năm | Tần suất trung bình |
| ALE | 96.000.000 đồng/năm | SLE × ARO |
| Mức tin cậy | Trung bình | Dựa trên dữ liệu và giả định |
| Chủ sở hữu rủi ro | Chủ sở hữu dịch vụ | Vai trò chịu trách nhiệm theo dõi |
| Ngày đánh giá | Ngày lập hồ sơ | Cần cập nhật theo chu kỳ |

Công thức bảng tính minh họa:

~~~text
SLE = AV * EF
ALE = SLE * ARO
ALE_after = SLE_after * ARO_after
ALE_reduction = ALE_before - ALE_after
Net_annual_benefit = ALE_reduction - Annualized_Control_Cost
~~~

Nên lưu thêm nguồn dữ liệu, thời kỳ, người cung cấp, giả định, phương pháp ước lượng, phiên bản mô hình và người phê duyệt. Một bảng tính chỉ có công thức và kết quả mà không có căn cứ sẽ khó được rà soát hoặc tái lập.

## 21. Ví dụ thực hành: Ước lượng ALE cho sự cố rò rỉ dữ liệu

Một doanh nghiệp xử lý hồ sơ khách hàng trong hệ thống CRM. Kịch bản là tài khoản nhân viên bị chiếm quyền và dữ liệu bị truy cập hoặc xuất trái phép.

Nhóm đánh giá ước lượng một lần sự cố có thể gây:

| Khoản tổn thất | Ước lượng |
|---|---:|
| Điều tra, ứng phó và khắc phục | 120 triệu đồng |
| Khôi phục hệ thống và rà soát dữ liệu | 80 triệu đồng |
| Hỗ trợ khách hàng và xử lý khiếu nại | 60 triệu đồng |
| Chi phí pháp lý và tư vấn có căn cứ | 90 triệu đồng |
| Tổn thất hoạt động và khách hàng rời bỏ được ước lượng | 150 triệu đồng |
| **SLE** | **500 triệu đồng** |

Nhóm đánh giá dùng dữ liệu nội bộ và tham chiếu phù hợp để ước lượng ARO = 0,15 lần mỗi năm.

\[
\text{ALE} = 500.000.000 \times 0,15
= 75.000.000 \text{ đồng/năm}
\]

Kết quả được ghi là 75 triệu đồng/năm theo giả định hiện tại. Do dữ liệu về khách hàng rời bỏ còn bất định, nhóm cũng xây dựng kịch bản thấp và cao, thay vì coi 500 triệu là con số chắc chắn.

Sau khi triển khai MFA, giới hạn quyền xuất dữ liệu, cảnh báo tải dữ liệu lớn và rà soát tài khoản, nhóm ước lượng ARO có thể giảm. Tuy nhiên, cần kiểm tra phạm vi tài khoản, ngoại lệ, nhật ký và hiệu lực vận hành trước khi cập nhật ALE sau kiểm soát.

## 22. Ví dụ thực hành: So sánh hai phương án bảo vệ hệ thống

Một hệ thống nghiệp vụ có ALE hiện tại ước lượng 120 triệu đồng/năm. Tổ chức cân nhắc hai phương án:

| Phương án | ALE sau kiểm soát ước lượng | Giảm ALE | Chi phí thường niên | Chênh lệch giảm ALE trừ chi phí |
|---|---:|---:|---:|---:|
| A: Tăng cường giám sát và phản ứng | 70 triệu | 50 triệu | 30 triệu | 20 triệu |
| B: Phân đoạn mạng và sao lưu độc lập | 45 triệu | 75 triệu | 55 triệu | 20 triệu |

Theo số liệu minh họa, cả hai phương án có chênh lệch kỳ vọng tương tự. Phương án B giảm ALE nhiều hơn nhưng chi phí cũng cao hơn. Quyết định còn phụ thuộc thời gian triển khai, khả năng vận hành, mức độ bao phủ, rủi ro còn lại, phụ thuộc nhà cung cấp và nghĩa vụ bắt buộc.

Nếu phương án A không đáp ứng ngưỡng rủi ro của tổ chức, chênh lệch tài chính tương tự không đủ để kết luận hai phương án tương đương. Cần so sánh cả hậu quả nghiêm trọng, khả năng khôi phục và yêu cầu quản trị.

## 23. Bằng chứng và quản lý chất lượng ước lượng

Để ALE có thể được rà soát, cần lưu:

- Mô tả kịch bản và phạm vi tài sản.
- Cách xác định AV, EF và SLE hoặc bảng bóc tách chi phí.
- Cách ước lượng ARO và thời kỳ quan sát.
- Nguồn dữ liệu nội bộ, bên ngoài và ý kiến chuyên gia.
- Giả định, giới hạn và khoảng ước lượng.
- Công thức, phiên bản bảng tính và cách tổng hợp.
- Kết quả phân tích độ nhạy.
- Kiểm soát trước và sau xử lý cùng bằng chứng hiệu lực.
- Chi phí kiểm soát và cách quy đổi theo năm.
- Người lập, người rà soát, chủ sở hữu rủi ro và quyết định.

Chất lượng dữ liệu cần được xem xét định kỳ. Khi số lượng sự cố, mức hoạt động hoặc công nghệ thay đổi, ARO và SLE có thể không còn phù hợp. Nên ghi ngày cập nhật và sự kiện kích hoạt đánh giá lại, chẳng hạn sự cố lớn, thay đổi kiến trúc, mở rộng dịch vụ hoặc thay đổi nhà cung cấp.

Không nên sửa số liệu đầu vào mà không lưu lịch sử và lý do. Nếu kết quả thay đổi đáng kể giữa hai kỳ, cần giải thích đó là do rủi ro thay đổi, kiểm soát cải thiện, dữ liệu tốt hơn hay phương pháp được điều chỉnh.

## 24. Những sai lầm thường gặp

- Coi ALE là số tiền chắc chắn sẽ mất trong năm tiếp theo.
- Nhầm ARO với xác suất phần trăm và không nhận ra ARO có thể lớn hơn 1.
- Dùng giá trị sổ sách của thiết bị làm AV mà bỏ qua tác động hoạt động.
- Gán một EF chung cho nhiều kịch bản khác nhau.
- Tính ARO từ dữ liệu sự cố thiếu hoặc không cùng định nghĩa.
- Coi không có sự cố được ghi nhận là ARO bằng 0.
- Cộng trùng doanh thu mất, biên lợi nhuận, chi phí phục hồi hoặc bồi thường.
- Cộng ALE của các kịch bản chồng lấn mà không loại trừ tổn thất trùng.
- Chọn một con số điểm nhưng không ghi giả định và độ bất định.
- Tính hiệu quả kiểm soát dựa trên kế hoạch chưa triển khai.
- So sánh giảm ALE với chi phí nhưng bỏ qua nghĩa vụ bắt buộc và tác động phi tài chính.
- Trừ khoản bảo hiểm hoặc bồi thường chưa chắc thu hồi.
- Dùng kết quả ALE thấp để bỏ qua kịch bản có hậu quả cực đoan.
- Không cập nhật mô hình khi quy mô, công nghệ hoặc môi trường đe dọa thay đổi.

## 25. Danh sách tự rà soát khi tính ALE

| Câu hỏi | Điều cần xác minh |
|---|---|
| Kịch bản rủi ro có cụ thể không? | Sự kiện, tài sản, phạm vi và hậu quả được mô tả |
| AV có phản ánh giá trị kinh tế liên quan không? | Nguồn và cách tính được ghi rõ |
| EF có gắn với đúng kịch bản không? | Tỷ lệ tổn thất có căn cứ và không dùng chung máy móc |
| SLE có tránh tính trùng không? | Các khoản tổn thất được phân loại và đối chiếu |
| ARO có đơn vị và thời kỳ rõ không? | Số sự cố, số năm quan sát và định nghĩa sự kiện |
| Dữ liệu có đủ tin cậy không? | Nguồn, mức đầy đủ, thay đổi và giới hạn |
| ALE có đúng công thức và đơn vị không? | SLE × ARO, tiền tệ mỗi năm |
| Độ nhạy đã được xem xét chưa? | Kịch bản thấp, cơ sở, cao và yếu tố chi phối |
| Kiểm soát đã được xác minh chưa? | Thiết kế, triển khai, vận hành và ngoại lệ |
| Chi phí kiểm soát đã tính đủ chưa? | Đầu tư phân bổ, vận hành, bảo trì và nhân sự |
| Nghĩa vụ và khẩu vị rủi ro đã được xem xét chưa? | Không dùng ALE thay cho quyết định tuân thủ |
| Bằng chứng có thể tái lập không? | Bảng tính, giả định, nguồn và người rà soát |

## 26. Tự kiểm tra kết quả học tập

Sau khi hoàn thành bài học, người học cần có khả năng:

1. Giải thích ALE và mục đích sử dụng trong định lượng rủi ro an toàn thông tin.
2. Phân biệt AV, EF, SLE và ARO.
3. Tính SLE từ AV × EF hoặc từ các khoản tổn thất theo kịch bản.
4. Ước lượng ARO từ dữ liệu lịch sử và diễn giải đúng đơn vị lần mỗi năm.
5. Tính ALE bằng SLE × ARO và giải thích ý nghĩa kỳ vọng.
6. Phân biệt ARO với xác suất có ít nhất một sự kiện trong năm.
7. Xử lý dữ liệu thiếu bằng khoảng ước lượng, giả định và phân tích độ nhạy.
8. Tính ALE cho nhiều kịch bản mà không đếm trùng tổn thất.
9. So sánh ALE trước và sau kiểm soát, đồng thời xem xét chi phí thường niên.
10. Nêu được giới hạn của ALE và kết hợp kết quả với khẩu vị, nghĩa vụ và tác động phi tài chính.
11. Lưu bằng chứng, nguồn dữ liệu và giả định để người khác có thể rà soát kết quả.

ALE giúp đưa tổn thất an toàn thông tin về một thước đo tài chính có thể thảo luận, nhưng độ hữu ích phụ thuộc vào cách mô tả kịch bản và chất lượng AV, EF, ARO. Khi tổ chức ghi rõ giả định, kiểm tra dữ liệu, phân tích độ nhạy và kết hợp ALE với nghĩa vụ cùng khẩu vị rủi ro, con số định lượng có thể hỗ trợ quyết định quản trị một cách minh bạch và có trách nhiệm.
