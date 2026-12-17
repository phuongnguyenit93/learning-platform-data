# Phân tích thay đổi giỏ làm mất hoặc phục hồi điều kiện dùng mã

> **Trọng tâm:** Đặc tả việc mã mất hoặc áp lại sau thay đổi giỏ bằng đúng ý định khách, phiên bản mua và quyền hiện hành. **Nguyên tắc cốt lõi:** Phục hồi điều kiện chỉ tạo một báo giá mới, không tự phục hồi lượt đã dùng, nhận đơn hay sửa tiền lịch sử của giao dịch cũ.

## Mục tiêu học tập

- Phân biệt ý định chọn mã, điều kiện áp dụng, tài nguyên còn lại và quyền của đơn đã nhận.
- Thiết kế danh mục thay đổi làm đánh giá lại ngưỡng, tập hưởng, tổng tiền hoặc khả năng dùng mới.
- Tính cơ sở ngưỡng, phân bổ ưu đãi và tiền hoàn từng phần của đúng dòng/lượng, tách giỏ mới khỏi đơn cũ.
- Xử lý phản hồi đến muộn theo cả phiên bản giỏ lẫn định danh lựa chọn mã, không ghi đè thao tác gỡ hoặc đổi mã.
- Kiểm chứng phục hồi tự động, mốc đóng, lượt cuối và yêu cầu gửi lại bằng đầu vào cùng kết quả quan sát được.

## 1. Một mã còn nằm trong ô nhập chưa chắc còn được giảm

Khách nhập mã, thấy được giảm 100.000đ rồi bớt một chiếc áo. Tổng đủ điều kiện xuống dưới ngưỡng nên khoản giảm biến mất. Khách thêm lại chiếc áo, nhưng lúc này chương trình đã hết giờ hoặc lượt cuối đã được người khác sử dụng. Câu “thêm lại hàng thì mã tự áp lại” không mô tả đầy đủ quyền của khách trong chuỗi thay đổi đó.

Bài toán cần giải quyết là quản lý **ý định dùng mã, kết quả đánh giá điều kiện, quyền tài nguyên và số tiền được xác nhận** qua từng phiên bản giỏ. Bốn thứ có liên quan nhưng không thay thế nhau:

- Ý định: khách muốn dùng mã nào, có còn chủ động giữ lựa chọn đó hay đã gỡ mã.
- Điều kiện: mã có phù hợp với người mua, dòng hàng và ngữ cảnh hiện tại hay không.
- Tài nguyên: còn lượt, ngân sách hoặc quyền cá nhân để cam kết hay không.
- Giao dịch: tổng nào đã được khách xác nhận và đã được cửa hàng chấp nhận.

Bài học tập trung vào quyết định thương mại điện tử ở dòng giỏ, mã và dòng đơn. Các tên trạng thái, thời hạn, giá và chính sách bên dưới là hợp đồng giả định để phân tích và kiểm thử, không phải mặc định của một nền tảng hoặc quy định pháp luật.

### 1.1. Đầu ra cần bàn giao

Một đặc tả có thể thi hành cần trả lời được:

1. Những thay đổi nào làm phải đánh giá mã lại, ở phạm vi dòng hay toàn giỏ?
2. Khi mất điều kiện, có giữ lựa chọn mã để khách khôi phục hay không?
3. Khi điều kiện phục hồi, hệ thống tự tính lại đến đâu và khi nào cần xác nhận mới?
4. Kết quả đến muộn, thao tác nhanh hoặc nhiều phiên mua được phân xử thế nào?
5. Sau khi đơn đã được nhận, thay đổi giỏ có còn được dùng để sửa tiền của đơn không?
6. Số tiền hoàn cho một phần đơn được tính từ đâu, và có phục hồi lượt mã hay không?

Không chỉ viết “revalidate coupon”. Hãy ghi rõ đầu vào, kết quả, tác động tiền, quyền và bằng chứng của mỗi lần kiểm.

## 2. Định nghĩa “mất điều kiện” và “phục hồi” theo từng lớp

### 2.1. Đủ điều kiện không có nghĩa đã giữ được quyền

Một mã có thể thỏa điều kiện trên giỏ mới nhưng chưa chắc cam kết được. Ví dụ: thành viên đúng nhóm, giỏ đủ tiền và sản phẩm đúng phạm vi, nhưng lượt mã cuối đã được một đơn khác giữ. Ngược lại, một đơn đã được nhận hợp lệ trước giờ đóng có thể được thanh toán trong hạn riêng của đơn dù chương trình hiện không nhận lượt mới.

| Lớp quyết định | Câu hỏi | Đầu ra mẫu | Không được suy ra |
|---|---|---|---|
| Nhận dạng mã | Mã được nhập có nhận dạng được một chương trình không? | Nhận dạng được / không nhận dạng / chưa kiểm tra được | Nhận dạng được là được giảm |
| Ý định của khách | Khách còn chọn mã này không? | Đang chọn / đã gỡ / được thay bằng mã khác | Mã từng dùng sẽ luôn tự quay lại |
| Điều kiện | Giỏ và ngữ cảnh hiện tại có thỏa luật không? | Đạt / không đạt / chưa xác định | Đạt là đã có lượt hoặc đã có đơn |
| Khả năng cam kết | Mọi quyền bắt buộc có giữ được không? | Chưa giữ / giữ thành công / không giữ được | Kết quả xem trước giữ chỗ vô thời hạn |
| Quyết định nhận đơn | Giá, hàng và mã có cùng được chấp nhận không? | Chưa nhận / đã nhận / bị từ chối / chưa rõ | Timeout đồng nghĩa chưa nhận |
| Tiền sau mua | Đã thu, đang hoàn hay đã hoàn bao nhiêu? | Nghĩa vụ, yêu cầu, kết quả thực | Hủy quyền mã là đã hoàn tiền |

### 2.2. Ba kết quả của một lần đánh giá

Dùng ba kết quả có nghĩa tường minh:

- **ĐẠT:** Các dữ kiện bắt buộc đã có và thỏa luật của phiên bản đang xét. Có thể tạo báo giá xem trước nếu tính được lợi ích.
- **KHÔNG ĐẠT:** Có bằng chứng về ít nhất một điều kiện thất bại, ví dụ cơ sở ngưỡng là 700.000đ trong khi cần tối thiểu 900.000đ.
- **CHƯA XÁC ĐỊNH:** Thiếu dữ kiện hoặc không lấy được kết quả có thẩm quyền, ví dụ địa chỉ chưa đủ để phân vùng hoặc nguồn xác minh thành viên chưa trả lời.

CHƯA XÁC ĐỊNH không phải KHÔNG ĐẠT và cũng không phải một khoản giảm bằng không đã chắc chắn. Nếu khoản mã làm thay đổi tổng phải trả, không được dùng kết quả chưa rõ để nhận đơn theo một tổng tưởng như đã được xác nhận.

### 2.3. Hai nghĩa khác nhau của “phục hồi”

**Phục hồi điều kiện trước nhận đơn:** Một phiên bản giỏ mới lại thỏa luật hiện hành. Hệ thống có thể tính báo giá mới cho ý định dùng mã vẫn còn.

**Khôi phục tài nguyên sau giao dịch:** Một lượt, ngân sách hoặc hạn mức đã giữ/dùng được trả lại theo chính sách hủy, hết hạn hoặc hoàn. Đây là sự kiện riêng, có định danh và chống lặp.

Không viết chung “mã được phục hồi” cho cả hai. Thêm hàng trở lại không hoàn lại lượt của một đơn cũ. Hoàn tiền cho khách cũng không mặc nhiên cấp lại mã dùng một lần.

## 3. Chốt hợp đồng mã trước khi liệt kê thay đổi giỏ

### 3.1. Hồ sơ tối thiểu của chương trình

| Nhóm thông tin | Nội dung phải chốt | Ví dụ giả định |
|---|---|---|
| Nhận dạng | Mã công khai, ID chương trình, phiên bản | MC100 → P-MC100, v7 |
| Phạm vi tham gia | Chủ thể khách, kênh, vùng, phương thức trả | Thành viên K1, ứng dụng, vùng Z1, trả trước |
| Tập góp điều kiện | Nhà bán, loại hàng, biến thể, phần lượng | Hàng được đánh dấu tham gia của S1 |
| Cơ sở ngưỡng | Lớp tiền, thuế/phí có tính hay không, phép so sánh | Tiền hàng S1 sau giảm trực tiếp, trước mã; từ 900.000đ |
| Tập hưởng | Những dòng/lượng nhận giảm | Cùng tập hàng S1 đủ quyền, không gồm hàng S2 |
| Lợi ích | Công thức, trần, đơn vị áp dụng | Giảm 100.000đ mỗi đơn; không vượt tiền tập hưởng |
| Phân bổ | Cơ sở tỷ trọng, bước tiền, đồng hạng | Theo tiền sau giảm trực tiếp; đồng nguyên; khóa dòng ổn định |
| Thời gian mới | Sự kiện quyết định, khoảng, múi giờ | Nhận quyền mới trong [09:00, 10:00), giờ Việt Nam |
| Giữ và dùng | Điểm giữ lượt, chuyển giữ sang dùng, hạn | Giữ khi nhận đơn; dùng khi thu thành công trong hạn |
| Kết hợp | Mã khác, giảm dòng, giảm phí | Một mã tiền hàng; giảm trực tiếp đã nằm trong cơ sở |
| Lưu lựa chọn | Mất điều kiện thì giữ mã hay gỡ? | Giữ lựa chọn ở trạng thái tạm không áp dụng |
| Hủy và hoàn | Bảo lưu giảm của phần giữ; khôi phục lượt? | Hoàn theo thực trả gốc; không phục hồi lượt khi trả sau giao |

