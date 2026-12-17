# Đối chiếu kết quả giao hàng với số tiền thực thu

> **Trọng tâm bài học:** Đối chiếu phần hàng thực giao có bằng chứng và quyền thu còn hiệu lực với các giao dịch tiền đã xác nhận ở đúng nghĩa vụ COD. **Nguyên tắc cốt lõi:** Không dùng số tổng khớp để che thiếu thu từng vận đơn; dữ liệu đến muộn, bản tin trùng và khoản hoàn phải được xử lý có lưu vết trước khi chốt kết luận.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn, lần giao và nghĩa vụ thu để chọn đúng một dòng đối chiếu.
- Tính số phải thu (E), thực thu xác nhận (A) và chênh lệch cho phần giao hợp lệ, không bù trừ tiền giữa các nghĩa vụ khác nhau.
- Kiểm chứng bảng kê COD bằng nhật ký quét mã, bằng chứng giao hàng, biên nhận và xác nhận tiền vào đúng nơi nhận.
- Xử lý giao một phần, bản tin gửi lại, cập nhật sai thứ tự và mất kết nối mà không nhân đôi tiền hoặc làm lùi kết quả giao.
- Thiết kế kết luận đối chiếu, trách nhiệm xử lý ngoại lệ và tiêu chí nghiệm thu cho dữ liệu thiếu, thu thiếu, thu thừa hoặc thu không có căn cứ.

Một vận đơn được cập nhật “giao thành công” chưa đủ để kết luận COD đã được thu đủ. Ngược lại, có một khoản tiền được ghi nhận cũng chưa chứng minh hàng đã được giao hợp lệ. Đối chiếu hai luồng bằng chứng này giúp bộ phận giao nhận, thu ngân và đối soát phát hiện đúng trường hợp cần xử lý, thay vì chỉ so hai tổng tiền cuối ngày.

Trong bài này, COD được hiểu là số tiền đơn vị vận chuyển được bên có thẩm quyền giao nhiệm vụ thu từ người nhận khi giao hàng. Các tình huống và số liệu đều là dữ liệu giả lập cho hàng hóa thông thường, có ủy quyền hợp lệ và hạch toán minh bạch. Quy tắc về chứng từ, người phê duyệt và thời hạn là chính sách vận hành của từng doanh nghiệp, không phải một chuẩn pháp lý được mặc định áp dụng cho mọi nơi.

## 1. Bối cảnh và ranh giới đối chiếu

Bài toán cần trả lời ở từng nghĩa vụ thu tiền:

1. Đã giao những hàng hóa nào, trong lần giao nào, với bằng chứng nào?
2. Theo điều kiện giao hàng và ủy quyền đang có hiệu lực, đáng lẽ phải thu bao nhiêu?
3. Đã thực sự thu bao nhiêu, bằng phương thức nào và có chứng cứ gì?
4. Khoản chênh lệch nằm ở dữ liệu, kết quả giao hàng, việc thu tiền hay việc gán tiền vào vận đơn?
5. Ai cần xử lý, cần bổ sung bằng chứng gì và khi nào có thể chốt?

Đây là đối chiếu **kết quả giao với tiền thu từ người nhận**. Nó liên quan nhưng không đồng nhất với:

- **Bàn giao tiền:** tiền tài xế hoặc bưu tá đã nộp cho thu ngân, tiền thu ngân đã nhận và trách nhiệm giữ tiền còn lại.
- **Chuyển trả COD:** tiền đơn vị vận chuyển chuyển cho bên gửi theo kỳ thanh toán.
- **Tính phí dịch vụ:** cước, phụ phí, phí thu hộ, bồi thường và các khoản khấu trừ có căn cứ.

Một vận đơn có thể đã thu đủ từ người nhận nhưng tiền vẫn còn ở người giao. Khi đó bước đối chiếu trong bài có thể khớp, còn bước bàn giao tiền chưa hoàn tất. Không dùng cước hoặc khoản phải chuyển trả ròng cho bên gửi để thay thế số COD phải thu tại cửa người nhận.

## 2. Chọn đúng đối tượng và độ chi tiết

### 2.1. Không coi đơn hàng, kiện hàng, vận đơn và lần giao là một

| Đối tượng | Ý nghĩa trong đối chiếu | Sai lầm cần tránh |
|---|---|---|
| Đơn hàng | Cam kết mua bán và tập hàng cần thực hiện; có thể tách thành nhiều phần giao | Lấy toàn bộ COD của đơn để đối chiếu với từng kiện |
| Kiện hàng | Đơn vị vật lý được đóng gói, quét mã và bàn giao | Cứ quét một kiện là phát sinh thêm một khoản phải thu |
| Vận đơn | Hồ sơ vận chuyển gắn với phạm vi hàng và điều kiện vận chuyển xác định | Giả định một vận đơn luôn tương ứng một đơn hoặc một kiện |
| Lần giao | Một lần thực hiện giao tại một thời điểm, có kết quả và bằng chứng riêng | Cộng nghĩa vụ thu tiền qua mọi lần giao lại, kể cả lần thất bại |
| Nghĩa vụ thu COD | Phạm vi tiền được ủy quyền thu cho phần hàng đủ điều kiện | Dùng số lần quét hoặc số bản ghi trạng thái làm số khoản phải thu |
| Giao dịch thu tiền | Một lần nhận tiền có số tiền, phương thức, người nhận tiền và mã tham chiếu | Coi mỗi lần đồng bộ cùng một giao dịch là một lần thu mới |

Một vận đơn có thể có nhiều lần giao và nhiều giao dịch thu; một giao dịch chuyển khoản có thể cần phân bổ cho nhiều nghĩa vụ thu. Mối quan hệ thực tế phải được mô tả rõ, không suy ra từ việc các mã trông giống nhau.

**Ví dụ:** đơn `DH-1001` gồm hai kiện `K-101`, `K-102`, được lập thành hai vận đơn. COD đã được bên có thẩm quyền phân bổ là 700.000 đồng và 500.000 đồng. Hôm nay chỉ kiện thứ nhất giao thành công. Nếu điều kiện giao một phần đã được chấp thuận, kỳ này có thể phát sinh nghĩa vụ thu 700.000 đồng, không phải 1.200.000 đồng và cũng không phải 1.200.000 đồng cho mỗi kiện.

Nếu doanh nghiệp chỉ cho phép giao cả bộ và không có phân bổ COD hợp lệ, người giao không được tự chia tiền theo số kiện hoặc theo khối lượng. Hồ sơ phải vào ngoại lệ trước khi xác nhận giao một phần và thu tiền theo một mức tự đặt.

### 2.2. Độ chi tiết của một dòng đối chiếu

Độ chi tiết nên đủ để xác định đồng thời:

> Nghĩa vụ thu được ủy quyền + phần hàng thực giao + lần giao phát sinh việc thu + các giao dịch tiền được phân bổ vào đó.

Không nhất thiết mỗi giao dịch là một dòng kết luận riêng. Một nghĩa vụ 500.000 đồng có thể được thanh toán bằng 200.000 đồng tiền mặt và 300.000 đồng chuyển khoản đã xác nhận. Dòng đối chiếu cần hiển thị hai thành phần nhưng chỉ kết luận một lần cho nghĩa vụ 500.000 đồng.

Ngược lại, hai vận đơn khác nhau có thể cùng được thanh toán bằng một chuyển khoản 900.000 đồng. Phải lưu phân bổ, chẳng hạn 400.000 đồng cho vận đơn thứ nhất và 500.000 đồng cho vận đơn thứ hai. Chỉ biết tổng chuyển khoản mà chưa xác định được phân bổ thì không được tự đánh dấu cả hai vận đơn đã thu đủ.

## 3. Dựng hai vế từ bằng chứng vận hành

### 3.1. Vế hàng hóa: xác định kết quả giao có hiệu lực

Không lấy riêng nhãn trạng thái mới nhất để tính COD. Một kết luận giao hàng cần xem các dữ liệu liên quan:

- Nhật ký quét mã: mã kiện, loại thao tác, người thao tác, điểm tác nghiệp, thời điểm thực hiện và thời điểm hệ thống nhận.
- Hồ sơ lần giao: mã lần giao, các kiện hoặc dòng hàng thuộc lần giao, kết quả, lý do không giao và phần hàng thực nhận.
- Bằng chứng giao hàng: xác nhận nhận hàng theo quy trình, số lượng, chứng từ hoặc tham chiếu bằng chứng; trường hợp giao một phần cần biết phần nào được nhận và phần nào tiếp tục vận chuyển hoặc hoàn.
- Các chỉnh sửa có thẩm quyền: phiên bản kết quả cũ, phiên bản thay thế, lý do và người phê duyệt.

