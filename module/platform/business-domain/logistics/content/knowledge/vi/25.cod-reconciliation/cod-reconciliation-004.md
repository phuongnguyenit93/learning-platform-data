# Bàn giao tiền giữa nhân viên giao, thu ngân và đơn vị nộp tiền

> **Trọng tâm bài học:** Nối phần hàng đã giao, khoản COD thực thu và từng lần chuyển trách nhiệm giữa nhân viên giao, thu ngân và người nộp tiền; “giao thành công” chưa có nghĩa là tiền đã về quỹ. **Nguyên tắc cốt lõi:** Chỉ xác nhận số tiền thực được chấp nhận theo bằng chứng phù hợp, tách nhận túi khỏi kiểm đếm và tách chứng từ nộp khỏi xác nhận ghi có; bảng kê có chữ ký không tự chứng minh tài khoản đã nhận tiền.

## Mục tiêu học tập

- Phân biệt khoản thu, bảng kê bàn giao, túi tiền và lô nộp để không cộng trùng hoặc bỏ sót nguồn COD.
- Tính số phải bàn giao, số thực nhận và chênh lệch còn mở theo đúng phương thức thu và phần hàng thực giao.
- Thiết kế điểm chuyển trách nhiệm có bằng chứng giữa nhân viên giao, thu ngân và người hoặc đơn vị nộp tiền được ủy quyền.
- Kiểm chứng quy tắc nhận tiền khi lệch, nhận túi chờ kiểm đếm và khớp tiền ghi có mà không tất toán nhầm ngoại lệ.
- Viết tiêu chí nghiệm thu cho giao một phần, quét trùng, sự kiện đến sai thứ tự và bàn giao khi mất kết nối.

Bài học tập trung vào dòng tiền mặt COD của hàng hóa thông thường, từ nhân viên giao hàng sang thu ngân, từ thu ngân sang người hoặc đơn vị được ủy quyền nộp tiền, rồi đến bước xác nhận nộp. Các quy tắc và số liệu dưới đây là mô hình nghiệp vụ minh họa, không phải quy định bắt buộc cho mọi doanh nghiệp. Việc phân công trách nhiệm, hạn nộp, mức phê duyệt và xử lý chênh lệch phải được xác nhận bằng quy trình, hợp đồng và thẩm quyền thực tế.

## 1. Đích đến của một lần bàn giao tiền

Một lần bàn giao tốt phải trả lời được:

- Khoản tiền xuất phát từ lần thu COD nào, ứng với hàng thực tế đã giao nào?
- Bên giao khai bao nhiêu, bên nhận thực kiểm và chấp nhận bao nhiêu?
- Đó là nhận túi tiền còn niêm phong hay đã kiểm đếm và nhận số tiền bên trong?
- Từ sự kiện nào, ai chịu trách nhiệm giữ tiền, ai còn khoản phải giải trình?
- Bằng chứng nào cho phép chuyển từ “đã nhận tiền” sang “đã nộp” và “đã xác nhận ghi có”?
- Nếu thiếu, thừa, quét trùng hoặc đồng bộ muộn, phần nào được tiếp tục và phần nào phải giữ mở?

Không nên gộp mọi câu trả lời vào một ô “đã đối soát”. Một vận đơn có thể đã hoàn tất giao hàng, khoản thu đã được xác minh, tiền đang trên đường nộp và nghĩa vụ trả COD cho chủ hàng vẫn chưa hoàn thành.

## 2. Nhận diện đúng đối tượng trước khi cộng tiền

### 2.1. Không dùng một mã thay cho cả chuỗi nghiệp vụ

| Đối tượng | Ý nghĩa trong bàn giao COD | Điều không được suy diễn |
|---|---|---|
| Đơn hàng | Yêu cầu mua bán hoặc yêu cầu phục vụ của chủ hàng | Một đơn luôn chỉ có một lần thu tiền |
| Kiện hàng | Đơn vị hàng hóa được xử lý, quét mã và bàn giao vật lý | Một kiện luôn tương ứng toàn bộ COD của đơn |
| Vận đơn | Hồ sơ vận chuyển có điều kiện giao và yêu cầu thu hộ | Trạng thái vận đơn tự chứng minh đã thu tiền |
| Lần giao | Một lần thực hiện giao nhận cụ thể, có thể thất bại hoặc giao một phần | Quét lại trong cùng lần giao là một lần thu mới |
| Phiếu thu COD | Một sự kiện thu tiền thực tế, có số tiền, phương thức và bằng chứng | Mỗi dòng nhật ký quét mã đều tạo một phiếu thu |
| Bảng kê bàn giao | Tập khoản thu được đưa vào một lần chuyển trách nhiệm giữ tiền | Tổng kê khai chính là tiền thực đếm |
| Túi hoặc gói tiền | Vật chứa tiền, có thể được niêm phong và theo dõi riêng | Nhận túi nguyên niêm phong bằng với xác nhận đủ tiền |
| Lô nộp tiền | Một lần hoặc một nhóm tiền được đưa đi nộp theo quy trình | Nộp một lô là đã tất toán mọi khoản thu của tuyến |
| Giao dịch ghi có | Bằng chứng từ nơi nhận tiền về khoản tiền đã vào tài khoản | Ảnh phiếu nộp thay thế mọi xác nhận của bên nhận tiền |

Ví dụ: đơn hàng có hai kiện, nhưng khách chỉ nhận một kiện theo điều kiện giao một phần đã được chủ hàng chấp thuận. Nếu số COD được duyệt cho phần giao là 600.000 đồng, bảng kê tiền mặt chỉ lấy khoản thực thu 600.000 đồng có bằng chứng. Không lấy toàn bộ COD 1.200.000 đồng của vận đơn, cũng không mặc định chia đôi COD vì có hai kiện.

### 2.2. Liên kết nhiều chiều cần giữ lại

Một khoản thu có thể liên quan đến nhiều kiện được giao trong cùng lần giao. Một bảng kê có nhiều khoản thu. Một lô nộp có thể gộp nhiều bảng kê đã nhận, và một bảng kê có thể được phân bổ qua nhiều lô nộp nếu quy trình cho phép.

Vì vậy, quan hệ giữa các đối tượng phải lưu cả **mã liên kết và số tiền phân bổ**, không chỉ danh sách mã. Với từng nguồn, tổng phân bổ có hiệu lực không được vượt số tiền đã được chấp nhận của nguồn; mỗi phân bổ mới không vượt phần còn khả dụng sau các phân bổ trước. Nếu không cho phép chia một khoản thu qua nhiều bàn giao, hệ thống phải chặn việc chia, thay vì ngầm coi dữ liệu bị thiếu là hợp lệ.

## 3. Các vai trò và điểm chuyển trách nhiệm

| Vai trò | Trách nhiệm chính | Bằng chứng tạo ra hoặc xác nhận |
|---|---|---|
| Nhân viên giao, người thu hộ | Ghi đúng lần thu, giữ tiền và bàn giao theo ca hoặc hạn quy định | Phiếu thu, liên kết bằng chứng giao hàng, bảng kê khai, xác nhận giao tiền |
| Thu ngân | Tiếp nhận, kiểm đếm, phân loại khoản thu và ghi nhận chênh lệch | Bảng kiểm đếm, biên bản nhận, kết quả đối chiếu, phiếu chuyển tiền đi nộp |
| Người hoặc đơn vị nộp tiền | Nhận đúng tiền hoặc túi tiền theo ủy quyền và nộp đúng nơi được chỉ định | Xác nhận nhận, mã túi/niêm phong, chứng từ nộp và trạng thái thực hiện |
| Bộ phận đối soát | Nối bằng chứng giao hàng, khoản thu, các lần bàn giao và giao dịch nhận tiền | Kết quả khớp, danh sách chưa khớp, hồ sơ điều tra chênh lệch |
| Người có thẩm quyền xử lý ngoại lệ | Duyệt điều chỉnh hoặc phương án xử lý theo phạm vi được giao | Quyết định có lý do, căn cứ, người duyệt và thời điểm hiệu lực |

“Đơn vị nộp tiền” có thể là bộ phận nội bộ hoặc đối tác được ủy quyền. Cần xác định rõ họ nhận tiền để vận chuyển, kiểm đếm hộ hay nhận tiền với giá trị đã được xác nhận. Không suy ra trách nhiệm từ tên chức danh.

### Hai kiểu nhận không được dùng chung một ý nghĩa

**Nhận sau kiểm đếm:** hai bên thống nhất số thực nhận. Sự kiện chấp nhận làm tăng số tiền bên nhận phải giữ hoặc giải trình và giảm phần tương ứng đã bàn giao của bên giao. Nếu có thiếu tiền so với bảng kê, phần thiếu được mở hồ sơ riêng.