Cần định nghĩa cả chương trình lẫn mã. Hai chuỗi mã khác nhau có thể cùng tiêu thụ một quỹ hoặc một quyền mỗi khách. Đổi chuỗi hiển thị không được tạo một hạn mức mới nếu chương trình quy định cùng nguồn quyền.

### 3.2. Tập góp ngưỡng không nhất thiết là cả giỏ

Một giỏ 1.200.000đ có thể chỉ chứa 700.000đ hàng góp ngưỡng. Phải lưu được cơ sở tính đến từng dòng:

```text
Cơ sở ngưỡng = tổng tiền của các dòng/lượng được phép góp
                sau các khoản giảm tiền nhiệm được chỉ định
                trước chính mã đang xét
```

Không lấy số tiền khách còn trả bằng thẻ sau khi dùng số dư. Số dư là nguồn trả tiền, không phải khoản giảm giá và không làm biến mất tiền hàng góp ngưỡng.

Nếu có nhiều tiền tệ hoặc nhiều cơ sở thuế, chương trình phải quy định cách chuẩn hóa và so sánh. Không cộng trực tiếp các con số khác đồng hoặc âm thầm đổi từ giá chưa thuế sang giá đã thuế để đủ ngưỡng. Các tình huống chưa chốt căn cứ tiền phải được giữ ở trạng thái cần làm rõ, không tự bịa kết quả.

## 4. Lập danh mục thay đổi và ảnh hưởng của chúng

### 4.1. Thay đổi trực tiếp ở dòng hàng

| Thay đổi | Có thể làm mất điều kiện gì? | Có thể làm lợi ích đổi thế nào? | Điểm cần kiểm |
|---|---|---|---|
| Tăng/giảm lượng | Ngưỡng tiền, ngưỡng lượng, giới hạn mỗi khách | Đổi tỷ trọng, chạm trần, thay phần hưởng | Lượng hợp lệ, đúng đơn vị bán, cùng SKU/offer |
| Bỏ dòng | Mất hàng góp ngưỡng hoặc hàng bắt buộc | Mã hết tác dụng, giảm thực tế thấp hơn | Đánh giá lại toàn bộ điều kiện phụ thuộc |
| Thêm lại dòng | Có thể đạt lại ngưỡng | Có báo giá mới, không có quyền lịch sử mới | Giá, tồn, thời gian và quyền hiện tại |
| Đổi màu/cỡ | Biến thể mới có thể bị loại | Giá hoặc tập hưởng thay đổi | Không lấy quyền của biến thể cũ |
| Đổi nhà bán | Mất phạm vi S1 dù hàng cùng tên | Không phân bổ giảm cho S2 | Offer là định danh mua, không chỉ sản phẩm cha |
| Đổi quy cách | Số lượng theo chiếc không còn cùng nghĩa với lốc | Bậc lượng và tiền thay đổi | Quy đổi theo hợp đồng, không cộng sai đơn vị |
| Thay hàng do hết tồn | Hàng thay có thể không tham gia | Đổi tổng và quyền lợi dù giá bằng nhau | Cần khách chọn/xác nhận, không thay hộ âm thầm |

Khi khách xóa A rồi thêm lại một A cùng tên, hệ thống không được coi đây chắc chắn là cùng lựa chọn mua cũ. Nhà bán, biến thể, nguồn đáp ứng hoặc giá có thể đã khác. Phải đánh giá bằng định danh hiện tại.

### 4.2. Thay đổi ngữ cảnh dù khách không sửa dòng

- Đăng nhập, đăng xuất, đổi tài khoản hoặc nhóm thành viên thay đổi.
- Đổi địa chỉ nhận, chia nhóm giao hoặc thay phương thức giao.
- Chuyển kênh từ ứng dụng sang website để tiếp tục giỏ.
- Đổi phương thức trả hoặc tỷ trọng giữa các nguồn trả.
- Chương trình qua mốc bắt đầu/kết thúc, bị tạm ngừng hoặc đổi phiên bản.
- Giá bán nền hoặc một ưu đãi tiền nhiệm thay đổi.
- Lượt, ngân sách hoặc quyền cá nhân bị giao dịch khác sử dụng.
- Hết hạn báo giá hoặc quyền giữ tài nguyên.

Không chỉ gắn việc kiểm lại vào nút tăng giảm lượng. Mở lại giỏ sau một khoảng thời gian, đổi tài khoản hoặc bước chấp nhận giao dịch đều có thể đòi hỏi đánh giá mới.

### 4.3. Đừng nhầm “không ảnh hưởng” với “không cần chứng minh”

Sửa ghi chú giao hàng có thể không ảnh hưởng mã nếu ghi chú không phải đầu vào của luật. Nhưng thay dịch vụ giao có thể ảnh hưởng chương trình giảm phí hoặc điều kiện thanh toán. Danh sách trường không ảnh hưởng phải dựa trên hợp đồng đã chốt, không dựa vào vị trí của trường trên giao diện.

Một thay đổi có thể giữ nguyên tổng cuối nhưng đổi người bán, hàng hưởng hoặc phân bổ tiền. Khi đó việc chỉ so tổng không đủ để giữ báo giá cũ.

## 5. Thiết kế trạng thái mã trong giỏ và chính sách giữ lựa chọn

### 5.1. Tách trạng thái lựa chọn khỏi trạng thái đánh giá

Có thể mô tả một lựa chọn mã bằng các trạng thái nghiệp vụ sau:

| Trạng thái hiển thị | Ý nghĩa | Tiền giảm được đưa vào tổng chắc chắn? | Hành động phù hợp |
|---|---|---|---|
| Chưa chọn | Không còn ý định dùng mã | Không | Cho nhập/chọn mã |
| Đang kiểm tra | Có ý định, kết quả cho phiên bản mới chưa xong | Chưa | Cho xem tiến trình, không chốt theo kết quả cũ |
| Đang áp dụng ở bản xem trước | Điều kiện hiện tại đạt, lợi ích tính được | Có trong báo giá tương ứng; chưa giữ quyền | Hiển thị số giảm và điều kiện thời hạn |
| Tạm không áp dụng | Có bằng chứng không đạt nhưng vẫn giữ lựa chọn | Không | Nêu nguyên nhân cụ thể và cách có thể sửa |
| Chưa đủ dữ kiện | Chưa quyết định được | Không gắn nhãn tổng đã chốt | Yêu cầu đúng dữ kiện còn thiếu |
| Không còn khả năng dùng mới | Hết hạn, vô hiệu hoặc quyền không còn | Không | Giải thích và cho gỡ/chọn khác |
| Đã gỡ chủ động | Khách đã bỏ lựa chọn | Không | Không tự phục hồi ở thay đổi sau |
| Đã gắn vào đơn nhận | Quyền thuộc giao dịch đã được nhận | Theo tiền lịch sử của đơn | Xử lý qua vòng đời đơn, không qua giỏ cũ |

“Đang áp dụng ở bản xem trước” cần được phân biệt với “đã giữ lượt”. Nếu giao diện không thể diễn đạt hết mọi tầng, ít nhất không được hứa giữ mã, giữ hàng hoặc tổng tiền vô hạn khi chưa có quyền thật.

### 5.2. Chọn và nêu rõ chính sách phục hồi tự động

Trong bài này dùng chính sách giả định:

1. Khi giỏ mất ngưỡng, giữ mã đã chọn nhưng đặt trạng thái tạm không áp dụng.
2. Khi khách sửa giỏ và luật lại đạt, tự tạo báo giá mới cho mã ấy nếu lựa chọn chưa bị gỡ hoặc thay.
3. Không tự chấp nhận đơn và không tự thu tiền chỉ vì mã áp lại.
4. Nếu tổng, lựa chọn mua, phân bổ hoặc quyền quan trọng đổi, khách phải xác nhận bản cuối phù hợp trước điểm chấp nhận.
5. Nếu khách đã gỡ mã, tăng giỏ lại không tự chọn mã cũ. Một lựa chọn chủ động mới phải có bằng chứng riêng.
6. Nếu mã không còn được dùng mới do hết giờ hoặc quyền hết, không phục hồi theo kết quả đủ ngưỡng đơn thuần.

Đây là lựa chọn trải nghiệm của cửa hàng, không phải quy tắc duy nhất. Một cửa hàng khác có thể yêu cầu nhập lại mã khi mất điều kiện, nhưng phải đặc tả rõ và nhất quán. Điều quan trọng là không vô tình ghi đè quyết định chủ động của khách.

### 5.3. Nhiều mã và ưu đãi tự động

Khi khách chọn mã B thay A, sự phục hồi điều kiện của A không có nghĩa hệ thống được gạt B để áp A. Cần chốt:

- Có được cùng chọn nhiều mã hay chỉ một mã tiền hàng?
- Mã nhập chủ động được ưu tiên hay hệ thống chọn tổng thấp nhất?
- Quan hệ kết hợp giữa mã và giảm tự động là gì?
- Nếu hai phương án cùng tổng nhưng khác phân bổ hoặc dùng quyền hiếm, chọn thế nào?

