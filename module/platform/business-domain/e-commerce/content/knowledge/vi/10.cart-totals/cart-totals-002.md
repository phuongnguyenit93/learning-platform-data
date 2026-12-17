# Phân biệt tổng tiền trước giảm, tiền được giảm và số tiền phải trả

> **Trọng tâm:** Phân biệt tiền trước giảm, mức giảm thực sự được áp dụng và nghĩa vụ phải trả của đúng phạm vi mua. **Nguyên tắc cốt lõi:** Mỗi ưu đãi chỉ làm giảm một lần trên đúng thành phần; nguồn dùng để trả không phải ưu đãi, còn hoàn từng phần phải bám phân bổ của giao dịch đã được chấp nhận.

## Mục tiêu học tập

- Phân loại các thành phần tiền hàng, phí giao, ưu đãi và nguồn thanh toán mà không dùng lẫn một nhãn tổng.
- Tính tổng nghĩa vụ theo đúng thứ tự giảm và kiểm chứng điều kiện ngưỡng, trần, quyền kết hợp của từng mã.
- Phân bổ mức giảm tới dòng và lượng để đối chiếu tổng, xử lý phần dư và tính quyền hoàn lịch sử.
- Thiết kế phản hồi khi đổi giỏ, thiếu địa chỉ, tranh chiếc cuối hoặc gửi lại yêu cầu mà không tự thay phạm vi và số tiền khách đã đồng ý.
- Kiểm chứng tiền đã thu, còn phải thanh toán và tiến độ hoàn từng nguồn bằng bằng chứng thực tế thay vì trạng thái yêu cầu xử lý.

Một giỏ có 1.000.000đ tiền hàng không có nghĩa khách sẽ bị thu đúng 1.000.000đ. Giỏ có thể được giảm ở từng dòng, giảm thêm theo điều kiện của cả giỏ, cộng phí giao và nhận một phần thanh toán từ số dư có sẵn. Nếu tất cả bị gom thành “tổng tiền”, hệ thống dễ đếm ưu đãi hai lần, báo khách đã tiết kiệm cả khoản họ tự trả bằng thẻ quà tặng hoặc hoàn sai khi chỉ trả một chiếc trong dòng mua hai chiếc.

Bài học tập trung vào ba đại lượng: **giá trị trước giảm**, **mức giảm có quyền áp dụng** và **nghĩa vụ phải trả**. Để ba đại lượng có thể sử dụng trong giao dịch thật, cần nối chúng với đúng dòng hàng, số lượng, thành phần phí, phiên bản giỏ và thời điểm xác nhận. Các chính sách, mức tiền và ngưỡng dưới đây là dữ kiện học tập giả định, không phải quy định pháp luật hay mặc định của một nền tảng cụ thể.

## 1. Ba con số trả lời ba câu hỏi khác nhau

### 1.1. Tổng tiền trước giảm: trước loại giảm nào?

Tổng tiền trước giảm chỉ có ý nghĩa khi đã xác định **phạm vi** và **cơ sở tính**. Trong bài này, “tiền hàng trước giảm” là tổng đơn giá bán áp dụng nhân số lượng của các dòng khách đang chọn mua, trước các ưu đãi tiền hàng được mô tả trong giỏ. Nó không tự bao gồm phí giao, không lấy giá gạch ngang để thay đơn giá bán và không gồm các dòng chỉ được lưu để xem sau.

Với dòng i:

```text
G_i = q_i × p_i
G = tổng G_i của các dòng thuộc phạm vi mua hiện tại
```

Trong đó q_i là lượng được tính và p_i là đơn giá bán nền hợp lệ của đúng biến thể, nhà bán, đơn vị đóng gói, kênh và điều kiện mua. Mã sản phẩm cha giống nhau không bảo đảm hai dòng có cùng p_i. Một áo đen cỡ M của nhà bán S1 và một áo trắng cỡ L của S2 có thể cần hai dòng riêng, dù giao diện cùng gọi là “áo thun”.

Nếu muốn nêu tổng trước giảm **bao gồm cả phí giao chuẩn**, phải đặt tên khác, chẳng hạn “Tổng tiền hàng và phí giao trước ưu đãi”. Không dùng cùng nhãn cho G và G cộng phí giao ở hai màn hình liên tiếp.

### 1.2. Tiền được giảm: giảm nghĩa vụ, không phải đổi nguồn trả

Tiền được giảm là phần nghĩa vụ thanh toán bị giảm bởi một quy tắc hợp lệ, trên đúng thành phần mà quy tắc cho phép. Có thể là giảm trực tiếp cho sản phẩm, phân bổ giảm của giỏ vào dòng, hoặc giảm riêng phí giao. Không cộng các loại giảm chỉ vì tất cả đều hiện cùng một biểu tượng mã ưu đãi.

Một mã giảm tồn tại chưa đủ để đưa số tiền vào tổng giảm. Phải biết mã còn hiệu lực không, khách có quyền dùng không, lượng/ngưỡng nào được xét, những dòng nào thuộc phạm vi và có được kết hợp với ưu đãi khác không. Khi điều kiện chưa rõ, số “có thể giảm” là đề xuất hoặc ước tính, chưa phải khoản giảm đã xác nhận.

### 1.3. Số tiền phải trả: nghĩa vụ của giao dịch, không phải mọi số dư còn lại

Số tiền phải trả là giá trị nghĩa vụ sau khi tính đúng tiền hàng, ưu đãi, phí và các thành phần bổ sung được công bố. Nó khác số còn cần thu qua một phương thức cụ thể.

Ví dụ nghĩa vụ của giỏ là 876.000đ. Khách dùng 176.000đ từ số dư có sẵn, còn cần trả 700.000đ qua ngân hàng. Giỏ không được tự đổi thành “Tổng phải trả: 700.000đ” nếu nhãn đó khiến khách hiểu giao dịch chỉ có giá trị 700.000đ. Có thể trình bày:

- Tổng thanh toán: 876.000đ.
- Dùng số dư: 176.000đ.
- Còn thanh toán qua ngân hàng: 700.000đ.

Đây là ba dữ kiện khác nhau. Chúng phải được đối chiếu được, thay vì thay nhau chiếm một trường `total` không rõ nghĩa.

## 2. Chốt phạm vi và từ điển tiền trước khi tính

Một hợp đồng tính tiền nên ghi rõ những trường sau. Tên kỹ thuật có thể khác, nhưng ý nghĩa nghiệp vụ phải ổn định.

| Thành phần | Ý nghĩa trong bài | Cấp lưu và câu hỏi phải trả lời |
|---|---|---|
| Đơn giá bán nền | Giá bán trước các ưu đãi tách riêng trong giỏ | Đúng biến thể/chào bán và một đơn vị nào? |
| Tiền hàng trước giảm | Đơn giá nền nhân lượng thuộc phạm vi | Tính những dòng và lượng nào? |
| Giảm trực tiếp trên dòng | Ưu đãi gắn với hàng trên dòng | Căn cứ lượng, trần và thứ tự tính nào? |
| Giảm giỏ phân bổ | Phần giảm cấp giỏ được gắn lại cho dòng | Dòng nào đủ quyền, phân bổ theo cơ sở nào? |
| Tiền hàng sau giảm | Tiền trước giảm trừ các khoản giảm tiền hàng | Có giữ được tổng sau làm tròn không? |
| Phí giao trước giảm | Khoản giao hàng của phương án đã chọn | Thu cho kiện/nhóm giao/đơn nào? |
| Giảm phí giao | Phần giảm chỉ tác động phí giao | Có được chuyển phần dư sang tiền hàng không? |
| Phí giao phải trả | Phí giao trước giảm trừ giảm phí giao | Đã có địa chỉ và phương án giao để chốt chưa? |
| Khoản bổ sung | Thuế tách riêng, phụ phí hoặc dịch vụ được áp dụng | Đã tính trong đơn giá chưa, có bị cộng hai lần không? |
| Tổng thanh toán | Toàn bộ nghĩa vụ được khách xác nhận | Đồng tiền, phiên bản và mức chắc chắn nào? |
| Nguồn thanh toán | Tiền lấy từ ngân hàng, số dư hoặc nguồn khác | Nguồn nào đã thành công, đang chờ hay chỉ được chọn? |
| Còn phải thanh toán | Nghĩa vụ còn mở sau các khoản trả thành công hợp lệ | Đã trừ khoản được phân bổ cho đúng nghĩa vụ chưa? |

Trong toàn bộ ca chính, mọi số tiền dùng VND, đơn giá và phí đã có đầy đủ các thành phần thuế theo giả định, không cộng thuế thêm, không có phụ phí hay dịch vụ khác. Nếu bài toán thực tế có thuế tách riêng, nhóm phân tích phải bổ sung hợp đồng cơ sở tính và thứ tự áp dụng phù hợp. Không suy ra thuế bằng không từ việc một ví dụ không tách thuế thành một dòng.

### 2.1. Ba loại “giỏ” cần phân biệt

1. **Giỏ lưu:** có thể chứa hàng để xem sau, hàng hết bán hoặc lượng khách gõ chưa hợp lệ.
2. **Phạm vi khách chọn mua:** các dòng/lượng dùng để dự tính báo giá hiện tại.
3. **Phạm vi đơn đã được chấp nhận:** những dòng/lượng đã tạo cam kết giao dịch và có căn cứ tiền lịch sử.

Một dòng bị bỏ chọn không được tiếp tục góp vào ngưỡng mã giảm của phạm vi mua. Một dòng chưa đủ quyền mua có thể vẫn được giữ trong giỏ lưu để giải thích, nhưng không được âm thầm tính như hàng đã được nhận đơn. Ngược lại, dòng của đơn đã được chấp nhận không bị xóa khỏi lịch sử tính tiền chỉ vì sản phẩm hiện đã ngừng bán.

### 2.2. Dòng hợp lệ về giá chưa chắc mua được

