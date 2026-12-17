# Giảm phí, ưu đãi và thẩm quyền phê duyệt ngoại lệ giá

> **Trọng tâm bài học:** Thiết kế giảm phí, ưu đãi và ngoại lệ giá thành các quy tắc có phí nền, điều kiện, phiên bản và bằng chứng kiểm chứng được. **Nguyên tắc cốt lõi:** Hạn mức ký không cho phép vượt giới hạn cứng của sản phẩm; giảm nghĩa vụ phí cũng không tự thay quyền lợi, người nhận tiền hay điều kiện hiệu lực hợp đồng.

## Mục tiêu học tập

- Phân biệt giảm phí theo biểu phí, ưu đãi chiến dịch, quà tặng và ngoại lệ thương mại.
- Xác định phí nền, thứ tự tính, giới hạn cộng dồn và thời hạn áp dụng.
- Xây dựng thẩm quyền phê duyệt gắn với phạm vi, phiên bản báo giá và bằng chứng.
- Phân biệt “đã duyệt”, “đã áp dụng”, “đã thu đúng phí” và “hợp đồng đã có hiệu lực”.
- Kiểm chứng rằng quyết định về giá không vô tình sửa quyền lợi, khấu trừ, giới hạn hoặc cách giải quyết yêu cầu bồi thường.

## 1. Giá được giảm vì điều gì, ai cho phép và điều gì không thay đổi?

Một báo giá bảo hiểm có dòng “ưu đãi 10%” vẫn chưa đủ để phát hành hợp đồng. Người phân tích nghiệp vụ phải làm rõ: giảm trên khoản phí nào, điều kiện đã được chứng minh chưa, có cộng dồn với ưu đãi khác không, ai có quyền duyệt, quyết định còn hiệu lực đến khi nào và mức phí cuối cùng có được thể hiện nhất quán trên hồ sơ hay không.

Trong module `BUSINESS_DOMAIN_INSURANCE`, bài học này tập trung vào luồng từ tư vấn, thẩm định đến phát hành, thu phí, thay đổi hợp đồng và tái tục. Không trình bày lại kỹ thuật BA cơ bản. Đầu ra cần tạo được là một bộ quy tắc giá có thể giải thích, tính toán, phê duyệt và truy vết theo từng sản phẩm bảo hiểm.

> Các sản phẩm, mã chương trình, ngày, mức phí và thẩm quyền trong ví dụ đều là dữ liệu giả lập phục vụ học tập, không phải điều kiện của một doanh nghiệp đang hoạt động. Quy tắc triển khai phải được xác nhận theo sản phẩm, hợp đồng, chính sách doanh nghiệp và pháp luật áp dụng; đây không phải tư vấn mua bảo hiểm hoặc tư vấn pháp lý cá nhân.

## 2. Không gom mọi lợi ích vào một trường “discount”

### 2.1. Bốn nhóm cần tách biệt

| Nhóm | Bản chất nghiệp vụ | Cần xác định | Không được suy diễn |
|---|---|---|---|
| Giảm phí theo biểu phí hoặc yếu tố rủi ro | Kết quả tính giá theo quy tắc sản phẩm, chẳng hạn mức giảm khi đáp ứng tiêu chí được quy định | Biểu phí, dữ liệu thẩm định, chứng cứ đủ điều kiện, thời điểm đánh giá | Nhân viên bán hàng được tự thay tiêu chí rủi ro |
| Ưu đãi theo chương trình | Quyền lợi thương mại đã được thiết kế cho một tập khách hàng, sản phẩm hoặc kênh | Mã và phiên bản chương trình, thời hạn, loại phí được giảm, giới hạn lượt và ngân sách nếu có | Có mã ưu đãi là chắc chắn được hưởng |
| Quà tặng, điểm thưởng, hoàn tiền riêng | Lợi ích ngoài hoặc khác với nghĩa vụ đóng phí trên hợp đồng, tùy thiết kế | Bên tài trợ, người nhận, điều kiện trao, thu hồi, quan hệ với nghĩa vụ phí | Giá trị quà tặng tự động làm giảm số phí cần thu |
| Ngoại lệ giá theo từng hồ sơ | Đề nghị lệch khỏi kết quả giá chuẩn trong phạm vi có thể xin duyệt | Lý do, tác động, thẩm quyền, giới hạn, hiệu lực và bằng chứng phê duyệt | Mọi điều cấm của sản phẩm đều có thể vượt qua bằng chữ ký cấp cao |