**Nhận nguyên túi, chờ kiểm đếm:** bên nhận đã giữ vật chứa, nhưng số tiền trong túi chưa được xác nhận. Cần ghi sự kiện nhận túi riêng, người đang giữ túi, tình trạng niêm phong và thời hạn kiểm đếm. Không ghi “đã nhận đủ tiền” chỉ vì quét được mã túi. Trách nhiệm đối với chênh lệch phát hiện sau mở túi phải theo thỏa thuận đã xác định trước, có chuỗi bằng chứng niêm phong và người chứng kiến cần thiết.

Một điểm vận hành nhỏ có thể có người kiêm nhiệm. Khi đó vẫn phải thể hiện từng vai trò, hành động và bước kiểm tra độc lập bù đắp; không cho một tài khoản tự xác nhận cả giao, nhận và xóa chênh lệch mà không có kiểm soát phù hợp.

## 4. Ba con số phải tách biệt

### 4.1. Số phải nộp theo hồ sơ

Đây là số tiền người thu phải bàn giao theo những khoản thu tiền mặt hợp lệ thuộc phạm vi đang xét. Nguồn của con số này là phiếu thu và điều chỉnh được duyệt, không phải số kiện đã quét hoặc tổng COD của mọi vận đơn trên tuyến.

Ở một thời điểm, có thể biểu diễn khoản chưa tất toán trách nhiệm như sau:

```text
Phải bàn giao còn mở
= Số còn mở đầu kỳ
+ Khoản thu tiền mặt đã xác minh
+ Khoản tăng trách nhiệm được duyệt
- Tiền đã được bên nhận chấp nhận
- Khoản chi/hoàn làm giảm trách nhiệm đã được duyệt và có bằng chứng
```

Công thức trên là góc nhìn trách nhiệm và đối soát. Nếu thiếu tiền, số còn mở không phải bằng chứng người giao đang giữ từng ấy tiền mặt. Nó có thể là chênh lệch chưa tìm được nguyên nhân. Với tiền thừa chưa rõ nguồn, phải theo dõi một khoản riêng, không để công thức tự tạo “khoản nợ âm” rồi bù sang người hoặc tuyến khác.

### 4.2. Số kê khai và số thực kiểm

- **Số kê khai:** bên giao khai đưa vào lần bàn giao.
- **Số thực kiểm:** số đếm được, kèm bảng mệnh giá nếu áp dụng.
- **Số chấp nhận:** số mà bên nhận chính thức nhận trách nhiệm sau khi các bên xác nhận theo quy trình.

Có thể có hai loại chênh lệch cùng lúc:

```text
Chênh lệch kê khai = Số kê khai - Số phải nộp trong phạm vi bảng kê
Chênh lệch kiểm đếm = Số thực kiểm được chấp nhận - Số kê khai
```

Kê khai thấp hơn số phải nộp không làm nghĩa vụ còn lại biến mất. Thực kiểm bằng kê khai cũng chưa đủ để kết luận bảng kê đã bao phủ mọi khoản thu của ca.

### 4.3. Số đã xác nhận nộp vào nơi nhận

Đây là số tiền đã khớp với xác nhận hợp lệ của nơi nhận tiền theo kênh nộp đã chọn. Với tài khoản ngân hàng, cần đối chiếu đúng tài khoản, số tiền, tham chiếu và trạng thái giao dịch. Phiếu nộp hoặc ảnh chụp là bằng chứng đầu vào, chưa tự động thay cho xác nhận ghi có khi quy trình yêu cầu đối chiếu tài khoản.

Phí vận chuyển, phí thu hộ, tiền tạm ứng hoặc khoản nhân viên đề nghị hoàn không được tự trừ khỏi tiền COD. Nếu doanh nghiệp cho phép cấn trừ một loại phí, phải có quy tắc, chứng từ và thẩm quyền riêng; vẫn giữ được số tiền thu hộ gốc, khoản phí và số ròng. Ví dụ trong bài không có cấn trừ phí.

## 5. Nhân viên giao bàn giao cho thu ngân

### Bước 1: Chốt phạm vi bảng kê

Phạm vi có thể là một nhân viên, một ca, một điểm vận hành và một loại tiền. Cần lưu mốc chốt, danh sách khoản thu được đưa vào và các khoản còn chờ xác minh. Chốt bảng kê không có nghĩa là cấm tiếp nhận sự kiện đến muộn; nó tạo một phiên bản có thể đối chiếu, không âm thầm thay số đã ký.

Bảng kê lấy các khoản thu tiền mặt chưa phân bổ hết vào bàn giao được chấp nhận. Khoản chuyển khoản đã xác nhận theo kênh được phép được đối chiếu trên luồng riêng, không nằm trong tiền mặt phải đếm. Khoản chuyển khoản chưa xác minh phải hiện là chưa xác minh, không tự chuyển thành đã thu hoặc tiền mặt.

### Bước 2: Đối chiếu với bằng chứng giao nhận

Thu ngân hoặc bộ phận đối soát cần nhận ra các trường hợp:

- Có trạng thái giao thành công nhưng không có khoản thu, dù vận đơn yêu cầu COD.
- Có khoản thu nhưng không liên kết được lần giao, bằng chứng giao hàng hoặc lý do thu hợp lệ.
- Giao một phần nhưng thu toàn bộ COD hoặc thu thấp hơn mức phần giao được duyệt.
- Có nhiều bản ghi nhận cùng một khoản thu do quét trùng hoặc đồng bộ lại.
- Khoản thu phát sinh trước mốc chốt nhưng thiết bị chưa đồng bộ.

Không sửa trạng thái giao hàng chỉ để khớp số tiền, cũng không tự điền phiếu thu từ trạng thái giao thành công. Các trường hợp chưa rõ phải có hàng chờ xác minh và người xử lý.

### Bước 3: Kê khai và kiểm đếm

Bên giao chọn các khoản thu, khai tổng tiền và bàn giao theo phương thức đã thống nhất. Khi có kiểm đếm, bên nhận ghi bảng mệnh giá, tổng thực kiểm và tình trạng bất thường. Hai bên cần có cơ hội xác nhận số tiền thực tế trước khi kết thúc lần bàn giao.

Mã túi và niêm phong dùng để nối chuỗi giữ vật chứa. Chúng không thay cho số tiền, phương thức nhận hoặc chữ ký/xác nhận của người có quyền nhận.

### Bước 4: Chấp nhận tiền, tách ngoại lệ

Có thể thiết kế hai phương án hợp lệ, nhưng phải chọn rõ trong quy trình:

1. Chỉ chấp nhận khi khớp hoàn toàn; trường hợp lệch giữ trạng thái chờ giải quyết và thể hiện đúng người đang giữ tiền thực tế.
2. Cho chấp nhận phần thực nhận và mở chênh lệch riêng; phần đã nhận được chuyển trách nhiệm, phần chưa giải quyết không được tất toán.

Bài này dùng phương án thứ hai. Thu ngân nhận 2.150.000 đồng từ bảng kê phải nộp 2.200.000 đồng thì nhận đúng 2.150.000 đồng, không ký nhận đủ 2.200.000 đồng. Chênh lệch 50.000 đồng được giữ mở để điều tra. Việc mở chênh lệch không tự kết luận người nào có lỗi và không tự tạo quyết định khấu trừ thu nhập.

### Bước 5: Trả bằng chứng và khóa phiên bản đã nhận

Sau khi chấp nhận, cả bên giao và bên nhận phải tra được biên bản cùng một phiên bản: số kê khai, số được nhận, các khoản phân bổ, người xác nhận và hồ sơ chênh lệch nếu có. Những thay đổi sau đó phải đi bằng chứng từ bổ sung hoặc điều chỉnh có tham chiếu, không ghi đè số đã ký.

## 6. Thu ngân bàn giao cho người hoặc đơn vị nộp tiền

### 6.1. Chuẩn bị lô tiền đi nộp

Thu ngân chọn phần tiền đã nhận còn khả dụng, xác định nơi nhận tiền và người được ủy quyền. Nếu một lô gộp nhiều nhân viên giao, bảng phân bổ phải giữ được nguồn đến từng bảng kê và khoản thu khi cần truy vết.

Trước khi xác nhận giao cần kiểm tra:

- Tiền đã nằm trong phần thu ngân được xác nhận nhận, không lấy từ bảng kê còn dự thảo.
- Không cùng lúc phân bổ một khoản vào hai lô nộp đang có hiệu lực.
- Loại tiền, số tiền và nơi nhận đúng với chỉ định đã duyệt.
- Đơn vị, người nhận tiền có ủy quyền còn hiệu lực theo phạm vi công việc.
- Cách nhận là nhận tiền đã kiểm đếm hay nhận túi niêm phong chờ kiểm đếm.
- Có đầu mối xử lý nếu không nộp được, bị từ chối hoặc thiếu xác nhận.