Phải tính lại trên **kế hoạch ưu đãi hoàn chỉnh**. Không giữ các khoản giảm của phương án cũ rồi thêm mã vừa phục hồi, trừ khi hợp đồng cho phép chính tổ hợp đó.

## 6. Đánh giá lại theo phiên bản, không chỉ gửi thêm một yêu cầu

### 6.1. Một kết quả phải biết mình thuộc giỏ nào

Hồ sơ tối thiểu cho lần đánh giá gồm:

- ID giỏ, phiên bản giỏ và định danh lựa chọn mã.
- Các dòng, biến thể/offer, lượng và giá nguồn đang xét.
- Chủ thể khách, kênh, vùng, phương thức trả cùng bằng chứng cần thiết.
- Phiên bản chương trình và bộ ưu đãi tiền nhiệm được dùng.
- Thời điểm có thẩm quyền và hạn của báo giá nếu có.
- Tập góp ngưỡng, số tiền cơ sở, tập hưởng, số giảm và phân bổ.
- Kết quả từng điều kiện, lý do chính, lý do phụ được phép công bố.
- Tình trạng tài nguyên và mức chắc chắn của kết quả.

Phản hồi chỉ được áp cho đúng phiên bản và đúng lựa chọn đang còn hiệu lực. Không dựa đơn thuần vào thời điểm phản hồi đến sau cùng.

### 6.2. Ví dụ phản hồi đến lệch thứ tự

Khách có giỏ v20 đủ ngưỡng. Sau đó:

1. Giảm một A tạo v21, cần bỏ giảm mã.
2. Nhanh chóng thêm lại A tạo v22, cần đánh giá mã lại.
3. Phản hồi v22 đến trước: mã đủ điều kiện, giảm 100.000đ.
4. Phản hồi v21 đến sau: mã không đủ ngưỡng.

Kết quả v21 không được ghi đè v22. Nếu không kiểm phiên bản, giao diện có thể báo mã mất trong giỏ hiện đã đủ. Chiều ngược lại còn nghiêm trọng hơn: kết quả đủ của giỏ cũ có thể làm tổng mới thấp hơn số cửa hàng sẽ chấp nhận.

Nếu khách gỡ mã giữa lúc kiểm, phản hồi cũ cũng không được làm mã xuất hiện lại dù phiên bản dòng hàng chưa đổi. Vì vậy cần theo dõi cả phiên bản lựa chọn mã hoặc một định danh tương đương.

### 6.3. Sơ đồ quyết định

```mermaid
flowchart TD
    A["Khách sửa giỏ hoặc ngữ cảnh"] --> B["Tạo phiên bản mới, giữ đúng ý định mã"]
    B --> C{"Khách còn chọn mã?"}
    C -- "Không" --> D["Tổng không dùng mã; không tự chọn lại"]
    C -- "Có" --> E["Lấy luật và dữ kiện đúng phiên bản"]
    E --> F{"Dữ kiện đủ và có thẩm quyền?"}
    F -- "Chưa" --> G["Chưa xác định; không chốt bằng giá cũ"]
    F -- "Đủ" --> H{"Thỏa điều kiện dùng mới?"}
    H -- "Không" --> I["Giữ lựa chọn tạm không áp dụng, nêu lý do"]
    H -- "Có" --> J["Tính lợi ích, phân bổ và tổng mới"]
    J --> K{"Phản hồi còn đúng phiên bản?"}
    K -- "Không" --> L["Bỏ kết quả cũ, không ghi đè trạng thái mới"]
    K -- "Có" --> M["Hiển thị báo giá và lấy xác nhận phù hợp"]
    M --> N["Kiểm quyền tại điểm nhận đơn"]
    N --> O{"Hàng, lượt và tổng cùng cam kết được?"}
    O -- "Không" --> I
    O -- "Có" --> P["Nhận một đơn, lưu tiền và phân bổ lịch sử"]
```

Nhánh không giữ được phải trả lý do theo kết quả hiện hành, không nhất thiết là thiếu ngưỡng. Không dùng thông báo “thêm 200.000đ để áp mã” nếu ngưỡng đã đủ nhưng lượt dùng không còn.

## 7. Sản phẩm mẫu: bớt hàng, phục hồi điều kiện và hoàn đúng dòng

### 7.1. Dữ kiện và chính sách cố định

Mọi số tiền trong ca này là đồng Việt Nam, đã là tiền hàng dùng để so ngưỡng; không có thuế tách riêng, giảm trực tiếp hoặc nguồn thanh toán thứ hai. Phí giao cố định 30.000đ, không góp ngưỡng và không được mã giảm. Tồn đủ cho các nhánh tính tiền, trừ ca tranh chiếc cuối tách riêng ở mục 8.

| Dòng | Lựa chọn mua | Nhà bán | Lượng gốc | Đơn giá | Tiền hàng | Góp ngưỡng và hưởng MC100? |
|---|---|---|---:|---:|---:|---|
| L-A | A đỏ cỡ M | S1 | 2 chiếc | 300.000đ | 600.000đ | Có |
| L-B | B tiêu chuẩn | S1 | 1 chiếc | 400.000đ | 400.000đ | Có |
| L-C | C tiêu chuẩn | S2 | 1 chiếc | 200.000đ | 200.000đ | Không |

Mã MC100 của P-MC100 v7 giảm cố định 100.000đ cho tiền hàng đủ quyền từ 900.000đ. Khách K1 là thành viên được xác minh, mua trên ứng dụng, giao vùng Z1, trả trước. Khách chỉ được dùng một mã tiền hàng; không có mã khác trong ca. Cửa sổ nhận quyền mới là [09:00, 10:00), giờ Việt Nam. Xem trước không giữ lượt; nhận đơn mới giữ lượt và tồn cùng quyết định. Đơn đã nhận hợp lệ được trả tiền tới hạn ghi riêng trên đơn.

Khi mất ngưỡng, lựa chọn MC100 được giữ ở trạng thái tạm không áp dụng. Khi đủ lại, tạo báo giá mới nếu vẫn còn khả năng dùng mới. Chính sách sau mua bảo lưu giảm của phần hàng giữ lại; trả hàng sau giao không khôi phục lượt dùng. Phí giao không hoàn trong nhánh trả một chiếc của ca này. Các nhánh dưới độc lập trừ khi được chỉ rõ nối tiếp.

### 7.2. Tính giỏ gốc v20

Cơ sở ngưỡng là 600.000 + 400.000 = 1.000.000đ. Dòng C không góp dù giỏ tổng cộng 1.200.000đ.

Phân bổ mã theo tỷ trọng tiền đủ quyền:

| Dòng | Tiền trước mã | Tỷ trọng trong tập hưởng | Phân bổ mã | Tiền hàng sau mã |
|---|---:|---:|---:|---:|
| L-A | 600.000đ | 60% | 60.000đ | 540.000đ |
| L-B | 400.000đ | 40% | 40.000đ | 360.000đ |
| L-C | 200.000đ | Không hưởng | 0đ | 200.000đ |
| Tổng | 1.200.000đ | 100% của tập hưởng | 100.000đ | 1.100.000đ |

Tổng phải trả là 1.100.000 + 30.000 = **1.130.000đ**. Mỗi chiếc A gánh 30.000đ giảm, thực trả tiền hàng 270.000đ. Bằng chứng đủ ngưỡng và phân bổ phải cùng thuộc v20, không ghép từ hai lần tính khác nhau.

### 7.3. Chuỗi bớt và thêm lại trước giờ đóng

| Bước | Thay đổi | Cơ sở ngưỡng | Tiền hàng trước mã | Giảm mã | Tổng gồm phí | Kết quả lựa chọn mã |
|---|---|---:|---:|---:|---:|---|
| v20, 09:40 | Giỏ gốc | 1.000.000đ | 1.200.000đ | 100.000đ | 1.130.000đ | Áp dụng xem trước |
| v21, 09:41 | Bớt một A | 700.000đ | 900.000đ | 0đ | 930.000đ | Giữ lựa chọn, tạm không áp dụng |
| v22, 09:42 | Thêm lại đúng A từ S1 | 1.000.000đ | 1.200.000đ | 100.000đ | 1.130.000đ | Điều kiện phục hồi; báo giá mới |

Thông báo v21 nên nêu “Hàng đủ điều kiện hiện là 700.000đ, cần thêm 200.000đ hàng tham gia để đạt ngưỡng 900.000đ”, kèm điều kiện chương trình và quyền hiện tại. Không nói khách phải đưa **tổng cả giỏ** lên 900.000đ vì tổng đó vốn đã đạt.

Ở v22, không ghi “đã lấy lại lượt” vì chưa hề có lượt bị giữ ở v20. Chỉ thông báo mã áp vào báo giá hiện tại, còn quyết định nhận đơn vẫn cần giữ được tài nguyên thực.

### 7.4. Những nhánh độc lập dễ nhầm