Quét “đến điểm giao” không phải bằng chứng giao thành công. Quét tại kho cũng không làm phát sinh việc thu từ người nhận. Với giao nhiều kiện, phải xác định kiện nào thực giao, không dùng kết quả của một kiện để suy ra tất cả kiện trong đơn đã giao.

### 3.2. Vế tiền: phân biệt số phải thu với số thực thu

Các trường tiền cần có tên và ý nghĩa riêng:

| Đại lượng | Câu hỏi trả lời | Nguồn cần kiểm tra |
|---|---|---|
| COD được ủy quyền | Được phép yêu cầu người nhận trả bao nhiêu theo điều kiện đang hiệu lực? | Yêu cầu thu hộ, thay đổi được duyệt, phân bổ cho phần hàng |
| COD phải thu theo kết quả giao | Với phần hàng đã giao hợp lệ trong phạm vi đối chiếu, phát sinh bao nhiêu tiền phải thu? | Kết quả giao hợp lệ kết hợp ủy quyền |
| Tiền thực thu đã xác nhận | Đã nhận bao nhiêu tiền từ người nhận, có chứng cứ đủ theo quy trình? | Biên nhận thu, xác nhận giao dịch, bằng chứng liên quan |
| Tiền đã hoàn | Đã thực trả lại bao nhiêu, vào đâu, căn cứ nào? | Quyết định hoàn và bằng chứng hoàn thành |
| Tiền đã bàn giao | Người đang giữ tiền đã nộp cho đầu mối nhận tiền bao nhiêu? | Bảng kê nộp tiền và xác nhận nhận tiền |
| Tiền đã chuyển trả bên gửi | Đơn vị vận chuyển đã thanh toán cho bên gửi bao nhiêu? | Lệnh chuyển trả và giao dịch được xác nhận |

Nhập một con số vào ô “đã thu” là một khai báo cần kiểm chứng, không tự làm nó trở thành bằng chứng tiền đã vào tài khoản. Ảnh chụp lệnh chuyển khoản do người nhận đưa ra có thể hỗ trợ tra soát, nhưng không tự thay thế xác nhận nhận tiền vào đúng tài khoản hoặc xác nhận của đơn vị thanh toán theo chính sách doanh nghiệp.

Với tiền mặt, biên nhận theo vận đơn và kiểm đếm bàn giao hỗ trợ các kết luận khác nhau. Nếu biên nhận đều ghi đủ nhưng tổng tiền bàn giao thiếu, chưa được tự gán thiếu tiền cho một vận đơn bất kỳ. Cần mở ngoại lệ bàn giao tiền ở đúng người giữ tiền và kỳ bàn giao, đồng thời điều tra căn cứ trước khi sửa kết quả thu của từng vận đơn.

### 3.3. Vai trò của bảng kê COD

Bảng kê COD là mặt nhìn tổng hợp để đối chiếu, không phải nguồn có thể ghi đè mọi sự kiện gốc. Mỗi dòng nên truy ngược được đến:

- Phạm vi hàng và lần giao được tính.
- Phiên bản ủy quyền thu hộ đã dùng.
- Các giao dịch thu, phân bổ và hoàn tiền liên quan.
- Các ngoại lệ, bằng chứng và quyết định điều chỉnh.

Nếu bảng kê ghi “thu đủ” nhưng giao dịch bị trùng, hệ thống phải xác định lại số tiền theo chứng cứ hợp lệ. Không sửa tay số tổng để hai bên trông có vẻ khớp.

## 4. Cách tính và quy tắc kết luận

### 4.1. Xác định số phải thu

Gọi `E` là COD phải thu cho phạm vi đối chiếu. Thứ tự xác định:

1. Chọn đúng phạm vi hàng đã được xác nhận giao hợp lệ.
2. Lấy điều kiện thu hộ có hiệu lực và được ủy quyền cho phạm vi đó.
3. Kiểm tra khoản đã thanh toán trước, giảm giá, phí người nhận chịu và thay đổi giá đã được xử lý trong con số COD hay chưa.
4. Áp dụng phân bổ giao một phần nếu được cho phép.

Nếu hợp đồng dữ liệu quy định trường “COD còn phải thu” đã là số cuối cùng, sử dụng trường đó, không trừ tiền trả trước hoặc cộng phí giao hàng lần thứ hai. Nếu phải tính từ thành phần, có thể mô tả quy tắc nghiệp vụ như sau:

```text
COD phải thu cho phần giao hợp lệ
= Giá trị hàng thuộc phần đó
+ Khoản phí được phép thu từ người nhận cho phần đó
- Khoản đã thanh toán trước được phân bổ hợp lệ
- Giảm trừ đã được chấp thuận và có hiệu lực
```

Công thức chỉ áp dụng khi các thành phần chưa được tính sẵn vào nhau. Cần quy định rõ cách phân bổ phí một lần cho nhiều lần giao và cách làm tròn đến đơn vị tiền sử dụng, để tổng phân bổ không lớn hơn hoặc nhỏ hơn tổng được ủy quyền.

Với lần giao thất bại và chưa có phần hàng nào được nhận, `E = 0` trong mô hình thu khi giao của ví dụ bài này. Nếu có một dịch vụ riêng được phép thu phí dù giao không thành, phải thể hiện thành nghĩa vụ phí được ủy quyền riêng, không tự gắn vào COD hàng hóa.

### 4.2. Xác định số thực thu

Gọi `A` là tổng tiền thực thu đã xác nhận, sau loại bản sao kỹ thuật, được phân bổ hợp lệ vào phạm vi đang xét:

```text
A = Tổng các giao dịch thu duy nhất, đã xác nhận và được phân bổ
Δ = A - E
```

Một giao dịch chỉ được tính một lần, dù thiết bị gửi lại nhiều lần. Một khoản thu chưa xác định vận đơn phải nằm ở danh sách tiền chờ phân bổ, không rải đều vào các dòng đang thiếu. Phân bổ không làm phát sinh thêm tiền: tổng phân bổ của một giao dịch không được vượt số tiền giao dịch đã xác nhận.

Hoàn tiền là dòng tiền ra độc lập, có tham chiếu đến khoản thu và quyết định xử lý. Báo cáo có thể bổ sung `A ròng = A - tiền đã hoàn được xác nhận`, nhưng phải hiển thị cả thu gốc và hoàn. Không xóa khoản thu sai sau khi đã hoàn; cũng không kết luận đúng chỉ vì tiền ròng về 0 mà sự cố giao hàng hoặc việc thu không có căn cứ chưa được giải quyết.

### 4.3. Không nhầm “không có dữ liệu” với “bằng không”

| Tình huống dữ liệu | Cách hiểu |
|---|---|
| Lần giao thất bại; xác nhận không thu theo quy trình và không có giao dịch liên quan | Có căn cứ kết luận thực thu 0 trong phạm vi được kiểm tra |
| Giao thành công; thiết bị chưa đồng bộ dữ liệu tiền | Thực thu chưa biết, không mặc định 0 |
| Có ảnh thanh toán nhưng chưa xác nhận tiền nhận | Chờ xác minh tiền, không coi là đã thu đủ |
| Có tiền vào tài khoản nhưng chưa xác định nghĩa vụ | Tiền chờ phân bổ, chưa được dùng để đóng vận đơn |
| Mức COD thay đổi chưa có phê duyệt | Số phải thu chưa đủ căn cứ; không lấy mức mới để làm khớp |

### 4.4. Kết luận theo hai chiều, không chỉ theo dấu chênh lệch