Giá hợp lệ không chứng minh hàng còn khả dụng, được phép bán hay giao được tới địa chỉ. Kết quả tính tiền cần đi kèm kết quả quyền mua. Nếu giỏ chỉ hiển thị phần hợp lệ, phải ghi đó là tổng của phần nào; khách cần được lựa chọn trước khi hệ thống tự đổi phạm vi mua.

Ví dụ giỏ lưu có A và B, nhưng B không giao được tới nơi nhận. Có thể hiển thị “Tạm tính phần A đủ điều kiện: …; B chưa thể mua tại địa chỉ này”, thay vì dùng một tổng thấp hơn mà không giải thích B đã bị loại. Việc khách chấp nhận chỉ mua A là đầu vào mới, kéo theo việc tính lại ngưỡng và ưu đãi.

## 3. Tính theo một đường đi giải thích được

Trong mô hình đơn giản của bài, ưu đãi tiền hàng có hai lớp: giảm trực tiếp trên dòng, rồi giảm giỏ được phân bổ. Phí giao được tính và giảm riêng.

```text
G_i = số lượng × đơn giá bán nền của dòng i
L_i = giảm trực tiếp trên dòng i
B_i = G_i − L_i
C_i = giảm cấp giỏ phân bổ cho dòng i
N_i = B_i − C_i

G = tổng G_i
L = tổng L_i
B = tổng B_i
C = tổng C_i
N = tổng N_i = G − L − C

F_net = F_gốc − F_giảm
T = N + F_net + X
```

X là các khoản phải cộng thêm chưa nằm trong N hoặc F_net; ca chính đặt X = 0. T là tổng thanh toán. Các công thức này không quy định rằng mọi cửa hàng phải dùng cùng thứ tự ưu đãi. Chúng cho thấy: khi đã chọn một thứ tự, mọi màn hình và bằng chứng nghiệm thu phải dùng đúng thứ tự ấy.

### 3.1. Tính điều kiện và tính tiền là hai bước khác nhau

Một ưu đãi “10% cho giỏ từ 900.000đ” còn thiếu dữ kiện nếu chưa biết 900.000đ được xét trước hay sau giảm trực tiếp. Trong bài này, mã giảm giỏ xét B, tức tiền hàng **sau giảm trực tiếp, trước giảm giỏ**, không xét phí giao và không xét nguồn thanh toán. Do đó:

- B = 900.000đ: đủ ngưỡng nếu quy tắc là “từ 900.000đ”.
- B = 899.999đ: không đủ ngưỡng.
- B chưa xác định vì thiếu giá một dòng: chưa thể kết luận đủ quyền.

Giảm giỏ sau đó được tính trên các dòng đủ điều kiện. Nếu một số dòng không tham gia chương trình, cần chốt rõ chúng có góp vào ngưỡng hay không và có nhận phân bổ hay không. Không mặc định hai phạm vi này luôn trùng nhau.

### 3.2. Áp trần và quyền kết hợp đúng chỗ

Giảm 10% tối đa 50.000đ không tương đương trừ 50.000đ cho mọi giỏ đủ ngưỡng. Giỏ đủ điều kiện có cơ sở 300.000đ chỉ được giảm 30.000đ. Nếu quy tắc không cho số âm, phần giảm áp dụng không vượt cơ sở được phép giảm. Giá trị danh nghĩa chưa dùng hết của mã giảm không tự trở thành tiền của khách.

Tương tự, giảm phí giao 30.000đ cho phí 20.000đ chỉ giảm 20.000đ nếu chính sách không cho chuyển phần dư. Không trừ thêm 10.000đ vào tiền hàng chỉ vì công cụ nhận cùng một mã.

### 3.3. Không trừ một ưu đãi hai lần

Một trang sản phẩm có thể đã hiển thị đơn giá sau giảm trực tiếp. Nếu p_i đang là giá đã giảm, không lấy p_i nhân lượng rồi lại trừ cùng ưu đãi trực tiếp. Có hai cách biểu diễn đều có thể hợp lệ:

- Lưu đơn giá nền, tính và hiển thị khoản giảm riêng.
- Dùng giá sau giảm làm giá đầu vào của phép tính tiếp theo, đồng thời không trừ lại cùng khoản giảm.

Bài dùng cách thứ nhất để người học nhìn được toàn bộ đường tiền. Khi đối chiếu với một hệ thống khác, trước tiên phải dịch tên trường sang ý nghĩa, không so hai trường cùng tên mà khác cơ sở.

## 4. Phân biệt giảm giá, lợi ích và nguồn tiền

| Sự kiện hoặc lợi ích | Có giảm nghĩa vụ T trong chính sách mẫu không? | Cách giải thích và bằng chứng |
|---|---|---|
| Giảm trực tiếp đủ quyền trên A | Có | Giảm tiền hàng, gắn vào dòng A |
| Mã giảm giỏ hợp lệ | Có | Phân bổ mức giảm thực tế vào các dòng tham gia |
| Mã giảm phí giao hợp lệ | Có | Chỉ giảm khoản phí giao tương ứng |
| Khách dùng số dư đã sở hữu | Không | Là nguồn trả cho một phần T, không phải ưu đãi mới |
| Thẻ quà tặng được dùng như phương tiện thanh toán | Không, theo giả định này | Theo dõi phần sử dụng và hoàn lại nguồn riêng |
| Điểm được quy đổi thành khoản giảm trong chương trình | Có thể có | Chốt chương trình coi đó là giảm hay nguồn trả; không tính cả hai |
| Hoàn thưởng sẽ nhận sau khi đơn đạt điều kiện | Không giảm T hiện tại | Hiển thị lợi ích dự kiến riêng; không ghi đã giảm hoặc đã nhận |
| Quà tặng vật lý | Không tự đổi thành tiền giảm | Có dòng/quyền nhận quà và điều kiện riêng |
| Khoản được bên thanh toán giữ chỗ nhưng chưa thu | Không làm giao dịch thành đã trả đủ | Theo dõi trạng thái tiền, không trừ như khoản thu thành công |
| Giá tham chiếu cao hơn đơn giá bán | Không tự là một khoản trừ trong giỏ | Chỉ phục vụ so sánh nếu có căn cứ phù hợp |

Từ “miễn phí” cũng cần phạm vi. “Miễn phí giao tối đa 30.000đ” không phải miễn toàn bộ nếu phương án giao có phí 45.000đ. Trong trường hợp đó phí giao còn phải trả là 15.000đ, không phải 0đ.

### 4.1. Tiết kiệm hiển thị không phải số tiền còn phải trả

Một nhãn “Bạn tiết kiệm 164.000đ” cần nêu hoặc cho truy được cơ sở so sánh. Nếu 164.000đ đã gồm giảm trực tiếp, mã giỏ và giảm phí giao, không cộng thêm một nhãn “giảm hàng 154.000đ” vào 164.000đ để báo tổng tiết kiệm 318.000đ. Giảm hàng 154.000đ là thành phần con, không phải một ưu đãi thứ tư.

Cũng không lấy giá tham chiếu không cùng biến thể hoặc điều kiện mua để làm tổng trước giảm. Nếu giá niêm yết chỉ dùng để đối chiếu, cần trình bày tách với số tiền bán nền đang thực sự tính vào giỏ. Giá gạch ngang không được xuất hiện trong công thức thu tiền chỉ vì nó lớn hơn.

### 4.2. Tiền dự kiến khác tiền đã xác nhận

Một giỏ chưa có địa chỉ có thể tính được tiền hàng nhưng chưa chốt phí giao. Phản hồi đúng có thể là “Tiền hàng sau giảm: 846.000đ; phí giao xác định sau khi nhập địa chỉ”, không phải “Tổng thanh toán: 846.000đ” kèm một ghi chú quá nhỏ nói có thể cộng phí.

Một mã đang kiểm tra hạn mức không được đồng thời hiển thị “đã giảm 94.000đ” và cho xác nhận một tổng chắc chắn dựa trên khoản chưa có quyền. Cần nêu phần chờ xác định, hoặc chưa cho chốt tổng cho tới khi có quyết định. Lỗi kiểm tra ưu đãi không chứng minh khách không đủ điều kiện, cũng không chứng minh khách chắc chắn được hưởng.

## 5. Sản phẩm mẫu: một giỏ, hai lớp giảm và hai nguồn thanh toán

### 5.1. Dữ kiện đầu vào

Khách K mua từ một nhà bán, cùng một đồng tiền VND, gồm:

| Dòng | Mặt hàng | Lượng | Đơn giá bán nền | Tiền hàng trước giảm |
|---|---|---:|---:|---:|
| A | Áo đen cỡ M | 2 | 300.000đ | 600.000đ |
| B | Túi màu nâu | 1 | 400.000đ | 400.000đ |
| Tổng | | 3 đơn vị | | 1.000.000đ |

Chính sách mẫu được chốt trước khi giải:

1. A được giảm trực tiếp 10%; B không có giảm trực tiếp.
2. Mã `GIO10` giảm 10% tiền hàng sau giảm trực tiếp nếu B, tức cơ sở xét ngưỡng, từ 900.000đ. Cả A và B đều được góp ngưỡng và nhận phân bổ. Mã không áp lên phí giao.
3. Các ưu đãi trên được phép kết hợp theo đúng thứ tự giảm trực tiếp rồi mã giỏ.
4. Phương án giao đã chọn có phí gốc 40.000đ. Mã `SHIP10` giảm 10.000đ phí giao nếu tiền hàng sau mọi giảm từ 800.000đ. Không chuyển giảm phí giao sang tiền hàng.
5. Giá và phí đã có đầy đủ thành phần theo mô hình mẫu; X = 0. Không có dịch vụ tùy chọn khác.
6. Giảm giỏ được phân bổ tỷ lệ theo tiền hàng sau giảm trực tiếp của các dòng tham gia. Ca này không phát sinh phần lẻ VND.
7. Trước cam kết, thay lượng hoặc bỏ dòng phải tính lại các điều kiện và cần xác nhận tổng mới. Sau khi đơn đã được chấp nhận, trả/hủy được duyệt không truy thu lại ưu đãi của hàng giữ lại trong ca mẫu.
8. Sau giao, khách được chấp thuận trả một A. Phí giao 30.000đ đã thực hiện không hoàn theo chính sách mẫu. Các nhánh bỏ hàng trước đặt và trả hàng sau giao là độc lập, không cộng dồn.
9. Hệ thống nhận đơn nguyên giỏ: nếu không giữ đủ bất kỳ dòng nào ở điểm chấp nhận thì không nhận giỏ đó. Giỏ hiển thị không tự giữ tồn.