| Nhánh từ v20 | Dữ kiện mới | Kết quả đúng |
|---|---|---|
| Bỏ riêng C | Cơ sở vẫn 1.000.000đ | Mã còn 100.000đ; tiền hàng sau mã 900.000đ, tổng 930.000đ |
| Bớt A rồi chỉ thêm C giá 200.000đ | Cơ sở vẫn 700.000đ dù cả giỏ tăng | Mã vẫn không đạt; hàng S2 không bù ngưỡng S1 |
| Đổi B sang chào bán S2, vẫn giá 400.000đ | Tiền cả giỏ không đổi; cơ sở chỉ còn 600.000đ | Mất mã; tổng 1.230.000đ, cần xác nhận lại |
| Gỡ MC100 chủ động rồi bớt/thêm A | Ý định dùng mã đã chấm dứt | Không tự áp lại MC100; tổng giỏ gốc không mã là 1.230.000đ |
| Thêm lại đủ hàng lúc đúng 10:00 | Ngưỡng đủ nhưng ngoài cửa sổ nhận mới | Không phục hồi quyền dùng mới; nêu hết hạn |
| Thêm lại đủ trước 10:00 nhưng lượt đã bị giữ hết | Điều kiện nội dung đạt, không cam kết được lượt | Không nhận đơn với giảm nếu không giữ được quyền; không tự đổi tổng và thu thêm |
| Đổi sang địa chỉ chưa phân vùng được | Chưa xác minh Z1 | Chưa xác định; không khẳng định mã chắc chắn áp dụng hoặc chắc chắn bị loại |

Không cộng các nhánh này vào nhau. Ví dụ tổng 1.230.000đ của nhánh đổi nhà bán không phải tiền thu thêm của một đơn đã trả 1.130.000đ. Đây là giỏ chưa được nhận và cần xác nhận tổng mới.

### 7.5. Nhận đơn và trả một phần

Theo chuỗi chính, K1 xác nhận v22 và được nhận đơn O1 lúc 09:50 với tổng 1.130.000đ; giữ lượt MC100 và hàng đúng một lần, hạn thanh toán 10:05. K1 trả tiền thành công lúc 10:02. Việc chương trình dừng tạo quyền mới lúc 10:00 không tự xóa quyền O1 đã nhận, vì khoản trả đến trong hạn và thỏa hợp đồng giữ của O1. Chuyển lượt đang giữ sang lượt đã dùng không tiêu thụ thêm một lượt.

Sau khi giao đủ, K1 được chấp thuận trả một chiếc A. Không tính lại ngưỡng bằng giỏ A một chiếc + B + C còn giữ. Nghĩa vụ hoàn tiền hàng của chiếc trả là **270.000đ**, lấy từ thực trả lịch sử của L-A.

| Đối chiếu sau trả một A | Giá trị |
|---|---:|
| Tiền thu gốc O1 | 1.130.000đ |
| Hoàn tiền hàng một A, khi được xác nhận thành công | 270.000đ |
| Tiền hàng còn giữ | A 270.000đ + B 360.000đ + C 200.000đ = 830.000đ |
| Phí giao giữ theo giả định | 30.000đ |
| Tổng còn giữ | 860.000đ |
| Kiểm tra bảo toàn | 270.000đ + 860.000đ = 1.130.000đ |

Không hoàn 300.000đ vì đó là tiền trước phân bổ mã. Không trừ thêm 100.000đ “thu hồi mã do còn dưới ngưỡng” vì chính sách mẫu đã bảo lưu giảm của phần giữ. Mã MC100 không tự quay lại như một lượt mới sau khoản trả này.

Nếu bên thanh toán chưa xác nhận, chỉ ghi nhận nghĩa vụ hoặc đang xử lý hoàn. Thông báo thành công bị gửi lại không tạo khoản hoàn thứ hai. Yêu cầu trả tiếp phần khác phải trừ quyền đã hoàn và quyền đang dành cho nghĩa vụ chưa rõ, không cấp cùng một phần tiền hai lần.

### 7.6. Sản phẩm bàn giao hoàn chỉnh: trạng thái, tiền và bằng chứng

Bộ quy tắc dưới đây dùng duy nhất dữ kiện MC100 ở mục 7.1–7.5. Ba bước v20 → v21 → v22 là chuỗi chính; nhánh lỗi tại một bước không được cộng thêm vào kết quả thành công của chính bước đó. Mỗi dòng là một tiêu chí Given–When–Then đi kèm bằng chứng để phát triển và kiểm thử nối được từ giỏ đến tiền sau mua.

| Quy tắc | Given — đầu vào kiểm soát | When — sự kiện | Then — kết quả và bằng chứng tối thiểu |
|---|---|---|---|
| PH-01 — Mất điều kiện | v20 có L-A hai chiếc, L-B, L-C; khách vẫn chọn MC100 | Bớt một A thành v21 | Cơ sở 700.000đ, mã tạm không áp dụng, tổng 930.000đ; lưu lựa chọn còn tồn tại và lý do thiếu 200.000đ đúng tập S1; chưa giữ lượt |
| PH-02 — Đủ lại | v21, cùng ý định MC100; đúng A/S1 được thêm lại 09:42, quyền dùng mới còn khả năng | Đánh giá v22 hoàn tất | Cơ sở 1.000.000đ, giảm 100.000đ, tổng 1.130.000đ; phân bổ L-A 60.000đ/L-B 40.000đ/L-C 0đ. Đây là báo giá mới cần xác nhận, không phải lượt cũ được trả lại |
| PH-03 — Lựa chọn hiện hành | Yêu cầu đánh giá v21 còn chạy; v22 đã có kết quả. Trong nhánh gỡ mã độc lập, khách đã chấm dứt lựa chọn MC100 | Kết quả v21 hoặc kết quả của lựa chọn đã gỡ đến muộn | Không ghi đè v22; không làm mã đã gỡ xuất hiện. Truy được cặp phiên bản giỏ/lựa chọn mà phản hồi thuộc về |
| PH-04 — Cam kết và gửi lại | Khách xác nhận v22 với mã yêu cầu đặt hàng R1; cùng tồn và lượt đều giữ được tại 09:50 | Nhận O1, sau đó nhận lại R1/cùng nội dung | Một O1 tổng 1.130.000đ, một quyền mã, một bộ lượng giữ đúng các dòng; R1 lặp trả kết quả O1. R1/khác nội dung bị nhận diện xung đột, không nhận phần tăng |
| PH-05 — Giờ đóng và tiền | O1 đã nhận 09:50, hạn trả riêng 10:05, chưa có khoản thu thành công trước đó | Nhận xác nhận thu thành công 10:02, kể cả thông báo lặp | O1 giữ căn cứ v22 và tiếp tục; một khoản thu 1.130.000đ. Quyền mã chuyển giữ sang dùng một lần, không trừ lượt hai lần vì chương trình đã đóng tạo mới 10:00 |
| PH-06 — Trả lịch sử | O1 đã thu/giao đủ; một A được chấp thuận trả theo chính sách mục 7.1; chưa có hoàn | Tạo RF1, chờ rồi nhận xác nhận thành công lặp | Một nghĩa vụ 270.000đ; trước bằng chứng thành công chưa ghi đã hoàn. Sau thành công lũy kế 270.000đ, phần giữ 860.000đ gồm phí; không phục hồi lượt mã hoặc chạy lại ngưỡng hiện hành |

**Bốn lựa chọn thiết kế và lý do:**

1. **Giữ ý định nhưng tính lại quyền:** Nhớ MC100 giúp khách không phải gõ lại sau một lần giảm lượng; tách khỏi kết quả áp dụng ngăn việc nhớ lựa chọn bị hiểu thành hứa giữ lượt.
2. **Dùng hai trục phiên bản:** Dòng hàng có thể không đổi trong khi khách gỡ hoặc đổi mã. Chỉ kiểm phiên bản giỏ không ngăn phản hồi cũ phục hồi một lựa chọn đã chấm dứt; phải kiểm thêm định danh lựa chọn hiện hành.
3. **Nhận tài nguyên cùng bộ tiền đã xác nhận:** Lượt còn ở xem trước không bảo đảm lượt còn lúc nhận đơn. Quyết định nhận phải bảo vệ cả hàng, mã và tổng; thiếu một phần thì không âm thầm đổi giá để nhận phần còn lại.
4. **Lưu phân bổ sau nhận:** Khoản hoàn A 270.000đ là quyền từ lần mua cũ, không phải giá của giỏ còn giữ. Giữ căn cứ dòng/lượng và trạng thái nghĩa vụ giúp giải thích được cả tiền lẫn việc không cấp lại mã.

**Nhánh ngoại lệ độc lập — điều kiện phục hồi nhưng bằng chứng vùng chưa rõ:** Bắt đầu lại từ v21, khách thêm A lúc 09:59 đồng thời đổi địa chỉ; địa chỉ mới chưa đủ dữ kiện để xác minh Z1. Dù tiền S1 đã trở lại 1.000.000đ, kết quả điều kiện tổng hợp là chưa xác định; lựa chọn MC100 vẫn được nhớ nhưng không được hứa giảm chắc chắn hoặc nhận theo báo giá v20. Nếu bằng chứng hợp lệ chỉ đến đúng 10:00 và chưa có quyền đơn nào được nhận, cửa sổ tạo mới đã đóng; không lùi thời điểm quyết định về 09:59. Trả lý do thời gian hiện hành, phân biệt với ngưỡng đã đạt và cho khách chọn phương án mới cần xác nhận. Ngoại lệ này không sửa quyền O1 của chuỗi chính.

## 8. Giữ được điều kiện qua cuộc đua, gửi lại và hết hạn

### 8.1. Hai khách tranh hàng hoặc lượt cuối