Không lấy một khoản COD khác để che chênh lệch đang mở. Một khoản tiền mới có thể được nhận và nộp bình thường, nhưng nguồn và nghĩa vụ tương ứng phải được ghi riêng.

### 6.2. Chấp nhận lần bàn giao tiếp theo

Nếu hai bên kiểm đếm và thống nhất, sự kiện nhận làm giảm tiền thu ngân đang chịu trách nhiệm giữ và tăng tiền người hoặc đơn vị nộp đang chịu trách nhiệm giữ. Số tiền này chuyển thành “đang đi nộp”, chưa thành “đã ghi có”.

Nếu chỉ nhận túi niêm phong, ghi người giữ túi mới và trạng thái chờ kiểm đếm. Không chuyển một sự kiện nhận túi thành hai lần tăng tiền: một lần khi quét túi và một lần khi kiểm đếm. Sự kiện kiểm đếm sau đó xác nhận giá trị của cùng lần nhận, đồng thời mở ngoại lệ nếu khác giá trị kê khai.

### 6.3. Trường hợp không nộp được

Không nộp được phải có lý do và phương án được phép: chờ xử lý theo hạn, chuyển cho người nhận khác được ủy quyền, hoặc hoàn lại tiền. Việc hoàn tiền về quỹ là một lần bàn giao ngược có xác nhận số thực nhận, không phải xóa lần giao đi trước đó.

Vận đơn vẫn có thể ở trạng thái giao thành công trong suốt quá trình này. Thất bại ở bước nộp tiền không biến một lần giao hàng đã có bằng chứng thành thất bại.

## 7. Từ chứng từ nộp đến xác nhận tiền đã về

Tối thiểu cần phân biệt:

1. **Chưa nộp:** người nhận nộp còn giữ tiền hoặc túi tiền.
2. **Đã có chứng từ nộp, chờ xác nhận:** có tài liệu hoặc thông báo nộp, nhưng chưa đủ điều kiện xác nhận tiền vào nơi nhận.
3. **Đã khớp số tiền nhận:** đối chiếu được giao dịch hợp lệ và phân bổ được số tiền.
4. **Có ngoại lệ:** thiếu, thừa, sai tài khoản, giao dịch chưa rõ trạng thái, chứng từ trùng hoặc không tìm được giao dịch tương ứng.

Một chứng từ có cùng số tiền không đủ để khớp nếu tài khoản nhận hoặc tham chiếu sai. Cũng không được ghép một giao dịch ghi có cho hai lô nộp rồi đánh dấu cả hai đã hoàn thành. Nếu một giao dịch nhận bao phủ nhiều lô, phải có bảng phân bổ bảo toàn tổng tiền.

Một số kênh có chứng từ xác nhận nhận tiền ngay tại điểm nộp; kênh khác cần chờ dữ liệu tài khoản. BA cần xác định bằng chứng nào được xem là đủ cho từng kênh và ai được duyệt ngoại lệ. Không mặc định mọi ảnh chụp đều giả, nhưng cũng không coi ảnh chụp là kết luận cuối cùng.

Ngay cả khi tiền đã ghi có đầy đủ, nghĩa vụ hoàn trả COD cho chủ hàng là một bước khác. Không gửi thông báo “đã trả COD” cho chủ hàng chỉ từ sự kiện tiền vừa vào tài khoản thu hộ.

## 8. Hồ sơ và trạng thái cần đủ để vận hành

### 8.1. Thông tin tối thiểu của một lần bàn giao

| Nhóm | Dữ liệu và mục đích |
|---|---|
| Định danh | Mã bàn giao duy nhất, phiên bản, loại bàn giao, điểm vận hành, ca, loại tiền |
| Chủ thể | Bên giao, bên nhận, vai trò, căn cứ ủy quyền khi cần |
| Nguồn tiền | Mã phiếu thu, vận đơn/lần giao liên quan, số tiền được phân bổ, bảng kê nguồn |
| Giá trị | Số phải nộp trong phạm vi, số kê khai, số kiểm đếm, số chấp nhận, loại chênh lệch |
| Vật chứa | Mã túi, mã niêm phong nếu áp dụng, tình trạng nhận, người đang giữ túi |
| Bằng chứng | Bảng mệnh giá, xác nhận hai bên, biên bản chênh lệch, chứng từ nộp, tham chiếu nhận tiền |
| Thời gian | Thời điểm xảy ra nghiệp vụ, thời điểm hệ thống nhận dữ liệu, thời điểm xác nhận, mốc chốt |
| Kiểm soát | Trạng thái, người thực hiện, lý do điều chỉnh, tham chiếu chứng từ đảo/bổ sung, hồ sơ ngoại lệ |

Chỉ lưu dữ liệu cá nhân cần thiết cho việc xác nhận và truy vết. Người xem bảng kê tổng hợp không mặc nhiên được xem toàn bộ dữ liệu khách hàng trong bằng chứng giao hàng. Quyền tra cứu bằng chứng, tải chứng từ và duyệt điều chỉnh phải theo nhiệm vụ.

### 8.2. Không ép các trạng thái độc lập vào một cột

| Trục theo dõi | Ví dụ trạng thái | Tác dụng |
|---|---|---|
| Giao hàng | Chưa giao, giao một phần, giao đủ, thất bại | Xác định phần hàng và điều kiện COD liên quan |
| Khoản thu | Chờ xác minh, đã xác minh, có điều chỉnh | Xác định tiền thực thu và phương thức thu |
| Bàn giao | Dự thảo, chờ nhận, đang kiểm đếm, đã chấp nhận, từ chối, hủy trước chấp nhận | Xác định hiệu lực chuyển trách nhiệm tiền |
| Kết quả kiểm đếm | Khớp, thiếu, thừa, chưa xác định | Theo dõi ngoại lệ, không che bằng trạng thái đã nhận |
| Nộp tiền | Đang giữ/đang đi nộp, có chứng từ chờ khớp, đã khớp, ngoại lệ | Xác định tiền đã về nơi nhận hay chưa |

Trong quy trình cho phép nhận có chênh lệch, một bàn giao có thể đồng thời là “đã chấp nhận” và “thiếu 50.000 đồng”. Trạng thái thứ nhất nói về phần thực nhận; trạng thái thứ hai giữ cho vấn đề chưa giải quyết còn nhìn thấy.

Sau khi đã chấp nhận, không cho thao tác “hủy” đơn giản làm biến mất lịch sử. Nếu thực sự trả lại tiền hoặc ghi nhận nhầm, phải có sự kiện đảo hoặc điều chỉnh liên kết với chứng từ gốc, kiểm soát số tiền đã được sử dụng ở các bước sau và ghi nhận người có quyền phê duyệt.

### 8.3. Sơ đồ chuyển trách nhiệm và giữ ngoại lệ

```mermaid
flowchart TD
    A["Khoản thu tiền mặt đã xác minh"] --> B["Lập bảng kê theo ca và nguồn thu"]
    B --> C{"Cách bên nhận tiếp nhận"}
    C -->|"Nhận túi niêm phong"| D["Ghi người giữ túi và chờ kiểm đếm"]
    C -->|"Kiểm đếm trực tiếp"| E["Hai bên xác nhận số thực nhận"]
    D --> E
    E --> F["Chấp nhận phần thực nhận và khóa phiên bản"]
    E -->|"Lệch so với kê khai hoặc nguồn"| X["Mở hồ sơ chênh lệch có người xử lý"]
    F --> G["Thu ngân bàn giao cho người nộp được ủy quyền"]
    G --> H["Có chứng từ nộp và chờ khớp"]
    H --> I{"Giao dịch nhận tiền đủ căn cứ"}
    I -->|"Có"| J["Khớp phần đã nhận tại đúng nơi nhận"]
    I -->|"Chưa đủ hoặc sai"| K["Giữ chờ khớp hoặc mở ngoại lệ nộp"]
    X --> L["Giải trình hoặc bàn giao bổ sung có xác nhận"]
```

Hai nhánh F và X có thể cùng tồn tại: nhận được tiền thật không đồng nghĩa đã giải quyết phần thiếu. Sơ đồ dùng quy trình cho chấp nhận phần thực nhận; với quy trình chỉ nhận khi khớp hoàn toàn, bước F phải chờ đạt điều kiện đó. Việc khớp ở J không tự đóng hồ sơ X hay tạo sự kiện đã trả COD cho chủ hàng.

## 9. Sản phẩm mẫu: lệch khi thu ngân nhận, nộp đủ phần thực nhận

Tình huống giả định tại điểm vận hành DC-01, ca C1. Tất cả số tiền dùng VND; không có tồn đầu ca, tạm ứng, hoàn tiền hay phí được cấn trừ. Các khoản thu trong bảng đã được xác minh trước khi lập phiên bản bàn giao chính thức.