Ký hiệu B trong công thức là tổng cơ sở sau giảm trực tiếp; ký hiệu “dòng B” là túi. Khi đặc tả triển khai nên chọn tên khác nhau để tránh nhầm giữa biến tính toán và mã dòng, chẳng hạn `eligible_subtotal` và `line_B`.

### 5.2. Tính tiền hàng trước và sau giảm trực tiếp

| Thành phần | A | B | Tổng |
|---|---:|---:|---:|
| Tiền hàng trước giảm G_i | 600.000đ | 400.000đ | 1.000.000đ |
| Giảm trực tiếp L_i | 60.000đ | 0đ | 60.000đ |
| Cơ sở sau giảm trực tiếp B_i | 540.000đ | 400.000đ | 940.000đ |

Cơ sở 940.000đ đủ ngưỡng 900.000đ của `GIO10`. Tiền giảm giỏ C là 10% × 940.000đ = 94.000đ. Không tính 10% của 1.000.000đ vì chính sách đã chọn cơ sở sau giảm trực tiếp.

### 5.3. Phân bổ giảm giỏ và tính nghĩa vụ cuối

| Thành phần | A | B | Tổng |
|---|---:|---:|---:|
| Cơ sở phân bổ | 540.000đ | 400.000đ | 940.000đ |
| Giảm giỏ C_i | 54.000đ | 40.000đ | 94.000đ |
| Tiền hàng sau mọi giảm N_i | 486.000đ | 360.000đ | 846.000đ |
| Tổng giảm tiền hàng | 114.000đ | 40.000đ | 154.000đ |

Tiền hàng sau giảm 846.000đ đủ ngưỡng 800.000đ của `SHIP10`, nên phí giao thực trả là 40.000đ − 10.000đ = 30.000đ. Tổng thanh toán:

```text
T = 1.000.000 − 60.000 − 94.000 + 40.000 − 10.000
  = 846.000 + 30.000
  = 876.000đ
```

Có thể trình bày gọn ở giỏ:

| Nhãn khách thấy | Số tiền |
|---|---:|
| Tiền hàng trước ưu đãi | 1.000.000đ |
| Giảm trực tiếp sản phẩm | −60.000đ |
| Mã GIO10 | −94.000đ |
| Phí giao | 40.000đ |
| Mã SHIP10 | −10.000đ |
| **Tổng thanh toán** | **876.000đ** |

Nếu có nhãn tổng lợi ích, “Tổng ưu đãi áp dụng: 164.000đ” được tính từ 60.000đ + 94.000đ + 10.000đ. Cơ sở đối chiếu của số này là 1.040.000đ tiền hàng và phí giao trước ba ưu đãi. Không được nói đã giảm 164.000đ từ riêng tiền hàng 1.000.000đ rồi vẫn cộng phí giao 30.000đ: cách trình bày đó ngầm tính giảm phí giao hai lần.

### 5.4. Phân tách hai nguồn thanh toán

Khách chọn dùng số dư 176.000đ và trả 700.000đ qua ngân hàng. Chỉ sau khi từng nguồn được xác nhận theo quy trình thanh toán, chúng mới được ghi nhận là đã trả cho nghĩa vụ. Để phục vụ ca hoàn, giả định chính sách phân bổ nguồn của cửa hàng đã ghi nhận thành công như sau:

| Đối tượng phân bổ | Tổng thực trả | Từ số dư | Từ ngân hàng |
|---|---:|---:|---:|
| A chiếc thứ nhất | 243.000đ | 48.000đ | 195.000đ |
| A chiếc thứ hai | 243.000đ | 48.000đ | 195.000đ |
| B | 360.000đ | 80.000đ | 280.000đ |
| Phí giao thực trả | 30.000đ | 0đ | 30.000đ |
| **Tổng** | **876.000đ** | **176.000đ** | **700.000đ** |

Đây là dữ kiện phân bổ nguồn của ca mẫu, không phải công thức phân bổ mặc định cho mọi cửa hàng. Bất kể chọn cách nào, tổng mỗi hàng phải bằng tổng nguồn của hàng đó, tổng mỗi cột phải khớp khoản nguồn thực tế và phải có cách hoàn đúng phần đã dùng. Không tự suy ra ưu đãi 176.000đ từ một khoản đã trả bằng số dư.

Nếu số dư 176.000đ đã được xác nhận nhưng ngân hàng 700.000đ vẫn đang chờ, T vẫn là 876.000đ; đã trả thành công là 176.000đ và nghĩa vụ còn mở là 700.000đ. Không gọi đơn đã thanh toán đủ chỉ vì đã tạo yêu cầu thu 700.000đ.

### 5.5. Gói quy tắc đầu-cuối có thể bàn giao

Đầu ra mẫu không chỉ là con số 876.000đ. Nhóm bàn giao kèm bảng thành phần ở mục 5.3, phân bổ nguồn ở mục 5.4 và hợp đồng chuyển trạng thái dưới đây. Đặt mã báo giá Q1 cho giỏ phiên bản V1 gồm hai A/một B; R1 là mã yêu cầu nhận đơn, O1 là đơn được chấp nhận. Nhánh chính đủ tồn, hai nguồn được thu thành công, giao đủ rồi chấp thuận trả đúng một A; RT1 là lần trả, RF1 là nghĩa vụ hoàn của lượng đó. Các mã chỉ định danh ca mẫu, không yêu cầu kiến trúc cụ thể.

| Quy tắc | Cho trước và khi | Kết quả, bằng chứng phải bàn giao |
|---|---|---|
| TT-01 — Xác định quyền và tổng | V1 đủ dữ kiện, đủ quyền hai mã; khách yêu cầu báo giá | Q1 ghi G = 1.000.000đ; giảm dòng 60.000đ; giảm giỏ 94.000đ; phí gốc 40.000đ, giảm phí 10.000đ; T = 876.000đ. Hai nguồn chọn trả không làm đổi mức giảm 164.000đ |
| TT-02 — Chấp nhận | Khách xác nhận Q1/V1; quyền giá, ưu đãi và lượng còn hợp lệ tại quyết định nhận | R1 gắn đúng O1, lưu tổng cùng phân bổ lịch sử, bảo vệ lượng B không vượt quyền khả dụng. Nếu gửi lại R1 cùng nội dung, trả O1 và trạng thái hiện có, không tăng lượng giữ hoặc nghĩa vụ thu |
| TT-03 — Thu hai nguồn | O1 có nghĩa vụ 876.000đ; số dư đã xác nhận 176.000đ, ngân hàng mới được yêu cầu 700.000đ | Báo còn mở 700.000đ. Chỉ khi ngân hàng xác nhận thu thành công mới ghi tổng đã trả 876.000đ; lưu tham chiếu từng khoản và bảng nguồn tới từng đối tượng |
| TT-04 — Trả một lượng | O1 đã giao đủ, hai nguồn thu đủ; RT1 cho một A được chấp thuận, chưa hoàn trước đó | Tạo RF1 một lần cho 243.000đ, gồm 48.000đ số dư và 195.000đ ngân hàng; giữ nguyên ưu đãi của A/B còn giữ và phí 30.000đ theo chính sách mẫu |
| TT-05 — Hoàn chưa rõ | Phần RF1 số dư đã khôi phục 48.000đ, yêu cầu ngân hàng 195.000đ chưa có kết quả xác định | Nghĩa vụ tổng vẫn 243.000đ, đã hoàn được xác nhận 48.000đ, phần còn xử lý 195.000đ. Không gọi toàn bộ đã hoàn; nối lại tham chiếu hiện hữu khi đối soát, không tạo nghĩa vụ mới |
| TT-06 — Hoàn xong và lặp kết quả | Ngân hàng xác nhận thành công phần RF1 195.000đ rồi gửi lại cùng thông báo | Tổng hoàn 243.000đ một lần, số dư còn giữ 128.000đ, ngân hàng còn giữ 505.000đ, thu ròng 633.000đ. Lượng trả vẫn một A, không tăng theo số lần nhận thông báo |

Bằng chứng cho ca này gồm đầu vào V1, kết quả Q1, quyết định nhận O1, bảng phân bổ giảm/nguồn, các tham chiếu thu và hoàn cùng trạng thái từng nguồn. Khi nghiệm thu, phải lần được từ RT1 tới đúng lượng A rồi tới RF1; chỉ nhìn tổng 633.000đ không đủ phân biệt một khoản hoàn đúng với nhiều khoản sai tình cờ bù nhau.

**Bốn lựa chọn thiết kế và lý do:**

1. **Tách nghĩa vụ khỏi nguồn trả:** T giữ 876.000đ dù khách đổi cách trả. Nhờ vậy số dư 176.000đ không bị quảng cáo thành ưu đãi và đối soát thu không sửa đường tính giảm.
2. **Chốt thứ tự rồi phân bổ:** Giảm giỏ lấy 940.000đ làm cơ sở sau giảm trực tiếp; 94.000đ được gắn A 54.000đ và B 40.000đ. Điều này giải thích đồng thời tổng giỏ và quyền của một A 243.000đ, không phải chia lại khi phát sinh trả.
3. **Giữ căn cứ theo phiên bản:** Q1 thuộc hai A/một B; bỏ một A tạo V2 với 710.000đ. Lưu danh tính phạm vi ngăn phản hồi đến muộn hoặc xác nhận giỏ cũ làm khách trả theo tổng khác điều đang thấy.
4. **Tách nghĩa vụ hoàn và kết quả từng nguồn:** Hai đường hoàn có thể hoàn tất khác lúc. Theo dõi RF1 cùng phần nguồn cho phép báo đúng tiến độ, giữ giới hạn còn quyền hoàn và không nhân đôi khi một bên chưa rõ kết quả.