Ca độc lập: hai khách đều chọn một A giá 300.000đ và hai B giá 400.000đ/chiếc, đều đủ điều kiện MC100. Mỗi giỏ có 1.100.000đ hàng hưởng mã, tổng xem trước sau mã và phí là 1.030.000đ. Tồn A chỉ còn một chiếc; B đủ. Mã cũng chỉ còn một lượt có thể cam kết.

Kết quả cần bảo vệ:

- Tối đa một lần nhận được giữ chiếc A cuối.
- Không có hai lượt cùng được cam kết từ một lượt còn lại.
- Không để khách thắng tồn nhưng mất mã bị tự thu theo tổng cao hơn chưa xác nhận.
- Nếu chính sách nhận nguyên giỏ, bên không giữ đủ phải không có đơn được chấp nhận; các giữ tạm phục vụ lần thử thất bại phải được kết thúc theo đúng cơ chế, không treo quyền vô hạn.
- Bên thành công có một đơn, một quyền mã, một bộ tiền và một yêu cầu thu tương ứng.

Trường hợp hàng đủ nhưng lượt hết cần lý do về lượt, không phải giả vờ thiếu ngưỡng. Nếu cửa hàng muốn cho khách tiếp tục không mã, phải trả một phương án mới và lấy xác nhận phù hợp trước khi nhận giao dịch thay đổi.

### 8.2. Gửi lại không phải một lần phục hồi mới

Mã yêu cầu đặt hàng R1 gắn với v22 và nội dung xác nhận cụ thể. Sau khi O1 đã được nhận:

- R1 cùng nội dung được gửi lại: trả về kết quả của cùng O1, không tạo đơn, giữ tồn, giữ mã hoặc thu lần nữa.
- R1 nhưng thay lượng hoặc tổng: báo xung đột nội dung; không sử dụng quyền cũ cho ý định mới.
- Yêu cầu mới sau khi O1 đã nhận: phải xác định rõ có phải mua lần khác không; không dùng việc giỏ còn hiển thị để tạo một bản sao ngoài ý định của khách.
- Chưa rõ R1 đã được nhận hay chưa: đối soát theo tham chiếu; không giải phóng quyền rồi tạo giao dịch mới chỉ vì hết thời gian chờ giao diện.

Chống lặp phải gắn với quyết định nghiệp vụ, không chỉ chặn một lần nhấn nút trên màn hình. Khách có thể gửi lại từ một cửa sổ khác hoặc kết nối tự thử lại.

### 8.3. Hết hạn quyền của đơn khác với hết giờ tạo quyền mới

Nhánh độc lập O2 đã được nhận nhưng chưa thu, hạn trả 10:05. Nếu quyền của O2 thực sự kết thúc theo chính sách rồi tiền mới đến, cần ghi nhận khoản tiền có thật và xử lý nghĩa vụ trả lại/đối soát phù hợp. Không tự phục hồi O2, không giành lại chiếc A đã cấp cho người khác và không coi khoản tiền muộn là quyền dùng mới ngoài chương trình.

Nếu kết quả thanh toán còn chưa rõ tại mốc hết hạn, quy tắc kết thúc giữ phải xét thông tin có thẩm quyền và trạng thái chưa rõ. Đừng kết luận “không có tiền” từ việc chưa nhận callback. Cần truy được cùng giao dịch, cùng thời hạn và quyết định xử lý, tránh vừa trả quyền cho khách khác vừa coi O2 có thể tiếp tục giao nguyên trạng.

### 8.4. Điều chỉnh giỏ không tự gia hạn quyền

Nếu cửa hàng có cơ chế giữ mã từ trước nhận đơn, phải đặc tả bổ sung thời hạn tuyệt đối, điều kiện chuyển giữ sang giỏ mới, cách giải phóng phần cũ và giới hạn gia hạn. Một thao tác tăng rồi giảm lượng không được giữ lượt hiếm mãi mãi trừ khi chương trình thật sự cho phép. Bài mẫu không giữ lượt ở xem trước để tránh trộn cơ chế đó vào phép tính chính.

## 9. Hợp đồng xử lý thay đổi và thông báo

### 9.1. Bảng quyết định rút gọn

| Mã | Tình huống | Quyết định mã và tiền | Tác động quyền/giao dịch |
|---|---|---|---|
| D01 | Không còn lựa chọn mã | Không dùng mã, tính các thành phần khác | Không tự khôi phục mã đã gỡ |
| D02 | Đã chọn mã, giỏ đang cập nhật | Chờ bản tính mới; kết quả cũ không dùng để chốt | Chưa tạo đơn/thu mới |
| D03 | Cơ sở đủ dữ kiện nhưng dưới ngưỡng | Tạm không áp dụng, giảm 0 trong báo giá xác định | Có thể giữ lựa chọn, không giữ quyền mới |
| D04 | Thêm hàng đủ ngưỡng, mã còn cho dùng mới | Tính lại lợi ích và phân bổ theo giỏ mới | Chỉ báo giá trước quyết định giữ |
| D05 | Thêm đủ hàng nhưng mã hết giờ | Không dùng mới, nêu lý do thời gian | Không sống lại bằng kết quả cũ |
| D06 | Thêm đủ nhưng không còn lượt | Không hứa giảm chắc chắn/không nhận theo tổng mã nếu không giữ được | Phương án không mã cần xác nhận mới |
| D07 | Đổi biến thể/nhà bán | Xét lại đúng tập góp và tập hưởng | Không kế thừa quyền từ lựa chọn cũ |
| D08 | Thiếu vùng hoặc bằng chứng khách | Chưa xác định, không coi thiếu là đạt | Không chấp nhận dựa trên khoản giảm chưa chắc |
| D09 | Phản hồi thuộc phiên bản cũ | Không áp phản hồi đó | Không ghi đè ý định/trạng thái hiện hành |
| D10 | Yêu cầu nhận đơn cùng mã yêu cầu và cùng nội dung bị gửi lại | Trả kết quả gắn với yêu cầu gốc | Không giữ/thu/nhận thêm |
| D11 | O1 đã nhận; giỏ hiện tại thay đổi | Tiền O1 giữ căn cứ lịch sử | Giỏ mới không sửa đơn cũ |
| D12 | Một phần O1 được chấp thuận trả | Tính hoàn từ dòng/lượng gốc và phân bổ đã nhận | Theo dõi một nghĩa vụ, không tự hoàn lượt mã |

### 9.2. Thông báo cần đủ để hành động nhưng không lộ dữ liệu thừa

Thông báo về ngưỡng nên cho biết cơ sở hiện tại, ngưỡng còn thiếu và phạm vi hàng có thể góp. Thông báo về hàng bị loại nên chỉ rõ các dòng liên quan, không nói toàn bộ giỏ bị cấm mua nếu vẫn có thể mua không mã hoặc mua phần hợp lệ.

Khi thiếu xác minh, nói “Chưa xác minh được điều kiện thành viên cho lần mua này” thay vì “Bạn không phải thành viên”. Khi mã không còn lượt, không tiết lộ danh tính hay giao dịch người đã lấy lượt. Khi thay đổi tổng, phân biệt số giảm bị mất với phần phí hoặc giá nền đổi đồng thời.

Nếu có nhiều lý do, chọn thứ tự ổn định dựa trên hợp đồng. Chẳng hạn mã đã hết hạn không nên chỉ báo thiếu 200.000đ khiến khách thêm hàng mà vẫn không dùng được. Tuy nhiên, thứ tự thông báo không thay thế kiểm tra tất cả điều kiện bắt buộc ở điểm nhận đơn.

### 9.3. Bằng chứng phục vụ vận hành

Nhóm hỗ trợ phải trả lời được: “Tại sao mã mất lúc 09:41 nhưng áp lại lúc 09:42?”, “Khách có gỡ mã không?”, “Tổng 1.130.000đ nào được xác nhận?”, “Lượt này được giữ bởi đơn nào?”, “Khoản hoàn 270.000đ đang ở trạng thái gì?”.

Lưu định danh và dấu vết cần thiết, không sao chép dư thông tin cá nhân hoặc chi tiết phương tiện trả tiền vào log giải thích mã. Phiên bản luật, kết quả điều kiện và tham chiếu giao dịch thường có ích hơn ảnh chụp một banner chung.

## 10. Bộ tiêu chí nghiệm thu có thể quan sát