### 9.1. Dữ kiện tuyến giao

| Vận đơn | Hàng và lần giao | COD theo điều kiện giao | Khoản thu xác minh | Cách xử lý trong tiền mặt |
|---|---|---:|---:|---|
| WB-301 | Một kiện, giao đủ tại ATT-301 | 800.000 | COL-301: 800.000 tiền mặt | Đưa vào bảng kê một lần |
| WB-302 | Hai kiện; chỉ kiện PK-302-A được nhận tại ATT-302, kiện PK-302-B chưa giao | Tổng 1.200.000; phần giao được duyệt thu 600.000 | COL-302: 600.000 tiền mặt | Đưa 600.000 vào bảng kê; phần chưa giao còn mở riêng |
| WB-303 | Một kiện, giao đủ tại ATT-303 | 500.000 | COL-303: 500.000 chuyển khoản qua kênh được phép, đã khớp | Đối soát luồng chuyển khoản, không đưa vào tiền mặt |
| WB-304 | Giao thất bại tại ATT-304, không thu tiền | 700.000 | Không có khoản thu | Không đưa 700.000 vào tiền mặt phải bàn giao |
| WB-305 | Một kiện, giao đủ tại ATT-305; thiết bị mất kết nối lúc giao | 800.000 | COL-305: 800.000 tiền mặt, đồng bộ muộn và được xác minh | Đưa vào bảng kê sau xác minh, không tạo phiếu thu thứ hai |

Nhật ký WB-301 có hai lần quét “giao thành công” của cùng lần giao. Chỉ có một giao dịch thu COL-301 và một bằng chứng thu tiền, nên không nhân đôi 800.000 đồng. Với WB-305, thời điểm nghiệp vụ là trong ca C1, còn thời điểm hệ thống nhận dữ liệu là sau mốc chốt sơ bộ. Ca đã giữ WB-305 trong danh sách chờ đồng bộ; bảng kê chính thức chỉ được xác nhận sau khi khoản thu được kiểm chứng.

Tổng tiền mặt phải bàn giao là:

```text
800.000 + 600.000 + 800.000 = 2.200.000 đồng
```

Tổng thu đã xác minh của các phương thức là 2.700.000 đồng, gồm 2.200.000 tiền mặt và 500.000 chuyển khoản. Không dùng 2.700.000 làm số tiền mặt cần đếm. Cũng không lấy tổng COD của cả tuyến làm số nhân viên đã thu.

### 9.2. Thu ngân kiểm đếm HO-01

Nhân viên giao kê khai 2.200.000 đồng. Hai bên cùng kiểm đếm:

| Mệnh giá | Số tờ | Thành tiền |
|---:|---:|---:|
| 500.000 | 3 | 1.500.000 |
| 200.000 | 2 | 400.000 |
| 100.000 | 2 | 200.000 |
| 50.000 | 1 | 50.000 |
| **Tổng** | **8** | **2.150.000** |

Theo quy trình minh họa, thu ngân chấp nhận 2.150.000 đồng và mở ngoại lệ EX-01 cho phần thiếu 50.000 đồng. Hồ sơ ghi rõ số phải nộp, kê khai và thực nhận. Không phân bổ tùy tiện phần thiếu cho một khách hàng hoặc sửa COL-305 thành 750.000 đồng chỉ để tổng khớp.

Nếu chưa biết khoản thu nào gây ra chênh lệch, EX-01 ở cấp bảng kê. Các khoản thu gốc giữ nguyên. Báo cáo có thể trình bày cả giá trị nguồn 2.200.000 đồng và phần tiền thực nhận 2.150.000 đồng cùng ngoại lệ; không được biến phân bổ kế toán nội bộ thành kết luận khách hàng đã trả thiếu.

### 9.3. Thu ngân giao đi nộp HO-02

Thu ngân bàn giao đúng 2.150.000 đồng cho người nộp được ủy quyền. Hai bên kiểm đếm, chấp nhận và gắn mã lô DEP-01. HO-02 tham chiếu tiền đã nhận ở HO-01, nhưng không mang theo lời khẳng định HO-01 đã đủ 2.200.000 đồng.

Người nộp đưa 2.150.000 đồng vào tài khoản được chỉ định. Khi mới có chứng từ nộp, DEP-01 ở trạng thái chờ khớp. Khi dữ liệu nơi nhận xác nhận giao dịch BANK-01 đúng 2.150.000 đồng và đúng tài khoản, DEP-01 mới được khớp toàn bộ.

### 9.4. Nhìn trách nhiệm theo từng thời điểm

| Mốc | Nhân viên giao: khoản chưa tất toán | Thu ngân: tiền đã nhận còn giữ | Người nộp: tiền đang giữ/đang nộp, chưa khớp | Tiền nộp đã khớp |
|---|---:|---:|---:|---:|
| Trước HO-01 | 2.200.000 | 0 | 0 | 0 |
| Sau HO-01 nhận thực tế | 50.000, đang ở EX-01 | 2.150.000 | 0 | 0 |
| Sau HO-02 nhận thực tế | 50.000, đang ở EX-01 | 0 | 2.150.000 | 0 |
| Có chứng từ nộp, chưa khớp | 50.000, đang ở EX-01 | 0 | 2.150.000 | 0 |
| BANK-01 đã khớp DEP-01 | 50.000, đang ở EX-01 | 0 | 0 | 2.150.000 |

Dòng cuối không chứng minh 50.000 đồng đang nằm trong túi nhân viên giao. Nó cho biết phần trách nhiệm từ bảng kê chưa được giải trình/tất toán. Dòng tiền thực nhận 2.150.000 đồng đã hoàn tất chặng nộp, còn bảng kê gốc vẫn có EX-01.

Nếu sau đó tìm thấy 50.000 đồng và nhân viên giao bàn giao bổ sung, tạo HO-03 tham chiếu EX-01, nhận thực tế 50.000 đồng rồi xử lý nộp tiếp theo. Không sửa HO-01 thành 2.200.000 đồng, không sửa BANK-01 và không tự đóng EX-01 chỉ vì có lời hứa sẽ nộp. Việc thu hồi đủ tiền và việc kết luận nguyên nhân là các kết quả khác nhau, có thể cần theo dõi riêng.

### 9.5. Bộ kết quả bàn giao và quyết định thiết kế

Bộ đầu ra đã hoàn chỉnh của ca DC-01 gồm bảng kê nguồn ở mục 9.1, biên bản kiểm đếm ở mục 9.2, bảng trách nhiệm ở mục 9.4 và sổ liên kết sau. Đây là mẫu đặc tả vận hành, không phải chứng từ thật của một đơn vị.

| Hồ sơ | Nguồn và giá trị VND | Kết quả cần lưu hoặc hiển thị |
|---|---|---|
| Bảng kê nguồn HO-01 | COL-301: 800.000; COL-302: 600.000; COL-305: 800.000 | Phải nộp và kê khai 2.200.000; giữ liên kết lần giao, kiện, bằng chứng giao hàng và phương thức của từng khoản |
| Biên bản nhận HO-01 | Thực kiểm và chấp nhận 2.150.000 | Nhân viên giao và thu ngân xác nhận cùng phiên bản; thu ngân nhận trách nhiệm giữ 2.150.000 |
| EX-01 | Thiếu 50.000 tại cấp HO-01, chưa xác định khoản thu gây lệch | Trạng thái mở; có người xử lý theo phân công ca; không giảm bất kỳ COL nào và không tự kết luận lỗi cá nhân |
| HO-02 và DEP-01 | Phần thực nhận HO-01: 2.150.000 | Hai bên kiểm đếm và xác nhận; thu ngân không còn giữ phần này, người nộp nhận trách nhiệm chặng nộp |
| Chứng từ nộp DEP-01 | Kê nộp 2.150.000 | Giữ chờ khớp cho tới khi đủ bằng chứng từ nơi nhận, không tăng tiền đã xác nhận về |
| Phân bổ BANK-01 vào DEP-01 | Đúng tài khoản chỉ định, số tiền 2.150.000, đủ tham chiếu | Khớp một lần 2.150.000; không còn tiền chờ khớp của DEP-01; EX-01 vẫn mở 50.000 |

Bốn quyết định thiết kế và lý do:

1. **Tách sổ nguồn thu khỏi sổ giữ tiền:** nguồn 2.200.000 vẫn giữ nguyên dù thực nhận 2.150.000, vì thiếu quỹ chưa chứng minh khách trả thiếu.
2. **Tách trạng thái nhận và trạng thái chênh lệch:** HO-01 được chấp nhận trong khi EX-01 còn mở, để tiền thật tiếp tục nộp mà không che mất phần cần giải trình.
3. **Chỉ đưa phần thực nhận vào bàn giao tiếp theo:** HO-02 dùng tối đa 2.150.000 còn khả dụng, tránh tạo tiền không tồn tại hoặc phân bổ cùng tiền hai lần.
4. **Khóa bằng chứng theo từng chặng:** chứng từ nộp không thay xác nhận BANK-01, và BANK-01 không thay quyết định xử lý EX-01, vì chúng chứng minh các sự kiện khác nhau.