**Ngoại lệ cần chạy riêng:** Cho B chỉ còn một và khách khác đã nhận chiếc đó trước quyết định R1. Dù Q1 vẫn hiển thị 876.000đ, chính sách nhận nguyên giỏ buộc từ chối nhận phạm vi cũ; không thu hai nguồn và không giữ A treo. Nếu khách chọn chỉ mua hai A, trình giỏ mới 580.000đ rồi nhận xác nhận mới, không tự coi đó là O1 đã sửa. Nhánh này bắt đầu lại từ giỏ chưa nhận, không dùng chung trạng thái thu/hoàn của TT-03 đến TT-06.

## 6. Bỏ hàng trước cam kết khác trả hàng sau giao

### 6.1. Nhánh độc lập: khách bỏ một A trước khi đặt

Giỏ mới còn một A và một B:

| Thành phần | Kết quả |
|---|---:|
| Tiền hàng trước giảm | 300.000đ + 400.000đ = 700.000đ |
| Giảm trực tiếp A | 30.000đ |
| Cơ sở xét GIO10 | 670.000đ |
| Giảm giỏ | 0đ vì dưới 900.000đ |
| Tiền hàng sau giảm | 670.000đ |
| Giảm phí giao | 0đ vì dưới 800.000đ |
| Phí giao phải trả | 40.000đ |
| Tổng thanh toán mới | **710.000đ** |

Không lấy tổng cũ 876.000đ trừ 243.000đ để ra 633.000đ cho giỏ mới. Con số 243.000đ là giá trị phân bổ của một A **trong giao dịch cũ đủ điều kiện**, không phải khoản trừ bảo đảm cho mọi lần đổi giỏ.

Hệ thống phải giải thích rằng lượng thay đổi làm mất quyền của hai mã, hiển thị 710.000đ và nhận xác nhận mới trước khi tạo cam kết. Chỉ giảm số lượng hiển thị mà giữ nguyên hai mã dưới dạng “đã áp dụng” là kết quả sai, dù khách có vẻ được lợi.

### 6.2. Nhánh độc lập: khách bỏ B trước khi đặt

Giỏ chỉ còn hai A: tiền hàng trước giảm 600.000đ, giảm trực tiếp 60.000đ, tiền hàng sau giảm 540.000đ. Cả hai mã không đủ ngưỡng, nên tổng là 540.000đ + 40.000đ = **580.000đ**. Không lấy 876.000đ − 360.000đ = 516.000đ cho nhánh này.

### 6.3. Nhánh chính sau giao: trả một A của đơn đã mua

Đơn đã chấp nhận đủ hai A và một B với tổng 876.000đ; hai nguồn tiền đã trả đủ, hàng đã giao. Một A được chấp thuận trả, chưa có khoản hoàn trước đó. Chính sách mẫu bảo lưu ưu đãi đã phân bổ của hàng giữ lại và không hoàn phí giao đã thực hiện.

| Đối tượng | Trước trả | Sau khi hoàn một A thành công |
|---|---:|---:|
| A còn giữ | Hai A tổng 486.000đ | Một A giá trị 243.000đ |
| B còn giữ | 360.000đ | 360.000đ |
| Phí giao giữ lại | 30.000đ | 30.000đ |
| Nghĩa vụ hoàn tiền hàng | 0đ | 243.000đ |
| Tiền còn giữ của giao dịch | 876.000đ | **633.000đ** |

Quyền hoàn của A được hình thành từ 300.000đ − 30.000đ giảm trực tiếp − 27.000đ giảm giỏ = **243.000đ**. Không hoàn giá nền 300.000đ, không chạy lại ngưỡng `GIO10` trên giỏ còn lại và không trừ tiếp tiền nguồn số dư như thể đó là giảm giá.

Theo bảng phân bổ nguồn, hoàn một A gồm khôi phục 48.000đ về số dư và hoàn 195.000đ qua ngân hàng. Khi cả hai kết quả hoàn đã thành công, phần nguồn còn giữ là:

- Số dư: 176.000đ − 48.000đ = 128.000đ.
- Ngân hàng: 700.000đ − 195.000đ = 505.000đ.
- Tổng còn giữ: 128.000đ + 505.000đ = 633.000đ.

Các phép đối chiếu độc lập đều phải khớp: 243.000đ + 633.000đ = 876.000đ; 243.000đ = 48.000đ + 195.000đ; 633.000đ = 243.000đ của A giữ lại + 360.000đ của B + 30.000đ phí giao. Nếu một nguồn hoàn còn chưa rõ kết quả, chỉ được nói nghĩa vụ hoàn tổng cộng 243.000đ đang được xử lý theo từng nguồn, không khẳng định toàn bộ đã hoàn thành.

### 6.4. Hủy trước giao cũng cần một quyết định riêng

Hủy được duyệt sau khi đã thu tiền có thể tạo nghĩa vụ hoàn, nhưng chính sách phí giao có thể khác nhánh đã giao. Nếu phí giao chưa thực hiện được hoàn toàn bộ, cần tính và ghi riêng khoản đó; không lấy kết luận “không hoàn 30.000đ” của nhánh trả sau giao áp cho mọi lần hủy.

Đơn COD chưa có khoản thu thành công thì giảm nghĩa vụ cần thu khi hủy phần chưa giao, không gọi đó là “hoàn tiền” đã diễn ra. Nếu chỉ hủy một dòng, trạng thái của dòng còn tiếp tục không bị đổi thành đã hủy toàn bộ. Cần tách lượng hủy, lượng đã giao, tiền đã thu và phần nghĩa vụ còn mở.

## 7. Phân bổ và làm tròn để tổng không đổi khi chia nhỏ

### 7.1. Tại sao không chỉ lưu tổng giảm của giỏ?

Tổng giảm 94.000đ đủ để trình bày một số ở cuối giỏ, nhưng chưa đủ để trả lời: trả một A được hoàn bao nhiêu, B còn giữ ưu đãi nào, một phần đã hủy cần giảm nghĩa vụ bao nhiêu. Cần ghi phần giảm của từng dòng và quy tắc chia theo lượng khi xử lý từng phần.

Một hợp đồng phân bổ phải xác định:

- Những dòng nhận phân bổ và cơ sở trọng số.
- Mức giảm thực tế sau khi xét trần, quyền kết hợp và phần cơ sở không được âm.
- Đơn vị nhỏ nhất dùng để ghi tiền.
- Cách xử lý phần dư và tiêu chí lựa chọn ổn định.
- Cách chia tiếp khi dòng có nhiều đơn vị, nhiều đợt hủy/trả.
- Dữ kiện lịch sử dùng để tái hiện, không phụ thuộc thứ tự giao diện đang sắp xếp.

### 7.2. Ví dụ độc lập có phần dư

Giỏ khác có ba dòng X, Y, Z, mỗi dòng 100.000đ, đều đủ quyền nhận một mã giảm cố định 10.000đ. Không phí hay ưu đãi khác. Phân bổ tỷ lệ cho ra 3.333,333…đ mỗi dòng. Nếu làm tròn xuống cả ba thì tổng chỉ 9.999đ; nếu làm tròn lên cả ba thì thành 10.002đ.

Giả định quy tắc phần dư ổn định cấp thêm một đồng cho dòng có mã nhỏ nhất trong các dòng cùng phần lẻ:

| Dòng | Trước giảm | Giảm phân bổ | Sau giảm |
|---|---:|---:|---:|
| X | 100.000đ | 3.334đ | 96.666đ |
| Y | 100.000đ | 3.333đ | 96.667đ |
| Z | 100.000đ | 3.333đ | 96.667đ |
| Tổng | 300.000đ | **10.000đ** | **290.000đ** |

Đổi vị trí thẻ X và Z không được chuyển một đồng đã phân bổ lịch sử từ X sang Z. Nếu trả X sau mua, căn cứ của X là 96.666đ trong giao dịch này, không phải một lần chia lại 10.000đ cho các dòng còn giữ.

### 7.3. Một dòng nhiều lượng và trả nhiều đợt

Ví dụ độc lập: một dòng ba đơn vị có tổng giá trị được hoàn 100.000đ. Chính sách chia thành 33.334đ, 33.333đ, 33.333đ theo thứ tự phân bổ đã lưu. Ba lần hoàn từng đơn vị phải cộng đúng 100.000đ, không làm tròn lại thành 33.334đ mỗi lần rồi hoàn 100.002đ.

Không nhất thiết phải gắn một đồng lẻ với một vật thể vật lý nếu hàng đồng nhất; có thể dùng quy tắc phân bổ theo số thứ tự xử lý và phần dư còn lại. Nhưng cách nào cũng phải tái hiện được, không vượt giá trị thực trả còn quyền hoàn, và không đổi kết quả khi cùng một sự kiện được gửi lại.

## 8. Từ báo giá đến chấp nhận và thu tiền

Một kết quả tiền nên mang danh tính của phạm vi mà nó mô tả: phiên bản giỏ, các dòng và lượng, người mua/nhóm quyền liên quan, địa chỉ hoặc vùng giao, phương án giao, mã ưu đãi, đồng tiền, thời điểm xét và phiên bản chính sách. Không cần đưa mọi dữ kiện nội bộ lên giao diện, nhưng phải truy được vì sao tổng là 876.000đ thay vì 710.000đ.