1. **Mất ngưỡng đúng cơ sở:** Cho v20 như ca mẫu, khi bớt một A thành v21, cơ sở thành 700.000đ, giảm mã bằng 0 và tổng 930.000đ; không lấy tổng cả giỏ để tiếp tục giảm.
2. **Phục hồi trước giờ đóng:** Cho lựa chọn MC100 còn lưu ở v21, khi thêm lại đúng A lúc 09:42 và mọi điều kiện/tài nguyên còn khả năng, báo giá mới có tổng 1.130.000đ; chưa tạo đơn hoặc giữ lượt chỉ vì xem trước.
3. **Hàng ngoài phạm vi không bù ngưỡng:** Cho v21, khi thêm C của S2, phần tăng không được cộng vào cơ sở S1; mã vẫn không đạt ngưỡng.
4. **Bỏ hàng không góp không mất mã:** Cho v20, khi bỏ C, cơ sở vẫn 1.000.000đ, mã giảm 100.000đ, tổng gồm phí là 930.000đ.
5. **Đổi nhà bán phải kiểm lại:** Cho v20, khi đổi B sang S2 cùng giá, cơ sở còn 600.000đ và tổng không mã 1.230.000đ; không nhận theo tổng mới nếu khách chưa xác nhận phù hợp.
6. **Gỡ chủ động không tự chọn lại:** Cho khách gỡ MC100 rồi bớt/thêm A, mã không được xuất hiện lại từ phản hồi cũ hoặc từ chính sách phục hồi tự động.
7. **Mốc kết thúc rõ dấu bằng:** Cho chưa có quyền đơn trước đó, khi giỏ đạt lại lúc đúng 10:00, không tạo quyền mới theo cửa sổ [09:00, 10:00).
8. **Đủ ngưỡng khác còn lượt:** Cho giỏ đạt lại trước giờ đóng nhưng lượt bị giữ hết, hệ thống không nhận theo tổng có mã nếu không giữ được quyền; lý do không bị gán nhầm là thiếu tiền.
9. **Thiếu dữ kiện không là thất bại chắc chắn:** Cho địa chỉ chưa phân vùng được, kết quả là chưa xác định; không khẳng định đủ quyền hoặc tự thu theo một báo giá chưa rõ.
10. **Phản hồi cũ không thắng:** Cho v21 không đủ và v22 đủ được xử lý lệch thứ tự, kết quả v21 đến sau không ghi đè trạng thái và tiền v22.
11. **Định danh lựa chọn được bảo vệ:** Cho khách gỡ mã khi lần kiểm đang chạy, kết quả đủ điều kiện của lựa chọn cũ không làm mã sống lại dù dòng hàng chưa đổi.
12. **Chiếc cuối và lượt cuối không bị hứa hai lần:** Với ca mục 8.1, tối đa một đơn được nhận với A cuối và lượt cuối; bên thất bại không bị thu theo tổng cao hơn chưa xác nhận.
13. **Gửi lại không nhân quyền:** Cho R1 đã nhận O1, khi gửi lại cùng nội dung, vẫn một đơn, một giữ tồn, một giữ/dùng mã và không thêm khoản thu; khác nội dung phải nhận diện xung đột.
14. **Quyền đơn trước giờ đóng có hạn riêng:** Cho O1 nhận 09:50, hạn 10:05, thu thành công 10:02, quyền nhận hợp lệ được tiếp tục theo hợp đồng, không bị hủy chỉ vì chương trình dừng tạo quyền mới 10:00.
15. **Tiền muộn không tự phục hồi:** Cho O2 thực sự đã kết thúc quyền rồi nhận tiền, hệ thống ghi tiền thực và xử lý nghĩa vụ phù hợp; không tự phục hồi đơn, giữ lại hàng hoặc tạo mã mới.
16. **Giỏ mới không sửa đơn cũ:** Cho O1 đã nhận 1.130.000đ, khi khách sửa giỏ dùng cho mua lần sau, giá và phân bổ O1 không bị ghi đè.
17. **Hoàn đúng phần thực trả:** Cho O1 đã thu/giao đủ và một A được chấp thuận trả, nghĩa vụ tiền hàng là 270.000đ; phần còn giữ gồm phí 860.000đ, không thu hồi thêm mã ngoài chính sách mẫu.
18. **Hoàn và phục hồi lượt tách nhau:** Cho khoản hoàn A được xác nhận thành công rồi thông báo lặp, lũy kế chỉ tăng 270.000đ một lần và lượt MC100 không tự được cấp lại; nghĩa vụ chưa rõ tiếp tục giữ quyền tiền chống hoàn lặp.

Bộ chứng cứ cần có giỏ trước/sau, phiên bản đánh giá, lựa chọn mã, thành phần tiền, kết quả giữ quyền và tham chiếu đơn/tiền. Chỉ ảnh chụp tổng cuối không chứng minh được các tiêu chí về lặp, lịch sử hoặc đồng thời.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Dùng tổng cả giỏ làm ngưỡng mặc định | Hàng S2 giúp mã S1 đủ sai | Gắn cơ sở với dòng/lượng và tiền nhiệm cụ thể |
| Mất ngưỡng là xóa luôn mã không thông báo | Khách phải nhập lại, không hiểu vì sao quyền thay đổi | Chọn rõ chính sách giữ/gỡ và thể hiện trạng thái |
| Đủ ngưỡng lại là tự nhận đơn | Cam kết/thu tiền ngoài xác nhận của khách | Tách báo giá phục hồi khỏi chấp nhận giao dịch |
| Mã đã gỡ vẫn được phản hồi cũ áp lại | Ghi đè lựa chọn chủ động, có thể dùng quyền hiếm ngoài ý định | Kiểm phiên bản lựa chọn mã cùng phiên bản giỏ |
| Chỉ kiểm khi lượng đổi | Đổi tài khoản, địa chỉ hoặc thời gian vượt kiểm | Liệt kê mọi đầu vào và điểm đánh giá lại |
| Cùng tổng thì giữ báo giá cũ | Nhà bán hoặc phân bổ đã đổi, hoàn về sau sai | So cả định danh mua, quyền và thành phần |
| Đủ điều kiện được gọi là giữ lượt | Hai khách cùng tin có lượt cuối | Phân biệt xem trước và cam kết tài nguyên |
| Timeout là chưa có đơn | Thử lại tạo đơn/giữ/thu trùng | Tra cùng yêu cầu và nội dung trước quyết định mới |
| Thêm bớt liên tục tự gia hạn mã | Chiếm quyền hiếm vô hạn | Chốt hạn, điều kiện chuyển và giới hạn gia hạn |
| Thiếu vùng được coi là không đủ hoặc đủ mặc định | Mất quyền sai hoặc giảm sai | Dùng trạng thái chưa xác định với hành động cụ thể |
| Trả hàng thì xét lại ngưỡng theo giỏ hiện tại | Thu hồi giảm ngoài chính sách, hoàn sai thực trả | Dùng phân bổ lịch sử và chính sách sau mua |
| Hoàn tiền là đã khôi phục lượt mã | Cấp quyền lặp, khó đối soát ngân sách | Tách sự kiện tiền và sự kiện tài nguyên, chống lặp riêng |

## Bài thực hành

### Bài 1. Lựa chọn mã qua năm lần thay đổi

Cửa hàng giả định dùng mã G90 giảm 90.000đ cho tiền hàng S1 từ 900.000đ; S2 không góp và không hưởng. Không thuế tách riêng, không ưu đãi khác, phí cố định 20.000đ. Mã còn hạn, còn lượt và người mua đúng điều kiện. Giỏ đầu có hai A của S1 giá 300.000đ/chiếc, một B của S1 giá 400.000đ và một C của S2 giá 200.000đ. Xem trước không giữ lượt. Cửa hàng giữ lựa chọn mã khi tạm mất điều kiện, nhưng không tự chọn mã khách đã gỡ.

Các bước nối tiếp: v1 áp G90; v2 bớt một A; v3 thêm một C; v4 thêm lại một A; v5 khách gỡ G90; v6 bớt rồi thêm lại đúng A, kết quả cuối có cùng dòng/lượng như v5.

1. Tính cơ sở ngưỡng, giảm và tổng phải trả của v1–v4.
2. Trình bày trạng thái lựa chọn G90 ở từng bước, gồm v5 và v6.
3. Cho phản hồi v2 đến sau v4 và phản hồi kiểm G90 trước khi gỡ đến sau v5. Nêu kết quả được phép áp dụng.
4. Phân bổ khoản giảm ở v1 tới A/B và tiền của một chiếc A nếu v1 trở thành đơn đã thu.

<details>
<summary>Tự đối chiếu bài 1</summary>

1. v1: cơ sở 1.000.000đ, hàng tổng 1.200.000đ, giảm 90.000đ, trả 1.130.000đ. v2: cơ sở 700.000đ, hàng tổng 900.000đ, không giảm, trả 920.000đ. v3 thêm C: cơ sở vẫn 700.000đ, hàng tổng 1.100.000đ, không giảm, trả 1.120.000đ. v4 thêm A: cơ sở 1.000.000đ, hàng tổng 1.400.000đ, giảm 90.000đ, trả 1.330.000đ.
2. v1 áp xem trước; v2/v3 giữ lựa chọn nhưng tạm không áp dụng; v4 đủ lại và có báo giá mới. v5 đã gỡ chủ động, tổng không mã là 1.420.000đ. v6 kết quả dòng/lượng không đổi so với v5 nên tổng vẫn 1.420.000đ, mã không tự xuất hiện. Một thao tác trung gian có thể có báo giá riêng nhưng không làm ý định cũ quay lại.
3. Không dùng kết quả v2 ghi đè v4. Không dùng phản hồi thuộc lựa chọn đã gỡ để áp mã ở v5. Kiểm cả định danh phiên bản giỏ lẫn lựa chọn, không lấy phản hồi tới sau cùng làm chân lý.
4. A hưởng 54.000đ và B hưởng 36.000đ. Dòng A thực trả 546.000đ cho hai chiếc, một chiếc 273.000đ; B thực trả 364.000đ. C không hưởng. Đây là căn cứ lịch sử nếu v1 được nhận và thu, không phải kết quả tự động của một giỏ mới sau trả.

</details>

### Bài 2. Đủ trở lại nhưng không phải cùng quyền

Mã T100 giảm 100.000đ cho hàng tham gia từ 900.000đ, cửa sổ nhận mới [14:00, 15:00), giờ Việt Nam. Xem trước không giữ lượt. Đơn đã nhận giữ quyền 10 phút tính từ lúc nhận. Các tình huống sau **độc lập**, hàng đều thuộc phạm vi và khách đúng nhóm:

- A: Giỏ từng đủ lúc 14:50, xuống 800.000đ lúc 14:55 rồi lên 1.000.000đ đúng 15:00; chưa nhận đơn.
- B: Giỏ lên lại 1.000.000đ lúc 14:58; lượt cuối đã được đơn khác giữ lúc 14:57.
- C: O-C đã được nhận hợp lệ 14:58, ghi hạn 15:08; thu thành công 15:03.
- D: O-D đã kết thúc quyền chờ trả theo bằng chứng hợp lệ, sau đó mới nhận một khoản tiền thật.

1. Xác định điều kiện ngưỡng, quyền tạo mới và kết quả đúng cho A/B.
2. C có bị hủy chỉ vì chương trình kết thúc 15:00 không? Giải thích điều kiện cần bảo vệ.
3. D có được tự phục hồi và giữ mã lại không? Nêu cách ghi nhận tiền.
4. Nêu hai loại thông báo dễ gây hiểu nhầm cần tránh ở A/B.

<details>
<summary>Tự đối chiếu bài 2</summary>

1. A đủ ngưỡng ở 15:00 nhưng đã ngoài cửa sổ nhận mới nên không phục hồi quyền dùng mới. B đủ ngưỡng và còn trong giờ, nhưng không giữ được lượt cuối; không nhận theo tổng có mã nếu thiếu quyền. Có thể trình phương án không mã, nhưng cần xác nhận mới phù hợp.
2. Không tự hủy C vì giờ đóng tạo quyền mới. C đã được nhận hợp lệ và thu trong hạn riêng 15:08; cần bảo vệ quyền, tổng và phân bổ của O-C. Chuyển giữ sang dùng không trừ lượt lần hai.
3. Không. Ghi khoản thu có thật theo tham chiếu, không xóa dấu tiền và không tự dùng tiền muộn làm quyền đơn mới. Theo dõi nghĩa vụ trả lại/đối soát phù hợp với việc O-D đã kết thúc; không báo đã hoàn khi chưa có xác nhận.
4. Không bảo A “thêm hàng để áp mã” khi giờ đã hết. Không bảo B “chưa đủ giá trị đơn” khi vấn đề là lượt đã được giữ. Cũng không nói cả hai đã lấy lại mã chỉ vì cơ sở tiền đạt 900.000đ.

</details>

### Bài 3. Phân biệt giỏ thay đổi, đơn lịch sử và yêu cầu lặp

Một đơn O3 đã được nhận và thu 930.000đ, gồm hai A giá 300.000đ/chiếc, một B giá 400.000đ; mã giảm cố định 100.000đ phân bổ theo tiền hàng, phí giao 30.000đ. Không thuế tách riêng hoặc ưu đãi khác. Chính sách giả định bảo lưu giảm của phần giữ, phí giao không hoàn trong ca trả một A; trả sau giao không khôi phục lượt mã. O3 đã giao đủ. Khách được chấp thuận trả một A, chưa có khoản hoàn trước đó. Một giỏ mới chỉ có một A và một B sẽ không đủ ngưỡng 900.000đ của mã.

1. Tính thực trả từng dòng O3 và nghĩa vụ hoàn một A; đối chiếu phần còn giữ với tiền thu gốc.
2. So sánh tổng của giỏ mới A một chiếc + B với khoản còn giữ sau trả một A của O3. Vì sao hai số không bắt buộc bằng nhau?
3. Yêu cầu nhận O3 với mã yêu cầu đặt hàng R3 được gửi lại cùng nội dung; sau đó R3 được gửi lại với lượng A tăng lên ba. Nêu kết quả đúng của hai lần.
4. Lệnh hoàn RF3 bị timeout, sau đó thông báo thành công tới hai lần. Nêu trạng thái tiền và lượt mã phải có.

<details>
<summary>Tự đối chiếu bài 3</summary>

1. A hưởng 60.000đ, thực trả 540.000đ cho hai chiếc; B hưởng 40.000đ, thực trả 360.000đ. Một A có quyền hoàn tiền hàng 270.000đ. Phần còn giữ A 270.000 + B 360.000 + phí 30.000 = 660.000đ. Hoàn 270.000 + còn giữ 660.000 = thu gốc 930.000đ.
2. Giỏ mới không mã có hàng 700.000đ và phí 30.000đ, tổng 730.000đ. Phần giữ của O3 là 660.000đ. Chênh 70.000đ đến từ giảm lịch sử còn gắn với A 30.000đ và B 40.000đ; chính sách đã chấp nhận bảo lưu phần đó. Không dùng việc giỏ mới mất ngưỡng để thu hồi ngược quyền lịch sử.
3. Cùng R3/cùng nội dung trả đúng kết quả O3, không tạo đơn/giữ/thu mới. Cùng R3 nhưng lượng khác là xung đột nội dung, không dùng quyền cũ để nhận thêm hàng. Nếu khách muốn mua mới phải có ý định và quy trình xác nhận phù hợp riêng.
4. Timeout để lại kết quả chưa rõ, không phải bằng chứng hoàn thất bại chắc chắn. Theo dõi cùng nghĩa vụ/tham chiếu, giữ quyền tiền đang xử lý để không cấp lại cho yêu cầu khác. Khi nhận thành công chỉ ghi 270.000đ một lần; thông báo lặp không tăng lũy kế. Lượt mã không được tự cấp lại theo chính sách ca này.

</details>

### Bài 4. Thiết kế phục hồi khi phạm vi hưởng và lựa chọn mã cùng thay đổi

Ca độc lập, tiền đồng Việt Nam. Không thuế tách riêng hoặc ưu đãi tiền nhiệm; phí giao cố định 20.000đ, không góp ngưỡng và không được giảm. Giỏ gốc X1 có hai A của S1 giá 250.000đ/chiếc, một B của S1 giá 300.000đ và một C của S2 giá 200.000đ. Mã P80 còn hạn, khách đủ quyền, còn lượt: hàng S1 góp ngưỡng từ 800.000đ, nhưng **chỉ dòng B của S1 hưởng giảm cố định 80.000đ**. Mã Q5 là lựa chọn khác còn hạn, giảm 5% mọi tiền hàng, không có ngưỡng; không được kết hợp P80. Xem trước không giữ tài nguyên. Khách chọn mã nào thì dùng lựa chọn đó, không tự thay bằng phương án có tổng thấp hơn.

Chuỗi trước nhận: X1 đang chọn P80; X2 bớt một A/S1; X3 thêm một A cùng mẫu từ S2; X4 đổi đúng chào bán A/S2 vừa thêm sang A/S1 cùng giá. P80 luôn được nhớ trong chuỗi X1–X4. Sau khi bắt đầu đánh giá P80 cho X4, khách chủ động đổi sang Q5; kết quả đánh giá P80 đến sau kết quả Q5. Trong nhánh sau mua **độc lập**, X1 đã được nhận/thu/giao đủ bằng P80; chính sách bảo lưu ưu đãi phần giữ, không hoàn phí giao và không khôi phục lượt khi trả sau giao. B được chấp thuận trả toàn bộ, chưa có nghĩa vụ hoàn khác.

1. Lập cơ sở ngưỡng P80, mức giảm, tổng trả và trạng thái mã cho X1–X4. Vì sao X3 không phục hồi mã dù tổng hàng đã trở lại như X1?
2. Tính báo giá Q5 cho X4 và xác định cách xử lý phản hồi P80 đến muộn. Nêu ít nhất bốn dữ kiện cần đối chiếu trước khi dùng một kết quả để chốt.
3. Ở nhánh X1 đã mua bằng P80, tính thực trả từng dòng, nghĩa vụ hoàn B và phần tiền còn giữ. So sánh với một giỏ mới chỉ còn A hai chiếc + C, vẫn chọn P80; các tài nguyên khác còn đủ.
4. Viết ba tiêu chí Given–When–Then cho: gỡ/đổi mã khi yêu cầu đang chạy; mất lượt tại điểm nhận dù xem trước đạt; thông báo hoàn thành công bị gửi lại. Mỗi tiêu chí phải chỉ rõ tác động không được phát sinh.

<details>
<summary>Tự đối chiếu bài 4</summary>