Nhánh biên của ca này là COL-305 đến muộn: ở dữ kiện gốc, chỉ mới chốt sơ bộ nên khoản thu được xác minh trước khi ký HO-01 chính thức. Nếu HO-01 đã ký trước khi COL-305 được xác minh, phải lập bảng kê hoặc chứng từ bổ sung cho khoản 800.000; không tăng ngầm HO-01 cũ và không áp nguyên các tổng của nhánh gốc cho phiên bản đã ký thiếu nguồn.

## 10. Quy tắc cho các ngoại lệ dễ làm sai số tiền

### 10.1. Quét trùng và gửi lại yêu cầu xác nhận

Một thiết bị có thể gửi lại cùng phiếu thu hoặc cùng yêu cầu nhận bàn giao khi không thấy phản hồi. Hệ thống phải nhận diện cùng một nghiệp vụ đã xử lý để trả lại kết quả hiện có, không tăng tiền thêm lần nữa.

Quy tắc chống trùng cần dựa trên mã giao dịch hoặc định danh nghiệp vụ ổn định, không chỉ dựa vào số tiền. Hai khách hàng khác nhau có thể cùng trả 800.000 đồng. Ngược lại, cùng một mã mà số tiền hoặc người nhận khác đi là xung đột cần kiểm tra, không phải lý do ghi đè bản cũ.

Nếu người dùng bấm nhận lại sau khi HO-01 đã thành công, chỉ có một lần chuyển trách nhiệm 2.150.000 đồng. Nhật ký có thể ghi nhận thao tác lặp, nhưng số dư và phân bổ không được tăng thêm.

### 10.2. Sự kiện đến sai thứ tự

Có thể nhận chứng từ nộp trước khi nhận dữ liệu xác nhận HO-02. Có thể nhận phiếu thu sau khi bảng kê sơ bộ đã chốt. Không được dùng thời điểm dữ liệu đến để giả định toàn bộ thứ tự nghiệp vụ thực tế.

Cần giữ cả thời điểm xảy ra và thời điểm ghi nhận. Chứng từ chưa có đủ liên kết được giữ ở trạng thái chờ, không tự tạo một lần nhận tiền giả để nối chuỗi. Khi dữ liệu trước đó được bổ sung và xác minh, hệ thống liên kết theo nghiệp vụ, lưu lịch sử vì sao liên kết được chấp nhận muộn.

Nếu đã có biên bản bàn giao được hai bên xác nhận, khoản thu đến muộn không âm thầm tăng số tiền của biên bản ấy. Tạo bảng kê hoặc chứng từ bổ sung có tham chiếu và giữ khoản còn mở theo quy trình.

### 10.3. Mất kết nối khi bàn giao

Phải phân biệt hai trường hợp:

- Giao tiền vật lý đã xảy ra, hai bên có biên bản dự phòng hợp lệ, hệ thống chưa cập nhật.
- Ứng dụng chỉ lưu thao tác nháp, chưa có bên nhận xác nhận và tiền chưa được giao.

Không dùng cùng một trạng thái cho hai tình huống. Phương án dự phòng cần có mã biên bản không trùng, người giao/nhận, thời điểm, số tiền, cách kiểm đếm, bằng chứng và người nhập lại. Khi khôi phục kết nối, bản nhập lại tham chiếu biên bản dự phòng, không sinh thêm một lần giao tiền thứ hai.

Trong thời gian chưa đồng bộ, báo cáo phải cho biết mức độ đầy đủ của dữ liệu. Người vận hành không thể kết luận “không còn tiền phải bàn giao” chỉ từ một màn hình chưa nhận hết giao dịch. Khi chưa đủ bằng chứng xác nhận việc giao vật lý, giữ trạng thái chờ xác minh và chỉ rõ người xử lý.

### 10.4. Tiền thiếu hoặc tiền thừa

**Thiếu:** xác nhận số thực nhận, lập chênh lệch, giữ liên kết nguồn và xử lý trong thời hạn quy định. Không đổi số khách đã trả nếu bằng chứng chưa chứng minh sai ở khoản thu.

**Thừa:** ghi nhận đầy đủ số tiền thực tế nhận và mở khoản thừa chưa xác định nguồn. Không tự gán cho một vận đơn, không cấn phần thừa của người này sang phần thiếu của người khác, không hoàn trả cho người yêu cầu khi chưa xác minh căn cứ.

Ví dụ độc lập: kê khai và phải nộp 1.000.000 đồng, thực nhận 1.050.000 đồng. Nếu quy trình cho nhận cả phần thừa, thu ngân chịu trách nhiệm giữ 1.050.000 đồng; 1.000.000 được khớp nguồn, 50.000 ở hồ sơ thừa chưa rõ nguồn. Việc nhận thêm 50.000 đồng không được làm COD của khách hàng tăng lên. Ví dụ này không cộng vào tình huống DC-01.

### 10.5. Điều chỉnh khoản thu, hoàn tiền và hoàn hàng

Nếu phát hiện phiếu thu bị ghi sai, phải có căn cứ và phê duyệt theo quy trình. Nếu tiền đã chuyển qua thu ngân hoặc đã nộp, việc sửa khoản thu phải làm rõ ảnh hưởng đến các phân bổ và số tiền đã chuyển, không chỉ sửa một màn hình nguồn.

Nếu hoàn tiền cho khách được cho phép, đó là sự kiện chi/hoàn riêng có người duyệt, người nhận và bằng chứng thực hiện. Nếu hoàn hàng sau khi đã thu COD, luồng hàng quay về không tự chứng minh tiền đã được hoàn. Cần theo dõi riêng số tiền còn phải hoàn hoặc còn được giữ theo điều kiện đã được chấp thuận.

### 10.6. Sai tài khoản hoặc giao dịch nộp không rõ trạng thái

Không khớp một khoản nộp sai tài khoản với nghĩa vụ vào đúng tài khoản chỉ vì số tiền bằng nhau. Giữ ngoại lệ, xác nhận tình trạng với bộ phận có trách nhiệm và thực hiện xử lý theo thẩm quyền. Không tự đánh dấu đã về quỹ trong khi tiền chưa vào nơi nhận được chỉ định.

Nếu chưa biết giao dịch nộp đã thành công hay chưa, không yêu cầu nộp lại như một bước mặc định. Kiểm tra trạng thái và bằng chứng trước để tránh nộp hai lần. Nếu thực tế đã có hai lần nộp, phải ghi đủ cả hai và xử lý phần dư minh bạch, không xóa một giao dịch cho báo cáo đẹp.

## 11. Quy tắc chuyển trạng thái và tiêu chí nghiệm thu

Những tiêu chí dưới đây gắn trực tiếp với vận hành. Khi đưa vào yêu cầu hệ thống, mỗi tiêu chí cần chỉ rõ nguồn bằng chứng, vai trò được thực hiện và dữ liệu phải lưu.