| Điều kiện | Kết luận nghiệp vụ |
|---|---|
| Giao hợp lệ, đủ chứng cứ tiền, `A = E` | Khớp giao hàng và thu tiền trong phạm vi đang xét |
| Giao hợp lệ, `A < E`, dữ liệu đầy đủ | Thiếu thu; xác định nguyên nhân và trách nhiệm xử lý |
| Giao hợp lệ, `A > E`, dữ liệu đầy đủ | Thu thừa hoặc phân bổ sai; cần xác minh và xử lý có thẩm quyền |
| Không phát sinh nghĩa vụ thu nhưng có tiền liên quan | Thu không phù hợp kết quả giao hoặc gán nhầm tiền |
| Thiếu bằng chứng giao, thiếu xác nhận tiền hoặc thiếu ủy quyền | Chờ xác minh; chưa đủ điều kiện so khớp cuối cùng |
| Tổng tiền khớp nhưng phạm vi hàng giao sai | Ngoại lệ giao hàng; không được đóng hồ sơ chỉ bằng số tiền |

Không dùng sai số mặc định để bỏ qua chênh lệch. Trong ví dụ tiền VND nguyên đồng, chênh 1 đồng vẫn có giá trị khác 0. Nếu doanh nghiệp có chính sách xử lý khoản chênh nhỏ, đó phải là một quyết định minh bạch, có thẩm quyền và lưu vết, không phải quy tắc làm biến mất dữ liệu.

## 5. Quy trình đối chiếu trong một kỳ

### Bước 1: Chốt phạm vi và thời điểm dữ liệu

Ghi rõ đơn vị vận hành, tuyến hoặc nhóm người giao, ngày giao thực tế, mốc nhận dữ liệu và phương thức thanh toán được bao gồm. Phân biệt:

- **Thời điểm phát sinh:** lúc giao hàng hoặc nhận tiền thực tế.
- **Thời điểm ghi nhận:** lúc hệ thống nhận được dữ liệu.
- **Thời điểm chốt phiên bản bảng kê:** mốc dữ liệu được dùng để đưa ra kết luận.

Một giao dịch thu phát sinh trước mốc chốt nhưng đồng bộ sau mốc chốt không tự biến thành khoản thu mới của ngày tiếp theo. Nó là dữ liệu đến muộn, cần được gắn đúng lần giao và kỳ nghiệp vụ; cách điều chỉnh kỳ đã khóa phải được quy định riêng.

### Bước 2: Khôi phục diễn biến giao hàng

Ghép nhật ký quét và bằng chứng theo mã kiện, vận đơn và lần giao. Kiểm tra sự kiện bị gửi trùng, đến sai thứ tự hoặc bị sửa. Đừng chọn trạng thái chỉ dựa trên bản tin đến sau cùng.

Ví dụ: một bản tin “đang giao” phát sinh lúc 14:00 được đồng bộ lúc 18:10, trong khi bằng chứng “giao thành công” phát sinh lúc 16:00 đã tới hệ thống lúc 16:01. Bản tin cũ đến muộn không được kéo vận đơn về “đang giao”. Tuy vậy, chỉ sắp xếp theo đồng hồ thiết bị cũng chưa đủ nếu giờ thiết bị sai; cần xét mã lần giao, thứ tự sự kiện và bằng chứng theo quy tắc đã thống nhất.

### Bước 3: Xác lập nghĩa vụ thu hợp lệ

Đối chiếu phần hàng thực giao với ủy quyền. Xác định `E`; đánh dấu trường hợp chưa có phân bổ, thay đổi COD chưa được duyệt hoặc phần hàng không rõ ràng. Việc người giao tự ghi lý do “khách trả ít” không làm giảm `E`.

### Bước 4: Xác minh và phân bổ tiền

Kiểm tra mã giao dịch thu, biên nhận, tài khoản nhận hoặc người giữ tiền, phương thức và số tiền. Chỉ loại bản sao khi đủ căn cứ đó là cùng một giao dịch. Hai lần thu có số tiền giống nhau nhưng khác mã tham chiếu có thể là hai khoản tiền thật; cần xác minh, không tự xóa một khoản.

### Bước 5: Tính chênh lệch tại từng nghĩa vụ

Tính `A`, `E`, `Δ` cho từng dòng đủ điều kiện. Tách riêng các dòng thiếu dữ liệu. Sau đó mới tổng hợp theo người giao, tuyến, bưu cục hoặc kỳ. Báo cáo phải giữ được cả tổng thiếu và tổng thừa, không chỉ chênh lệch ròng.

### Bước 6: Mở và xử lý ngoại lệ

Mỗi ngoại lệ có mã hồ sơ, loại vấn đề, phạm vi ảnh hưởng, người phụ trách, bằng chứng cần bổ sung, hạn xử lý theo chính sách và lịch sử quyết định. Không mặc định mọi chênh lệch đều do người giao: nguồn lỗi có thể là ủy quyền sai, phân bổ sai, nhận tiền sai tài khoản, dữ liệu trùng hoặc bàn giao tiền thiếu.

Các hành động có thể gồm xác minh lại kết quả giao, bổ sung chứng cứ tiền, sửa liên kết phân bổ hoặc thực hiện hoàn tiền được duyệt. Việc thu bổ sung từ người nhận phải theo ủy quyền và quy trình liên hệ được phép; không coi màn hình “thiếu thu” là quyền tự động đòi tiền.

### Bước 7: Chốt có kiểm soát

Chỉ chốt dòng khi các nguồn cần thiết đã đủ và ngoại lệ được giải quyết theo thẩm quyền. Bảng kê cần nêu số dòng đã khớp, số đang chờ, tổng thiếu, tổng thừa và thời điểm chốt. Nếu doanh nghiệp cho phép chốt một phần, các dòng chưa giải quyết vẫn phải còn trong danh sách theo dõi; không đổi chúng thành “đã khớp” để hoàn thành kỳ.

Sau mốc khóa, dữ liệu đến muộn hoặc quyết định mới tạo phiên bản điều chỉnh có liên kết với bản cũ. Người đọc phải biết kết luận trước đây dựa trên dữ liệu nào và vì sao thay đổi.

### Luồng bằng chứng và điểm dừng khi chưa đủ căn cứ

```mermaid
flowchart TD
    A["Chọn phạm vi hàng và lần giao"] --> B["Ghép nhật ký quét và bằng chứng giao"]
    B --> C{"Đủ căn cứ giao và ủy quyền thu?"}
    C -->|Không| H["Chờ xác minh và giao người xử lý"]
    C -->|Có| D["Xác định COD phải thu E"]
    D --> F["Ghép giao dịch thu duy nhất và phân bổ"]
    F --> G{"Đủ xác nhận tiền và dữ liệu kỳ?"}
    G -->|Không| H
    G -->|Có| I["Tính A và chênh lệch từng nghĩa vụ"]
    I --> J{"Khớp tiền và đúng phạm vi hàng?"}
    J -->|Có| K["Chốt dòng với phiên bản bằng chứng"]
    J -->|Không| L["Mở ngoại lệ thiếu thu hoặc thu sai căn cứ"]
    L --> M["Xác minh và điều chỉnh hoặc hoàn có phê duyệt"]
    M --> N["Tính lại và chốt kết quả xử lý có lịch sử"]
    H --> B
```

Nhánh chờ xác minh không được đổi thành thiếu thu chỉ để đóng kỳ. Khi đủ chứng cứ mới quay lại đối chiếu; dữ liệu đến sau mốc khóa đi qua phiên bản điều chỉnh, không ghi đè bảng kê đã chốt.

## 6. Sản phẩm mẫu: tổng tiền dương vẫn có thiếu thu

### 6.1. Dữ kiện

Giả định kỳ đối chiếu dùng VND, chưa có hoàn tiền, không có phí tách riêng. Những con số COD dưới đây là số còn phải thu đã được ủy quyền, không cộng thêm cước. Chỉ tính giao dịch đã được xác nhận vào cột thực thu. Các dòng có đầy đủ bằng chứng giao, trừ điểm đến muộn được nêu riêng.

Đơn `DH-1001` được phép giao một phần, có hai kiện và hai vận đơn như bảng. Các đơn còn lại mỗi đơn chỉ có một kiện, một vận đơn. Mỗi dòng thể hiện một lần giao; `DH-1001` chưa hoàn tất toàn đơn vì kiện thứ hai chưa giao.