```mermaid
flowchart TD
    A["Khách chọn dòng và số lượng"] --> B["Xác định đúng chào bán, quyền mua và giá nền"]
    B --> C{"Đủ dữ kiện giá và giao?"}
    C -->|"Chưa"| D["Nêu phần tạm tính hoặc yêu cầu dữ kiện"]
    C -->|"Đủ"| E["Tính giảm dòng và xét quyền giảm giỏ"]
    E --> F["Phân bổ giảm, tính phí và tổng thanh toán"]
    F --> G["Khách xác nhận phiên bản và tổng"]
    G --> H{"Giá, quyền ưu đãi và tồn còn hợp lệ?"}
    H -->|"Thay đổi"| I["Trình tổng hoặc phạm vi mới để xác nhận"]
    I --> G
    H -->|"Hợp lệ"| J["Chấp nhận đúng một đơn và ghi phân bổ lịch sử"]
    J --> K["Theo dõi từng nguồn thu và nghĩa vụ còn mở"]
    K --> L["Hủy hoặc trả được duyệt theo dòng và lượng"]
    L --> M["Tính nghĩa vụ hoàn từ thực trả gốc, xử lý đúng một lần"]
```

Sơ đồ mô tả trách nhiệm nghiệp vụ, không quy định một kiến trúc phần mềm cụ thể. Điểm quan trọng là kết quả “được chấp nhận” phải bảo vệ đồng thời phạm vi, quyền ưu đãi, lượng và tổng đã đồng ý. Không có khoảng mà hai yêu cầu đều được hứa cùng một đơn vị tồn cuối rồi mới sửa bằng cách báo khách “giá đã thay đổi”.

### 8.1. Tổng thay đổi thì khách đang đồng ý với điều gì?

Trong ca mẫu, báo giá 876.000đ là của hai A và một B. Nếu chỉ còn một A, tổng của giỏ mới là 710.000đ, không phải tổng cũ giảm cơ học một dòng. Hệ thống cần báo cả thay đổi phạm vi lẫn thay đổi ưu đãi và tổng mới. Một hộp thoại chỉ nói “giỏ đã cập nhật” không chứng minh khách đã biết mã nào bị bỏ và số phải trả mới là bao nhiêu.

Nếu giá giảm, chính sách có thể quy định có cần xác nhận lại hay không, nhưng phải rõ. Nếu giá tăng, mất ưu đãi hoặc phát sinh phí, không được tự thu thêm mà không có căn cứ chấp thuận phù hợp. Bài không dùng một quy tắc ngầm “chênh dưới mức nhỏ thì thu luôn”.

### 8.2. Khóa giá, giữ tồn và đã trả tiền là ba quyền độc lập

Một báo giá còn hạn không chứng minh đã giữ được B. Một giữ tồn không chứng minh khách được hưởng mã nếu quyền mã chưa được quyết định. Một yêu cầu thanh toán được tạo không chứng minh đã thu tiền thành công.

Đối với hàng cuối, cần xác định chính sách nhận nguyên giỏ hay cho mua phần còn lại. Trong mẫu nhận nguyên giỏ, nếu khách không được giữ B thì không tạo đơn chỉ có A bằng tổng cũ, không thu 876.000đ và không để lại một quyền giữ A treo không có mục đích. Nếu khách muốn chỉ mua A, đó là một phạm vi mới cần tính lại 580.000đ và xác nhận.

## 9. Cuộc đua, gửi lại và tiền đến muộn

### 9.1. Hai khách cùng thấy chiếc B cuối

Giả định tồn B khả dụng bằng một, A đủ hàng. Hai khách K1 và K2 đều đã thấy giỏ 876.000đ như nhau, không có giữ tồn trước đó. Khi hai yêu cầu nhận đơn cạnh tranh, chỉ một yêu cầu được cam kết đơn vị B. Yêu cầu còn lại không được nhận đơn nguyên giỏ và không bị thu tiền cho giỏ thất bại. Nếu hiển thị đề nghị mua riêng A, phải dùng tổng mới 580.000đ, không gọi đó là thực hiện tiếp đơn cũ.

Bằng chứng cần thu không chỉ là hai thông báo giao diện. Phải đối chiếu tổng lượng B đã được cam kết, số đơn được nhận, các khoản giữ còn hiệu lực và các khoản tiền đã thu. Hai màn hình cùng báo thành công nhưng sau đó một màn hình nhận thông báo hủy không phải bằng chứng tránh bán vượt.

### 9.2. Gửi lại yêu cầu không tạo thêm ưu đãi, đơn hoặc khoản thu

Một yêu cầu R1 với đúng phạm vi hai A và một B đã được chấp nhận thành O1, tổng 876.000đ. Khi R1 được gửi lại cùng nội dung, hệ thống trả về đúng O1 và trạng thái hiện có, không tính mã lần hai, không giữ thêm một B, không tạo O2 và không thu thêm 876.000đ.

Nếu cùng mã R1 nhưng lượng A đổi thành một, phải nhận diện nội dung không còn giống ý định gốc. Không tự trả thành công với tổng cũ cho nội dung mới, cũng không âm thầm sửa O1 đã nhận. Cần xử lý xung đột và yêu cầu ý định mới theo hợp đồng được đặc tả.

Chống lặp tại nhận đơn không tự đủ cho hoàn tiền. Yêu cầu trả một A, nghĩa vụ hoàn cho lượng đó và kết quả của từng nguồn hoàn cũng cần định danh. Một thông báo ngân hàng hoàn 195.000đ bị lặp không làm phần ngân hàng hoàn thành 390.000đ.

### 9.3. Tiền đến sau khi đơn đã hết quyền tiếp tục

Nhánh độc lập: O-LATE từng được nhận với tổng 876.000đ nhưng kết thúc vì hết hạn chờ tiền theo chính sách mẫu, lượng giữ được giải phóng. Sau đó ngân hàng thông báo đã thu một khoản cho O-LATE. Hệ thống phải ghi nhận sự thật về tiền đến và đối soát theo giao dịch, không bỏ qua vì đơn đã đóng.

Khoản tiền đến muộn không tự phục hồi tồn, không tự mở lại quyền mã và không tạo đơn mới thay khách. Cửa hàng cần xử lý nghĩa vụ liên quan đến khoản thu ngoài trạng thái mong đợi theo chính sách đã duyệt, theo dõi đến kết quả. Không báo “đã hoàn” chỉ vì đã tạo yêu cầu hoàn; khi kết quả chưa rõ cần giữ tham chiếu và kiểm tra giao dịch cũ, không phát sinh lệnh mới cho cùng nghĩa vụ một cách mù quáng.

### 9.4. Phản hồi tính tiền cũ không thắng giỏ mới

Khách đổi từ hai A xuống một A. Nếu phản hồi 876.000đ của phiên bản giỏ cũ đến sau phản hồi 710.000đ của phiên bản mới, màn hình phải giữ kết quả thuộc phiên bản hiện hành. Không dùng phản hồi mới đến gần nhất làm chân lý chỉ vì nó đến sau trên mạng.

Nút xác nhận phải gắn với phiên bản và tổng khách thực sự đang thấy. Nếu khách gửi xác nhận bản cũ, hệ thống cần nhận diện không còn là phạm vi hợp lệ và xử lý theo chính sách cập nhật, không thu số tiền của một ảnh giỏ đã lỗi thời.

## 10. Tiêu chí nghiệm thu có thể quan sát

Các ca dưới dùng chính sách mẫu, trừ những ca nêu rõ bộ dữ kiện độc lập. Mỗi ca chạy với trạng thái ban đầu riêng; không cộng lượng giữ, tiền hoặc các lần trả giữa các ca.

| Mã | Cho trước | Khi | Kết quả cần quan sát |
|---|---|---|---|
| CT-01 | Hai A, một B và đủ quyền cả ba ưu đãi | Tính giỏ | Tiền trước giảm 1.000.000đ; giảm hàng 154.000đ; phí thực trả 30.000đ; tổng 876.000đ |
| CT-02 | Cơ sở sau giảm trực tiếp đúng 900.000đ, mọi điều kiện khác đạt | Xét ngưỡng GIO10 | Đủ ngưỡng; dùng cơ sở đã định nghĩa, không xét phí giao hoặc nguồn trả |
| CT-03 | Cơ sở sau giảm trực tiếp 899.999đ | Xét GIO10 | Không đủ ngưỡng, không làm tròn lên 900.000đ để cấp quyền |
| CT-04 | Ca chính, khách bỏ một A trước nhận đơn | Tính lại | Tổng mới 710.000đ, hai mã không đủ ngưỡng; không hiển thị chúng là đã áp dụng |
| CT-05 | Ca chính, khách bỏ B trước nhận đơn | Tính lại | Tổng mới 580.000đ; không lấy 876.000đ trừ 360.000đ |
| CT-06 | Chưa có địa chỉ và chưa biết phí giao | Xem giỏ | Phân biệt tiền hàng đã tính và phí chưa rõ; không gọi riêng tiền hàng là tổng chắc chắn |
| CT-07 | Tổng 876.000đ; khách chọn số dư 176.000đ | Hiển thị nguồn trả | Tổng nghĩa vụ vẫn 876.000đ; phần còn qua ngân hàng 700.000đ; số dư không cộng vào tiền giảm |
| CT-08 | Số dư đã trả 176.000đ, ngân hàng còn chờ | Đọc trạng thái đơn | Chưa thanh toán đủ; nghĩa vụ còn mở 700.000đ, không trừ khoản chờ như đã thu |
| CT-09 | Ví dụ phí gốc 20.000đ, mã giao tối đa 30.000đ và không chuyển phần dư | Tính phí | Giảm 20.000đ, phí thực trả 0đ, không sinh giảm hàng thêm 10.000đ |
| CT-10 | Ví dụ X/Y/Z và mã giảm 10.000đ | Phân bổ rồi đảo thứ tự thẻ | Tổng giảm đúng 10.000đ, tổng còn 290.000đ; phần dư không đổi theo cách sắp thẻ |
| CT-11 | Hai khách tranh một B, chính sách nhận nguyên giỏ | Cùng nhận đơn | Tối đa một B được cam kết; yêu cầu thua không có khoản thu hoặc đơn một phần tự phát |
| CT-12 | R1/O1 đã được nhận với tổng 876.000đ | Gửi R1 cùng nội dung lần nữa | Cùng O1, không thêm giữ, không thêm thu, không áp giảm trùng |
| CT-13 | R1 đã dùng cho hai A và một B | Gửi R1 nhưng đổi A thành một | Phát hiện xung đột; không sửa giao dịch cũ bằng nội dung mới |
| CT-14 | Đơn chính đã trả đủ, giao đủ và cho trả một A | Chấp thuận nghĩa vụ hoàn | Tổng nghĩa vụ 243.000đ; phần nguồn 48.000đ và 195.000đ; ưu đãi hàng giữ lại không tính lại |
| CT-15 | Nghĩa vụ hoàn ca CT-14 đã có kết quả cả hai nguồn thành công | Nhận kết quả ngân hàng lặp | Tổng hoàn vẫn 243.000đ; thu ròng 633.000đ; phần ngân hàng không tăng thêm |
| CT-16 | Hoàn một A chưa rõ kết quả ngân hàng, số dư đã khôi phục | Xem trạng thái và thử lại | Thể hiện tiến độ từng nguồn, không gọi toàn bộ đã hoàn; không tạo nghĩa vụ thứ hai |
| CT-17 | O-LATE đã kết thúc rồi tiền đến | Nhận kết quả thanh toán | Ghi đúng khoản tiền đến, không phục hồi đơn/tồn; theo dõi nghĩa vụ xử lý tiền tới kết quả |
| CT-18 | Phiên bản mới một A/một B đã tính 710.000đ | Phản hồi cũ 876.000đ đến sau | Giao diện và xác nhận không bị ghi đè bởi kết quả của phiên bản cũ |