| Mã | Điều kiện và hành động | Kết quả cần nghiệm thu |
|---|---|---|
| AC-01 | WB-302 giao một phần, mức thu phần giao được duyệt 600.000 đồng, khoản thu tiền mặt được xác minh | Bảng kê chỉ tăng 600.000 đồng; giữ liên kết kiện đã giao, lần giao và căn cứ mức COD; phần chưa giao không bị đánh dấu đã thu |
| AC-02 | Hai bản tin quét thành công cho WB-301 trong cùng lần giao, cùng phiếu thu COL-301 | Chỉ có 800.000 đồng ở nguồn thu và chỉ một phần phân bổ hợp lệ; vẫn giữ nhật ký bản tin lặp |
| AC-03 | Cùng yêu cầu xác nhận HO-01 được gửi lại sau khi đã chấp nhận | Trả kết quả lần nhận trước; không tăng quỹ và không giảm khoản chưa tất toán thêm lần nữa |
| AC-04 | HO-01 kê khai 2.200.000 đồng, thực nhận 2.150.000 đồng; người nhận có quyền chấp nhận kèm ngoại lệ | Thu ngân tăng trách nhiệm giữ 2.150.000 đồng; còn mở 50.000 đồng ở EX-01; không có thông báo “nhận đủ” |
| AC-05 | Thu ngân đã phân bổ toàn bộ 2.150.000 đồng cho HO-02 có hiệu lực; một người khác đồng thời cố dùng lại tiền nguồn | Không chấp nhận thêm phân bổ vượt phần còn khả dụng; phản hồi rõ tiền đã nằm ở lần bàn giao nào |
| AC-06 | Thu ngân mới nhận túi niêm phong và chưa kiểm đếm | Hiện người giữ túi và trạng thái chờ kiểm đếm; không hiện đã nhận đủ tiền; kiểm đếm sau đó không nhân đôi số nhận |
| AC-07 | Có chứng từ nộp DEP-01 nhưng chưa có xác nhận nhận tiền đủ điều kiện | Giữ “chờ khớp”; không tăng số tiền nộp đã xác nhận và không đóng toàn bộ bảng kê |
| AC-08 | BANK-01 đúng tài khoản, đúng số 2.150.000 đồng và đủ tham chiếu | DEP-01 được khớp 2.150.000 đồng một lần; EX-01 vẫn mở 50.000 đồng |
| AC-09 | Chứng từ BANK-01 bị nhập lại với tên tệp khác | Không được sử dụng cùng giao dịch nhận tiền để khớp lại vượt số tiền thực có; có dấu vết kiểm tra trùng |
| AC-10 | Dữ liệu COL-305 đến sau mốc chốt sơ bộ | Nhận diện ca nghiệp vụ theo bằng chứng; đưa vào phiên bản chưa xác nhận hoặc chứng từ bổ sung theo tình trạng; không sửa âm thầm bản đã ký |
| AC-11 | Sau khi chấp nhận HO-02, người dùng muốn sửa trực tiếp số tiền HO-01 | Chặn sửa ghi đè; hướng sang luồng điều chỉnh có kiểm soát các chứng từ liên quan và số tiền đã nộp |
| AC-12 | Bàn giao vật lý có biên bản dự phòng; hai thiết bị cùng nhập lại khi có mạng | Một nghiệp vụ được ghi nhận có hiệu lực; lưu người nhập, mã biên bản, thời điểm thực tế và thời điểm đồng bộ |
| AC-13 | COL-303 đã xác nhận chuyển khoản 500.000 đồng | Không đưa 500.000 vào tiền mặt phải nhận; vẫn giữ khoản thu và đối chiếu chuyển khoản riêng |
| AC-14 | Đơn vị nộp trả lại tiền do không nộp được | Tạo bàn giao ngược, xác nhận thực nhận và cập nhật người giữ; không xóa HO-02 hay chứng từ đã phát sinh |

Một kết quả nghiệm thu không chỉ kiểm tra con số cuối. Cần kiểm tra màn hình người giao, màn hình người nhận, báo cáo đối soát và lịch sử đều mô tả cùng một thực tế. Các lần cập nhật đồng thời không được khiến cùng một khoản tiền có hai chủ thể cùng được báo cáo là đã nhận để sử dụng tiếp.

## 12. Các câu hỏi BA phải chốt với vận hành

Trước khi thống nhất thiết kế, cần đưa ra các quyết định nghiệp vụ cụ thể:

1. **Khi nào phải bàn giao?** Theo ca, hạn thời gian sau thu, mức tiền giữ hoặc sự kiện kết thúc tuyến? Khi trễ hạn, ai nhận cảnh báo và ai tiếp nhận xử lý?
2. **Có được nhận tiền khi lệch không?** Nếu có, nhận số thực tế hay nhận túi chờ kiểm? Ai được chấp nhận, ai được đóng chênh lệch?
3. **Chủ thể nào được nhận?** Khi đổi ca, đổi thu ngân hoặc dùng đơn vị ngoài, căn cứ ủy quyền được kiểm tra ở đâu?
4. **Giao một phần áp dụng COD thế nào?** Nguồn nào cho phép mức thu khác tổng vận đơn? Bằng chứng được ghi ở lần giao hay ở quyết định điều chỉnh nào?
5. **Quy trình khi thiếu dữ liệu là gì?** Có được chốt sơ bộ không? Khoản offline xuất hiện trên danh sách chờ nào, do ai xác nhận sau đồng bộ?
6. **Nhận niêm phong có ý nghĩa gì?** Ai giữ túi, lúc nào kiểm đếm, khi lệch cần những bằng chứng nào, trách nhiệm theo thỏa thuận nào?
7. **Khi nào xem là đã nộp?** Bằng chứng đủ điều kiện của từng kênh là gì? Ai xử lý trường hợp có phiếu nhưng chưa thấy tiền vào?
8. **Điều chỉnh sau nhận thực hiện ra sao?** Có thể đảo phần chưa nộp hay phải dùng khoản bù/hoàn riêng? Ai phê duyệt và ai xác nhận tiền vật lý?
9. **Phân bổ tiền nhiều nguồn thế nào?** Có cho chia một khoản thu qua nhiều lô không? Có cần theo dõi chi tiết đến vận đơn trong từng lô nộp không?
10. **Báo cáo cần tách những tồn đọng nào?** Tiền chưa bàn giao, tiền đang giữ, tiền đang đi nộp, giao dịch chờ khớp, thiếu chưa rõ nguyên nhân và thừa chưa rõ nguồn không nên nằm trong một cột chung.

Các chỉ số hữu ích gồm số tiền phải bàn giao quá hạn, số tiền đã nhận chưa đi nộp, số tiền đang đi nộp quá hạn xác nhận, tuổi hồ sơ chênh lệch và số sự kiện đồng bộ muộn. Mỗi chỉ số phải có mốc bắt đầu, mốc kết thúc và phạm vi rõ ràng. Không gọi toàn bộ tiền chờ khớp là “mất tiền”, cũng không tính một ngoại lệ đang điều tra thành lỗi nhân viên khi chưa có kết luận.

## Lỗi thường gặp và cách sửa

| Lỗi hoặc biểu hiện sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Một nút “đã đối soát” đồng thời đóng giao hàng, thu tiền, bàn giao và ghi có | Gộp các bằng chứng độc lập; một bước xong làm mất khoản chưa thu hoặc chưa nộp | Tách các trục tại mục 8.2; Sai: có POD là đã về quỹ → Đúng: POD xác nhận phần giao, khoản thu và ghi có có bằng chứng riêng |
| Bảng kê lấy tổng COD vận đơn thay vì khoản thực thu theo phương thức | Không phân biệt phần giao, lần giao và tiền mặt/chuyển khoản; thu ngân bị yêu cầu nhận cả tiền chưa thu | Lấy phiếu thu đã xác minh và số chưa phân bổ; WB-302 chỉ lấy 600.000 tiền mặt, COL-303 đi luồng chuyển khoản |
| Quét nhận túi là xác nhận đủ số kê khai | Nhầm quyền giữ vật chứa với giá trị đã kiểm; mất căn cứ khi mở túi thấy lệch | Lưu mã túi, niêm phong, người giữ và chờ kiểm đếm; chỉ ghi số chấp nhận sau kiểm đếm theo thẩm quyền |
| Hai bên sửa riêng biên bản đã nhận hoặc tự phân thiếu vào một vận đơn | Không khóa phiên bản hoặc không giữ ngoại lệ cấp bảng kê; số khách trả và lịch sử trách nhiệm bị sai | Khóa bản HO-01 đã ký; mở EX-01 đúng cấp, mọi sửa đổi đi bằng chứng từ điều chỉnh liên kết và có người duyệt |
| Lấy thừa của tuyến khác hoặc khoản mới thu để che thiếu | Bỏ liên kết nguồn để làm tổng quỹ khớp; che khuất nhiều hồ sơ chưa giải quyết | Ghi tiền thừa riêng đủ số thực nhận, giữ khoản thiếu riêng; chỉ xử lý bù/hoàn khi có căn cứ và thẩm quyền, không tự cấn |
| Tiền biến mất khỏi báo cáo ngay khi thu ngân giao đi | Báo cáo chỉ theo quỹ thu ngân, không theo người nộp và lô chờ khớp; không ai theo dõi tiền trên đường nộp | Giảm tiền thu ngân đồng thời hiện trách nhiệm người nộp; giữ DEP-01 cho tới khi đủ xác nhận nơi nhận |
| Phiếu thu, lệnh nhận hoặc ảnh chứng từ nhập lại làm tăng tiền hai lần | Chống trùng bằng tên tệp hoặc số tiền, không bằng nghiệp vụ; số dư bị nhân đôi | Kiểm tra mã khoản thu, mã bàn giao, mã biên bản dự phòng và tham chiếu giao dịch nhận; lặp cùng nghiệp vụ trả kết quả cũ, xung đột đưa kiểm tra |
| Khoản offline làm thay đổi lặng lẽ biên bản đã ký; điều chỉnh xóa dấu vết nguồn hoặc người giữ cũ | Dùng thứ tự đồng bộ làm thứ tự nghiệp vụ, ghi đè lịch sử; không tái hiện được ca bàn giao | Lưu thời điểm nghiệp vụ và thời điểm nhận dữ liệu; bản đã ký chỉ thay bằng bổ sung/đảo có liên kết, giữ đầy đủ nguồn, lý do và người duyệt |