| Đơn / kiện / vận đơn | Lần giao và kết quả | COD của phần hàng theo ủy quyền | Phải thu kỳ này `E` | Thực thu xác nhận `A` | Ghi chú chứng cứ |
|---|---|---:|---:|---:|---|
| `DH-1001` / `K-101` / `VD-101` | `LG-101-1`: giao đủ kiện | 700.000 | 700.000 | 700.000 | Biên nhận `C-101`, tiền mặt |
| `DH-1001` / `K-102` / `VD-102` | `LG-102-1`: không gặp người nhận, không giao | 500.000 | 0 | 0 | Xác nhận không thu; kiện còn trong luồng giao lại |
| `DH-1002` / `K-201` / `VD-201` | `LG-201-1`: giao đủ | 300.000 | 300.000 | 280.000 | Biên nhận `C-201` và xác minh người nhận cùng xác nhận đã trả 280.000 |
| `DH-1003` / `K-301` / `VD-301` | `LG-301-1`: giao đủ | 450.000 | 450.000 | 450.000 | Giao dịch `C-301` xuất hiện hai bản đồng bộ, cùng mã nguồn |
| `DH-1004` / `K-401` / `VD-401` | `LG-401-1`: người nhận từ chối, không giao | 150.000 | 0 | 150.000 | Chuyển khoản `C-401` đã vào tài khoản, đã xác minh đúng người nhận và vận đơn; không có ủy quyền thu khi thất bại |
| `DH-1005` / `K-501` / `VD-501` | `LG-501-1`: giao đủ | 200.000 | 200.000 | 200.000 | `C-501` phát sinh 17:50, tới hệ thống 18:20 do mất mạng |

Mốc chốt sơ bộ là 18:00; bảng trên là phiên bản sau khi nhận và xác minh dữ liệu lúc 18:30. Tại 18:00, `VD-501` phải ở trạng thái chờ dữ liệu tiền, không được kết luận thiếu thu 200.000 đồng chỉ vì chưa thấy bản tin. Việc chọn 18:00 và 18:30 chỉ phục vụ ví dụ, không phải thời hạn vận hành chung.

### 6.2. Tính toán sau khi đủ dữ liệu

```text
Tổng phải thu E
= 700.000 + 0 + 300.000 + 450.000 + 0 + 200.000
= 1.650.000 đồng

Tổng thực thu A, sau loại đúng bản sao C-301
= 700.000 + 0 + 280.000 + 450.000 + 150.000 + 200.000
= 1.780.000 đồng

Chênh lệch ròng = 1.780.000 - 1.650.000 = +130.000 đồng

Thiếu thu cần xử lý: VD-201 = 20.000 đồng
Tiền thu không phù hợp kết quả giao: VD-401 = 150.000 đồng
```

Không được dùng 150.000 đồng của `VD-401` bù cho 20.000 đồng thiếu ở `VD-201`. Hai khoản có người nhận, căn cứ thu và cách xử lý khác nhau. Kết quả ròng dương 130.000 đồng không có nghĩa tuyến đã “thu dư nên không có vấn đề”.

Nếu cộng cả hai bản đồng bộ của `C-301`, tổng thực thu bị nâng sai lên 2.230.000 đồng. Ngược lại, nếu hai bản ghi có hai mã giao dịch ngân hàng khác nhau, không được dựa vào cùng số tiền 450.000 đồng để khẳng định là trùng; phải kiểm tra xem có hai lần thanh toán thật hay không.

### 6.3. Quyết định cho từng dòng

| Vận đơn | Kết luận phù hợp | Bước tiếp theo |
|---|---|---|
| `VD-101` | Khớp giao và thu cho phần đã giao | Giữ liên kết với đơn chưa hoàn tất; không đóng `VD-102` thay |
| `VD-102` | Không phát sinh COD trong lần giao này; không có tiền thu | Giữ COD 500.000 cho lần thực hiện tiếp theo nếu ủy quyền còn hiệu lực; không coi là thiếu thu hôm nay |
| `VD-201` | Thiếu thu 20.000 | Mở hồ sơ thiếu thu; xác minh nguyên nhân, quyết định thu bổ sung hoặc xử lý theo thẩm quyền |
| `VD-301` | Khớp sau loại bản sao có chứng cứ | Lưu dấu bản tin gửi lại; không tạo thu hay hoàn tiền mới |
| `VD-401` | Có tiền dù không phát sinh nghĩa vụ thu | Mở ngoại lệ; xác minh và thực hiện hoàn hoặc xử lý khác được ủy quyền, không sửa thành giao thành công |
| `VD-501` | 18:00 chờ xác minh; 18:30 khớp sau đồng bộ | Cập nhật phiên bản bảng kê; không tạo thêm khoản thu ở kỳ khác |

Giả sử sau đó `C-401` được hoàn đủ 150.000 đồng với phê duyệt và bằng chứng hoàn thành. Báo cáo vẫn phải giữ thu gốc 150.000 đồng, hoàn 150.000 đồng và hồ sơ lý do. Khi tính tiền thu ròng của toàn bộ ví dụ, kết quả còn 1.630.000 đồng, vẫn thiếu 20.000 đồng so với nghĩa vụ 1.650.000 đồng. Số hoàn không làm thay đổi nghĩa vụ thu của `VD-201`.

### 6.4. Bảng kê đầu ra và hồ sơ xử lý hoàn chỉnh

Sản phẩm bàn giao của người phân tích là mẫu bảng kê dưới đây cùng quy tắc chuyển trạng thái, không chỉ hai ô tổng tiền. Phiên bản giả định `BK-MAU/v2` dùng dữ liệu đã xác minh lúc 18:30, kế thừa phiên bản sơ bộ `v1` lúc 18:00. Mọi số tiền trong bảng là VND; cột `Δ` dùng thực thu gốc, chưa trừ hoàn.

| Dòng theo vận đơn / lần giao | Căn cứ thu và tiền | E | A | Δ | Kết luận tại v2 / đầu mối xử lý |
|---|---|---:|---:|---:|---|
| `VD-101/LG-101-1` | Phân bổ 700.000, bằng chứng giao đủ kiện, `C-101` | 700.000 | 700.000 | 0 | Khớp phần đã giao; đối soát giữ liên kết với đơn còn kiện chưa giao |
| `VD-102/LG-102-1` | Không giao, xác nhận không thu, đủ nguồn kiểm tra | 0 | 0 | 0 | Không phát sinh thu lần này; vận hành theo dõi kiện chưa giao và ủy quyền 500.000 còn lại |
| `VD-201/LG-201-1` | Giao đủ, ủy quyền 300.000, `C-201` xác nhận 280.000 | 300.000 | 280.000 | -20.000 | Ngoại lệ thiếu thu `XL-201`; đối soát xác minh và trình quyết định |
| `VD-301/LG-301-1` | Giao đủ, hai bản đồng bộ cùng nguồn `C-301` | 450.000 | 450.000 | 0 | Khớp; lưu cả dấu nhận lại nhưng chỉ tính một giao dịch |
| `VD-401/LG-401-1` | Không giao, không được thu, tiền `C-401` đã xác nhận | 0 | 150.000 | +150.000 | Ngoại lệ thu không phù hợp `XL-401`; vận hành xác nhận hàng, đầu mối tiền xử lý theo phê duyệt |
| `VD-501/LG-501-1` | Giao đủ, `C-501` đến muộn nhưng đúng lần giao | 200.000 | 200.000 | 0 | Từ chờ dữ liệu tại v1 sang khớp tại v2; đối soát giữ thời điểm phát sinh và nhận tin |
| **Tổng** | **Không bù thiếu với thu sai căn cứ** | **1.650.000** | **1.780.000** | **+130.000** | **Thiếu 20.000; thu không phù hợp 150.000; hai hồ sơ đang mở** |

Để đi hết vòng xử lý trong kịch bản giả định, bổ sung các dữ kiện **sau v2**, không coi chúng là dữ kiện đã có lúc 18:30:

1. Người có thẩm quyền cho phép thu bổ sung 20.000 cho `VD-201` theo quy trình liên hệ được phép; đầu mối thu xác nhận giao dịch mới `C-201-BS` đúng 20.000. `A` của dòng này thành 300.000, `Δ = 0`; đối soát đóng `XL-201` kèm tham chiếu quyết định và giao dịch bổ sung.
2. `VD-401` được xác nhận vẫn chưa giao hàng; quyết định hoàn 150.000 được duyệt và chứng từ `H-401` xác nhận hoàn đủ, liên kết `C-401`. Dòng giữ `E = 0`, thu gốc 150.000, hoàn 150.000, thu ròng 0; `Δ` thu gốc vẫn +150.000 nhưng ngoại lệ được đóng với kết quả **đã hoàn có căn cứ**, không đổi nhãn thành đã giao hoặc xóa thu gốc.
3. Bảng kê `BK-MAU/v3` liên kết v2: tổng thu gốc = 1.800.000, tổng hoàn = 150.000, thu ròng = 1.650.000, tổng phải thu = 1.650.000. Hồ sơ đối chiếu phạm vi kỳ đã xử lý xong; `VD-102` vẫn còn việc giao lại hoặc hoàn. Việc nộp tiền và chuyển trả bên gửi vẫn cần đối soát riêng.