Với các ca tiền, bằng chứng nên gồm bảng từng dòng, tổng giảm theo loại, phí, tổng nghĩa vụ, trạng thái nguồn và phân bổ hoàn. Ảnh cuối màn hình chỉ có “Thành công” không đủ giải thích chênh một đồng hoặc một khoản hoàn đang chờ.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách đặc tả lại |
|---|---|---|
| Dùng “tạm tính” cho cả tiền trước giảm và sau giảm | Hai màn hình có vẻ mâu thuẫn dù dùng khác cơ sở | Đặt nhãn và định nghĩa riêng cho từng tầng tiền |
| Lấy giá tham chiếu nhân lượng làm tiền hàng nền | Phóng đại giá trị trước giảm, sai đường tiền | Dùng đúng giá bán áp dụng; so sánh tham chiếu ở lớp giải thích riêng |
| Trừ giảm trực tiếp vào đơn giá đã giảm | Đếm ưu đãi hai lần | Ghi rõ cơ sở từng trường và dấu vết khoản giảm đã được áp |
| Xét ngưỡng bằng tổng gồm phí giao dù quy tắc chỉ xét hàng | Cấp mã sai quyền | Đặc tả ngưỡng, tập góp ngưỡng và tập nhận giảm riêng |
| Tính số dư hoặc thẻ quà tặng vào “tiền được giảm” | Lợi ích bị thổi phồng, quyền hoàn nguồn bị mất | Tách nghĩa vụ giao dịch với nguồn dùng để thanh toán |
| Gộp giảm phí giao vào giảm hàng rồi vẫn trừ lại trên phí | Tổng phải trả thấp hơn đúng một lần giảm phí | Mỗi khoản giảm có một thành phần đích và chỉ ghi một lần |
| Giữ nguyên mã khi khách đổi lượng | Tổng không còn phản ánh quyền hiện tại | Tính lại trước cam kết, giải thích mất mã và xác nhận tổng mới |
| Chỉ lưu tổng giảm cuối giỏ | Không biết hoàn đúng một chiếc là bao nhiêu | Lưu phân bổ dòng/lượng, phần dư và lịch sử nghĩa vụ hoàn |
| Tính lại ưu đãi hiện tại khi xử lý trả sau mua | Khách được hoàn thừa hoặc thiếu so với thực trả | Bám căn cứ lịch sử và chính sách xử lý sau cam kết đã chọn |
| Coi tạo yêu cầu thu/hoàn là đã thành công | Báo đã trả hoặc đã hoàn khi tiền chưa rõ | Tách nghĩa vụ, yêu cầu xử lý và bằng chứng kết quả từng nguồn |
| Gửi lại thì chạy như lần mua mới | Nhân đôi đơn, giữ tồn, ưu đãi hoặc thu tiền | Nhận diện cùng ý định và nội dung; xung đột phải được phát hiện |
| Cho phản hồi đến muộn ghi đè tổng mới | Khách xác nhận một phạm vi nhưng bị thu theo phạm vi khác | Gắn báo giá với phiên bản, loại kết quả cũ và kiểm lại khi xác nhận |

Không phải mọi sai số đều sửa bằng cách thêm một dòng “điều chỉnh”. Nếu chưa giải thích được nó phát sinh ở đâu, một dòng điều chỉnh chỉ che đi phép trừ hai lần hoặc mất phần dư. Trước tiên cần chứng minh từng khoản thuộc đúng thành phần, rồi mới áp dụng quy tắc điều chỉnh được phê duyệt nếu thật sự cần.

## Bài thực hành

### Bài 1. Tính tổng và gọi đúng tên từng khoản

Một giỏ khác có hai bình C, mỗi bình 250.000đ, và một túi D giá 200.000đ. C được giảm trực tiếp 10%, D không giảm trực tiếp. Mã giỏ giảm cố định 65.000đ khi tiền hàng sau giảm trực tiếp từ 600.000đ; cả C và D đều nhận giảm theo tỷ lệ giá trị sau giảm trực tiếp. Phí giao gốc 35.000đ, mã giao giảm 15.000đ khi tiền hàng sau mọi giảm từ 550.000đ. Các mã được kết hợp, giá/phí đã đủ các thành phần, không khoản cộng thêm. Số dư 105.000đ được chọn làm một nguồn thanh toán, phần còn lại qua ngân hàng. Trong ca này các tỷ lệ phân bổ đều ra số nguyên VND.

1. Tính tiền hàng trước giảm, giảm trực tiếp, cơ sở xét mã và giảm giỏ.
2. Tính phân bổ mã giỏ cho C và D, tiền hàng sau giảm, phí thực trả và tổng thanh toán.
3. Tính tổng ưu đãi, nói rõ cơ sở so sánh; phân biệt với số dư được dùng.
4. Tính phần còn qua ngân hàng nếu số dư đã được xác nhận; nếu ngân hàng còn chờ thì đơn đã trả đủ chưa?
5. Sau khi đơn đã trả đủ và giao đủ, khách được chấp thuận trả một C. Theo chính sách bảo lưu ưu đãi và không hoàn phí giao đã thực hiện, tính nghĩa vụ hoàn tiền hàng và tiền còn giữ. Chưa yêu cầu phân bổ hoàn theo nguồn vì đề không cung cấp quy tắc nguồn.

<details>
<summary>Tự đối chiếu bài 1</summary>

1. Tiền trước giảm là 2 × 250.000đ + 200.000đ = 700.000đ. Giảm trực tiếp C là 50.000đ. Cơ sở sau giảm trực tiếp là 650.000đ, đủ ngưỡng 600.000đ, nên giảm giỏ 65.000đ.
2. C có cơ sở 450.000đ, D 200.000đ. Mã phân bổ cho C là 45.000đ, D 20.000đ. Tiền hàng sau giảm C là 405.000đ, D 180.000đ, tổng 585.000đ. Đủ ngưỡng mã giao 550.000đ, nên phí thực trả 35.000đ − 15.000đ = 20.000đ. Tổng nghĩa vụ là **605.000đ**.
3. Tổng ưu đãi áp dụng là 50.000đ + 65.000đ + 15.000đ = **130.000đ**, so với 735.000đ tiền hàng và phí trước các ưu đãi. Số dư 105.000đ là tiền của khách dùng để trả, không cộng vào 130.000đ.
4. Còn qua ngân hàng 605.000đ − 105.000đ = **500.000đ**. Nếu mới chỉ số dư được xác nhận và ngân hàng còn chờ, đơn chưa trả đủ; nghĩa vụ còn mở 500.000đ. Không dùng trạng thái “đã tạo yêu cầu” thay kết quả thu thành công.
5. Hai C thực trả 405.000đ nên một C có quyền hoàn **202.500đ**. Tiền còn giữ sau hoàn thành công là 605.000đ − 202.500đ = **402.500đ**, gồm C giữ lại 202.500đ, D 180.000đ và phí giao 20.000đ. Không tự suy đoán số hoàn về ngân hàng hay số dư; cần hợp đồng và phân bổ nguồn gốc mới xác định được.

</details>

### Bài 2. So sánh đổi giỏ và trả sau mua

Dùng lại dữ kiện ca chính: hai A giá 300.000đ/chiếc, một B 400.000đ; A giảm trực tiếp 10%; `GIO10` giảm 10% trên tiền hàng sau giảm trực tiếp từ 900.000đ; phí giao 40.000đ, `SHIP10` giảm 10.000đ khi tiền hàng sau mọi giảm từ 800.000đ. Các mã kết hợp; tổng ban đầu 876.000đ. Sau cam kết, chính sách mẫu bảo lưu ưu đãi hàng giữ lại; trả sau giao không hoàn phí đã thực hiện. Các câu dưới là nhánh độc lập.

1. Khách bỏ một A trước nhận đơn. Tính tổng mới, chỉ rõ mã nào còn quyền áp dụng và cần thông báo gì.
2. Khách mua đủ giỏ, trả đủ và giao đủ rồi được chấp thuận trả một A. Tính nghĩa vụ hoàn và số còn giữ sau hoàn thành công.
3. Giải thích vì sao hai kết quả về phần còn lại không bằng nhau, dù cuối cùng khách cùng giữ một A và một B.
4. Một phản hồi 876.000đ của giỏ cũ đến sau kết quả giỏ mới 710.000đ. Nêu kết quả giao diện và xác nhận đúng.