## Bài thực hành

Các bài 1–4 độc lập, không cộng với DC-01 hoặc với nhau. Mọi giá trị dùng VND. Trừ khi đề nêu khác, không có tồn đầu, tạm ứng, phí cấn trừ, hoàn tiền hoặc nguồn thu khác.

### Bài 1. Xác định phạm vi tiền mặt

Ca T1 có A1 thu 450.000 tiền mặt đã xác minh; A2 thu 250.000 chuyển khoản được phép và đã khớp; vận đơn A3 yêu cầu COD 650.000 nhưng giao thất bại, chưa thu. Không có quét trùng. Nhân viên kê khai 450.000 và thu ngân kiểm, nhận đủ 450.000.

**Đầu ra:** lập ba dòng phân loại nguồn thu hoặc chưa thu; tính tiền mặt phải bàn giao, tiền mặt còn mở sau nhận và tiền chuyển khoản theo dõi riêng. Giải thích vì sao không thêm 650.000 của A3 vào tiền mặt phải đếm.

### Bài 2. Nhận túi chưa phải nhận đủ tiền

Bảng kê S1 có nguồn thu tiền mặt và kê khai 900.000. Lúc 17:00, thu ngân nhận túi BAG-S1 còn nguyên niêm phong, chưa kiểm đếm. Lúc 17:20, hai bên mở kiểm và cùng xác nhận 880.000. Quy trình cho chấp nhận phần thực nhận; thỏa thuận xử lý chênh lệch niêm phong cần được kiểm tra trước khi quy trách nhiệm thiếu. Một lượt quét lại lúc 17:21 dùng đúng mã lần nhận túi cũ, không có giao tiền mới.

**Đầu ra:** lập hai dòng trạng thái ở 17:00 và sau 17:20, chỉ rõ người giữ túi/tiền, giá trị đã xác nhận và khoản cần điều tra. Viết một tiêu chí nghiệm thu cho lượt quét lại, không tự gán lỗi cho nhân viên giao hoặc thu ngân.

### Bài 3. Khôi phục chuỗi bàn giao sau mất kết nối

Thu ngân đã nhận đủ 700.000 từ nguồn tiền mặt xác minh, còn khả dụng. Người nộp được ủy quyền nhận đúng 700.000 lúc 16:00 theo biên bản dự phòng DP-07 được hai bên ký và đã kiểm đếm; mạng đang mất. Tiền được nộp đúng tài khoản. Lúc 16:40, hệ thống nhận xác nhận ghi có BN-07 hợp lệ 700.000 nhưng chưa có hồ sơ bàn giao đi nộp để liên kết. Lúc 17:00, hai thiết bị cùng gửi bản nhập lại DP-07 với nội dung giống nhau; bằng chứng dự phòng được kiểm chứng hợp lệ.

**Đầu ra:** mô tả trạng thái chờ lúc 16:40, cách xử lý hai bản nhập lại và kết quả sau khi nối đủ chuỗi. Viết ba tiêu chí Given–When–Then lần lượt cho thiếu liên kết, nhập trùng và khớp hoàn tất; nêu hai thời điểm phải lưu của DP-07.

### Bài 4. Tổng hợp bàn giao lệch và chặng nộp

Đây là tình huống độc lập, không cộng với DC-01.

Trong một ca, nhân viên B có ba khoản: R1 thu 900.000 đồng tiền mặt đã xác minh; R2 thu 400.000 đồng chuyển khoản qua kênh được phép đã khớp; R3 thu 300.000 đồng tiền mặt tại lần giao một phần đã được duyệt. Thiết bị gửi hai lần cùng phiếu R3. Không có tồn đầu, tạm ứng, phí cấn trừ hoặc hoàn tiền.

B kê khai 1.200.000 đồng. Thu ngân đếm và cùng B xác nhận có 1.180.000 đồng. Quy trình cho nhận số thực tế và mở ngoại lệ. Sau đó thu ngân giao đủ 1.180.000 đồng cho người nộp được ủy quyền. Cuối ngày có ảnh chứng từ nộp 1.180.000 đồng, nhưng chưa có xác nhận nhận tiền đáp ứng quy trình.

Hãy xác định:

- Số tiền mặt phải bàn giao và số tiền chuyển khoản cần đối soát riêng.
- Số thu ngân được ghi nhận đã nhận, chênh lệch cần mở và vì sao không sửa R3.
- Chủ thể đang chịu trách nhiệm cho chặng nộp và trạng thái của lô nộp cuối ngày.
- Nếu sáng hôm sau khớp giao dịch đúng 1.180.000 đồng thì khoản nào được đóng, khoản nào chưa?

**Đầu ra:** một bảng số dư theo chủ thể trước nhận, sau nhận, sau giao đi nộp và sau xác nhận ghi có; kèm kết luận tách phần chặng nộp đã xong và ngoại lệ chưa xong.

<details>
<summary>Đáp án gợi ý bài thực hành 1–4</summary>

1. **Bài 1:** A1: tiền mặt 450.000 được đưa vào bảng kê; A2: chuyển khoản 250.000 đối soát riêng; A3: giao thất bại, chưa thu, không có khoản tiền mặt để nhận. Phải bàn giao 450.000, thu ngân đã chấp nhận 450.000 nên tiền mặt còn mở bằng 0. COD yêu cầu của A3 không phải thực thu; nghĩa vụ xử lý giao lại hoặc hoàn vẫn theo luồng hàng riêng.

2. **Bài 2:** Lúc 17:00 thu ngân giữ BAG-S1, trạng thái nhận túi/chờ kiểm đếm; 900.000 mới là số nguồn và kê khai, giá trị bên trong chưa được xác nhận, không trình bày như 0 đồng hoặc đã nhận đủ. Sau 17:20 thu ngân nhận trách nhiệm giữ 880.000 đã kiểm, mở thiếu 20.000 ở S1 để điều tra theo thỏa thuận niêm phong; giữ nguyên nguồn thu 900.000. Tiêu chí: Given mã nhận túi đã tồn tại, When quét lại đúng mã và cùng nội dung, Then trả kết quả nhận trước và hiện kết quả kiểm đếm hiện hành, không thêm 900.000 hay 880.000 vào quỹ. Lượt quét không tạo tiền mới và chưa có căn cứ quy lỗi cá nhân.

3. **Bài 3:** Lúc 16:40 lưu BN-07 ở danh sách chưa phân bổ/chờ liên kết, chưa tự tạo bàn giao hoặc kết luận không ai giữ tiền. Hệ thống cần hiển thị chuỗi dữ liệu chưa đầy đủ; thực tế người nộp đã nhận và nộp theo DP-07, nhưng hệ thống chỉ xác nhận sau kiểm chứng. Hai bản nhập lại DP-07 được nhận diện là cùng một lần giao 700.000; lưu dấu vết nhập nhưng chỉ chuyển trách nhiệm một lần. Sau nối đủ bằng chứng, BN-07 phân bổ 700.000 một lần, thu ngân và người nộp không còn giữ phần này, lô nộp đã khớp, không có chênh lệch. Ba tiêu chí: (a) Given BN-07 chưa có bàn giao nguồn, When nhận xác nhận ghi có, Then giữ chưa phân bổ và giao người đối soát xử lý; (b) Given DP-07 đã được ghi nhận hợp lệ, When bản nhập giống hệt đến, Then trả cùng kết quả, không tăng trách nhiệm hay số dư lần hai; (c) Given DP-07 đã kiểm chứng, đúng tài khoản và BN-07 còn khả dụng 700.000, When xác nhận phân bổ, Then khớp 700.000 đúng một lần và đóng chặng nộp. Lưu thời điểm nghiệp vụ 16:00 và thời điểm hệ thống nhận bản nhập 17:00 để không đảo lịch sử vận hành theo thứ tự dữ liệu đến.