**Ba quyết định thiết kế cần bảo vệ:**

- **Khóa theo nghĩa vụ và lần giao, không theo tổng đơn:** giữ nguyên trách nhiệm hàng của `K-102`; không lấy phần chưa giao làm thiếu tiền hoặc kết luận toàn đơn hoàn tất.
- **Tách số tiền khỏi trạng thái xử lý:** `XL-401` có thể được giải quyết bằng hoàn hợp lệ dù chênh lệch thu gốc chưa về 0. Người kiểm tra luôn thấy thu gốc, hoàn, thu ròng và căn cứ đóng hồ sơ.
- **Phiên bản hóa theo dữ liệu dùng để quyết định:** v1 chờ, v2 đủ dữ liệu nhưng còn ngoại lệ, v3 giải quyết xong ngoại lệ. Bản tin `C-301` trùng không đổi tiền; `C-501` đến muộn làm đổi kết luận đúng phạm vi, không tạo thêm thu ở kỳ sau.

## 7. Các ngoại lệ dễ làm sai kết luận

### 7.1. Giao một phần

Cần phân biệt ba trường hợp:

- **Giao đủ một kiện trong đơn nhiều kiện:** đối chiếu phần đã giao theo phân bổ hợp lệ, chưa kết luận toàn đơn đã giao.
- **Người nhận nhận một phần hàng trong cùng kiện:** phải ghi được dòng hàng, số lượng nhận và phần trả lại; một nhãn “giao một phần” chung chung chưa đủ để tính tiền.
- **Người nhận nhận đủ hàng nhưng trả một phần tiền:** đây là thiếu thu nếu không có thay đổi được duyệt, không phải giao một phần.

Nhân viên kho tiếp nhận phần hàng chưa giao cần quét và xác nhận theo luồng vật lý. Việc giảm tiền phải thu không được làm hàng chưa giao biến mất khỏi trách nhiệm tồn giữ hoặc hoàn trả.

### 7.2. Quét trùng và thu trùng là hai chuyện khác nhau

Hai bản tin quét cùng một lần giao không tạo hai lần giao. Hai bản tin thu cùng mã giao dịch không tạo hai khoản thu. Tuy nhiên, hai khoản thanh toán thật cùng một nghĩa vụ là thu thừa hoặc cần phân bổ khác, không phải “lỗi trùng” được xóa khỏi báo cáo.

Quy tắc nghiệp vụ cần yêu cầu sự kiện gửi lại giữ cùng mã nguồn. Nếu nguồn cấp mã mới mỗi lần gửi lại, chỉ có thể gắn cờ nghi trùng dựa trên dấu hiệu như cùng người thu, số tiền, thời điểm và tham chiếu. Kết luận phải có chứng cứ; không xóa tiền thật bằng một điều kiện gần giống.

### 7.3. Cập nhật sai thứ tự và sửa kết quả giao

Nếu đã thu đủ nhưng sau đó có yêu cầu đổi kết quả từ “giao thành công” sang “không giao”, không được tự động hoàn tiền hoặc xóa khoản thu. Cần làm rõ hàng đang ở đâu, bằng chứng giao nào bị hủy, khoản tiền đã nhận xử lý thế nào và ai cho phép sửa.

Một quyết định sửa hợp lệ phải liên kết bản cũ và bản thay thế. Tính lại nghĩa vụ thu từ dữ liệu có hiệu lực và mở lại đối chiếu nếu kết luận cũ không còn đúng. Lịch sử phải cho thấy hồ sơ từng được chốt rồi được mở lại, không giả vờ rằng kết quả mới đã luôn tồn tại.

### 7.4. Mất kết nối

Dữ liệu ngoại tuyến cần giữ mã lần giao, mã giao dịch, thời điểm phát sinh và tham chiếu bằng chứng. Khi đồng bộ lại:

1. Ghép vào đúng lần giao, kể cả vận đơn đã có lần giao mới.
2. Kiểm tra giao dịch đã tồn tại trước đó hay chưa.
3. Đánh dấu đến muộn nếu qua mốc nhận dữ liệu.
4. Tính lại phần bị ảnh hưởng theo quy tắc khóa kỳ, không cộng thêm một nghĩa vụ thu.

Về vận hành, doanh nghiệp cần một danh sách người giao hoặc thiết bị chưa đồng bộ khi chốt kỳ. Nếu không có danh sách đó, báo cáo “không có giao dịch tiền” có thể đang phản ánh thiếu dữ liệu chứ không phải thiếu thu.

### 7.5. Sai số tiền, sai đối tượng và sai nơi giữ tiền

- **Sai số tiền ghi nhận:** bằng chứng xác nhận người nhận trả 500.000 đồng nhưng nhập 50.000 đồng. Điều chỉnh bằng giao dịch hoặc phiên bản được kiểm soát, lưu cả giá trị cũ và căn cứ mới; không thu thêm 450.000 đồng khi người nhận đã trả đủ.
- **Gán nhầm vận đơn:** tiền thật có đủ nhưng được gắn sang vận đơn khác. Sửa phân bổ có lưu vết, không tạo thêm thu rồi xóa thiếu bằng một dòng không có nguồn.
- **Tiền vào sai tài khoản:** không mặc định đơn vị vận chuyển đã nhận được tiền. Cần xác minh tài khoản và trách nhiệm xử lý theo quy trình; không yêu cầu người nhận trả lần nữa chỉ để làm đẹp trạng thái.
- **Thiếu lúc nộp tiền:** thu từ người nhận có thể đã đúng nhưng tiền bàn giao thiếu. Ghi nhận ngoại lệ trách nhiệm giữ tiền, không tự sửa mức người nhận đã trả.

## 8. Yêu cầu nghiệp vụ và tiêu chí nghiệm thu

### 8.1. Dữ liệu tối thiểu trên màn hình hoặc bảng kê

Bên cạnh mã đơn, kiện, vận đơn và lần giao, người đối soát cần xem được:

| Nhóm dữ liệu | Nội dung cần có |
|---|---|
| Phạm vi giao | Phần hàng giao thực tế, kết quả có hiệu lực, tham chiếu bằng chứng, phần chưa giao |
| Căn cứ thu | Phiên bản ủy quyền, COD phải thu, phân bổ đã duyệt, thay đổi và thời điểm hiệu lực |
| Chứng cứ tiền | Mã giao dịch nguồn, phương thức, số tiền, trạng thái xác nhận, người giữ tiền hoặc tài khoản nhận, phân bổ |
| Thời gian | Thời điểm phát sinh, nhận dữ liệu, mốc chốt và phiên bản bảng kê |
| Kết luận | Đủ hoặc thiếu dữ liệu, số phải thu, số đã thu, chênh lệch, loại ngoại lệ và người xử lý |
| Điều chỉnh | Bản gốc, lý do, bằng chứng, người phê duyệt, số thu hoặc hoàn liên quan và kết quả tính lại |

Chỉ hiển thị dữ liệu cá nhân cần cho người có trách nhiệm xử lý. Bằng chứng chứa thông tin người nhận hoặc thanh toán cần được truy cập theo vai trò, không đưa toàn bộ vào các bản xuất phổ biến nếu không cần thiết cho đối chiếu.

Nên tách ít nhất ba khía cạnh trạng thái: **kết quả giao**, **tình trạng xác nhận thu tiền** và **tình trạng đối chiếu**. Nếu hệ thống chỉ có một ô “hoàn tất”, người vận hành không biết hoàn tất giao hàng, hoàn tất thu hay hoàn tất xử lý ngoại lệ.

### 8.2. Các tiêu chí có thể kiểm thử