1. X1: cơ sở S1 800.000đ; hàng 1.000.000đ, giảm 80.000đ vào B, trả 940.000đ; P80 áp xem trước. X2: cơ sở 550.000đ, hàng 750.000đ, giảm 0đ, trả 770.000đ; nhớ P80 nhưng tạm không áp dụng. X3: cơ sở vẫn 550.000đ dù hàng lại 1.000.000đ, giảm 0đ, trả 1.020.000đ; A/S2 không góp ngưỡng S1. X4: đổi đúng offer về S1 đưa cơ sở về 800.000đ, hàng 1.000.000đ, giảm 80.000đ, báo giá 940.000đ; chưa nhận đơn hay giữ lượt chỉ vì phục hồi điều kiện.
2. Q5 giảm 50.000đ trên 1.000.000đ tiền hàng; tổng 970.000đ gồm phí. Giữ Q5 dù P80 có tổng thấp hơn vì khách đã chủ động thay lựa chọn. Không áp phản hồi P80 cũ. Cần đối chiếu ID/phiên bản giỏ, định danh lựa chọn mã hiện hành, offer/lượng của các dòng, phiên bản luật và ngữ cảnh/bằng chứng khách–vùng–thời gian; bộ tổng được xác nhận phải thuộc đúng bản đó. Kết quả tài nguyên vẫn được kiểm tại điểm nhận, không suy từ báo giá.
3. X1 lịch sử: A thực trả 500.000đ, B 220.000đ, C 200.000đ; phí 20.000đ, đã thu 940.000đ. Nghĩa vụ hoàn B 220.000đ, phần giữ 720.000đ gồm phí; 220.000 + 720.000 = 940.000đ. Giỏ mới A hai chiếc + C có cơ sở S1 500.000đ, hàng 700.000đ, không đủ ngưỡng và cũng không còn B hưởng; không giảm, tổng 720.000đ. Hai số phần giữ và giỏ mới trùng nhau trong dữ kiện này nhưng căn cứ khác nhau: số thứ nhất là tiền lịch sử sau nghĩa vụ hoàn, số thứ hai là báo giá hiện hành chưa tạo đơn. Không dùng việc chúng trùng để bỏ dấu vết dòng hoặc tự cấp lại lượt P80.
4. **Đổi mã:** Given X4 đang kiểm P80 rồi khách chọn Q5, When P80 đến muộn, Then chỉ Q5 hiện hành có thể được áp theo đúng phiên bản; không tự chọn P80 hoặc giữ quyền P80. **Mất lượt:** Given báo giá P80 đạt và khách xác nhận 940.000đ nhưng lượt cuối đã được giao dịch khác giữ, When nhận đơn, Then không nhận theo giảm không có quyền và không tự thu 1.020.000đ; phương án không mã cần xác nhận mới, giữ tạm của lần thử thất bại phải kết thúc đúng một lần. **Hoàn lặp:** Given RF-B cho nghĩa vụ B 220.000đ đang xử lý, When nhận thành công rồi cùng thông báo đến lần hai, Then chỉ ghi đã hoàn 220.000đ một lần; không tăng quyền hoàn hoặc tự khôi phục lượt mã.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao lưu MC100 trong giỏ không đủ để kết luận khách đang có một lượt được giữ?
2. Trong một giỏ chưa được nhận, ngưỡng đã đủ lại nhưng địa chỉ chưa xác minh được. Nên dùng kết quả “không đạt” hay “chưa xác định”, và kết quả đó ngăn điều gì?
3. Vì sao kiểm phiên bản giỏ thôi chưa chặn được mã đã gỡ tự xuất hiện trở lại?
4. Một lần thay nhà bán giữ nguyên tên hàng và tổng cuối. Những phần nào của quyết định mã vẫn phải kiểm lại?
5. Vì sao giờ kết thúc nhận quyền mới không tự hủy một đơn đã được nhận hợp lệ và còn trong hạn riêng?
6. Hoàn tiền một dòng sau giao có phải là phục hồi điều kiện của giỏ hoặc khôi phục lượt mã không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Lưu mã là lưu ý định, còn giữ lượt là một tác động tài nguyên có định danh, hạn và quyết định thành công. Trong hợp đồng bài này xem trước không giữ, nên nhiều giỏ cùng hiển thị mã không được coi đều đã có quyền chắc chắn.
2. Dùng “chưa xác định” khi không có đủ bằng chứng vùng; ngưỡng tiền đạt không bù được điều kiện vùng còn thiếu. Không nhận theo một tổng có giảm chưa được xác minh hoặc tự kết luận khách không thuộc vùng để thu thêm.
3. Gỡ hoặc đổi mã có thể không sửa dòng hàng, nên phiên bản nội dung giỏ vẫn như trước. Phải kiểm thêm lựa chọn mã hiện hành để phản hồi thuộc ý định cũ không được ghi đè thao tác mới của khách.
4. Kiểm định danh offer/SKU, phạm vi S1/S2, tập góp ngưỡng, tập hưởng, phân bổ, quyền kết hợp và bộ tiền được xác nhận. Cùng tổng không chứng minh cùng quyền hoặc cùng căn cứ hoàn; thay lựa chọn mua vẫn cần xác nhận phù hợp.
5. Đây là hai hợp đồng thời gian khác nhau: cửa sổ chương trình giới hạn quyền mới, còn đơn đã nhận có quyền cùng hạn thanh toán riêng. Chỉ tiếp tục khi quyền cũ hợp lệ và các điều kiện của nó được đáp ứng, không dùng nó để tạo đơn mới ngoài giờ.
6. Không. Hoàn dòng dùng lượng, phân bổ thực trả và chính sách đã nhận; giỏ mới đánh giá điều kiện hiện hành riêng. Khôi phục lượt là sự kiện tài nguyên khác theo chính sách, không tự suy từ hoàn tiền hoặc từ việc một giỏ mới đủ ngưỡng.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt được ý định chọn mã, trạng thái điều kiện, tài nguyên giữ/dùng và trạng thái đơn/tiền trong dữ liệu cùng thông báo.
- [ ] Hồ sơ mã nêu tập góp ngưỡng, tập hưởng, cơ sở tiền, thời gian, kết hợp và chính sách giữ/gỡ lựa chọn.
- [ ] Danh mục thay đổi gồm lượng, SKU/offer, nhà bán, khách, kênh, địa chỉ, phương thức trả và biến động ngoài thao tác khách.
- [ ] Ca bớt/thêm đúng hàng và thêm hàng bị loại chứng minh tiền cả giỏ không được dùng thay cơ sở được chọn.
- [ ] Gỡ hoặc đổi mã khi đang đánh giá không bị phản hồi cũ phục hồi; kiểm cùng lúc phiên bản giỏ và lựa chọn.
- [ ] Trạng thái chưa xác định không bị trình bày như đủ quyền hoặc thất bại chắc chắn; có dữ kiện và hành động tiếp theo cụ thể.
- [ ] Phục hồi điều kiện chỉ tạo báo giá mới; tổng, offer, phân bổ hoặc quyền thay đổi được xác nhận trước điểm nhận.
- [ ] Ca đúng mốc đóng và ca có hạn riêng của đơn cho kết quả khác nhau đúng hợp đồng, không tự gia hạn bằng thêm/bớt hàng.
- [ ] Tranh hàng/lượt cuối không tạo cam kết vượt tài nguyên hoặc tự thu tổng cao hơn; giữ tạm của lần thử thất bại không treo vô hạn.
- [ ] Gửi lại cùng yêu cầu/cùng nội dung không nhận, giữ hoặc thu trùng; cùng mã yêu cầu/khác nội dung được xử lý xung đột.
- [ ] Đơn đã nhận giữ được phân bổ lịch sử khi giỏ hiện tại đổi; hoàn từng phần đối chiếu lượng, thực trả, phần giữ và phí theo chính sách.
- [ ] Nghĩa vụ hoàn chưa rõ giữ đúng quyền tiền, thành công lặp chỉ ghi một lần; khôi phục lượt có chính sách và dấu vết tách khỏi tiền hoàn.

## 11. Kết luận và gói bàn giao

Thay đổi giỏ làm mã mất hoặc áp lại là một chuỗi quyết định có phiên bản, không phải bật tắt một nhãn giảm giá. Muốn mô tả đúng, phải giữ riêng ý định của khách, điều kiện của luật, khả năng cam kết tài nguyên và tiền đã được nhận.

Gói bàn giao nên gồm hợp đồng mã; danh mục thay đổi và phụ thuộc; mô hình trạng thái lựa chọn; bộ tiền trước/sau theo dòng; quy tắc bỏ phản hồi cũ; điểm xác nhận và nhận đơn; chính sách hết hạn, giữ/dùng/khôi phục; cùng bộ ca ngưỡng, tranh quyền, gửi lại và hoàn từng phần. Nhóm triển khai phải tái hiện được cả lúc mã mất, lúc điều kiện quay lại nhưng quyền không còn, và lúc giỏ mới không được phép sửa lịch sử của một đơn đã mua.

## Tài liệu tham khảo

Các nguồn dưới đây giúp đối chiếu khái niệm và hành vi của nền tảng cụ thể; chính sách nhớ lựa chọn, cửa sổ MC100, điểm giữ quyền và bảo lưu ưu đãi trong bài là hợp đồng giả định, không suy thành mặc định Shopify.

1. [Shopify Help Center — Amount off discounts](https://help.shopify.com/en/manual/discounts/discount-types/percentage-fixed-amount). Tra cứu điều kiện tiền tối thiểu, phạm vi sản phẩm và khách được dùng để rà cơ sở ngưỡng sau thay đổi giỏ.
2. [Shopify Help Center — Discount codes](https://help.shopify.com/en/manual/discounts/discount-methods/discount-codes). Đối chiếu cấu hình thời gian và điều kiện sử dụng; không lấy việc nhớ chuỗi mã làm bằng chứng giữ lượt.
3. [Shopify Help Center — Combining discounts](https://help.shopify.com/en/manual/discounts/discount-combinations). Tra cứu quyền kết hợp và trường hợp nhiều ưu đãi để kiểm lại kế hoạch khi khách đổi mã hoặc dòng hàng.
4. [Shopify Developer — Cart API reference](https://shopify.dev/docs/api/ajax/reference/cart). Tra cấu trúc giỏ, cập nhật dòng và mã giảm để xác định bằng chứng tiền trước/sau; tham khảo kỹ thuật này không thay thế hợp đồng phiên bản và điểm cam kết của bài.