4. **Bài 4:**

   Tiền mặt phải bàn giao là 900.000 + 300.000 = **1.200.000 đồng**. R3 gửi lặp vẫn chỉ là một khoản thu. R2 là **400.000 đồng** ở luồng chuyển khoản, không làm tăng số tiền mặt cần kiểm.

   Thu ngân ghi nhận thực nhận **1.180.000 đồng**, mở thiếu **20.000 đồng** ở bảng kê. Chưa có căn cứ quy lỗi cho R3 hoặc sửa số tiền khách đã trả ở R3. Khoản chưa tất toán của B là 20.000 đồng đang chờ giải trình, không mặc nhiên là tiền mặt đã được kiểm chứng đang do B giữ.

   Sau khi nhận bàn giao có kiểm đếm, người nộp chịu trách nhiệm chặng nộp 1.180.000 đồng. Cuối ngày, lô ở trạng thái **có chứng từ, chờ khớp**, không phải đã xác nhận tiền về. Sáng hôm sau nếu giao dịch hợp lệ được khớp một lần, chặng nộp 1.180.000 đồng được hoàn tất. Ngoại lệ thiếu 20.000 đồng chưa tự đóng; nghĩa vụ thanh toán COD cho chủ hàng cũng phải được theo dõi ở quy trình tương ứng, không suy ra từ việc nộp đã khớp.

   | Mốc | B: khoản còn mở | Thu ngân: tiền giữ | Người nộp: phần chưa khớp | Nộp đã khớp |
   |---|---:|---:|---:|---:|
   | Trước bàn giao | 1.200.000 | 0 | 0 | 0 |
   | Sau thu ngân nhận | 20.000 đang giải trình | 1.180.000 | 0 | 0 |
   | Sau giao người nộp, mới có ảnh chứng từ | 20.000 đang giải trình | 0 | 1.180.000 | 0 |
   | Sau khớp giao dịch sáng hôm sau | 20.000 đang giải trình | 0 | 0 | 1.180.000 |

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không thể dùng mã vận đơn để thay cho mã khoản thu và mã lần bàn giao?
2. Nhận nguyên túi niêm phong và nhận số tiền đã kiểm khác nhau ở bằng chứng nào?
3. Kê khai bằng thực kiểm có đủ để chứng minh toàn bộ khoản phải bàn giao trong ca đã được bao phủ không? Vì sao?
4. Hai khách khác nhau cùng trả một số tiền có phải là dấu hiệu đủ để loại một khoản thu trùng không?
5. Khi một bảng kê được phân qua nhiều lô nộp, quy tắc tổng phân bổ phải bảo vệ điều gì?
6. Tại sao tiền đã ghi có vào tài khoản thu hộ vẫn chưa đồng nghĩa chủ hàng đã nhận COD?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. **Câu 1:** Vận đơn mô tả vận chuyển; một vận đơn có thể có nhiều lần giao và khoản thu theo điều kiện được duyệt, còn một bàn giao gom nhiều khoản. Mã riêng cùng quan hệ và số tiền phân bổ cho phép truy vết mà không đồng nhất giao hàng với thu hoặc nhận tiền.
2. **Câu 2:** Nhận túi có mã, tình trạng niêm phong, người giữ và xác nhận giao vật chứa; nhận tiền đã kiểm còn có kết quả đếm và số chấp nhận của các bên. Chỉ bước thứ hai xác nhận giá trị bên trong theo quy trình, nên không đổi giá trị kê khai thành thực nhận ngay khi quét túi.
3. **Câu 3:** Không. Hai số có thể cùng bỏ sót một phiếu thu offline hoặc một khoản chưa kê; phải so với phạm vi nguồn thu đã xác minh và danh sách chờ dữ liệu để biết còn nghĩa vụ nào mở.
4. **Câu 4:** Không. Số tiền bằng nhau có thể thuộc hai giao dịch hợp lệ khác nhau. Cần đối chiếu định danh nghiệp vụ, lần giao, bằng chứng và lịch sử; cùng mã nhưng nội dung khác là xung đột cần xử lý, không tự xóa bản nào.
5. **Câu 5:** Với mỗi nguồn, tổng phân bổ có hiệu lực không vượt số thực nhận được chấp nhận; mỗi phân bổ mới không vượt phần còn khả dụng sau các phân bổ trước. Giao dịch ghi có cũng không được dùng vượt giá trị nhận thực tế. Kiểm tra cả các thao tác đồng thời để một khoản không có hai nơi cùng được quyền sử dụng.
6. **Câu 6:** Ghi có chứng minh chặng nộp vào nơi nhận thu hộ, không chứng minh một giao dịch thanh toán cho chủ hàng. Nghĩa vụ trả COD cần chứng từ, điều kiện và đối soát ở luồng thanh toán tương ứng.

</details>

## Checklist nghiệm thu

- [ ] Mỗi phiếu thu nối được vận đơn, lần giao, phần kiện đã giao, số COD được phép thu và bằng chứng liên quan.
- [ ] Bảng kê tách tiền mặt khỏi chuyển khoản; vận đơn giao thất bại chưa thu không làm tăng tiền phải đếm.
- [ ] Thử một lần giao một phần: chỉ mức COD phần giao được phê duyệt đi vào nguồn thu, không tự chia theo số kiện.
- [ ] Thử nhận túi chưa kiểm: thấy đúng người giữ và chờ kiểm đếm, không có xác nhận nhận đủ số kê khai.
- [ ] Thử thiếu hoặc thừa: số thực nhận được lưu đúng, phần chênh lệch có hồ sơ và người xử lý, không gán sai vào khoản khách đã trả.
- [ ] Thử nhận và phân bổ đồng thời: tổng phân bổ không vượt số thực nhận của nguồn, mỗi phân bổ mới không vượt phần còn khả dụng và một yêu cầu lặp không tạo chuyển trách nhiệm mới.
- [ ] Thử chứng từ nộp chưa có ghi có đủ điều kiện: giữ chờ khớp; đúng số tiền nhưng sai tài khoản không được coi là đã nộp đúng.
- [ ] Thử giao dịch nhận tiền nhập lại: tổng phân bổ không vượt giá trị giao dịch gốc dù tên tệp chứng từ khác.
- [ ] Thử sự kiện đến muộn và DP-07 nhập lại: giữ hai thời điểm, kiểm chứng bằng chứng dự phòng, không sửa lặng lẽ bản đã ký hoặc nhận tiền hai lần.
- [ ] Đối chiếu báo cáo người giao, thu ngân, người nộp và quỹ: phần đã khớp có thể đóng nhưng chênh lệch chưa giải quyết vẫn hiện đúng.
- [ ] Thử sửa, đảo hoặc hoàn sau nhận: có chứng từ liên kết, người có thẩm quyền và lịch sử đầy đủ; quyền xem bằng chứng không vượt nhiệm vụ.

## Ghi nhớ

Cốt lõi của bàn giao COD không phải là tìm một trạng thái cuối cùng thật nhanh. Đó là bảo toàn mối liên hệ giữa **phần hàng đã giao, khoản tiền thực thu, số thực nhận, người giữ tiền và bằng chứng tiền đã đến nơi nhận**. Mỗi chặng có thể hoàn tất phần của mình trong khi một chênh lệch khác vẫn còn mở; hệ thống phải thể hiện được cả hai sự thật đó một cách minh bạch.

## Tài liệu tham khảo

1. [Luật Kế toán 88/2015/QH13 — Cơ sở dữ liệu quốc gia về văn bản pháp luật](https://vbpl.moj.gov.vn/TW/Pages/vbpq-thuoctinh.aspx?ItemID=95924) — Điểm tra cứu về hồ sơ làm căn cứ ghi sổ, chữ ký và lưu trữ khi thiết kế chứng từ thu, chi và bàn giao. Trang thuộc tính ghi văn bản hết hiệu lực một phần, nên cần đọc văn bản liên quan và bản đang áp dụng, không dùng nguyên bản gốc để kết luận tuân thủ hiện tại.
2. [Ngân hàng Nhà nước — Văn bản hợp nhất 07/VBHN-NHNN ngày 20/06/2025](https://congbao.chinhphu.vn/van-ban/van-ban-hop-nhat-so-07-vbhn-nhnn-45217.htm) — Đối chiếu thuật ngữ niêm phong và các bước kiểm, nhận tiền trong tài liệu đã hợp nhất sửa đổi đến Thông tư 05/2025/TT-NHNN. Đọc phạm vi và đối tượng tại Điều 1–2; chỉ tham khảo cho phân tích rủi ro bàn giao COD, không biến quy định ngành ngân hàng thành quy tắc bắt buộc cho bàn giao nội bộ doanh nghiệp logistics. Khi triển khai phải kiểm tra sửa đổi phát sinh sau bản hợp nhất này.
3. [Vietnam Post — Bưu kiện, mục dịch vụ giá trị gia tăng COD](https://vnpost.vn/vi/dich-vu/chuyen-phat-trong-nuoc-dn/buu-kien) — Tra mô tả thu tiền từ người nhận rồi thanh toán cho người gửi qua các phương thức được cung cấp; dùng để phân biệt sự kiện thu hộ với sự kiện trả COD, không coi đó là quy trình chi tiết bàn giao quỹ của mọi nhà vận chuyển.

Các nguồn là điểm tra cứu chính thống cho chứng từ và dịch vụ. Quy tắc chấp nhận số thực nhận, hạn xử lý, ủy quyền và dữ liệu tình huống trong bài là giả định nghiệp vụ cần được vận hành phê duyệt; phải đối chiếu hợp đồng và quy trình thực tế trước khi dùng làm yêu cầu chính thức.