| Mã | Dữ kiện ban đầu và sự kiện | Kết quả phải quan sát được |
|---|---|---|
| `NT-01` | Vận đơn COD 300.000, giao hợp lệ, thu xác nhận 300.000 | Một nghĩa vụ được kết luận khớp; truy được bằng chứng giao và giao dịch tiền |
| `NT-02` | Một đơn hai kiện, phân bổ 700.000/500.000; chỉ kiện thứ nhất giao | Phải thu 700.000 cho phần đã giao; phần còn lại chưa bị coi là đã giao hoặc thiếu thu 500.000 |
| `NT-03` | Nhận lại cùng bản tin `C-301` đã xử lý, cùng mã nguồn và nội dung | Số thực thu không tăng; giữ dấu vết nhận lại; không sinh thêm dòng thu |
| `NT-04` | Hai giao dịch đã xác nhận khác mã nguồn, mỗi khoản 450.000, cùng nghĩa vụ 450.000 | Không tự loại một khoản; ghi nhận tổng 900.000 và ngoại lệ thu thừa hoặc chờ xác minh phân bổ |
| `NT-05` | Bản tin “đang giao” cũ đến sau bằng chứng giao thành công | Không lùi kết quả giao chỉ do thứ tự nhận; không nhân đôi hoặc xóa nghĩa vụ thu |
| `NT-06` | Giao thành công, chưa đồng bộ tiền tại mốc chốt | Trạng thái chờ dữ liệu tiền; không tự kết luận `A = 0` và thiếu thu cuối cùng |
| `NT-07` | Giao dịch ngoại tuyến đến muộn, đúng lần giao, đủ bằng chứng | Ghép đúng lần giao; tính một lần; cập nhật phiên bản hoặc hồ sơ điều chỉnh theo trạng thái khóa kỳ |
| `NT-08` | Giao đủ COD 300.000, thực thu được xác minh 280.000 | Giữ phải thu 300.000; thiếu 20.000; không cho lý do tự nhập làm giảm mức phải thu |
| `NT-09` | Không giao hàng, không có nghĩa vụ thu khi thất bại, nhưng nhận được 150.000 | Có ngoại lệ thu không phù hợp; không tự chuyển kết quả giao sang thành công |
| `NT-10` | Thu đủ theo vận đơn nhưng tổng bàn giao tiền mặt thiếu | Không tự phân bổ thiếu vào vận đơn; tạo hoặc liên kết ngoại lệ bàn giao tiền |
| `NT-11` | Sau khi chốt có quyết định sửa kết quả giao kèm phê duyệt | Giữ lịch sử; tính lại nghĩa vụ và mở lại đối chiếu nếu cần; không tự xóa khoản thu |
| `NT-12` | Một khoản chuyển khoản 900.000 được phân bổ cho hai nghĩa vụ 400.000 và 500.000 | Tổng phân bổ bằng 900.000; ngăn việc dùng thêm cùng tiền cho nghĩa vụ thứ ba |

Các tiêu chí trên kiểm tra tác động tới vận hành và sổ theo dõi, không áp đặt kiến trúc phần mềm. Công nghệ chỉ có ích khi giúp đội giao nhận biết việc nào còn chờ, thu ngân biết tiền nào chưa xác nhận và người đối soát truy được căn cứ kết luận.

### 8.3. Phân công trách nhiệm không làm đứt dấu vết

- Người giao ghi nhận kết quả và khoản thu, cung cấp chứng cứ và giải trình chênh lệch trong phạm vi được giao.
- Bộ phận vận hành xác minh phần hàng đã giao, còn giữ, giao lại hoặc hoàn; xác nhận bàn giao vật lý khi cần.
- Thu ngân hoặc đầu mối thanh toán xác minh tiền nhận, tiền nộp và chứng cứ liên quan đúng vai trò.
- Người đối soát nối các chứng cứ, phân loại ngoại lệ và theo dõi đến kết luận.
- Người có thẩm quyền phê duyệt thay đổi nghĩa vụ, hoàn tiền hoặc điều chỉnh theo chính sách; không dùng chính một thao tác nhập liệu để thay thế toàn bộ bước kiểm soát.

Doanh nghiệp có thể tổ chức các vai trò khác nhau, nhưng cần quy định rõ ai được ghi nhận sự kiện, ai được xác nhận bằng chứng và ai được duyệt thay đổi. Hồ sơ ngoại lệ không được mất người chịu trách nhiệm khi chuyển giữa kho, giao nhận và thu ngân.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Lấy COD 1.200.000 của toàn đơn cho mỗi kiện hoặc cho lần giao thất bại | Nhầm đơn với nghĩa vụ thu; tạo thiếu thu giả và đòi tiền sai người | Dùng phân bổ được duyệt theo phần thực giao: kiện 700.000 giao thì E = 700.000; kiện 500.000 chưa giao thì lần giao thất bại E = 0 |
| Dùng số tiền vừa khớp tổng tuyến để đóng mọi dòng | Bù thu thừa của người này cho thiếu của người khác; che sai phạm vi và sai căn cứ | Tính từng nghĩa vụ rồi báo riêng tổng thiếu, thu thừa và thu không phù hợp; không dùng +150.000 ở VD-401 bù -20.000 ở VD-201 |
| Cộng hai bản đồng bộ cùng C-301 thành hai khoản thu | Nhầm số bản tin với số giao dịch; báo thu thừa giả hoặc hoàn nhầm tiền | Nhận diện cùng nguồn và cùng nội dung, tính một lần; khác mã ngân hàng thì xác minh khoản tiền thật, không tự loại |
| Gán A = 0 vì người giao chưa đồng bộ lúc chốt | Thiếu dữ liệu bị coi là không thu; có thể yêu cầu người nhận trả lại tiền đã trả | Dùng trạng thái chờ dữ liệu, đối chiếu danh sách thiết bị chưa đồng bộ; chỉ kết luận thiếu sau khi đủ nguồn xác nhận |
| Chọn bản tin đến cuối cùng làm trạng thái hiện tại | Sự kiện đang giao cũ kéo lùi kết quả giao; nghĩa vụ thu bị mất hoặc bị tính lại | Ghép đúng lần giao, xét thứ tự nghiệp vụ và bằng chứng; bản tin cũ chỉ bổ sung diễn biến, sửa kết quả phải có thẩm quyền |
| Lấy ảnh chuyển khoản của người nhận thay xác nhận tiền vào | Không xác minh nơi nhận hoặc trạng thái thanh toán; chốt thu đủ khi tiền chưa được xác nhận | Giữ ảnh làm chứng cứ tra soát; chờ đầu mối thanh toán xác nhận đúng giao dịch và tài khoản theo quy trình |
| Xóa thu gốc hoặc đổi giao thất bại thành thành công sau hoàn tiền | Làm mất lịch sử tiền và che sai kết quả giao; không còn truy trách nhiệm được | Giữ thu gốc, hoàn được duyệt, bằng chứng hoàn và kết quả giao thật; đóng hồ sơ với lý do đã hoàn, không sửa hàng để làm khớp tiền |
| Phân bổ tiền bàn giao thiếu vào một vận đơn tùy ý | Nhầm tiền thu từ người nhận với trách nhiệm giữ tiền; gán lỗi sai cho người nhận | Giữ mức thu từng vận đơn theo biên nhận đã xác minh; mở ngoại lệ bàn giao ở đúng người giữ tiền và kỳ nộp |

## Bài thực hành

Các bài dưới đây là **bốn tình huống độc lập**, không cộng số liệu giữa các bài. Tất cả dùng VND nguyên đồng, mô hình COD chỉ phát sinh cho hàng giao hợp lệ; không có phí riêng nếu đề không nêu. Các quyền thu, hoàn hoặc thay đổi phải có phê duyệt; người học chỉ lập sản phẩm phân tích.

### Bài 1. Tính từng nghĩa vụ trước khi nhìn tổng

Hai vận đơn thuộc hai đơn khác nhau, đều đã giao đủ và có ủy quyền còn hiệu lực. `VD-B11` phải thu 420.000, biên nhận tiền mặt duy nhất đã xác minh là 400.000. `VD-B12` phải thu 180.000, tiền vào tài khoản đã xác nhận là 200.000. Nguồn dữ liệu của kỳ đã đủ, không có hoàn hay thay đổi COD.

**Đầu ra:** Lập bảng E, A, Δ và kết luận cho hai vận đơn; tính tổng phải thu, tổng thực thu, tổng thiếu và tổng thừa. Nêu có được đóng kỳ là khớp chỉ vì tổng tiền bằng nhau hay không và việc cần giao xử lý.