<details>
<summary>Tự đối chiếu bài 2</summary>

1. Giỏ mới có tiền trước giảm 700.000đ, giảm trực tiếp 30.000đ, cơ sở 670.000đ. `GIO10` không đủ 900.000đ; tiền hàng sau giảm 670.000đ cũng không đủ ngưỡng 800.000đ của `SHIP10`. Phí phải trả 40.000đ, tổng mới **710.000đ**. Phải nói lượng đổi làm mất hai mã, cho thấy tổng mới và nhận xác nhận đúng phạm vi trước giao dịch.
2. Một A trong đơn đã mua có thực trả phân bổ 243.000đ, nên nghĩa vụ hoàn **243.000đ**. Sau thành công, phần còn giữ **633.000đ**. Không kiểm lại ngưỡng mã trên phần còn giữ để truy thu theo một chính sách không có trong đề.
3. 710.000đ là giá của một ý định mua mới chưa có quyền lịch sử; 633.000đ là phần của giao dịch đã được nhận và trả đủ, sau một khoản hoàn dựa trên phân bổ cũ. Số hàng vật lý còn giữ giống nhau không xóa sự khác nhau về thời điểm, điều kiện và cam kết ưu đãi. Cả hai kết quả chỉ đúng trong chính sách đã nêu, không phải quy tắc hoàn bắt buộc cho mọi cửa hàng.
4. Giữ kết quả thuộc phiên bản mới, không ghi đè bằng phản hồi cũ. Nút xác nhận gắn với giỏ một A/một B và tổng 710.000đ. Yêu cầu xác nhận phiên bản cũ phải được phát hiện và xử lý theo hợp đồng cập nhật, không tự thu theo ảnh giỏ đã lỗi thời.

</details>

### Bài 3. Thiết kế kết quả cho chiếc cuối và hoàn theo hai nguồn

Ca độc lập có hai A giá nền 300.000đ/chiếc, một B giá 400.000đ; A giảm trực tiếp 10%, B không giảm trực tiếp. Mã giỏ giảm 10% tiền hàng sau giảm trực tiếp khi cơ sở từ 900.000đ; cả A/B góp ngưỡng và nhận phân bổ, không xét phí. Phí giao 40.000đ, giảm giao 10.000đ khi tiền hàng sau mọi giảm từ 800.000đ. Các mã kết hợp theo thứ tự trên; giá/phí đã đủ thành phần, không khoản cộng thêm, tổng giỏ là 876.000đ. Chính sách nhận nguyên giỏ; trước nhận nếu khách chọn phạm vi khác phải tính lại và xác nhận mới, sau giao bảo lưu ưu đãi phần giữ và không hoàn phí đã thực hiện. A đủ tồn; B chỉ còn một; xem giỏ không giữ tồn. K1 và K2 đều gửi yêu cầu nhận giỏ hai A/một B. Giả định K1 thắng và được nhận thành O1; các nguồn của O1 đã trả thành công theo phân bổ mẫu: mỗi A 243.000đ gồm 48.000đ số dư + 195.000đ ngân hàng; B 360.000đ gồm 80.000đ số dư + 280.000đ ngân hàng; phí giao 30.000đ từ ngân hàng. Sau giao, một A được chấp thuận trả; chưa hoàn khoản nào. Yêu cầu hoàn nguồn số dư thành công nhưng kết quả ngân hàng chưa rõ.

1. Nêu kết quả phải quan sát cho K2 và các đại lượng cần đối chiếu, không chỉ thông báo.
2. K1 gửi lại đúng yêu cầu nhận đơn ban đầu. Nêu kết quả đúng và điều không được phát sinh.
3. K1 dùng lại mã yêu cầu đó nhưng đổi lượng A thành một. Nêu cách phân loại và ranh giới với O1.
4. Tính nghĩa vụ hoàn một A, kết quả từng nguồn và trạng thái khách nên thấy khi ngân hàng chưa rõ.
5. Sau đó ngân hàng xác nhận hoàn thành công 195.000đ hai lần. Tính tổng hoàn, tiền còn giữ theo nguồn và cách kiểm chứng không hoàn trùng.

<details>
<summary>Tự đối chiếu bài 3</summary>

1. K2 không được nhận đơn nguyên giỏ vì B đã hết quyền khả dụng. Không tự nhận phần A, không thu cho giỏ thất bại và không để quyền giữ tạm không còn mục đích. Cần đối chiếu lượng B được cam kết tối đa một, số đơn nhận, lượng giữ còn hiệu lực và số tiền thực thu. Nếu K2 chọn mua riêng A, phải trình phạm vi mới với tổng 580.000đ và nhận xác nhận mới.
2. Trả đúng O1 và trạng thái hiện có. Không tạo đơn, giữ thêm B, áp ưu đãi thêm lần nữa, gia hạn quyền hoặc thu lại 876.000đ chỉ vì có lần gửi lại.
3. Đây không còn là cùng nội dung của yêu cầu gốc. Phát hiện xung đột ý định; không âm thầm đổi O1 đã nhận và không trả thành công cho lượng mới bằng tổng cũ. Muốn đổi mua cần quy trình ý định mới hoặc sửa đơn được cho phép riêng.
4. Nghĩa vụ hoàn **243.000đ**, gồm 48.000đ về số dư và 195.000đ qua ngân hàng. Số dư đã khôi phục 48.000đ, ngân hàng đang chờ/đối soát theo sự thật hiện có. Khách nên thấy tiến độ đó, chưa thấy toàn bộ 243.000đ là đã hoàn thành. Không tạo một nghĩa vụ hoàn ngân hàng thứ hai chỉ vì chưa biết kết quả của yêu cầu hiện tại.
5. Chỉ ghi một kết quả thành công 195.000đ cho đúng tham chiếu nguồn và nghĩa vụ. Tổng hoàn cả hai nguồn là **243.000đ**, không phải 438.000đ. Phần còn giữ từ số dư 128.000đ, từ ngân hàng 505.000đ, tổng **633.000đ**. Đối chiếu 48.000đ + 195.000đ = 243.000đ và 128.000đ + 505.000đ + 243.000đ = 876.000đ; lượng trả chỉ tăng một A, không tăng theo số lần thông báo.

</details>

### Bài 4. Thiết kế ngưỡng, phần dư và giới hạn nghĩa vụ theo nguồn

Một giỏ độc lập có X một chiếc giá nền 100.000đ, Y hai chiếc cùng chào bán giá nền 100.000đ/chiếc và Z một chiếc 50.000đ. Không giảm trực tiếp. Mã HANG10 giảm cố định 10.000đ nếu riêng X và Y đạt ngưỡng 300.000đ; Z không góp ngưỡng, không nhận giảm. Mã chỉ áp tiền hàng, cho kết hợp giảm giao. Phân bổ HANG10 theo giá trị X/Y; làm tròn xuống tới đồng, phần dư cấp cho dòng có phần lẻ lớn hơn. Phần Y sau giảm được chia đều cho hai chiếc và làm tròn xuống tới đồng; một đồng dư được cấp cho chiếc xử lý trước theo thứ tự đã lưu. Phí giao gốc 25.000đ; giảm giao 5.000đ nếu tiền hàng toàn giỏ sau giảm từ 340.000đ. Giá/phí đã đủ thành phần, không khoản cộng thêm; tất cả tiền VND.

Sau khi khách xác nhận, đơn được chấp nhận đủ phạm vi, đã thu đủ và giao đủ. Giả định đã lưu phân bổ nguồn hợp lệ: nguồn số dư trả 100.000đ, gồm X 20.000đ, toàn dòng Y 60.000đ và Z 20.000đ; ngân hàng trả phần còn lại của từng dòng và toàn phí giao. Hai chiếc Y cùng nhận 30.000đ số dư/chiếc. Chính sách trả sau giao bảo lưu ưu đãi phần giữ và không hoàn phí giao đã thực hiện; chưa có hoàn trước đó. Nhánh bỏ hàng trước nhận và nhánh trả sau giao dưới đây là độc lập.

1. Lập bảng X/Y/Z gồm tiền trước giảm, cơ sở xét HANG10, giảm phân bổ và tiền sau giảm; tính tổng ưu đãi trên cả hàng/phí, tổng nghĩa vụ và phần cần trả ngân hàng.
2. Nếu bỏ một Y trước nhận đơn, tính tổng mới, chỉ rõ quyền hai mã và nội dung cần xác nhận lại. Không dùng phân bổ của đơn đã mua cho nhánh này.
3. Nếu giữ nguyên đơn đã mua rồi chấp thuận trả một Y, tính nghĩa vụ hoàn tiền hàng, hoàn từng nguồn, tổng còn giữ và phần từng nguồn còn giữ sau cả hai đường hoàn thành công.
4. Thiết kế hai Given–When–Then cho việc nguồn số dư đã hoàn nhưng ngân hàng chưa rõ và việc ngân hàng gửi hai lần cùng kết quả thành công. Chỉ ra các mã/bằng chứng cần gắn với nghĩa vụ để không tăng lượng trả hay tạo hoàn trùng.

<details>
<summary>Đáp án gợi ý bài 4</summary>