Trong hướng dẫn bảo hiểm xe của Texas, TDI nêu rằng doanh nghiệp quyết định loại và mức giảm phí mình cung cấp. Đây là ví dụ cho tính phụ thuộc doanh nghiệp và thị trường, không phải quy tắc pháp lý áp dụng cho Việt Nam. [TDI, Auto insurance guide](https://www.tdi.texas.gov/pubs/consumer/cb020.html).

Cơ quan quản lý bảo hiểm Hong Kong phân biệt việc sử dụng quà tặng trong bán bảo hiểm và lưu ý nguy cơ khách hàng bị phân tâm khỏi quyết định phù hợp nhu cầu. Vì vậy, khi phân tích hệ thống, cần kiểm tra điều kiện quà tặng riêng thay vì chỉ hiển thị một con số “tiết kiệm”. Không áp dụng máy móc quy định Hong Kong vào sản phẩm ở thị trường khác. [Insurance Authority, quy định và thực tiễn bán bảo hiểm](https://www.ia.org.hk/en/consumer/industry_practices_associated_with_the_sale_of_Insurance_policies.html).

### 2.2. Phí thấp hơn không luôn là giảm phí

Ba báo giá sau có thể có số tiền phải trả khác nhau nhưng không tương đương:

1. Giữ nguyên quyền lợi, giảm một phần phí theo chương trình đủ điều kiện.
2. Giảm số tiền bảo hiểm hoặc bỏ quyền lợi bổ sung nên phí giảm.
3. Tăng mức khấu trừ, thay phạm vi bảo hiểm hoặc kỳ đóng phí nên giá thay đổi.

Trường hợp 2 và 3 là thay đổi cấu hình bảo hiểm hoặc phương thức đóng phí, không được trình bày như cùng một mức bảo vệ với “giảm giá”. Bản so sánh cần giữ các cột quyền lợi, số tiền bảo hiểm, khấu trừ, giới hạn, loại trừ và thời hạn để người đọc nhìn ra sự khác biệt.

Với sản phẩm có bảng minh họa quyền lợi, cần xác nhận cách ưu đãi tác động đến phí đóng, giá trị minh họa, khoản phân bổ và các giả định liên quan. Không tự sửa một dòng phí rồi giữ nguyên mọi kết quả minh họa. Không gộp lợi ích không bảo đảm với khoản giảm phí bảo đảm trong một tổng số thiếu giải thích.

## 3. Xác định đúng chủ thể và ranh giới quyền hạn

Bên mua bảo hiểm, người được bảo hiểm và người thụ hưởng có thể là ba người khác nhau:

- **Bên mua bảo hiểm:** chủ thể giao kết và thực hiện nghĩa vụ theo hợp đồng, bao gồm nghĩa vụ phí theo điều khoản áp dụng.
- **Người được bảo hiểm:** người có tính mạng, sức khỏe hoặc đối tượng rủi ro liên quan được bảo hiểm theo sản phẩm. Tiêu chí về người này có thể ảnh hưởng điều kiện hoặc mức phí.
- **Người thụ hưởng:** người được chỉ định hoặc được xác định để nhận quyền lợi theo điều khoản và sự kiện tương ứng. Không mặc định đây là người nhận quà tặng hay hoàn phí.

Ví dụ giả lập: chị An là bên mua, anh Bình là người được bảo hiểm, chị Chi là người thụ hưởng quyền lợi tử vong. Chương trình giảm phí được kiểm tra theo hợp đồng của chị An; dữ liệu thẩm định liên quan anh Bình. Nếu chương trình có quà tặng cho bên mua, không tự chuyển quà cho chị Chi chỉ vì chị là người thụ hưởng.

| Vai trò nghiệp vụ | Việc được đề xuất trong thiết kế | Ranh giới cần bảo vệ |
|---|---|---|
| Tư vấn hoặc nhân viên kinh doanh | Lập báo giá, chọn ưu đãi hợp lệ, gửi đề nghị ngoại lệ | Không tự duyệt đề nghị do mình tạo; không sửa kết quả thẩm định để lấy giá thấp |
| Thẩm định | Xác nhận thông tin rủi ro, điều kiện chấp nhận và kết quả thẩm định | Duyệt rủi ro không tự đồng nghĩa duyệt ngân sách ưu đãi |
| Chủ sản phẩm hoặc bộ phận quản lý giá | Ban hành quy tắc tính giá và giới hạn chuyên môn theo phân công | Không để cấu hình chiến dịch ghi đè điều kiện bảo hiểm ngoài phạm vi được phép |
| Cấp duyệt thương mại | Duyệt ngoại lệ trong đúng hạn mức được giao | Không biến thẩm quyền về giá thành quyền bỏ loại trừ hoặc nhận rủi ro bị cấm |
| Vận hành phát hành, thu phí | Kiểm tra báo giá cuối, điều kiện phát hành, số phải thu và đối soát | Không coi email đồng ý chung chung là đủ để áp giá mới |
| Kiểm soát, tuân thủ | Kiểm tra quy trình, giới hạn và hồ sơ chứng minh | Không chỉ kiểm tra chữ ký mà bỏ qua đối tượng, ngày hiệu lực và phiên bản |

IAIS đặt vấn đề đối xử công bằng với khách hàng trên toàn vòng đời sản phẩm, từ thiết kế và phân phối tới giải quyết yêu cầu, khiếu nại và rà soát sản phẩm. Từ nguyên tắc này, bài học suy ra yêu cầu thiết kế: bằng chứng ưu đãi phải đủ rõ để giải thích cho khách hàng và đủ bền vững để dùng ở các khâu sau, không chỉ phục vụ chốt bán. [IAIS, Application Paper về fair treatment](https://www.iais.org/2025/07/iais-publishes-application-paper-on-fair-treatment-of-a-wide-range-of-consumers/).

## 4. Mô hình hóa một quy tắc ưu đãi đủ để vận hành

Một dòng “giảm 8% cho khách hàng mới” chứa nhiều chỗ chưa xác định. Người phân tích cần làm rõ ít nhất các nhóm dữ liệu dưới đây.

| Nhóm | Câu hỏi cần chốt với nghiệp vụ | Ví dụ giả lập |
|---|---|---|
| Nhận diện | Quy tắc nào, phiên bản nào, ai sở hữu? | `CAM-A`, phiên bản `03`, chủ sở hữu Khối sản phẩm |
| Phạm vi | Sản phẩm, quyền lợi, kênh, địa bàn, tiền tệ, nhóm khách nào? | Chỉ sản phẩm H, kênh trực tiếp, VND |
| Điều kiện | “Khách hàng mới” tính theo bên mua hay người được bảo hiểm? Xét dữ liệu ở ngày nào? | Bên mua chưa có hợp đồng H đang hiệu lực tại ngày nộp đơn |
| Phí nền | Tính trên phí cơ bản, phí bổ sung, phụ phí rủi ro hay tổng phải thu? | Chỉ phí quyền lợi chính sau giảm theo biểu phí |
| Cách tính | Tỷ lệ, số tiền cố định, bậc, trần, sàn, quy tắc làm tròn? | 8%, tối đa 800.000 đồng |
| Cộng dồn | Ưu đãi nào được cùng áp dụng? Theo thứ tự nào? | Sau giảm theo biểu phí, trước ngoại lệ thương mại |
| Thời hạn | Dựa vào ngày nộp, phát hành, hiệu lực hay thu phí? | Nộp đơn trong cửa sổ chương trình và phát hành trước hạn quy định |
| Kỳ áp dụng | Một kỳ, năm đầu, mọi năm hay tái tục phải đánh giá lại? | Chỉ phí năm đầu, phương thức đóng năm |
| Người hưởng | Ai được giảm nghĩa vụ phí hoặc nhận lợi ích riêng? | Giảm trên hợp đồng của bên mua; quà theo hồ sơ riêng |
| Bằng chứng | Dữ liệu nguồn, tài liệu, xác nhận hay sự kiện nào chứng minh? | Kết quả tra cứu điều kiện và ảnh chụp quy tắc tại lúc tính |
| Ngoại lệ | Điều kiện nào được xin duyệt, điều kiện nào không được vượt? | Được xin giảm thêm trong trần; không vượt trần tổng |
| Sau bán | Hủy, thay đổi, chuyển kỳ đóng phí hoặc tái tục xử lý ra sao? | Đánh giá lại theo quy tắc thay đổi; không tự kéo dài ưu đãi |

### Các thời điểm không thể dùng thay cho nhau

Một chương trình có thể yêu cầu đồng thời:

- Ngày tiếp nhận đơn nằm trong khoảng cho phép.
- Ngày phát hành không muộn hơn một mốc khác.
- Phí đầu tiên được ghi nhận trước hạn.
- Quyền lợi ưu đãi chỉ áp dụng cho năm hợp đồng đầu tiên.

Nếu chương trình chỉ quy định một mốc, không tự bổ sung mốc còn lại. Nếu diễn đạt mơ hồ, hồ sơ cần được giữ ở trạng thái chờ làm rõ, thay vì tự chọn ngày có lợi nhất. Quy tắc biên phải nêu bao gồm hay không bao gồm ngày kết thúc, múi giờ, cách xử lý hồ sơ nhập muộn và sự kiện thanh toán bị đảo.

Cũng cần tách thời điểm nghiệp vụ của khoản thanh toán, thời điểm ngân hàng xác nhận và thời điểm hệ thống nhận dữ liệu. Việc bộ phận vận hành nhập bản ghi hôm sau không tự chứng minh bên mua đã trả trễ.

## 5. Phí nền, thứ tự giảm và phép tính có thể kiểm chứng

### 5.1. Mô hình tính minh họa

Giả sử sản phẩm giả lập H có:

- Phí quyền lợi chính trước giảm: 12.000.000 đồng/năm.
- Phí quyền lợi bổ sung: 3.000.000 đồng/năm.
- Phụ phí rủi ro: 1.000.000 đồng/năm.
- Không có thuế hoặc khoản thu khác trong tình huống học tập này.
- Chỉ phí quyền lợi chính được giảm; quyền lợi bổ sung và phụ phí không được giảm.

Quy tắc được xác nhận như sau:

1. Giảm theo biểu phí 5% trên 12.000.000 đồng.
2. Ưu đãi `CAM-A` bằng 8% phần phí chính còn lại sau bước 1, tối đa 800.000 đồng.
3. Ngoại lệ thương mại là một khoản tiền cố định được duyệt, áp dụng sau hai bước trên.
4. Tổng cả ba khoản giảm không vượt 15% phí chính ban đầu.
5. Các khoản giảm không được làm phí thấp hơn sàn sản phẩm; giả sử sàn không bị chạm trong ví dụ này.
6. Kết quả tính ra đồng nguyên; nếu có phần lẻ thì làm tròn từng khoản giảm theo quy tắc đã ban hành trước khi kiểm tra trần.

| Bước | Phép tính | Kết quả |
|---|---|---:|
| Phí chính ban đầu | Theo biểu phí và cấu hình đã chấp thuận | 12.000.000 |
| Giảm theo biểu phí | 12.000.000 × 5% | 600.000 |
| Phí chính sau bước 1 | 12.000.000 − 600.000 | 11.400.000 |
| Ưu đãi trước trần | 11.400.000 × 8% | 912.000 |
| Ưu đãi được áp dụng | Nhỏ hơn giữa 912.000 và 800.000 | 800.000 |
| Trần tổng giảm | 12.000.000 × 15% | 1.800.000 |
| Dư địa ngoại lệ tối đa | 1.800.000 − 600.000 − 800.000 | 400.000 |
| Ngoại lệ được duyệt | Giả sử duyệt đúng 400.000 | 400.000 |
| Phí chính cuối | 12.000.000 − 600.000 − 800.000 − 400.000 | 10.200.000 |
| Tổng phí phải thu | 10.200.000 + 3.000.000 + 1.000.000 | **14.200.000** |

Mức giảm tổng so với 16.000.000 đồng ban đầu là 1.800.000 đồng, tương đương 11,25% tổng phí. Không được quảng bá thành “giảm 15% toàn bộ phí”, vì tỷ lệ 15% chỉ đúng với phí quyền lợi chính trong giả định này.

Nếu có quà tặng trị giá giả định 200.000 đồng, số phí phải thu vẫn là 14.200.000 đồng, trừ khi văn bản chương trình và chứng từ giá quy định rõ một cách xử lý khác. Không tự thu 14.000.000 đồng rồi ghi rằng đã thu đủ phí.

### 5.2. Hai lỗi tính thường gặp

**Cộng tỷ lệ không đúng thứ tự.** Giảm 10% rồi giảm tiếp 5% trên phần còn lại không bằng giảm 15% trên phí gốc. Với phí 1.000.000 đồng, hai bước lần lượt cho kết quả 900.000 rồi 855.000 đồng, tức giảm 145.000 đồng. Chỉ cộng thẳng tỷ lệ nếu quy tắc nêu rõ cùng phí nền và cho phép cách tính đó.

**Dùng cùng một phí nền cho mọi khoản.** Phí quyền lợi bổ sung, phụ phí thẩm định, phí trả góp hoặc khoản thu theo quy định có thể có phạm vi khác nhau. Không mặc định mức giảm trên phí chính cũng áp cho các khoản này. Sản phẩm có thuế phải làm rõ cơ sở tính thuế và thứ tự trước/sau giảm theo quy định được xác nhận, không suy từ ví dụ miễn thuế ở trên.

### 5.3. Không chia phí năm để tự suy ra phí kỳ

Phí đóng theo tháng, quý và năm có thể sử dụng hệ số hoặc quy tắc riêng. Nếu ưu đãi chỉ dành cho phương thức đóng năm, đổi sang quý phải tính lại theo quy tắc áp dụng; không lấy 14.200.000 chia bốn rồi giữ nguyên chương trình. Cần lưu cả phương thức đóng phí, kỳ được hưởng và lịch phải thu để tránh áp lặp mức giảm năm đầu ở từng kỳ.

## 6. Kiểm tra điều kiện trước khi xin ngoại lệ

Phân loại kết quả kiểm tra thành ba nhóm thay vì chỉ có “được/không được”:

- **Đủ điều kiện:** dữ liệu và bằng chứng đáp ứng quy tắc; hệ thống có thể tính ưu đãi chuẩn.
- **Không đủ điều kiện:** đã có dữ kiện xác nhận không đáp ứng; không được áp tự động.
- **Chưa xác định:** thiếu hoặc mâu thuẫn dữ liệu; cần bổ sung, không mặc định đây là bị từ chối hoặc được chấp thuận.

| Tình huống | Kết quả xử lý đề xuất | Lý do |
|---|---|---|
| Đúng sản phẩm, đúng kỳ đóng, đủ chứng cứ, trong hạn | Tính ưu đãi chuẩn | Không cần mở hồ sơ ngoại lệ nếu nằm hoàn toàn trong quy tắc tự động |
| Không có chứng cứ xác nhận điều kiện khách hàng mới | Chờ bổ sung | Thiếu chứng cứ không phải bằng chứng đã đủ điều kiện |
| Chương trình không cho áp với sản phẩm đang chọn | Không áp chương trình | Xin giảm khác chỉ được thực hiện nếu có cơ chế ngoại lệ riêng cho sản phẩm |
| Hai ưu đãi không được cộng dồn | Chọn phương án hợp lệ theo quy tắc hoặc xin khách hàng xác nhận phương án | Không tự cộng hai khoản để tạo một mức không được phép |
| Muốn giảm thêm 400.000 đồng trong ví dụ mục 5 | Gửi đúng cấp duyệt ngoại lệ | Có dư địa trần nhưng chưa có quyền phê duyệt |
| Muốn giảm thêm 500.000 đồng trong cùng ví dụ | Chặn mức đề nghị hoặc yêu cầu sửa về phạm vi cho phép | Vượt trần tổng dù cấp quản lý có hạn mức ký riêng cao hơn |
| Gửi lại cùng yêu cầu vì lần trước hết thời gian chờ | Trả lại kết quả của yêu cầu cũ hoặc đối chiếu liên kết | Không tạo thêm lượt hưởng chỉ vì gửi lại |

Cần xác định khóa chống áp lặp theo chính sách: một hợp đồng, một bên mua, một người được bảo hiểm, một hộ gia đình hay một kỳ chương trình. Không tự chọn khóa “mỗi email một lượt” nếu chính sách kiểm soát theo người hoặc hợp đồng. Các dấu hiệu gần giống nên được đưa vào đối chiếu, không tự kết luận gian lận hoặc xóa hồ sơ hợp lệ.

## 7. Thẩm quyền ngoại lệ: hạn mức ký không phải quyền thay đổi mọi điều kiện

### 7.1. Ma trận giả lập

Ma trận sau chỉ dùng để luyện phân tích, không phải hạn mức của doanh nghiệp thực tế. Mọi cấp vẫn chịu các giới hạn cứng của sản phẩm và chương trình.

| Phạm vi | Thẩm quyền giả lập | Điều kiện bắt buộc |
|---|---|---|
| Ưu đãi chuẩn đúng cấu hình | Hệ thống áp dụng theo quy tắc đã được ban hành | Có dữ liệu đầu vào và lưu vết tính giá |
| Ngoại lệ thương mại đến 300.000 đồng/hợp đồng | Trưởng nhóm được ủy quyền | Không tự duyệt hồ sơ mình đề xuất; đúng sản phẩm, thời hạn ủy quyền và trần tổng |
| Trên 300.000 đến 600.000 đồng/hợp đồng | Quản lý thương mại được phân quyền | Có lý do, tác động phí, chấp thuận chuyên môn bổ sung nếu chính sách yêu cầu |
| Vượt 600.000 đồng hoặc ngoài phạm vi phân quyền | Không áp dụng trong luồng này | Chuyển cơ chế xem xét riêng nếu tồn tại; không tự bỏ chặn |
| Vượt trần tổng, vi phạm sàn hoặc điều kiện không được ngoại lệ | Không cấp nào trong ma trận được duyệt | Muốn đổi chính sách phải qua quy trình ban hành chính sách khác, không sửa một hồ sơ để né quy tắc |

Trong ví dụ mục 5, đề nghị 400.000 đồng phải tới quản lý thương mại, dù nó vừa bằng dư địa trần. Nếu đề nghị 500.000 đồng, hạn mức ký 600.000 đồng không làm đề nghị hợp lệ: tổng giảm sẽ thành 1.900.000 đồng, vượt trần 1.800.000 đồng.

### 7.2. Nội dung của một quyết định duyệt hợp lệ

Quyết định cần gắn với tối thiểu:

1. Mã yêu cầu và phiên bản báo giá được duyệt.
2. Sản phẩm, quyền lợi, cấu hình và phương thức đóng phí liên quan.
3. Mức giảm tối đa hoặc mức giảm chính xác, đơn vị tiền và phí nền.
4. Người duyệt, vai trò, phạm vi ủy quyền và hiệu lực ủy quyền tại lúc duyệt.
5. Lý do, bằng chứng, điều kiện kèm theo, thời hạn sử dụng quyết định.
6. Tổng giảm dự kiến, phí cuối và kết quả kiểm tra trần/sàn.
7. Các thay đổi buộc đánh giá lại: rủi ro, quyền lợi, số tiền bảo hiểm, kênh, bên mua, kỳ phí, phiên bản biểu phí hoặc chương trình.

Email “đồng ý hỗ trợ khách” không đủ cho máy áp giá nếu thiếu số tiền, hồ sơ đích hoặc điều kiện. Cần bổ sung quyết định có cấu trúc hoặc ghi nhận xác nhận theo quy trình được doanh nghiệp cho phép; không tự điền phần thiếu.

### 7.3. Kiểm soát né thẩm quyền

- Cộng các đề nghị ngoại lệ liên quan theo đúng phạm vi hạn mức để phát hiện việc tách 400.000 thành hai đề nghị 200.000 đồng.
- Kiểm tra người đề nghị và người duyệt ngay cả khi một người đồng thời có nhiều vai trò.
- Kiểm tra ủy quyền khi duyệt, không chỉ khi đăng nhập; ủy quyền có thể hết hạn hoặc chỉ áp dụng cho một nhóm sản phẩm.
- Không dùng tài khoản của người vắng mặt. Người thay thế phải có ủy quyền hợp lệ và được lưu vết riêng.
- Không mặc định “không phản hồi” là chấp thuận. Hết hạn xử lý cần nhắc, chuyển cấp hoặc hết hiệu lực theo chính sách.
- Nếu sửa số tiền đề nghị, phải biết đây là yêu cầu mới hay phiên bản mới. Quyết định duyệt khoản cũ không tự bao phủ khoản mới.

## 8. Quản lý trạng thái và phiên bản xuyên suốt luồng báo giá

```mermaid
flowchart TD
    A["Chọn cấu hình và tính giá chuẩn"] --> B["Kiểm tra điều kiện ưu đãi"]
    B -->|Thiếu dữ liệu| C["Chờ bổ sung"]
    C --> B
    B -->|Không đủ điều kiện| L["Không áp chương trình không hợp lệ"]
    L --> D["Tính giá với các ưu đãi hợp lệ"]
    B -->|Đủ điều kiện| D
    D --> E{"Có xin ngoại lệ?"}
    E -->|Không| H["Chốt phiên bản báo giá"]
    E -->|Có| F["Kiểm tra trần và thẩm quyền"]
    F -->|Không hợp lệ| G["Không áp ngoại lệ hoặc sửa đề nghị"]
    G --> D
    F -->|Hợp lệ| I["Chờ quyết định đúng cấp"]
    I -->|Duyệt còn hiệu lực| H
    I -->|Từ chối hoặc hết hạn| G
    H --> J["Khách hàng xác nhận và kiểm tra phát hành"]
    J --> K["Đối soát phí và ghi nhận hợp đồng"]
```

Sơ đồ mô tả luồng giá, không thay cho toàn bộ điều kiện hiệu lực hợp đồng. Thu phí, phát hành và hiệu lực phải tuân theo quy tắc riêng của sản phẩm.

Trạng thái của ngoại lệ nên tách khỏi trạng thái báo giá và hợp đồng. Một ngoại lệ `APPROVED` có thể chưa `APPLIED`; một báo giá đã áp dụng vẫn có thể chưa được khách hàng chấp thuận. Các mã là gợi ý thiết kế, không phải chuẩn bắt buộc:

| Trạng thái ngoại lệ | Ý nghĩa | Chuyển tiếp cần kiểm soát |
|---|---|---|
| `DRAFT` | Đề nghị chưa gửi | Có thể sửa, chưa tạo quyền hưởng |
| `PENDING` | Đã gửi và chờ duyệt | Khóa thông tin cần duyệt hoặc tạo phiên bản khi sửa |
| `APPROVED` | Quyết định duyệt hợp lệ | Chỉ áp khi điều kiện, phiên bản và thời hạn vẫn khớp |
| `REJECTED` | Đề nghị bị từ chối | Không tự áp; nếu sửa căn cứ thì tạo phiên bản hoặc yêu cầu mới |
| `EXPIRED` | Quyết định quá hạn sử dụng | Phải đánh giá lại theo chính sách |
| `APPLIED` | Đã đưa quyết định vào phiên bản báo giá xác định | Lưu mã quyết định và toàn bộ kết quả tính |
| `INVALIDATED` | Dữ liệu thay đổi làm quyết định không còn áp dụng | Không xóa lịch sử; chuyển về kiểm tra hoặc xin duyệt lại |

Ví dụ: ngoại lệ duyệt cho báo giá `Q-27/v2`, phí chính 12 triệu và đóng năm. Nếu sau đó đổi người được bảo hiểm, phát sinh phụ phí hoặc chuyển sang đóng quý, hệ thống phải kiểm tra lại phạm vi quyết định. Không lấy việc tổng phí mới cao hơn làm bằng chứng rằng khoản giảm cũ vẫn hợp lệ.

Một lần gửi lại yêu cầu phát hành do lỗi kết nối không được áp mức giảm lần thứ hai. Cần giữ mã yêu cầu nghiệp vụ, mã quyết định và phiên bản để nhận biết lần thử lại, trả về kết quả đã có hoặc xử lý tiếp bước còn thiếu.

## 9. Ví dụ hoàn chỉnh: từ đề nghị giảm phí đến số phải thu

### 9.1. Dữ kiện

Ngày 10/3 trong năm giả lập N, chị An đề nghị hợp đồng H cho anh Bình, đóng phí năm. Chị Chi được chỉ định là người thụ hưởng quyền lợi tử vong. Dữ liệu giá và ưu đãi đúng như mục 5. Chương trình `CAM-A/03` áp dụng cho hồ sơ này, chỉ năm đầu. Ngoại lệ thương mại được phép cộng dồn trong trần tổng 15% phí chính ban đầu.

Nhân viên lập báo giá `Q-27/v1` với tổng phí 14.600.000 đồng sau giảm theo biểu phí và ưu đãi chương trình. Khách hàng đề nghị giảm thêm 400.000 đồng. Trưởng nhóm chỉ có hạn mức 300.000 đồng; quản lý thương mại có hạn mức đến 600.000 đồng nhưng không được vượt trần tổng.

### 9.2. Phân tích và xử lý

1. **Xác minh đối tượng:** chị An là bên mua và đối tượng được giảm nghĩa vụ phí; điều kiện thẩm định của anh Bình đã được xác nhận. Không dùng thông tin chị Chi để thay cho tiêu chí của hai người này.
2. **Kiểm tra phép tính:** giảm chuẩn 600.000 đồng, chương trình 800.000 đồng, còn 400.000 đồng trước khi chạm trần tổng.
3. **Lập đề nghị:** ghi mức giảm thêm 400.000 đồng, phí cuối 14.200.000 đồng, áp dụng cho báo giá được xác định và không sửa phạm vi bảo hiểm.
4. **Chuyển cấp đúng:** trưởng nhóm không được duyệt 400.000 đồng hoặc tự tách thành hai khoản. Đề nghị chuyển tới quản lý thương mại.
5. **Ghi nhận quyết định:** giả sử quản lý duyệt, có hiệu lực đến hết ngày 15/3 năm N, dành cho cấu hình đóng năm đang xét.
6. **Chốt báo giá mới:** tạo `Q-27/v2`, liên kết quyết định; hiển thị tổng phí 14.200.000 đồng, thời hạn, phí năm đầu và cách xác định phí các năm sau. Không nói chắc phí năm sau giữ nguyên nếu chưa có căn cứ.
7. **Xác nhận và phát hành:** kiểm tra khách hàng đã chấp nhận đúng bản cuối, kết quả thẩm định vẫn phù hợp và các điều kiện phát hành được đáp ứng.
8. **Thu và đối soát:** số phải thu theo bản cuối là 14.200.000 đồng trong tình huống này. Đối chiếu khoản thực nhận, khoản thu phân bổ và công nợ; không chỉ kiểm tra tổng tiền vào tài khoản.

### 9.3. Các nhánh cần định nghĩa thêm

- **Khách chỉ nộp 14.000.000 đồng vì trừ giá trị quà:** ghi nhận thiếu 200.000 đồng theo số phải thu của giả định, xử lý theo quy trình thu phí của sản phẩm. Không tự ghi đủ phí hoặc tự tuyên bố hợp đồng vô hiệu.
- **Đã thu 14.600.000 đồng theo phương án trước, sau đó mới hoàn tất việc đổi giá hợp lệ:** khoản chênh 400.000 đồng phải có chứng từ điều chỉnh và phương án hoàn hoặc bù trừ được cho phép. Không tự hoàn cho người thụ hưởng hay tài khoản bất kỳ.
- **Sau ngày 15/3 mới yêu cầu dùng quyết định:** kiểm tra hết hạn và xin xử lý lại. Không sửa ngược ngày tạo báo giá để hợp thức hóa.
- **Thẩm định thay đổi trước phát hành:** tính lại và kiểm tra lại ưu đãi, trần cùng thẩm quyền theo dữ liệu mới. Chưa có kết quả này thì không hứa mức phí cũ.
- **Đến kỳ tái tục:** ưu đãi năm đầu không tự tiếp tục. Lưu quy tắc xác định phí kỳ mới và giải thích phần ưu đãi đã hết, tách khỏi phần thay đổi do tuổi, rủi ro hoặc cấu hình.

### 9.4. Ba quyết định thiết kế và lý do

1. **Kiểm tra giới hạn cứng trước thẩm quyền ký.** Với dữ liệu này, dư địa chỉ là 400.000 đồng. Đưa phép kiểm tra trần lên trước giúp chặn ngay đề nghị 500.000 đồng, thay vì gửi tới người có hạn mức 600.000 đồng rồi hiểu nhầm rằng chữ ký đã hợp thức hóa giá.
2. **Ràng buộc quyết định với ảnh chụp cấu hình và chuỗi phiên bản.** Quyết định duyệt dữ liệu đầu vào của `Q-27/v1`; `Q-27/v2` là bản kết quả chỉ thêm đúng khoản ngoại lệ đã duyệt. Lưu cả liên kết đầu vào–đầu ra để vừa giải thích được vì sao phát sinh phiên bản mới, vừa chặn việc lấy quyết định cũ áp cho kỳ đóng quý hoặc cấu hình quyền lợi khác.
3. **Tách chứng từ giá, quà tặng và thanh toán.** Khoản ngoại lệ làm giảm số phải thu; quà tặng không phải tiền phí; tiền đã thu cần phân bổ đúng hợp đồng. Tách ba đối tượng này giúp vận hành không ghi đủ phí khi khách tự trừ quà và không hoàn chênh lệch cho người thụ hưởng sai vai trò.

### 9.5. Sản phẩm mẫu bàn giao và tiêu chí nghiệm thu

Bộ đặc tả bàn giao gồm kết quả giá, quyết định duyệt, liên kết báo giá và tiêu chí nghiệm thu dưới đây. Bổ sung giả định để hoàn tất nhánh thành công: ngày 12/3 năm N, mọi điều kiện chương trình và phát hành đã được xác minh đạt, cấu hình không đổi; chị An xác nhận bản cuối và khoản thực nhận 14.200.000 đồng được phân bổ đầy đủ cho đúng hợp đồng. Không suy ra ngày hiệu lực hợp đồng chỉ từ việc thu đủ tiền.

| Thành phần đầu ra | Giá trị của nhánh thành công | Bằng chứng/đối chiếu bắt buộc |
|---|---|---|
| Chủ thể | Bên mua: An; người được bảo hiểm: Bình; người thụ hưởng tử vong: Chi | Không dùng vai trò của Chi làm căn cứ nhận quà hoặc hoàn phí |
| Dữ liệu nguồn | `Q-27/v1`, sản phẩm H, đóng năm, phí chính 12.000.000; bổ sung 3.000.000; phụ phí 1.000.000 đồng | Tham chiếu biểu phí, thẩm định và `CAM-A/03` đã dùng; không truy cấu hình mới để thay lịch sử |
| Ưu đãi chuẩn | Giảm biểu phí 600.000; chương trình 800.000 đồng, chỉ năm đầu | Lưu phí nền, thứ tự, trần chương trình và kết quả điều kiện |
| Quyết định ngoại lệ | `EX-27/01`: giảm chính xác 400.000 đồng, quản lý thương mại duyệt, dùng đến hết 15/3 năm N | Lưu người lập khác người duyệt, ủy quyền hợp lệ, ảnh chụp cấu hình và thời điểm xét hạn theo múi giờ nghiệp vụ |
| Báo giá cuối | `Q-27/v2`: phí chính 10.200.000; tổng phải thu 14.200.000 đồng | Tham chiếu `EX-27/01` và `Q-27/v1`; chỉ khoản ngoại lệ thay đổi, quyền lợi không đổi |
| Kết quả áp dụng | `EX-27/01` có trạng thái `APPLIED` cho `Q-27/v2` đúng một lần | Lưu mã yêu cầu nghiệp vụ để lần gửi lại trả cùng kết quả |
| Khách hàng và phát hành | Bản khách chấp nhận và bản dùng phát hành cùng tham chiếu `Q-27/v2` | Kiểm tra điều kiện phát hành độc lập; thể hiện rõ ưu đãi chỉ năm đầu |
| Thu và đối soát | Phải thu 14.200.000; đã phân bổ 14.200.000; còn phải thu 0 đồng | Tham chiếu khoản thu và hợp đồng; quà không được bù vào phí |

Các tiêu chí dưới đây kiểm chứng cùng một bộ đặc tả, không phải các quyền ngoại lệ mới:

| Mã | Given — Đã có | When — Khi | Then — Kết quả bắt buộc |
|---|---|---|---|
| AC-01 | Đủ điều kiện và dữ liệu giá mục 5 | Tính ưu đãi chuẩn | Giảm 600.000 và 800.000 đồng; tổng trước ngoại lệ 14.600.000 đồng; lưu căn cứ từng khoản |
| AC-02 | Đề nghị 400.000 đồng, còn đủ dư địa | Trưởng nhóm thử duyệt | Không chấp nhận quyết định của trưởng nhóm; chuyển đúng cấp, chưa áp giá 14.200.000 đồng |
| AC-03 | Quản lý có ủy quyền duyệt đúng 400.000 đồng, dữ liệu không đổi, còn hạn | Chốt và áp quyết định | Tạo `Q-27/v2`, tổng giảm 1.800.000, phải thu 14.200.000 đồng; không sửa quyền lợi |
| AC-04 | Cùng dữ liệu nhưng đề nghị 500.000 đồng | Quản lý hạn mức 600.000 đồng thử duyệt | Chặn do vượt trần tổng; không tự hạ thành 400.000 hoặc tách đề nghị để né chặn |
| AC-05 | `EX-27/01` đã áp thành công | Nhận lại cùng mã yêu cầu áp dụng | Trả kết quả đã có, không trừ thêm 400.000 đồng; tổng phải thu vẫn 14.200.000 đồng |
| AC-06 | Quyết định chỉ cho cấu hình đóng năm hoặc đã hết hạn | Đổi sang quý hoặc dùng sau hạn | Không áp lại tự động; tạo phiên bản, tính và kiểm tra/duyệt lại theo phạm vi được phép |
| AC-07 | Bản cuối phải thu 14.200.000 đồng | Chỉ nhận 14.000.000 vì khách tự trừ quà | Ghi nhận còn thiếu 200.000 đồng, chuyển quy trình thu phí; không ghi đủ hay tự kết luận hợp đồng vô hiệu |

Nhánh ngoại lệ không chỉ dừng ở thông báo lỗi: hồ sơ giữ lý do chặn, phiên bản và trạng thái hiện có; người xử lý thấy việc cần bổ sung hoặc đề nghị lại. Không xóa quyết định lịch sử và không sửa lùi ngày để làm cho ca hết hạn trở thành ca hợp lệ.

## 10. Ranh giới với quyền lợi và giải quyết yêu cầu bồi thường

Ngoại lệ giá được duyệt trong ví dụ chỉ thay số phí theo phạm vi cho phép. Nó không tự thay người thụ hưởng, mức khấu trừ, giới hạn, loại trừ, thời gian chờ hoặc số tiền bảo hiểm. Nếu khách hàng chọn thay quyền lợi để giảm phí, phải xử lý đó như một thay đổi cấu hình bảo hiểm có hồ sơ và phiên bản phù hợp, không giấu dưới tên ngoại lệ giá.

Khi có sự kiện bảo hiểm, phải dùng **phiên bản hợp đồng có hiệu lực tại ngày xảy ra sự kiện** để xác định phạm vi, khấu trừ, giới hạn và số còn được chi trả. Báo giá mới nhất hoặc ưu đãi hiện hành tại ngày nộp yêu cầu không tự thay được phiên bản đó. Việc thu phí và tình trạng hiệu lực vẫn phải kiểm tra theo điều khoản sản phẩm; không kết luận mọi trường hợp thiếu phí có cùng một hậu quả.

### Minh họa kiểm chứng liên thông

Đây là ca giả lập riêng để kiểm tra rằng hệ thống không lấy quyết định giá làm quyết định quyền lợi:

- Tại ngày sự kiện, hợp đồng có quyền lợi viện phí với hạn mức năm 20.000.000 đồng, dùng chung cho các hồ sơ của quyền lợi này.
- Khấu trừ 1.000.000 đồng cho mỗi sự kiện; không có đồng chi trả hoặc giới hạn con khác trong ca học tập.
- Một sự kiện trước đó đã được chi trả 3.000.000 đồng, không có khoản giữ chỗ nào khác.
- Sự kiện A có tổng chi phí đủ điều kiện 12.000.000 đồng. Đợt đầu đã xác minh 9.000.000 đồng và đã trả 8.000.000 đồng sau khấu trừ.
- Sau đó hồ sơ bổ sung có thêm 3.000.000 đồng chi phí đủ điều kiện, thuộc chính sự kiện A.

Kết quả tích lũy của sự kiện A là 12.000.000 − 1.000.000 = 11.000.000 đồng. Đã trả 8.000.000 nên còn có thể trả bổ sung 3.000.000 đồng, trong điều kiện các dữ kiện trên vẫn đúng. Không trừ khấu trừ thêm lần nữa chỉ vì tài liệu được nộp ở đợt sau.

Tổng đã dùng hạn mức năm sau khi trả bổ sung là 3.000.000 + 11.000.000 = 14.000.000 đồng; còn 6.000.000 đồng. Nếu hồ sơ B khác của cùng quyền lợi có số đủ trả trước kiểm tra hạn mức năm là 9.000.000 đồng, tối đa còn 6.000.000 đồng theo giả định. Nếu các hồ sơ xử lý đồng thời, phải kiểm soát sử dụng hoặc giữ chỗ hạn mức nhất quán để không cùng lấy số dư cũ.

Nếu cùng hóa đơn của A được nộp lại với mã yêu cầu mới, phải đối chiếu sự kiện, chứng từ, khoản đã trả và mối liên hệ hồ sơ trước khi quyết định. Không tính thành một sự kiện mới, nhưng cũng không loại bỏ chứng từ bổ sung hợp lệ chỉ vì cùng ngày hoặc cùng cơ sở y tế. Cách xác định trùng, khấu trừ, thứ tự phân bổ và hoàn trả hạn mức phải xác nhận theo từng sản phẩm.

Mức giảm phí 1.800.000 đồng ở mục 5 không được đem trừ vào khoản bồi thường, không làm tăng hạn mức 20.000.000 đồng và không tạo quyền trả cho người thụ hưởng tử vong đối với quyền lợi viện phí. Người nhận khoản chi cụ thể phải xác định theo điều khoản, ủy quyền và hồ sơ tương ứng.

## 11. Bộ bằng chứng để giải thích một con số giá cuối

Một người kiểm tra độc lập cần tái hiện được đường đi từ dữ liệu đầu vào đến số phải thu mà không hỏi lại người bán. Không cần sao chép dư thừa dữ liệu cá nhân; lưu đúng phạm vi cần thiết, có phân quyền và thời hạn lưu theo chính sách.

| Thành phần hồ sơ | Nội dung cần lưu hoặc tham chiếu có kiểm soát |
|---|---|
| Cấu hình báo giá | Mã báo giá, phiên bản, sản phẩm, quyền lợi, số tiền bảo hiểm, khấu trừ, kỳ phí |
| Căn cứ tính | Phiên bản biểu phí, kết quả thẩm định liên quan, thời điểm hiệu lực quy tắc |
| Ưu đãi chuẩn | Mã/phiên bản chương trình, điều kiện, kết quả kiểm tra, phí nền, thứ tự, trần và sàn |
| Ngoại lệ | Mã yêu cầu, lý do, người đề nghị, người duyệt, phạm vi và hiệu lực quyết định |
| Kết quả | Từng khoản giảm, phí sau giảm, khoản thu khác nếu có, số phải thu cuối |
| Tương tác khách hàng | Bản báo giá đã gửi, bản được chấp nhận, giải thích ưu đãi có thời hạn hoặc chỉ năm đầu |
| Phát hành và thu phí | Bản hợp đồng liên quan, số phải thu, tiền thực nhận, phân bổ, điều chỉnh hoặc hoàn phí |
| Lịch sử thay đổi | Giá trị trước/sau, tác nhân, thời điểm, lý do và liên kết phiên bản bị thay thế |

Các đối soát cần trả lời được:

- Vì sao số được duyệt khác số thực tế áp dụng? Ví dụ quyết định cho phép tối đa nhưng trần sản phẩm chỉ cho áp ít hơn.
- Báo giá khách hàng xác nhận có đúng bản dùng để phát hành không?
- Chương trình còn hợp lệ tại các mốc bắt buộc không?
- Một quyết định có bị sử dụng cho nhiều hợp đồng ngoài phạm vi không?
- Tổng chi phí ưu đãi, quà tặng và ngoại lệ có được phân loại đúng, tránh đếm hai lần không?
- Khi đảo thanh toán, hủy hợp đồng hoặc thay đổi giữa kỳ, số ưu đãi và chứng từ liên quan có được xử lý theo đúng quy tắc không?

Chỉ số theo dõi có thể gồm tỷ lệ ngoại lệ, thời gian chờ duyệt, tỷ lệ quyết định hết hạn, tỷ lệ giá phát hành lệch báo giá và số lần vi phạm cộng dồn bị chặn. Cần đọc cùng lý do, nhóm sản phẩm và chất lượng dữ liệu; tỷ lệ duyệt cao chưa chứng minh chính sách tốt, tỷ lệ duyệt thấp chưa chứng minh kiểm soát hiệu quả.

## 12. Tình huống kiểm thử nghiệp vụ có kết quả mong đợi

| Ca kiểm thử | Kết quả mong đợi trong mô hình giả lập |
|---|---|
| Đề nghị ngoại lệ đúng 300.000 đồng, mọi điều kiện khác đạt | Có thể chuyển trưởng nhóm hợp lệ; vẫn kiểm tra trần/sàn và tách người lập/người duyệt |
| Đề nghị 300.001 đồng | Không để trưởng nhóm duyệt theo hạn mức 300.000; chuyển đúng cấp |
| Đề nghị 400.000 đồng theo dữ liệu mục 5 | Nếu cấp hợp lệ duyệt thì tổng phải thu 14.200.000 đồng |
| Đề nghị 500.000 đồng theo cùng dữ liệu | Chặn vượt trần tổng; không tự duyệt chỉ vì dưới hạn mức ký 600.000 |
| Nhận hai yêu cầu gửi lại cùng mã nghiệp vụ | Không giảm phí hai lần; trả hoặc tiếp tục đúng giao dịch đã ghi nhận |
| Ưu đãi hết hạn trong khi chờ phê duyệt | Kiểm tra mốc chính sách; không coi việc đã gửi đề nghị là quyền hưởng vĩnh viễn |
| Thay kỳ phí sau khi được duyệt | Kiểm tra lại điều kiện chương trình, số phí và phạm vi duyệt; tạo phiên bản phù hợp |
| Thiếu bằng chứng điều kiện | Giữ chờ bổ sung, không tự áp hoặc tự quy là vi phạm |
| Hủy thao tác áp dụng do lỗi kỹ thuật | Có cơ chế khôi phục hoặc xử lý bù trừ, không để báo giá đã giảm nhưng chứng từ vẫn thu giá cũ |
| Hai hồ sơ cùng dùng hạn mức quyền lợi | Kiểm soát số đã trả và phần giữ chỗ liên quan; không suy số dư từ giá ưu đãi |

Các giá trị biên còn cần kiểm thử gồm đúng ngày cuối, ngay sau ngày cuối, mức sàn chính xác, chênh một đồng do làm tròn, ủy quyền vừa hết hạn và trường hợp thay biểu phí. Với lỗi giữa các bước, kiểm tra trạng thái thực tế trước khi thử lại để tránh lặp áp dụng hoặc lặp hoàn tiền.

## 13. Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Gắn nhãn “giảm 15% tổng phí” trong khi chỉ giảm phí chính | Khách hiểu sai giá trị ưu đãi; báo giá không giải thích được chênh lệch với số thu | Hiển thị từng phí nền và khoản giảm. Với mục 5, ghi giảm 1.800.000 đồng, bằng 15% phí chính hoặc 11,25% tổng phí ban đầu |
| Cộng thẳng 10% và 5% dù khoản sau tính trên phần còn lại | Bỏ qua thứ tự khiến hệ thống thu thiếu; với phí nền 1.000.000, thu 850.000 thay vì 855.000 đồng | Đặc tả công thức theo từng bước và kiểm thử số cuối; chỉ cộng tỷ lệ khi cùng phí nền và chính sách cho phép |
| Cho quản lý ký 500.000 đồng vì hạn mức ký là 600.000 đồng | Nhầm quyền duyệt với quyền vượt trần; tổng giảm thành 1.900.000 đồng, vượt trần 1.800.000 | Chặn giới hạn cứng trước duyệt; yêu cầu sửa đề nghị và duyệt lại mức hợp lệ, không tự cắt hoặc tách khoản |
| Chép quyết định đã duyệt sang báo giá đóng quý hoặc áp lại sau hạn | Bỏ ràng buộc phiên bản/thời hạn, làm ưu đãi đi theo cấu hình chưa được đánh giá | Lưu ảnh chụp đầu vào, phiên bản đích và quy tắc vô hiệu hóa; tính lại, kiểm tra điều kiện và xin duyệt lại khi cần |
| Gửi lại giao dịch rồi trừ ngoại lệ thêm lần nữa | Chỉ nhận biết lần gọi kỹ thuật, không nhận biết cùng yêu cầu nghiệp vụ; phí cuối bị giảm lặp | Giữ mã yêu cầu và kết quả áp dụng; tra giao dịch hiện có trước thử lại, trả cùng kết quả hoặc tiếp tục bước chưa hoàn tất |
| Trừ giá trị quà vào phí hoặc hoàn chênh lệch cho người thụ hưởng tử vong | Trộn nghĩa vụ phí với lợi ích thương mại và vai trò nhận tiền; công nợ sai hoặc chi sai người | Xác định số phải thu riêng; xác minh điều kiện nhận quà/hoàn phí, chủ thể, tài khoản và ủy quyền theo đúng khoản chi |

Các lỗi về chọn phiên bản hợp đồng, khấu trừ lặp và hạn mức bồi thường dùng chung phải kiểm tra ở luồng quyền lợi như mục 10; không “sửa” chúng bằng cách điều chỉnh giảm phí.

## 14. Bài thực hành

### Bài 1: Tỷ lệ không cùng phí nền

Một báo giá giả lập có phí chính 8.000.000 đồng, phí bổ sung 2.000.000 đồng. Được giảm 10% phí chính, sau đó giảm tiếp 5% phần phí chính còn lại; không giảm phí bổ sung, không có phụ phí hoặc thuế. Tính số phải thu. Viết một câu giải thích vì sao không thể nói “giảm 15% tổng phí”.

<details>
<summary>Tự đối chiếu bài 1</summary>

Giảm lần đầu 800.000 đồng, phí chính còn 7.200.000 đồng. Lần hai giảm 360.000 đồng, còn 6.840.000 đồng. Tổng phải thu là 8.840.000 đồng. Tổng giảm 1.160.000 đồng, bằng 11,6% tổng phí ban đầu 10.000.000 đồng; hai mức giảm nối tiếp chỉ tác động lên phí chính, không phải 15% của toàn bộ phí.

</details>

### Bài 2: Một người, nhiều vai trò

Bên mua là ông Dũng, người được bảo hiểm là bà Hà, người thụ hưởng tử vong là anh Lâm. Quà tặng chương trình dành cho bên mua; hoàn phí nếu có phải theo quy trình xác minh của hợp đồng. Nhân viên nhập anh Lâm làm người nhận cả quà lẫn hoàn phí vì “đã là người thụ hưởng”. Hãy chỉ ra hai kiểm tra phải làm trước khi xử lý.

<details>
<summary>Tự đối chiếu bài 2</summary>

Trước hết kiểm tra người nhận quà theo thể lệ: dữ kiện nói dành cho bên mua nên không tự chuyển cho anh Lâm. Tiếp theo kiểm tra chủ thể có quyền nhận hoàn phí, chứng từ, tài khoản và ủy quyền theo quy trình áp dụng; vai trò thụ hưởng tử vong không tự chứng minh quyền nhận khoản hoàn này. Nếu thông tin nhận tiền chưa đủ thì yêu cầu bổ sung, không tự chọn tài khoản.

</details>

### Bài 3: Đủ hạn mức ký nhưng vượt giới hạn sản phẩm

Dùng dữ kiện mục 5 và ma trận mục 7. Quản lý thương mại đồng ý giảm thêm 500.000 đồng. Nhân viên nói “đã có chữ ký cấp đủ quyền nên cứ phát hành”. Xác định lỗi và cách xử lý hồ sơ mà không tự thay chính sách.

<details>
<summary>Tự đối chiếu bài 3</summary>

Tổng giảm là 600.000 + 800.000 + 500.000 = 1.900.000 đồng, vượt trần 1.800.000 đồng. Thẩm quyền ký tối đa 600.000 đồng không cho phép vượt trần sản phẩm. Không áp quyết định sai phạm vi; cần ghi nhận nguyên nhân và điều chỉnh đề nghị/duyệt lại về mức hợp lệ, tối đa 400.000 đồng theo dữ kiện. Không tự coi 500.000 là 400.000 nếu quyết định và quy trình không cho phép áp số thấp hơn, cũng không tách thành hai khoản.

</details>

### Bài 4: Thay đổi sau duyệt và hồ sơ bổ sung

Ngoại lệ chỉ duyệt cho báo giá đóng năm. Trước phát hành, bên mua đổi sang đóng quý. Sau này phát sinh yêu cầu viện phí và nộp thêm chứng từ cho cùng sự kiện. Cần kiểm tra gì tại hai thời điểm này để tránh dùng sai quyết định giá hoặc trừ khấu trừ hai lần? Đầu ra gồm một bảng hai thời điểm nêu dữ liệu cần kiểm tra, hành động và điều kiện cho phép tiếp tục; viết thêm hai tiêu chí Given–When–Then, một cho đổi kỳ phí và một cho hồ sơ bổ sung.

<details>
<summary>Tự đối chiếu bài 4</summary>

Ở thời điểm đổi sang quý: tạo hoặc xác định phiên bản mới; tính lại phí theo phương thức mới; kiểm tra điều kiện chương trình, phạm vi và hiệu lực duyệt; chỉ áp ngoại lệ nếu được phép hoặc đã được duyệt lại. Không chia phí năm cho bốn để suy ra giá mới.

Ở thời điểm hồ sơ bổ sung: dùng phiên bản hợp đồng hiệu lực tại ngày sự kiện, liên kết sự kiện và hồ sơ cũ, xác minh chứng từ có thực sự bổ sung hay trùng, tính quyền lợi tích lũy theo quy tắc sản phẩm rồi trừ phần đã trả. Nếu khấu trừ theo sự kiện và đã được tính đủ thì không tự trừ thêm theo số lần nộp. Đồng thời kiểm tra hạn mức còn lại dùng chung và các hồ sơ đang xử lý liên quan.

Bảng đầu ra có hai dòng: đổi kỳ phí → kiểm tra cấu hình, giá, chương trình và quyết định → tiếp tục khi phiên bản mới đủ điều kiện/được duyệt đúng phạm vi; bổ sung viện phí → kiểm tra phiên bản hợp đồng tại ngày sự kiện, chứng từ, tổng quyền lợi và đã trả → tiếp tục khi chứng từ hợp lệ, không trùng, đủ hạn mức sau đối chiếu các hồ sơ liên quan.

- Given quyết định chỉ duyệt đóng năm; When bên mua đổi sang quý; Then không tái sử dụng tự động quyết định đó, phải tính/kiểm tra và duyệt lại khi cần trước khi áp giá mới.
- Given chứng từ mới thuộc cùng sự kiện và khấu trừ theo sự kiện đã tính đủ; When xác minh hồ sơ bổ sung; Then không trừ thêm khấu trừ, chỉ xác định phần tăng thêm sau phần đã trả và hạn mức dùng chung. Hai tiêu chí kiểm soát hai quyết định khác nhau, không suy quyền lợi từ khoản giảm phí.

</details>

## 15. Câu hỏi tự kiểm tra

Trước khi chốt đặc tả, người phân tích cần trả lời ngắn gọn được: “Ai được hưởng?”, “Giảm cái gì?”, “Dựa trên bằng chứng nào?”, “Ai có quyền duyệt?”, “Quyết định ràng buộc phiên bản nào?” và “Điều gì làm phải tính lại?”. Nếu một câu chưa có đáp án, chưa nên biến khoảng trống đó thành mặc định trong hệ thống.

1. Giảm phụ phí rủi ro và tặng một món quà có nên dùng chung một loại giao dịch không?
2. Vì sao cần lưu phiên bản chương trình dù đã lưu số tiền giảm?
3. Người duyệt có hạn mức 600.000 đồng có luôn được duyệt ngoại lệ 400.000 đồng không?
4. Quyết định đã duyệt có nghĩa là hệ thống đã thu đúng phí chưa?
5. Hợp đồng tái tục có tự tiếp tục ưu đãi năm đầu không?
6. Một hồ sơ bổ sung và một yêu cầu trùng cần được phân biệt bằng gì?

<details>
<summary>Gợi ý tự kiểm tra</summary>

1. Không nên gộp bản chất. Cần xác nhận riêng nghĩa vụ phí, căn cứ thẩm định, điều kiện quà và chứng từ liên quan.
2. Để giải thích lại điều kiện, phí nền, thứ tự, trần và mốc thời gian áp dụng tại lúc tính, thay vì dùng cấu hình đã thay đổi.
3. Không. Còn phụ thuộc sản phẩm, ủy quyền, phân tách vai trò, trần/sàn, cộng dồn và hiệu lực quyết định.
4. Không. Cần kiểm tra việc áp vào báo giá cuối, số phải thu, tiền nhận, phân bổ và điều kiện phát hành.
5. Không tự động; phải theo đúng phạm vi ưu đãi và quy tắc kỳ tái tục đã xác nhận.
6. Dựa vào sự kiện, chứng từ, khoản chi phí, liên kết hồ sơ, phần đã trả và quy tắc sản phẩm, không chỉ dựa trên mã yêu cầu hoặc ngày nộp.

</details>

## 16. Checklist nghiệm thu

- [ ] Phân biệt đủ bên mua, người được bảo hiểm, người thụ hưởng và người nhận lợi ích thương mại.
- [ ] Xác định loại giảm phí, chương trình, quà tặng hoặc ngoại lệ, không dùng một nhãn mơ hồ.
- [ ] Có mã và phiên bản sản phẩm, biểu phí, chương trình, quy tắc thẩm quyền.
- [ ] Ghi rõ điều kiện đủ, không đủ và thiếu dữ liệu; có bằng chứng kiểm tra.
- [ ] Chốt phí nền cho từng khoản, thứ tự áp dụng và quy tắc cộng dồn.
- [ ] Có trần, sàn, tiền tệ, làm tròn và cách xử lý khoản thu khác nếu có.
- [ ] Xác định thời điểm xét điều kiện, cửa sổ chương trình và ngày hết hiệu lực quyết định.
- [ ] Nêu rõ kỳ hưởng: một kỳ, năm đầu hay các kỳ khác; không hứa tự gia hạn ưu đãi.
- [ ] Ma trận duyệt có phạm vi sản phẩm, giới hạn và kiểm tra ủy quyền.
- [ ] Chặn tự duyệt, tách đề nghị để né cấp và áp lặp do gửi lại.
- [ ] Quyết định duyệt liên kết đúng báo giá và có quy tắc vô hiệu hóa khi dữ liệu thay đổi.
- [ ] Bản gửi khách hàng, bản được chấp nhận, bản phát hành và số phải thu khớp nhau.
- [ ] Quà tặng/hoàn tiền riêng không bị tự khấu trừ vào phí phải thu.
- [ ] Có xử lý cho hủy, đảo thanh toán, thay đổi hợp đồng, hoàn hoặc bù trừ đúng thẩm quyền.
- [ ] Ngoại lệ giá không ngầm sửa quyền lợi, người thụ hưởng, khấu trừ hoặc giới hạn.
- [ ] Luồng bồi thường chọn đúng phiên bản hợp đồng tại ngày sự kiện; kiểm tra hồ sơ bổ sung, trùng và hạn mức dùng chung theo sản phẩm.
- [ ] Có kiểm thử giá trị biên, lỗi giữa chừng, thử lại, thay phiên bản và tái tục.
- [ ] Lưu đủ bằng chứng để tái hiện giá nhưng không mở rộng thu thập dữ liệu cá nhân ngoài nhu cầu.

## 17. Tài liệu tham khảo

Các nguồn dưới đây hỗ trợ nguyên tắc và ví dụ thị trường được nêu trong bài. Chúng không ban hành các tỷ lệ, trần hoặc ma trận giả lập của bài học và không thay thế hồ sơ sản phẩm áp dụng tại Việt Nam.

1. [Texas Department of Insurance, Auto insurance guide](https://www.tdi.texas.gov/pubs/consumer/cb020.html): tham khảo tính phụ thuộc doanh nghiệp của giảm phí, đồng thời tách phí với các yếu tố quyền lợi. Phạm vi nguồn: bảo hiểm xe tại Texas.
2. [International Association of Insurance Supervisors, Application Paper on fair treatment of a wide range of consumers](https://www.iais.org/2025/07/iais-publishes-application-paper-on-fair-treatment-of-a-wide-range-of-consumers/): tham khảo nguyên tắc đối xử công bằng xuyên suốt vòng đời bảo hiểm. Đây là nguồn hướng dẫn giám sát quốc tế, không phải bảng giá hoặc quy định sản phẩm cụ thể.
3. [Hong Kong Insurance Authority, Regulations and Industry Practices associated with the Sale of Insurance Policies](https://www.ia.org.hk/en/consumer/industry_practices_associated_with_the_sale_of_Insurance_policies.html) và [GL25, Guideline on Offering of Gifts](https://www.ia.org.hk/en/legislative_framework/files/GL25_English.pdf): tham khảo lý do cần kiểm soát và giải thích quà tặng trong phân phối bảo hiểm. Phạm vi áp dụng phải đọc theo đúng văn bản và thị trường của nguồn, không suy thành quyền tặng hoặc hoàn phí chung cho mọi sản phẩm.

Điểm chốt: một ưu đãi tốt không chỉ tạo ra giá thấp hơn. Nó tạo ra một mức phí có căn cứ, đúng thẩm quyền, đúng phiên bản và có thể giải thích mà không làm sai bản chất bảo hiểm.