### Bài 2. Giao một phần, gửi lại giao dịch và bản tin đến muộn

Một đơn có hai kiện, COD còn phải thu được phân bổ hợp lệ là 600.000 đồng cho kiện A và 400.000 đồng cho kiện B. Được phép giao một phần. Trong ngày:

1. Kiện A giao thành công, xác nhận nhận đủ hàng. Người nhận chuyển khoản 600.000 đồng vào tài khoản thu hộ đã chỉ định. Tiền vào được xác nhận bằng giao dịch `T-01`.
2. Thiết bị gửi `T-01` hai lần vì mất kết nối. Hai bản tin giữ cùng mã nguồn và nội dung.
3. Kiện B giao thất bại, người nhận không nhận hàng và xác nhận không trả tiền. Không có giao dịch tiền nào liên quan sau khi kiểm tra đủ nguồn của kỳ.
4. Hôm sau, một bản tin “đang giao” của lần giao kiện A đến muộn. Nó phát sinh trước sự kiện giao thành công đã xác nhận.
5. Bảng kê hiện tại đang ghi phải thu 1.000.000 đồng và thực thu 1.200.000 đồng.

**Đầu ra:** Xác định số phải thu, số thực thu đúng và chênh lệch; chỉ ra hai lỗi trong bảng kê, quy tắc xử lý bản tin đến muộn và kết luận phạm vi đã hoàn tất. Phân biệt đối chiếu trong bài với bàn giao hoặc chuyển trả COD.

### Bài 3. Chờ tiền ngoại tuyến và thu khi không giao

Mốc nhận dữ liệu là 18:00. `VD-B31` giao đủ có bằng chứng, E = 320.000; thiết bị người giao còn ngoại tuyến, chưa có dữ liệu thu. Lúc 18:25, giao dịch `T-B31` tiền mặt phát sinh 17:45 được đồng bộ, biên nhận hợp lệ xác nhận 320.000 và chưa từng được tính. Kỳ vẫn chưa khóa. Độc lập với dòng đó, `VD-B32` bị từ chối nhận, không có nghĩa vụ thu khi thất bại nhưng đã nhận chuyển khoản xác nhận 90.000. Lúc 18:30, quyết định hoàn đủ 90.000 cho `VD-B32` được duyệt; chưa có bằng chứng hoàn tiền hoàn tất. Đến 19:00 mới nhận chứng từ hoàn thành duy nhất `H-B32` đúng 90.000.

**Đầu ra:** Lập diễn biến kết luận của B31 tại 18:00 và 18:25; nêu cách gắn kỳ cho tiền đến muộn. Lập E, thu gốc, hoàn đã xác nhận, thu ròng và trạng thái hồ sơ B32 tại 18:30 và 19:00. Giải thích vì sao không xóa khoản thu gốc hoặc đóng hoàn ngay khi duyệt.

### Bài 4. Thiết kế kiểm soát phân bổ và chuyển trạng thái

`VD-B41` và `VD-B42` thuộc hai đơn, đều giao đủ có bằng chứng; E lần lượt là 400.000 và 500.000. Giao dịch ngân hàng `P-B4` duy nhất đã được xác nhận 900.000. Bảng phân bổ được duyệt ghi 400.000 cho B41 và 500.000 cho B42. Sau đó có yêu cầu phân bổ thêm 100.000 từ cùng P-B4 cho `VD-B43`; B43 đã giao đủ, E = 100.000 nhưng chưa có khoản tiền nào khác được xác nhận. Nhật ký cũng nhận lại bản sao quét giao thành công của B41, cùng mã nguồn và nội dung. Nguồn của kỳ đã đủ.

**Đầu ra:** Lập bảng kê ba nghĩa vụ với trạng thái cuối; đề xuất tối thiểu sáu trường cần truy vết và bốn tiêu chí nghiệm thu Given–When–Then cho: phân bổ đúng, phân bổ vượt tiền, quét trùng và chốt dòng thiếu. Xác định ai xác minh tiền, ai xác minh hàng và ai theo dõi ngoại lệ; không tự chuyển tiền hay thu bổ sung.

## Câu hỏi tự kiểm tra

1. Vì sao COD của một đơn không luôn là số phải thu cho từng kiện hoặc từng lần giao?
2. Tiền thu đã khớp vận đơn có chứng minh người giao đã nộp tiền và bên gửi đã nhận COD không? Vì sao?
3. Khi nào có thể phân biệt “thực thu bằng 0” với “thực thu chưa biết”?
4. Hai lần thanh toán cùng số tiền có đủ để kết luận trùng không? Cần kiểm tra gì trước khi loại khỏi số thực thu?
5. Tại sao chỉ sắp theo thời điểm hệ thống nhận hoặc chỉ theo đồng hồ thiết bị đều có thể cho kết quả giao sai?
6. Điều gì phải còn lại trong hồ sơ sau khi hoàn đủ một khoản đã thu cho lần giao thất bại?

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

### Bài 1

| Vận đơn | E | A | Δ = A − E | Kết luận |
|---|---:|---:|---:|---|
| VD-B11 | 420.000 | 400.000 | -20.000 | Thiếu thu 20.000 |
| VD-B12 | 180.000 | 200.000 | +20.000 | Thu thừa 20.000 hoặc phân bổ sai cần xác minh |
| Tổng | 600.000 | 600.000 | 0 | Tổng thiếu 20.000 và tổng thừa 20.000, không khớp từng nghĩa vụ |

Không được đóng cả hai dòng là khớp: người nhận và căn cứ thu khác nhau. Đối soát mở hai ngoại lệ, giao đầu mối tiền kiểm chứng biên nhận và phân bổ, phối hợp vận hành khi cần kiểm tra phần giao; người có thẩm quyền quyết định xử lý. Màn hình thiếu không tự cho phép thu thêm, màn hình thừa cũng không tự ra lệnh hoàn.

### Bài 2

- **Phải thu phần đã giao = 600.000**, vì kiện A đủ điều kiện phát sinh nghĩa vụ; 400.000 của kiện B chưa phát sinh ở lần giao thất bại này.
- **Thực thu = 600.000**, vì T-01 là một giao dịch xác nhận với hai bản đồng bộ; chênh lệch phần đã giao bằng 0.
- Bảng kê sai phạm vi nghĩa vụ (cộng cả 400.000 chưa giao) và sai số lần thu (đếm đôi T-01). Đây không phải thu thừa 200.000 cần hoàn.
- Bản tin đang giao cũ được lưu vào đúng lần giao nhưng không làm lùi kết quả giao hợp lệ, vì thứ tự nhận không thay thế diễn biến và bằng chứng thực tế.
- Chỉ phần kiện A khớp giao và thu; toàn đơn chưa hoàn tất vì kiện B còn cần theo dõi giao lại hoặc hoàn. Kết quả này chưa chứng minh tiền đã bàn giao hoặc đã chuyển trả bên gửi, vì hai công đoạn đó cần bằng chứng riêng.

### Bài 3

**VD-B31:** Lúc 18:00, E = 320.000, A chưa biết, Δ chưa kết luận; trạng thái chờ dữ liệu tiền, không phải thiếu thu 320.000. Lúc 18:25, A = 320.000, Δ = 0 và khớp sau khi ghép T-B31 vào đúng lần giao. Tiền phát sinh 17:45 thuộc phạm vi nghiệp vụ đang xét, không là lần thu mới của thời điểm đồng bộ; vì kỳ chưa khóa, cập nhật phiên bản bảng kê và giữ hai thời điểm.

| VD-B32 tại mốc | E | Thu gốc | Hoàn đã xác nhận | Thu ròng | Kết luận |
|---|---:|---:|---:|---:|---|
| 18:30 | 0 | 90.000 | 0 | 90.000 | Ngoại lệ thu không phù hợp; đã duyệt hoàn nhưng đang chờ hoàn thành |
| 19:00 | 0 | 90.000 | 90.000 | 0 | Đủ căn cứ đóng ngoại lệ với kết quả đã hoàn, không đổi kết quả giao |

Quyết định duyệt hoàn chưa chứng minh tiền đã trả. Giữ khoản thu gốc, quyết định, H-B32 và lịch sử trạng thái giúp kiểm tra được cả lỗi ban đầu lẫn cách khắc phục; chênh lệch thu gốc vẫn +90.000 nhưng có khoản hoàn được xác nhận giải trình đầy đủ.