1. X/Y góp ngưỡng 100.000đ + 200.000đ = 300.000đ, đủ quyền HANG10; Z không góp. X nhận 3.333đ, Y nhận 6.667đ vì phần lẻ Y lớn hơn và nhận một đồng dư sau làm tròn xuống. Tiền sau giảm X 96.667đ, Y 193.333đ, Z 50.000đ, tổng hàng 340.000đ. Đúng biên “từ 340.000đ” nên giảm phí 5.000đ, phí thực trả 20.000đ. T = **360.000đ**, tổng ưu đãi 15.000đ so với 375.000đ hàng/phí trước ưu đãi. Số dư 100.000đ là nguồn trả, phần ngân hàng **260.000đ**, không cộng số dư vào 15.000đ.
2. X/Y chỉ còn 200.000đ góp ngưỡng, không đủ 300.000đ; HANG10 không áp. Toàn giỏ X 100.000đ + một Y 100.000đ + Z 50.000đ = 250.000đ, không đủ ngưỡng giảm giao. Phí 25.000đ; tổng mới **275.000đ**. Cần thông báo bỏ một Y làm mất cả hai quyền và nhận xác nhận đúng phạm vi/tổng mới; không lấy 360.000đ trừ giá trị phân bổ một Y của giao dịch khác.
3. Theo quy tắc phần dư của Y, chiếc xử lý trước có thực trả 96.667đ, chiếc sau 96.666đ. Lần trả đầu hoàn **96.667đ**, gồm số dư 30.000đ, ngân hàng **66.667đ**. Sau cả hai kết quả thành công, còn giữ 263.333đ, gồm X 96.667đ + Y còn lại 96.666đ + Z 50.000đ + phí 20.000đ. Số dư còn giữ 70.000đ, ngân hàng còn giữ 193.333đ, tổng 263.333đ. Phân bổ phần dư đã lưu ngăn lần trả thứ hai lại nhận 96.667đ làm vượt tổng Y; không chạy lại ngưỡng để truy thu phần giữ.
4. GWT thứ nhất: Cho nghĩa vụ RF-Y1 gắn dòng Y/lượng một và tham chiếu hoàn nguồn; khi số dư đã khôi phục 30.000đ nhưng phần ngân hàng 66.667đ chưa rõ, hiển thị đã hoàn được xác nhận 30.000đ và còn xử lý 66.667đ, giữ RF-Y1 cùng tham chiếu cũ để đối soát. GWT thứ hai: Cho RF-Y1 chưa có thành công ngân hàng; khi nhận cùng kết quả 66.667đ hai lần, ghi một kết quả cho phần nguồn đó, tổng hoàn 96.667đ và lượng trả một Y. Bằng chứng gồm đơn/dòng, mã lần trả, lượng và phần thực trả còn quyền hoàn, mã nghĩa vụ, mã yêu cầu từng nguồn, giao dịch thu gốc và tham chiếu kết quả thực tế. Mã khác nhau cho hai nguồn không được hiểu là hai nghĩa vụ toàn số 96.667đ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “giảm phí giao 10.000đ” không được vừa cộng vào giảm hàng vừa trừ khỏi phí?
2. Tổng thanh toán có thay đổi không khi khách dùng thêm số dư làm nguồn trả, với các điều kiện giá/ưu đãi giữ nguyên?
3. Một mã còn hiệu lực nhưng điều kiện nhóm khách chưa xác định có được ghi là đã áp dụng không? Vì sao?
4. Tại sao bỏ một chiếc trước nhận đơn và trả một chiếc sau giao có thể tạo hai giá trị phần còn lại khác nhau?
5. Mục đích của phân bổ phần dư ổn định là gì khi khách trả từng chiếc qua nhiều đợt?
6. Nếu ngân hàng chưa xác nhận hoàn, vì sao không thể lấy trạng thái đơn “đã đóng” làm bằng chứng “đã hoàn đủ”?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Một quyền giảm phải có đúng thành phần đích và được ghi một lần. Cộng vào giảm hàng rồi tiếp tục giảm phí làm giảm nghĩa vụ hai lần cho một lợi ích; phải tách tổng giảm hàng và giảm phí hoặc dùng tổng ưu đãi có cơ sở hàng/phí đầy đủ.
2. Không. Nghĩa vụ thuộc hợp đồng mua; số dư chỉ thay phần còn cần trả qua nguồn khác. Chỉ các thay đổi có căn cứ về phạm vi, giá, ưu đãi hoặc phí mới làm T thay đổi, không phải bản thân chuyển cách trả.
3. Chưa được. Hiệu lực thời gian chỉ là một điều kiện; quyền nhóm chưa xác định không đồng nghĩa đạt hay không đạt. Phản hồi phải nêu chờ xác định, không chốt một tổng chắc chắn dựa trên quyền chưa có.
4. Trước nhận, giỏ mới phải xét lại ngưỡng và phạm vi hiện hành; sau nhận, quyền hoàn dựa trên thực trả lịch sử và chính sách đã cam kết. Cùng hàng còn giữ không xóa khác biệt về giao dịch và quyền đã hình thành.
5. Bảo toàn tổng dòng, tổng giảm và quyền thực trả qua các lần chia nhỏ. Nếu làm tròn lại độc lập cho mỗi lần, có thể hoàn thừa/thiếu; phải trừ phần đã xử lý và dùng phần dư được lưu, không để đổi thứ tự thẻ thay lịch sử.
6. Đóng vòng đời đơn không chứng minh giao dịch tiền đã hoàn thành. Phải có kết quả từng nguồn; chưa rõ thì giữ tham chiếu và đối soát, báo phần đã xác nhận cùng phần còn xử lý thay vì tạo lệnh toàn số mới.

</details>

## Checklist nghiệm thu

- [ ] Mỗi nhãn tiền nêu rõ phạm vi dòng/lượng, trước hay sau loại giảm nào và có gồm phí không.
- [ ] Đơn giá đầu vào đúng biến thể, nhà bán, đơn vị và ngữ cảnh; giá tham chiếu không được lấy để thu tiền.
- [ ] Thứ tự tính, tập góp ngưỡng, tập nhận phân bổ, biên bằng và trần giảm có dữ liệu kiểm thử cụ thể.
- [ ] Giảm trực tiếp đã nằm trong giá đầu vào không bị trừ lần nữa; giảm phí chỉ tác động đúng khoản phí.
- [ ] Tổng nghĩa vụ được tách khỏi số dư/thẻ quà tặng và khoản còn cần trả qua từng nguồn.
- [ ] Chưa đủ dữ kiện giao hoặc quyền mã thì phản hồi tách tạm tính/chờ xác định, không trình tổng chắc chắn giả.
- [ ] Tổng phân bổ giảm, từng dòng/lượng và phần dư đối chiếu khớp; đảo thứ tự hiển thị không đổi căn cứ lịch sử.
- [ ] Đổi phạm vi trước cam kết tính lại quyền mã và tổng; xác nhận gắn phiên bản, phản hồi cũ không ghi đè giỏ mới.
- [ ] Ca tranh chiếc cuối nhận nguyên giỏ không cam kết vượt tồn, không thu cho giỏ thất bại hoặc tự đặt phần còn lại.
- [ ] Gửi lại cùng yêu cầu/nội dung không tạo đơn, giữ hoặc thu trùng; đổi nội dung cùng mã được nhận diện xung đột.
- [ ] Hoàn từng phần bám thực trả lịch sử, chính sách phí và nguồn gốc; tổng còn giữ cộng hoàn đối chiếu với tổng đã thu.
- [ ] Kết quả từng nguồn thu/hoàn có tham chiếu và trạng thái thực; sự kiện lặp không tăng tiền hoặc lượng, chưa rõ không báo hoàn đủ.

## 11. Kết luận và gói bàn giao

“Tổng trước giảm”, “tiền được giảm” và “phải trả” không phải ba nhãn có thể thay thế tùy trang. Chúng là ba tầng trong một hợp đồng tiền, có phạm vi, cơ sở và thời điểm quyết định riêng. Một thiết kế tốt chứng minh được từ từng dòng tới tổng, từ tổng tới các nguồn đã trả, rồi từ lượng hủy/trả trở về phần tiền lịch sử tương ứng.

Gói bàn giao cho phát triển, kiểm thử và vận hành nên gồm từ điển thành phần tiền, thứ tự tính và xét quyền, chính sách phân bổ/làm tròn, bộ dữ liệu có kết quả mong đợi, hành vi khi đổi giỏ, điểm chấp nhận và bảng đối chiếu nguồn thu/hoàn. Với ca chính, bốn số kiểm tra nền tảng là **1.000.000đ tiền hàng trước giảm**, **164.000đ tổng ưu đãi trên cả hàng và phí**, **876.000đ tổng thanh toán**, và **243.000đ quyền hoàn một A sau mua**. Mỗi số chỉ đúng khi đi cùng cơ sở và chính sách đã nêu; bỏ cơ sở là bắt đầu mất khả năng giải thích tiền của khách.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây dùng để đối chiếu cách tách dữ liệu tiền và trạng thái giao dịch; tên trường, thứ tự giảm và phân bổ hai nguồn của bài là hợp đồng học tập giả định, không được suy thành mặc định của Shopify. Khi áp dụng, đọc phiên bản API và chính sách của hệ thống đang triển khai.

1. [Shopify Storefront API — CartCost](https://shopify.dev/docs/api/storefront/latest/objects/cartcost). Tra cứu định nghĩa từng trường chi phí giỏ và cờ ước tính để không dùng lẫn giá trị tổng với thành phần.
2. [Shopify GraphQL Admin API — Order](https://shopify.dev/docs/api/admin-graphql/latest/objects/order). Đối chiếu dữ liệu tổng đơn, giảm giá và các trường hiện tại sau thay đổi với căn cứ giao dịch ban đầu.
3. [Shopify GraphQL Admin API — Refund](https://shopify.dev/docs/api/admin-graphql/latest/objects/refund). Tra cứu liên hệ khoản hoàn với dòng được hoàn và các giao dịch tiền, thay vì chỉ dùng một nhãn tổng.
4. [Shopify Checkout UI Extensions — Cost API](https://shopify.dev/docs/api/checkout-ui-extensions/latest/target-apis/checkout-apis/cost-api). Tham khảo việc phân tách tiền hàng, phí giao, thuế và tổng khi hiển thị chi phí tại bước thanh toán.