### Bài 4

| Nghĩa vụ | E | A phân bổ hợp lệ | Δ | Kết luận |
|---|---:|---:|---:|---|
| VD-B41 | 400.000 | 400.000 | 0 | Khớp một lần; quét trùng không thêm nghĩa vụ |
| VD-B42 | 500.000 | 500.000 | 0 | Khớp |
| VD-B43 | 100.000 | 0 | -100.000 | Thiếu thu 100.000 vì đủ nguồn kiểm tra nhưng không còn tiền hợp lệ để phân bổ |

Tổng E = 1.000.000, A = 900.000. Không lấy yêu cầu phân bổ vượt hạn mức làm bằng chứng thu. Các trường truy vết tối thiểu gồm mã đơn/kiện/vận đơn/lần giao; phạm vi và bằng chứng giao; phiên bản ủy quyền và E; mã P-B4, phương thức, số tiền xác nhận; các dòng phân bổ được duyệt và tổng đã dùng; mã nguồn sự kiện quét; thời điểm phát sinh/nhận; phiên bản bảng kê, loại ngoại lệ, người xử lý và lịch sử phê duyệt.

1. **Given** P-B4 đã xác nhận 900.000 và hai nghĩa vụ có bằng chứng giao, **When** áp dụng phân bổ được duyệt 400.000/500.000, **Then** B41 và B42 khớp, tổng dùng P-B4 đúng 900.000 và truy được từng liên kết.
2. **Given** P-B4 đã được dùng hết 900.000, **When** yêu cầu thêm 100.000 cho B43, **Then** không tính phân bổ này vào A, giữ nguyên hai phân bổ hợp lệ và ghi nhận yêu cầu bị từ chối cùng lý do vượt số tiền.
3. **Given** sự kiện giao B41 đã được xử lý, **When** nhận bản sao cùng mã nguồn và nội dung, **Then** chỉ lưu dấu nhận lại; số nghĩa vụ, E và A không tăng.
4. **Given** B43 đã giao và các nguồn kỳ đầy đủ, E = 100.000, A = 0, **When** chốt đối chiếu, **Then** giữ ngoại lệ thiếu thu 100.000 với người xử lý, không gán nhãn đã khớp và không tự phát lệnh thu bổ sung.

Đầu mối thanh toán xác minh P-B4 và phân bổ; vận hành xác minh hàng và lần giao; người đối soát quản lý bảng kê và ngoại lệ B43. Thay đổi nghĩa vụ, hoàn hoặc liên hệ thu bổ sung chỉ thực hiện theo quyết định được phép, không phát sinh từ chính thao tác phân loại.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. Một đơn có thể chia nhiều kiện, vận đơn và lần giao; nghĩa vụ phụ thuộc phần giao hợp lệ và phân bổ được duyệt. Nếu lặp COD toàn đơn cho từng phần, hệ thống tạo ra quyền thu không có thật.
2. Không. Thu từ người nhận, nộp cho thu ngân và chuyển trả bên gửi là các sự kiện khác nhau, có người giữ tiền và chứng từ riêng; khớp ở bước đầu không xác nhận hai bước sau.
3. Có thể kết luận 0 khi phạm vi và nguồn kiểm tra đã đủ, có xác nhận không thu theo quy trình và không thấy giao dịch liên quan. Nếu thiết bị chưa đồng bộ hoặc tiền chưa xác nhận thì chưa biết, vì thiếu dữ liệu không chứng minh không có tiền.
4. Chưa đủ. Cần mã nguồn, tham chiếu ngân hàng hoặc biên nhận, trạng thái xác nhận, phạm vi phân bổ và dấu gửi lại. Hai mã thanh toán thật khác nhau có thể là thu hai lần; loại nhầm một khoản sẽ che thu thừa.
5. Bản tin cũ có thể đến sau khi mất mạng, còn giờ thiết bị có thể sai. Cần ghép đúng lần giao và xét thứ tự nghiệp vụ, bằng chứng cùng quyết định sửa được duyệt để chọn kết quả có hiệu lực.
6. Phải giữ thu gốc, liên kết đến lần giao và khoản thu, lý do cùng phê duyệt hoàn, chứng cứ hoàn hoàn tất, số thu ròng và lịch sử đóng ngoại lệ. Những dấu vết đó chứng minh tiền đã được xử lý chứ không giả tạo một lần giao thành công.

</details>

## Checklist nghiệm thu

- [ ] Mỗi dòng bảng kê chỉ rõ nghĩa vụ, phạm vi hàng và lần giao; không dùng toàn bộ COD đơn cho từng kiện.
- [ ] E được tính từ kết quả giao hợp lệ và phiên bản ủy quyền có hiệu lực; không cộng/trừ lại thành phần đã nằm trong COD còn phải thu.
- [ ] Giao một phần chỉ tính theo phân bổ được phép; phần hàng chưa giao vẫn có đầu mối chịu trách nhiệm.
- [ ] Mỗi số thực thu truy được biên nhận hoặc giao dịch đã xác nhận và đúng nơi nhận; ảnh lệnh thanh toán chưa xác nhận không đủ để chốt thu.
- [ ] Bản tin quét và giao dịch gửi lại được tính một lần; hai giao dịch thật không bị loại chỉ vì cùng số tiền.
- [ ] Tổng phân bổ không vượt số tiền giao dịch; tiền chưa rõ nghĩa vụ nằm riêng, không tự rải vào các dòng thiếu.
- [ ] Bản tin sai thứ tự không làm lùi kết quả giao hợp lệ; sửa kết quả có lý do, phê duyệt và lịch sử thay thế.
- [ ] Thiết bị chưa đồng bộ và khoản tiền chưa xác nhận được liệt kê là chờ; không mặc định A = 0 khi thiếu dữ liệu.
- [ ] Bảng kê giữ tổng thiếu, tổng thừa và thu không phù hợp riêng; không cho chênh lệch ròng che ngoại lệ từng nghĩa vụ.
- [ ] Tiền hoàn chỉ được tính khi có bằng chứng hoàn thành; thu gốc, quyết định hoàn và chênh lệch thu gốc vẫn truy được sau khi đóng hồ sơ.
- [ ] Dữ liệu đến muộn gắn đúng kỳ/lần giao; kỳ đã khóa có phiên bản điều chỉnh và liên kết bảng kê cũ, không ghi đè âm thầm.
- [ ] Ngoại lệ có người xử lý và căn cứ đóng; kết quả đối chiếu không bị dùng thay chứng từ bàn giao/chuyển trả tiền, bằng chứng cá nhân được giới hạn theo vai trò.

## Ghi nhớ

Đối chiếu COD bắt đầu từ **hàng thực giao và quyền được thu**, đi qua **tiền có chứng cứ**, rồi mới đến số tổng. Giữ được độ chi tiết và lịch sử này giúp phát hiện đúng ngoại lệ mà không làm sai trách nhiệm hàng hóa hoặc trách nhiệm tiền.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu mô hình bằng chứng và thuật ngữ nghiệp vụ; không biến điều kiện dịch vụ của một nhà khai thác nước ngoài thành chính sách COD mặc định tại Việt Nam. Quy tắc ủy quyền, thời hạn và xử lý tiền của doanh nghiệp phải được xác nhận riêng.

1. [USPS Postal Explorer — Domestic Mail Manual, mục Collect on Delivery (COD)](https://pe.usps.com/). Tra cứu phạm vi dịch vụ thu khi giao, điều kiện chấp nhận và trách nhiệm liên quan đến thu tiền; từ cổng chính thức chọn bản DMM hiện hành và tìm “Collect on Delivery”.
2. [GS1 — EPCIS](https://www.gs1.org/standards/epcis). Tra cứu cách mô tả và chia sẻ sự kiện truy xuất hàng hóa; dùng khi yêu cầu nhật ký quét giữ được đối tượng, bước nghiệp vụ và thời điểm để dựng lại diễn biến giao.
3. [GS1 — Core Business Vocabulary (CBV), cổng tiêu chuẩn](https://www.gs1.org/standards). Tra cứu CBV để thống nhất từ vựng bước nghiệp vụ và tình trạng đối tượng khi ghép sự kiện kho, giao nhận với bảng kê; các từ vựng hàng hóa không tự xác nhận một khoản tiền đã thu.
