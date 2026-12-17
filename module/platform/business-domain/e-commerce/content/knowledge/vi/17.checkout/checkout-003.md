# Xác định phương án giao và trả tiền hợp lệ cho toàn bộ giỏ

> **Trọng tâm bài học:** Xác định một tổ hợp giao và trả tiền bao phủ đúng toàn bộ phần mua, với khoản trả trước, COD và quyền hữu hạn được kiểm tra trên đúng phạm vi. **Nguyên tắc cốt lõi:** Từng nhóm hợp lệ chưa đủ làm toàn giỏ hợp lệ; một cam kết chỉ giữ, thu và hoàn đúng phần của nó, kể cả khi chia kiện hoặc nhận lại cùng yêu cầu.

## Mục tiêu học tập

- Phân biệt tập mua, nhóm thực hiện, kiện giao và đơn vị thu để kiểm tra không thiếu hoặc trùng lượng.
- Lập ma trận điều kiện theo hàng, nơi nhận, dịch vụ, nhà bán và khả năng kết hợp phương thức của sản phẩm.
- Tính tiền ròng, hỗ trợ phí, nền trần COD và kế hoạch trả trước/COD khớp tổng theo từng nhóm.
- Thiết kế bản phương án được khách xác nhận, kết quả chấp nhận và sổ thu riêng cho giao nhiều đợt.
- Kiểm chứng hàng hoặc quà cuối, yêu cầu lặp, tiền muộn và hoàn một phần bằng tiêu chí có đối chiếu tiền, lượng và nguồn.

## 1. Một lựa chọn hợp lệ cho từng món chưa chắc hợp lệ cho cả giỏ

Khách chọn địa chỉ giao, bấm “Giao tiêu chuẩn” rồi chọn “Thanh toán khi nhận hàng”. Một dòng có thể giao đến địa chỉ ấy nhưng không được thu hộ; dòng khác cho thu hộ nhưng vượt trần của tuyến; quà đi kèm lại nằm ở nguồn không phục vụ được phương án đang chọn. Nếu chỉ kiểm tra ba ô đã có giá trị, cửa hàng có thể tạo một đơn không có cách thực hiện đầy đủ.

Bài toán cần giải là tìm một **tập phương án đồng thời thực hiện được cho đúng toàn bộ lượng khách xác nhận**, với tổng tiền và nghĩa vụ thu của từng phần rõ ràng. Đó không nhất thiết là một phương thức chung duy nhất. Giỏ nhiều nhà bán có thể giao nhiều đợt, trả trước một phần và trả khi nhận phần khác, nếu chính sách và khả năng vận hành thực sự hỗ trợ tổ hợp ấy. Ngược lại, không được tự tách giỏ hoặc đổi cách trả chỉ vì từng phần riêng lẻ có vẻ hợp lệ.

Trong bài này, “toàn bộ giỏ” là tập mua khách đang xác nhận tại checkout, gồm cả thành phần bắt buộc của bộ và quà đã chọn thuộc cam kết. Dòng lưu mua sau hoặc chưa được chọn không được tính vào ngưỡng, phí hay lượng giữ của giao dịch này. Nếu không mua được một phần của tập đã xác nhận, phải trả về một phương án mới để khách quyết định, không âm thầm làm tập mua nhỏ đi.

Cần phân biệt ba kết quả:

- **Có thể đề nghị:** Theo dữ kiện hiện có, tìm được một tổ hợp giao và trả tiền; chưa chắc đã có hàng hoặc quyền hữu hạn dành cho khách.
- **Được khách đồng ý:** Khách xác nhận đúng nội dung, tổng tiền, phần trả trước và phần trả khi nhận của một bản phương án.
- **Được cửa hàng chấp nhận:** Điều kiện tại ranh giới nhận đơn và kết quả giữ nguồn lực đủ để tạo cam kết theo chính sách đã công bố trong tình huống.

Không dùng “hợp lệ” làm một nhãn chung thay cho cả ba mức trên. Một báo giá còn hạn có thể chưa giữ hàng. Một phương thức được khách chọn chưa có nghĩa tiền đã thu. Một đơn đã chấp nhận có thể còn nghĩa vụ COD chưa đến hạn thu.

## 2. Chốt tập mua, nhóm thực hiện và đơn vị thu trước khi kiểm tra

### 2.1. Các đối tượng cần tách

| Đối tượng | Câu hỏi phải trả lời | Sai lệch nếu nhập làm một |
|---|---|---|
| Dòng giỏ | Khách muốn mã, cấu hình, vai trò và lượng nào? | Gộp quà với hàng mua hoặc gộp hai nhà bán cùng mã |
| Đơn vị được mua | Bao nhiêu chiếc, hộp hoặc thành phần thực sự nằm trong tập xác nhận? | Một hộp hai chiếc bị giữ như một chiếc |
| Chào bán | Ai bán, mức giá và điều kiện nào được đề nghị? | Dùng chính sách COD của nhà bán khác |
| Nhóm thực hiện | Lượng nào đi từ nguồn nào đến nơi nào bằng dịch vụ nào? | Một lượng xuất hiện ở hai kho hoặc không nhóm nào chịu giao |
| Kiện giao | Hàng được đóng và bàn giao thành các kiện nào? | Chia kiện làm tăng hỗ trợ phí hoặc tăng tiền phải thu |
| Đơn vị thu | Khoản nào trả trước, khoản nào thu ở lần giao nào? | Hai kiện cùng thu toàn bộ số COD của đơn |
| Cam kết mua | Một đề nghị mua được chấp nhận theo những bản dữ liệu nào? | Đổi nhóm vận hành làm thay đổi giá đã chốt |

Một nhà bán có thể dùng hai kho; một kho có thể tách hai kiện; một lần thanh toán có thể trả cho nhiều nhóm. Vì vậy không suy rằng một nhóm nhà bán tương ứng đúng một kiện hoặc một khoản thu.

### 2.2. Bảo toàn lượng khi phân nhóm

Mỗi đơn vị của tập mua phải được bao phủ đúng một lần bởi phương án thực hiện đã chọn. Với dòng có lượng 3, phương án có thể giao 2 từ kho W1 và 1 từ W2. Không được ghi W1 giao 3 và W2 giao 1 chỉ vì W2 là nguồn dự phòng. Nguồn thay thế chưa được chọn không phải lượng cộng thêm.

Nếu một bộ yêu cầu hai thành phần A và B, phải kiểm tra cả định mức và khả năng giao cùng hoặc khác đợt theo chính sách. Một bộ hiển thị một dòng thương mại vẫn có thể cần hai lượng vật lý. Nếu quà bắt buộc đi kèm được chấp nhận, quà phải có nguồn và phương án giao thực sự; giá 0 đồng không làm nghĩa vụ giao bằng 0.

Nếu nhóm giao chỉ phục vụ trình bày, việc khách thu gọn hoặc đổi cách sắp xếp nhóm không được tạo một bản phí khác. Chỉ khi đầu vào nghiệp vụ thay đổi, như nguồn, dịch vụ, nơi nhận hoặc số lần giao khách chọn, mới có căn cứ phát hành phương án khác.

### 2.3. Bảo toàn tiền theo đúng phạm vi

Cần lưu ít nhất các lớp sau:

1. Tiền hàng trước giảm theo từng dòng và đơn vị.
2. Từng khoản giảm, nền xét và tập đơn vị nhận giảm.
3. Tiền hàng ròng đã phân bổ.
4. Phí giao gốc theo phương án thực hiện.
5. Hỗ trợ phí giao theo đúng trần và phạm vi quyền.
6. Phí khách thực trả, cùng phụ phí phương thức nếu tình huống có quy định rõ.
7. Phần nghĩa vụ dự kiến được trả bằng từng cách, chưa đánh đồng với tiền đã thu.

Dòng tổng chỉ là kết quả đối chiếu. Không thể dựa duy nhất vào tổng để biết kiện nào được COD hoặc món nào được hoàn.

## 3. Lập ma trận điều kiện giao theo ngữ cảnh thật

### 3.1. Kiểm tra khả năng phục vụ trước khi tính rằng khách có lựa chọn

Một dịch vụ giao cần được xét trên tổ hợp dữ kiện, không chỉ tên “nhanh” hoặc “tiêu chuẩn”:

| Nhóm điều kiện | Dữ kiện cần có | Kết quả cần biểu đạt |
|---|---|---|
| Nơi nhận | Địa chỉ đủ chi tiết, vùng phục vụ, điểm nhận hoặc cửa hàng đã chọn | Phục vụ được, cần bổ sung, hay không phục vụ |
| Nguồn hàng | Kho hoặc nguồn được phép đáp ứng lượng ấy | Có nguồn phù hợp, nguồn dự kiến, hay chưa chọn được |
| Hàng và cấu hình | Đơn vị, khối lượng/quy cách cần dùng tính dịch vụ, hàng phải đi cùng | Dịch vụ tương thích với đúng tập hàng |
| Lịch thực hiện | Khoảng dự kiến, khung khách chọn, hạn nhận hoặc điều kiện đặt trước | Mốc nào được đề nghị và mốc nào đã cam kết |
| Cấu trúc giao | Một lần, nhiều đợt, cho tách lượng hay yêu cầu đủ bộ | Tổ hợp có được phép dùng hay phải đổi tập mua |
| Phí và quyền | Phí gốc, phụ phí, hỗ trợ theo hạng/mã/vùng | Số khách trả và căn cứ của số ấy |
| Thu khi giao | Dịch vụ có hỗ trợ thu hộ, giới hạn và đồng tiền | Có thể mang nghĩa vụ COD nào đi cùng |

Địa chỉ trong hồ sơ khách không tự là địa chỉ của giao dịch. Khách có thể đổi nơi nhận ở checkout. Việc đổi từ nội thành sang vùng khác có thể đồng thời đổi nguồn đáp ứng, phí, thời gian, quyền hỗ trợ và tập phương thức trả tiền. Cần một bản tính nhất quán cho ngữ cảnh mới, không lấy phí vùng mới nhưng giữ quyền COD vùng cũ.

### 3.2. Dịch vụ chung và tổ hợp dịch vụ là hai bài toán khác nhau

Nếu sản phẩm chỉ cho một phương án giao chung cho cả tập mua, cần tìm dịch vụ thực sự đáp ứng mọi nhóm. Việc cả ba nhóm đều có nhãn “tiêu chuẩn” chưa đủ: một nhóm có thể yêu cầu trả trước hoặc chỉ phục vụ ở khoảng ngày khác. Phải kiểm tra các thuộc tính quyết định của dịch vụ.

Nếu sản phẩm cho từng nhóm chọn khác nhau, có thể tồn tại tổ hợp dù không có dịch vụ chung. Khi ấy, màn hình phải trình bày đúng các nhóm, thời gian, phí, khoản phải trả và quan hệ giữa chúng. Không hiển thị “giao một lần” ở cấp giỏ trong khi cam kết thực tế là ba đợt không cùng ngày.

Một phương án “nhận tại cửa hàng” không tự hợp lệ cho hàng do nhà bán khác trực tiếp giao. Muốn đề nghị, cần có quy tắc thực hiện tương ứng: hàng nào đến điểm nhận, ai chịu trách nhiệm, phí và hạn nhận thế nào. Nếu chưa có, trả “không có phương án phù hợp” thay vì tạo một tuyến tưởng tượng.

### 3.3. Nguồn hàng có thể là phương án thay thế, không phải lời hứa mới

W1 hết một đơn vị không có nghĩa được tự chuyển sang W2 nếu chuyển nguồn làm đổi nơi nhận, phí hoặc lịch khách đã đồng ý. Cần xác định thay nguồn nào được bảo lưu bên trong cam kết và thay đổi nào cần khách chấp thuận lại.

Trong giai đoạn chưa nhận đơn, có thể tính một phương án mới. Khi đã giữ hàng cho phương án cũ, thay giữ phải tránh cả hai lỗi: giải phóng phần cũ trước khi chắc có phương án mới khiến khách mất hàng, hoặc giữ cả cũ và mới vô thời hạn làm giảm khả dụng hai lần. Chính sách cần nêu kết quả nếu thay giữ không hoàn tất: giữ nguyên phương án cũ còn hiệu lực, hay quay lại trạng thái chưa cam kết. Không để một nửa dòng theo nguồn cũ, một nửa phí theo nguồn mới.

## 4. Kiểm tra phương thức trả tiền trên cả cấp giỏ lẫn từng phần phải thu

### 4.1. Phương thức được hỗ trợ không có nghĩa luôn dùng được

| Điều kiện | Ví dụ trong một chính sách sản phẩm | Cách nghiệm thu |
|---|---|---|
| Phạm vi chủ thể | Nhà bán An nhận phương thức X, Bình không nhận | Không áp X cho phần của Bình |
| Tuyến và dịch vụ | Tuyến thường có COD, tuyến hẹn giờ không có | Đổi dịch vụ phải xét lại COD |
| Giá trị | COD của nhóm không vượt một trần xác định | Kiểm tra trên đúng khoản sẽ thu, kể cả phí theo quy tắc |
| Tập hàng | Hàng cấu hình riêng của tình huống yêu cầu trả trước | Không giữ nhãn COD từ giỏ cũ |
| Đồng tiền | Các phần trong một thanh toán phải cùng đồng tiền được hỗ trợ | Không cộng hai số khác đơn vị tiền thành tổng một con số |
| Kết hợp nguồn trả | Hệ thống có hoặc không cho chia trả trước/COD | Không tự sinh phương thức hỗn hợp chỉ vì có thể tính được |
| Thời điểm | Hạn hoàn thành khoản trả trước trước khi chuyển thực hiện | Thu muộn không tự phục hồi lượng giữ đã hết |
| Trạng thái kết quả | Đang xử lý khác thất bại chắc chắn và khác thành công | Không gửi khoản thu mới khi kết quả cũ chưa rõ |

Đây là các ví dụ cần được đặc tả cho sản phẩm, không phải một bộ luật chung áp cho mọi cửa hàng. Mỗi trường hợp phải nói rõ bên chịu trách nhiệm, nền tiền kiểm tra và mốc kiểm tra.

### 4.2. Kiểm tra COD trên đúng khoản gắn với đơn vị thu

Giả sử một nhóm có tiền hàng ròng 352.000đ và phí khách trả 28.000đ. Nếu trần COD của tuyến áp dụng cho toàn bộ số thu là 350.000đ, thì nhóm không hợp lệ cho COD vì cần thu 380.000đ. Không kiểm tra trên giá niêm yết 400.000đ; cũng không bỏ phí để so 352.000đ rồi kết luận gần đúng.

Nếu một đơn vị thu gồm nhiều nhóm hoặc nhiều kiện cùng giao, cần biết trần áp cho lần thu, từng kiện, từng đơn hay từng chủ thể. Không được tách một khoản 380.000đ thành hai kiện để lách trần nếu quy tắc trần vẫn áp theo đơn vị thu ban đầu.

Phải xác định điều gì xảy ra khi chia kiện sau nhận đơn. Trong chính sách giữ nguyên nghĩa vụ, tổng COD của các lần thu mới phải đúng phần COD còn chưa thu; không nhân tổng cũ lên từng kiện. Mỗi phần hàng đã trả trước phải được nhận diện để người giao không thu lại.

### 4.3. Không tự suy diễn phương thức hỗn hợp

Có ba thiết kế khác nhau:

- Một phương thức cho toàn bộ giỏ, không cho chia nguồn hoặc chia nhóm.
- Một phương thức theo từng nhà bán hoặc từng nhóm thực hiện được hỗ trợ.
- Một kế hoạch thu ở cấp cam kết, trong đó có khoản trả trước và các khoản thu khi giao được phân bổ rõ.

Chỉ thiết kế đã được sản phẩm và vận hành hỗ trợ mới được đề nghị. Nếu chỉ hỗ trợ cách thứ nhất, việc một nhóm không được COD có thể làm **toàn bộ lựa chọn COD không hợp lệ**. Gợi ý trả trước toàn bộ là một lựa chọn để khách đồng ý, không phải lệnh tự đổi.

Nếu có hỗn hợp, phải cho khách biết tổng phải trả, trả trước bao nhiêu, còn phải trả bao nhiêu ở mỗi lần giao, điều kiện chuyển thực hiện và hậu quả nếu không hoàn tất phần trả trước. Không dùng một nhãn “đã thanh toán” cho cả đơn chỉ vì đã nhận đúng khoản trả trước của một nhóm.

## 5. Quy trình xác định một tổ hợp hợp lệ và giải thích khi không tìm được

### 5.1. Trình tự xét trên một bản dữ kiện nhất quán

1. **Cố định tập mua:** Chốt dòng, lượng, cấu hình, vai trò mua/quà, người nhận và phiên bản giỏ đang xét.
2. **Xác định ràng buộc thực hiện:** Nơi nhận, nguồn, dịch vụ, tách hay đi cùng, các điều kiện có thể chặn.
3. **Dựng các phương án có khả năng thực hiện:** Mỗi phương án bao phủ đúng toàn bộ tập mua, có nguồn và phạm vi rõ.
4. **Tính tiền hàng và quyền theo chính sách:** Giá, mã, giảm theo hạng, bộ/quà và cách phân bổ được tính theo đúng thứ tự.
5. **Tính phí theo phương án giao:** Sau đó xác định hỗ trợ, phí ròng và khoản nào khách còn phải trả.
6. **Kiểm tra tổ hợp trả tiền:** Xét điều kiện toàn giỏ, từng nhóm, đơn vị thu, nền trần và khả năng hỗn hợp.
7. **So với nội dung khách đã chọn:** Nếu đổi tổng, nhóm, thời gian, nguồn quyền, phần COD hay phân bổ quan trọng, phát hành bản thay đổi để khách đồng ý đúng nội dung.
8. **Tái kiểm tra và giữ khi nhận đơn:** Phân xử đủ hàng cùng quyền hữu hạn, nhận đúng một kết quả cho một ý định.
9. **Bàn giao kế hoạch thu và thực hiện:** Lưu bản chốt, định danh giữ, các khoản dự kiến/thực thu và trạng thái riêng.

Trình tự tính có thể khác nếu chính sách khác, nhưng phải được nêu rõ. Chẳng hạn, nền hỗ trợ phí giao trước hay sau mã hàng là một quyết định nghiệp vụ, không nên phụ thuộc vào thứ tự gọi màn hình.

### 5.2. Thế nào là “không có phương án”?

Phải trả lý do gắn với phạm vi chặn, không chỉ thông báo “thanh toán không khả dụng”. Ví dụ:

- Nhóm B không có dịch vụ giao tới địa chỉ đã chọn.
- Dịch vụ có thể giao B nhưng không nhận COD; sản phẩm hiện không cho hỗn hợp.
- Có phương án nhưng còn thiếu lượng một thành phần bắt buộc.
- Còn đủ hàng nhưng suất quà bắt buộc đã hết và khách chưa đồng ý phương án không quà.
- Tổ hợp từng nhóm hợp lệ nhưng vượt một hạn mức áp cho toàn bộ cam kết.

Có thể đưa ra lựa chọn cụ thể như đổi nơi nhận, đổi dịch vụ, trả trước, hoặc chỉ mua phần còn đáp ứng. Tuy nhiên, mỗi lựa chọn làm thay đổi tập mua hoặc nghĩa vụ phải tạo bản phương án mới. Không lấy sự đồng ý với phương án ban đầu làm sự đồng ý với mọi cách thay thế.

### 5.3. Các điều kiện bất biến để đối chiếu

- Mỗi đơn vị của tập xác nhận được giao đúng một lần theo phương án đã chấp nhận.
- Tổng tiền hàng ròng của các nhóm bằng tổng tiền hàng ròng của tập mua.
- Tổng hỗ trợ phí không vượt quyền cấp cho cam kết; chia kiện không nhân trần.
- Tổng khoản dự kiến trả trước và dự kiến COD bằng tổng khách phải trả, sau khi xét các nguồn khác nếu chính sách có.
- Khoản thực thu chỉ tăng theo giao dịch thu được xác nhận, không theo thao tác chọn phương thức.
- Một khoản trả trước không đồng thời là một khoản COD còn phải thu.
- Yêu cầu gửi lại không sinh thêm đơn, thêm giữ hay thêm lần tiêu quyền.
- Tiền hoàn không vượt quyền hoàn còn lại và phải xét phần đang xử lý, không chỉ phần đã thành công.

## 6. Ví dụ hoàn chỉnh: ba nhóm giao nhưng chỉ hai nhóm được COD

### 6.1. Dữ kiện và chính sách mẫu

Khách K-17 mua cho một địa chỉ Z1. Tất cả số tiền dùng đồng Việt Nam, đã bao gồm những thành phần giá mà bài yêu cầu; không có thuế hoặc phụ phí nào khác cần cộng ngoài các khoản nêu rõ. Các ca sau dùng cùng bản chốt trừ khi ghi là nhánh độc lập.

| Dòng | Bên bán và nguồn dự kiến | Lượng | Giá một đơn vị | Tiền trước giảm |
|---|---|---:|---:|---:|
| L-A | An, W1 | 2 chiếc A | 300.000đ | 600.000đ |
| L-B | An, W2 | 1 chiếc B | 400.000đ | 400.000đ |
| L-C | Bình, W3 | 1 chiếc C | 200.000đ | 200.000đ |
| L-G | Quà G của chương trình giỏ, đi cùng B từ W2 | 1 chiếc | 0đ | 0đ |

Chính sách mẫu:

- M120 giảm cố định 120.000đ khi tập hàng mua có A và B đạt nền 1.000.000đ; chỉ A/B nhận giảm, phân bổ theo giá trước giảm. C và G không nhận giảm.
- Quyền quà G cần tiền hàng ròng A/B từ 800.000đ trở lên; một suất cho cam kết mua này. G phải có hàng khi nhận đơn; không tự thay quà hay bỏ quà trong ca chính.
- Có ba nhóm giao tiêu chuẩn: K1 giao A, K2 giao B cùng G, K3 giao C. Phí gốc lần lượt 30.000đ, 40.000đ, 30.000đ.
- F30 hỗ trợ tổng cộng 30.000đ cho toàn bộ cam kết tại Z1, không phải 30.000đ mỗi nhóm. Phân bổ theo tỷ trọng phí gốc 30:40:30. Không phụ thuộc số kiện vận hành tách ra về sau.
- COD xét trên tiền hàng ròng cộng phí khách thực trả của đúng nhóm thu. Trần K1 là 600.000đ, K2 là 350.000đ, K3 là 300.000đ. Ba tuyến đều có thu hộ, nhưng vẫn phải xét trần.
- Cho phép trả trước toàn bộ giỏ. Ngoài ra, có hỗ trợ hỗn hợp ở cấp kế hoạch thu: trả trước nguyên nhóm K2, COD nguyên nhóm K1 và K3. Không cho trả trước tùy ý một phần K2 chỉ để đưa COD của K2 xuống trần.
- Toàn bộ tập mua chỉ được nhận cùng một kết quả chấp nhận; trong ca này không chấp nhận riêng nhóm Bình nếu nhóm An hoặc G không đáp ứng.
- Sau nhận đơn, các nhóm cùng chờ hoàn tất khoản trả trước K2 trước khi được chuyển thực hiện. Trong hạn chờ, hàng/quà được giữ đủ. Khi K2 đã thu đủ đúng hạn, chuyển giữ sang nghĩa vụ thực hiện; hạn chờ thu cũ không được giải phóng phần đang thực hiện.
- Ca trả sau giao do B lỗi: bảo lưu tiền A/C cùng hỗ trợ giao đã thực hiện; khách gửi lại G và được nhận kiểm tra. Hoàn riêng tiền hàng ròng B, không hoàn phí giao và không trừ giá tham khảo G. Đây là chính sách của ca, không phải quy tắc cho mọi nguyên nhân trả.

### 6.2. Lập sổ tiền trước khi kiểm tra phương thức

Tiền hàng trước giảm là 1.200.000đ. Nền nhận M120 là 1.000.000đ của A/B:

| Đơn vị | Trước giảm | Phần M120 | Tiền hàng ròng |
|---|---:|---:|---:|
| A-1 | 300.000đ | 36.000đ | 264.000đ |
| A-2 | 300.000đ | 36.000đ | 264.000đ |
| B-1 | 400.000đ | 48.000đ | 352.000đ |
| C-1 | 200.000đ | 0đ | 200.000đ |
| G-1 | 0đ | 0đ | 0đ |
| **Tổng** | **1.200.000đ** | **120.000đ** | **1.080.000đ** |

A/B ròng là 880.000đ nên đạt ngưỡng G. Giữ quà không tạo thêm tiền hàng hoặc thêm phần giảm.

| Nhóm giao/thu | Tiền hàng ròng | Phí gốc | F30 được phân bổ | Phí khách trả | Tổng phải trả theo nhóm |
|---|---:|---:|---:|---:|---:|
| K1: A-1, A-2 | 528.000đ | 30.000đ | 9.000đ | 21.000đ | 549.000đ |
| K2: B-1, G-1 | 352.000đ | 40.000đ | 12.000đ | 28.000đ | 380.000đ |
| K3: C-1 | 200.000đ | 30.000đ | 9.000đ | 21.000đ | 221.000đ |
| **Tổng** | **1.080.000đ** | **100.000đ** | **30.000đ** | **70.000đ** | **1.150.000đ** |

Không lấy 1.150.000đ để so với từng trần COD. Cũng không chỉ lấy 1.080.000đ tiền hàng, vì ca này quy định nền trần gồm phí khách trả.

### 6.3. So sánh các phương án trả tiền

| Phương án | K1 | K2 | K3 | Kết luận cho toàn bộ giỏ |
|---|---|---|---|---|
| P1: trả trước toàn bộ | Trả trước 549.000đ | Trả trước 380.000đ | Trả trước 221.000đ | Hợp lệ theo chính sách; vẫn cần giữ đủ hàng/quà |
| P2: COD toàn bộ | 549.000 ≤ 600.000 | 380.000 > 350.000 | 221.000 ≤ 300.000 | Không hợp lệ vì K2; không được chỉ nhận K1/K3 |
| P3: hỗn hợp được hỗ trợ | COD 549.000đ | Trả trước 380.000đ | COD 221.000đ | Hợp lệ: trả trước 380.000đ, COD còn lại 770.000đ |
| P4: tách B thành hai khoản COD | Không đổi | Hai khoản giả định cộng lại 380.000đ | Không đổi | Không được đề nghị; không phải phương án hỗn hợp đã hỗ trợ |

P3 không biến thành hai lần mua độc lập để tính lại ngưỡng M120. M120 được xét trên đúng tập mua của một cam kết đã định nghĩa. Nếu cửa hàng thực sự tách thành những giao dịch mua độc lập khác, phải xác định lại phạm vi quyền và phát hành báo giá khác, không vừa tách để thu tiền vừa giữ nguyên ngưỡng toàn giỏ theo ý muốn.

### 6.4. Theo phương án P3 từ chấp nhận đến hoàn B

Q17 gắn với giỏ v7, Z1, ba nhóm trên và P3; có hiệu lực đề nghị đến trước 09:05. Khách đồng ý Q17 và gửi I17 lúc 09:01. Cửa hàng tái kiểm tra và giữ đủ A:2/B:1/C:1/G:1, nhận một O17. Hạn chờ khoản trả trước là trước 09:13, tính 12 phút từ chấp nhận; hạn này khác hạn báo giá. Giỏ có hạn riêng, không dùng thay hạn của O17.

| Mốc | Hàng và quyền | Sổ thu và nghĩa vụ |
|---|---|---|
| 09:00 xem Q17 | Mới là đề nghị đủ điều kiện theo dữ kiện đang có | Phải trả 1.150.000đ; thực thu 0đ |
| 09:01 chấp nhận I17 | Giữ đúng A:2/B:1/C:1/G:1 một lần; một lượt M120/F30 và một suất G theo cam kết | Dự kiến trả trước K2 380.000đ; COD K1/K3 770.000đ; chưa coi khoản nào đã thu |
| 09:02 gửi lại I17 | Trả cùng O17 và trạng thái hiện tại; không giữ thêm | Không tạo thêm khoản trả trước hay thêm COD |
| 09:03 nhận xác nhận K2 trả trước đủ | Chuyển đủ hàng/quà sang thực hiện; không còn áp nhánh chưa thu ở hạn 09:13 | Thực thu trả trước 380.000đ; COD chưa thu 770.000đ |
| Đến 09:13 | Tác vụ hạn chờ cũ đối chiếu trạng thái mới, không giải phóng hàng đã chuyển thực hiện | Không tạo nợ hoặc hoàn vì báo giá Q17 đã hết hạn |
| K1 giao thành công và thu đúng | Xuất/giao A:2; không còn giữ cho lượng đã xuất | COD thu 549.000đ; COD còn phải thu 221.000đ; thực thu lũy kế 929.000đ |
| K2 giao thành công | Xuất/giao B:1/G:1 theo phần đã trả trước | Không thu 380.000đ lần nữa |
| K3 giao thành công và thu đúng | Xuất/giao C:1; tất cả nghĩa vụ giao ca chính đã thực hiện | COD thu thêm 221.000đ; thực thu tổng 1.150.000đ; COD còn phải thu 0đ |
| Nhận trả B-1/G-1 do B lỗi | Ghi đúng hiện vật vào nơi kiểm tra, chưa tự tăng khả dụng bán | Duyệt quyền hoàn B 352.000đ; lệnh RF-B17 còn chờ chiếm đúng phần quyền này |
| RF-B17 thành công, xác nhận tới lại | Không nhận thêm B/G hoặc mở thêm suất quà | Hoàn thành công 352.000đ một lần; tiền ròng 798.000đ |

Đối chiếu cuối ca: A còn giữ 528.000đ + C còn giữ 200.000đ + phí giao đã thực hiện 70.000đ = 798.000đ. Nguồn trả trước K2 thu 380.000đ, hoàn tiền hàng 352.000đ, còn 28.000đ phí; COD lịch sử K1/K3 là 770.000đ. Tổng ròng 28.000 + 770.000 = 798.000đ. Không ghi một khoản COD âm tại K2 để thay cho hoàn nguồn trả trước.

### 6.5. Hai nhánh độc lập không cộng vào lịch sử trên

**Quà cuối không giữ được lúc nhận I17:** Nếu G đã được giao dịch khác giữ trước khi I17 được chấp nhận, toàn bộ đề nghị hiện tại chưa được nhận. Không tạo riêng O17 cho K1/K3, không thu K2 và không ghi đã cam kết G. Có thể đề nghị lựa chọn khác theo chính sách, nhưng phải tính và lấy sự đồng ý mới.

**Tiền K2 đến sau hết giữ:** Giả sử K2 chưa thu đến 09:13, không có kết quả thu chưa rõ cần đối chiếu; hết giữ được xác nhận hợp lệ, hàng/quà đã giải phóng và B cuối đã thuộc khách khác. Tại 09:15 có khoản thực nhận 380.000đ của I17. Chính sách nhánh này không tiếp tục đơn khi không đủ tập mua. Cửa hàng ghi một khoản thực thu và một nghĩa vụ hoàn 380.000đ, không khôi phục B, không thu COD 770.000đ và không hoàn cả 1.150.000đ chưa từng thu. Xác nhận tiền đến lặp chỉ cập nhật cùng giao dịch.

### 6.6. Sản phẩm bàn giao PA-Q17: bộ quyết định một phương án toàn giỏ

Đầu ra của phân tích không chỉ là danh sách ba phương thức. Bộ PA-Q17 sau là bản mẫu để chủ sản phẩm, kiểm thử và vận hành cùng xác định **đề nghị nào được phép chấp nhận và mỗi lần giao được thu gì**. Nó dùng đúng dữ kiện mục 6.1–6.5, không bổ sung một khả năng thanh toán mà ca chưa hỗ trợ.

| Thành phần của sản phẩm | Nội dung hoàn chỉnh áp dụng cho Q17 |
|---|---|
| Phạm vi và phiên bản | K-17, giỏ v7, nơi nhận Z1; A-1/A-2 ở K1–W1, B-1/G-1 ở K2–W2, C-1 ở K3–W3; mỗi đơn vị xuất hiện một lần |
| Bản tiền | A-1/A-2/B-1/C-1/G-1 ròng 264.000/264.000/352.000/200.000/0đ; M120 tổng 120.000đ; F30 tổng 30.000đ; phí ròng K1/K2/K3 là 21.000/28.000/21.000đ |
| Tổ hợp được đề nghị | P1 trả trước toàn bộ 1.150.000đ; P3 trả trước nguyên K2 và COD nguyên K1/K3; P2 bị chặn ở K2; P4 không phải khả năng sản phẩm được hỗ trợ |
| Kế hoạch khách chọn | P3: TT-K2 380.000đ; COD-K1 549.000đ; COD-K3 221.000đ; tổng 1.150.000đ; số thu khi giao K2 bằng 0đ |
| Điều kiện nhận | Khách đồng ý đúng Q17/P3 trước 09:05; tái kiểm tra đủ mọi nhóm, giữ đủ hàng, một lượt M120/F30 và một suất G; ca không cho chấp nhận riêng phần còn đủ |
| Kết quả một ý định | I17 cùng nội dung đọc O17 hoặc trạng thái hiện tại; I17 đổi thành P1 bị xung đột; một chỗ giữ thành công không đồng nghĩa cả giỏ đã nhận |
| Điều kiện chuyển thực hiện | O17 chấp nhận 09:01, chờ khoản TT-K2 đến trước 09:13; đủ 380.000đ lúc 09:03 chuyển cả tập sang thực hiện, không tiếp tục chạy nhánh giải phóng vì chưa thu |
| Bàn giao từng lần thu | K1 thu 549.000đ một lần; K2 đã trả trước nên không thu lại; K3 thu 221.000đ một lần; mọi chia kiện sau đó phải phân chia nghĩa vụ còn lại, không sao chép tổng |
| Quyền sau giao của ca chính | B lỗi và B/G được nhận kiểm tra; RF-B17 hoàn 352.000đ từ tiền trả trước K2; khi chờ đã chiếm quyền; cuối ca ròng 798.000đ, trong đó K2 giữ lại đúng 28.000đ phí |
| Kết thúc nhánh tiền muộn | Khi đã giải phóng hợp lệ, B không còn và không tiếp tục: TT-K2 thực nhận muộn 380.000đ chỉ sinh nghĩa vụ hoàn 380.000đ; COD chưa thu 770.000đ không biến thành tiền hoàn |

Bộ này có thể tách thành các trường dữ liệu trong sản phẩm thực tế, nhưng các liên kết phải còn nguyên: **đơn vị hàng → nhóm thực hiện → nghĩa vụ thu → giao dịch thực thu → quyền hoàn**. Tên trường hay số bảng lưu không quyết định nghiệp vụ. Đạt yêu cầu khi truy được một khoản hoàn của B về đúng tiền hàng 352.000đ trong khoản TT-K2 380.000đ, đồng thời chứng minh được 28.000đ còn lại là phí đã thực hiện chứ không phải COD chưa thu.

Bốn lựa chọn thiết kế cần giải thích khi bàn giao:

1. **Giữ ranh giới toàn tập mua, dù chia nhóm vận hành:** khách đồng ý A/B/C/G cùng một tập. Nhận riêng K1/K3 khi K2 thất bại có thể làm mất mã hoặc quà mà khách chưa chấp thuận. Vì vậy PA-Q17 cho phép nhiều nhóm giao, không cho biến thiếu nhóm thành mua thiếu âm thầm.
2. **Đặt trần ở đúng đơn vị thu và dùng phí ròng:** K2 cần thu 380.000đ, không phải giá B 400.000đ hoặc chỉ hàng ròng 352.000đ. Tách kiện không tạo quyền lách trần 350.000đ; cách hợp lệ ở ca này là phương án P3 đã được hỗ trợ và đồng ý.
3. **Tách kế hoạch thu khỏi thực thu:** P3 có 770.000đ COD dự kiến nhưng sau 09:03 mới thực nhận 380.000đ. Cách tách này ngăn nhãn “đã thanh toán” làm kho bỏ thu COD, và ngăn nhánh tiền muộn hoàn cả 1.150.000đ chưa từng nhận.
4. **Giữ bản chốt để hoàn theo nguồn:** B/G quay về không tạo một giỏ mua mới để tính mã lại. Dùng phân bổ và chính sách trả đã chốt cho B; phần đang hoàn chiếm quyền trước khi có kết quả cuối, nên nhiều nhân viên không thể cấp lại cùng 352.000đ.

### 6.7. Tiêu chí Given–When–Then cho PA-Q17 và các biên quyết định

| Mã | Given — điều kiện trước | When — sự kiện | Then — kết quả phải đối chiếu |
|---|---|---|---|
| PA-G1 | Q17 có đúng bản tiền mục 6.2, khách chưa chọn P3 | Khách chọn COD toàn bộ | Chặn đúng K2 vì 380.000 > 350.000đ, không nhận một đơn thiếu K2 và không tự đổi sang trả trước |
| PA-G2 | P3 đã được khách đồng ý, đủ các nguồn và quyền lúc 09:01 | Chấp nhận I17 | Một O17 giữ A:2/B:1/C:1/G:1, ghi TT-K2 380.000đ/COD 770.000đ dự kiến; thực thu vẫn 0đ |
| PA-G3 | I17 đã nhận, phản hồi tới khách bị mất | Cùng I17/P3 gửi lại; hoặc cùng khóa nhưng đổi P1 | Cùng nội dung đọc O17; đổi nội dung bị xung đột; cả hai không nhân giữ hay tạo khoản thu mới |
| PA-G4 | K2 thu đủ 380.000đ lúc 09:03 và đã chuyển thực hiện | Tác vụ hạn chờ cũ chạy 09:13; K2 được giao sau đó | Không giải phóng phần đang thực hiện; K2 thu khi giao 0đ; K1/K3 vẫn còn nghĩa vụ COD tương ứng |
| PA-G5 | K1 đã giao/thu 549.000đ, TT-K2 đã thu 380.000đ | K3 giao/thu 221.000đ, thông báo thu tới lặp | Thực thu tổng 1.150.000đ một lần, COD còn 0đ; từng nhóm vẫn có liên kết về khoản thật đã thu |
| PA-G6 | B/G được nhận kiểm tra ở ca chính, RF-B17 còn chờ | Gửi lại R-B17 hoặc hồ sơ khác nhắm B-1; sau đó xác nhận RF tới hai lần | Không cấp thêm quyền; hoàn thành công 352.000đ một lần, tiền ròng 798.000đ; chưa tự tăng B/G bán được |
| PA-G7 | Nhánh độc lập trước nhận đơn: G cuối đã thuộc giao dịch khác | I17 đề nghị nhận toàn Q17 | Không báo đủ quà, không nhận riêng K1/K3; chỗ giữ dở phải được đối chiếu/giải quyết theo trạng thái, không bỏ quên |
| PA-G8 | Nhánh độc lập đã giải phóng hợp lệ 09:13, B thuộc khách khác, chưa giao hay thu COD | TT-K2 380.000đ thực nhận muộn, thông báo tới lặp | Một thực thu và một nghĩa vụ hoàn 380.000đ; không hồi sinh B, không thu COD 770.000đ, không hoàn 1.150.000đ |

PA-G1–G6 kiểm tra các mốc và lựa chọn của bộ PA-Q17; những hành động thử xung đột không làm thay đổi ca chính. PA-G7 và PA-G8 là các nhánh khôi phục dữ kiện riêng, không cộng hiện vật hoặc khoản hoàn vào lịch sử đã giao đủ ở G6. Bộ tiêu chí là đầu ra phân tích mẫu, không phải tuyên bố đã chạy thành công trên một hệ thống bán hàng thật.

## 7. Tập phương án phải thay đổi nhất quán khi khách sửa đầu vào

### 7.1. Đổi địa chỉ hoặc dịch vụ

Z1 có F30 và COD theo trần nêu trên không có nghĩa Z2 cũng vậy. Nếu Z2 không được F30, phải tính lại phí ròng và khoản COD trước khi kiểm tra trần. Chẳng hạn K1 có thể tăng từ 549.000đ lên 558.000đ khi mất phần hỗ trợ 9.000đ, còn K2 từ 380.000đ lên 392.000đ. Đây là hai ví dụ chênh lệch theo nhóm từ cùng phí gốc, không phải báo giá đủ của Z2; còn phải kiểm tra nguồn và dịch vụ của Z2 trước khi đề nghị.

Nếu chọn giao nhanh nhưng K2 không có dịch vụ đó, không thể xác nhận “nhanh cho cả giỏ”. Có thể đề nghị nhanh K1/K3 và tiêu chuẩn K2 nếu sản phẩm cho tổ hợp; phải trình bày lịch, phí và cách trả của từng phần. Khách đồng ý “nhanh” ở một nhóm không phải đã đồng ý tổ hợp mới cho tất cả.

### 7.2. Bỏ một nhóm hoặc giảm lượng

Nếu khách bỏ B để tiếp tục, tập mua A/C không còn đạt điều kiện M120 và không còn quyền G theo chính sách mẫu. Không lấy tổng cũ trừ 380.000đ của K2 rồi nhận phần còn lại, vì 380.000đ chứa cả phân bổ giá và phí của phương án cũ. Cần tính lại giá A/C, quyền F30 theo điều kiện thực tế và nhóm giao mới.

Khác với bỏ B **trước nhận đơn**, hoàn B lỗi **sau giao** ở mục 6 dùng chính sách bảo lưu lịch sử riêng. Không lấy phương án giỏ mới để viết lại tiền hoàn 352.000đ của B đã mua.

### 7.3. Đổi cách trả nhưng tổng không đổi

P1 và P3 có thể cùng tổng 1.150.000đ nhưng nghĩa vụ rất khác. P1 thu trước 1.150.000đ; P3 thu trước 380.000đ và COD 770.000đ. Bản khách xác nhận phải thể hiện sự khác biệt này. Không coi đó là thay đổi không đáng kể chỉ vì con số tổng bằng nhau.

Nếu đổi từ P3 sang P1 khi khoản trả trước K2 đã gửi nhưng chưa rõ kết quả, phải đối chiếu hoặc có quy tắc chuyển được kiểm soát. Không tạo khoản mới 1.150.000đ rồi bỏ quên khoản cũ 380.000đ, vì nếu cả hai thành công sẽ thu thừa. Khoản đã thực nhận, phần còn phải thu và phương án khách đồng ý phải được nối bằng định danh, không bằng suy đoán “lần bấm sau thay lần trước”.

## 8. Nhiều người cùng mua và một yêu cầu được gửi lại

### 8.1. Ranh giới quyết định hàng cuối

Một phương án giao hợp lệ về vùng và giá không giải quyết việc hai khách cùng mua B cuối. Cần phân xử ở nơi lượng được cam kết. Chỉ một giao dịch được giữ đơn vị ấy. Giao dịch còn lại nhận kết quả thiếu hàng hoặc lựa chọn mới, không có hàng giữ âm và không được thu tiền như đã có đủ.

Nếu A và B dùng chung một nguồn vật lý với một bộ khác, việc tách nhóm hiển thị không tạo hai kho độc lập. Lượng phải giữ phải tổng hợp theo nguồn thật và đơn vị quy đổi. Tương tự, quà G và G bán lẻ có thể cùng nguồn; quyền quà và hàng để thực hiện quyền là hai điều kiện cần kiểm tra riêng.

### 8.2. Một ý định, một kết quả nhận đơn

I17 phải gắn với nội dung đủ xác định: tập mua, bản giỏ, bản phương án, người nhận/nơi nhận, nhóm giao, bản tiền, kế hoạch trả trước/COD và lựa chọn quyền hữu hạn. Gửi lại cùng I17 với cùng nội dung đọc cùng O17 hoặc cùng trạng thái xử lý.

Nếu cùng I17 nhưng khách đổi P3 thành P1, không được trả “thành công” cho nội dung mới trong khi O17 vẫn mang COD. Cần báo xung đột nội dung và hướng xử lý thích hợp. Nếu khách thật sự muốn sửa đơn đã chấp nhận, đó là một nghiệp vụ thay đổi cam kết có điều kiện, không phải lặp lại checkout.

Đổi sang khóa yêu cầu mới cũng không tự chứng minh có ý định mua mới. Cần quan hệ với lượt xác nhận và phần lượng đã chuyển sang đơn để tránh đặt trùng từ hai tab. Kết quả chưa rõ không được tự biến thành thất bại chắc chắn chỉ vì trình duyệt hết thời gian chờ.

### 8.3. Chấp nhận toàn giỏ và giữ từng nhóm

Hạ tầng có thể cần giữ ở nhiều nguồn, nhưng kết quả nghiệp vụ không được để khách nhận một cam kết nửa vời ngoài chính sách. Nếu giữ K1 thành công rồi K2 thất bại, cần giải quyết chỗ giữ K1 theo cơ chế bù hoặc trạng thái chờ có hạn đã định. Không kết luận toàn giỏ thành công trước khi đủ điều kiện.

Trong ca mẫu, khách không cho nhận một phần nên kết quả cuối không có đơn chỉ K1. Khi chưa kết thúc đối chiếu giữ, đầu ra phải trung thực là đang xử lý, không vừa báo thất bại để khách đặt lại vừa còn giữ hàng vô thời hạn ở lần trước.

## 9. Theo dõi giao, thu và hoàn theo các sổ khác nhau

### 9.1. Không thu COD khi phần ấy đã trả trước

Phiếu giao cần nhận biết số phải thu của chính lần giao, không suy từ tổng đơn trừ một số “đã trả” không có phân bổ. Với P3, K2 có hàng B/G nhưng số thu khi giao là 0đ. K1 thu 549.000đ và K3 thu 221.000đ theo lịch sử cam kết.

Nếu K1 bị chia hai kiện sau nhận đơn, phải phân bổ lại phần COD chưa thu theo quy tắc vận hành đã hỗ trợ và liên kết về cùng nghĩa vụ 549.000đ. Hai kiện không được cùng mang 549.000đ. Nếu một kiện đã thu, phần còn lại chỉ mang khoản chưa thu tương ứng.

### 9.2. Giao không thành công không phải đã thu rồi hoàn

Nhánh độc lập: K1 giao không thành công và chưa thu đồng nào. Việc quyết định hủy K1 có thể làm phát sinh điều chỉnh nghĩa vụ, phí hoặc quyền theo chính sách riêng. Nhưng không được ghi hoàn 549.000đ vì đó mới là khoản dự kiến COD, không phải tiền đã thực nhận.

Nếu một đơn vị đã giao nhưng khoản thu chưa rõ, tách trạng thái giao khỏi thu. Không tự gửi thêm lệnh thu hoặc kết luận khách còn nợ chỉ từ việc thông báo thu chưa tới. Cần đối chiếu đúng giao dịch và đơn vị thu.

### 9.3. Hoàn một phần và khoản đang chờ

Trong ca chính, quyền hoàn B là 352.000đ và nguồn tiền B nằm trong khoản trả trước K2. Khi RF-B17 còn chờ, khoản 352.000đ đã được cấp cho nghĩa vụ ấy; một nhân viên khác không được tạo thêm RF khác chỉ vì báo cáo “đã hoàn thành công” còn là 0đ.

Nếu RF-B17 thất bại chắc chắn, việc thử lại phải cùng nghĩa vụ và không vượt quyền còn lại. Nếu kết quả chưa rõ, tiếp tục đối chiếu cùng giao dịch; không coi chưa biết là thất bại chắc chắn. Xác nhận thành công đến hai lần không tạo hai khoản hoàn hoặc hai lần tăng hàng bán được.

Tiền hoàn không chứng minh hiện vật đã được kiểm nhận. B nhận về có thể đang ở khu kiểm tra, G cũng vậy. Chỉ tăng lượng có thể hứa bán khi đạt điều kiện nhập lại đã định, độc lập với lúc tiền hoàn thành công.

## 10. Hồ sơ phương án và luồng bàn giao

### 10.1. Dữ liệu tối thiểu cần giải thích được

| Nhóm dữ liệu | Nội dung cần giữ | Dùng để kiểm tra điều gì |
|---|---|---|
| Phạm vi xác nhận | Dòng/đơn vị, lượng, cấu hình, chủ thể bán và vai trò quà/bộ | Không thiếu hoặc nhân lượng |
| Bản phương án | Mã, phiên bản, địa chỉ/khu vực, dịch vụ, nguồn, lịch và hạn | Không nhận một bản lai |
| Phân nhóm | Mỗi phần lượng thuộc nhóm thực hiện và đơn vị thu nào | Không thu hai lần khi chia kiện |
| Tiền theo đơn vị | Giá, giảm, phần dư, tiền hàng ròng | Tính đúng nền trần và tiền hoàn |
| Phí và hỗ trợ | Phí gốc, quyền, phạm vi trần và phân bổ | Không nhân F30 theo nhóm/kiện |
| Kế hoạch trả tiền | Phương thức từng phần, dự kiến trả trước, dự kiến COD | Tổng bằng nghĩa vụ của giỏ |
| Kết quả giữ | Nguồn, lượng, định danh, hạn, trạng thái chuyển thực hiện | Không nhầm đủ điều kiện với đã giữ |
| Sự đồng ý | Bản khách nhìn/xác nhận, nội dung thay đổi và quyết định | Cùng tổng nhưng khác COD vẫn cần đúng đồng ý |
| Định danh ý định | Lượt xác nhận, khóa yêu cầu, dấu nội dung và kết quả | Gửi lại không nhân đơn |
| Sổ thu/hoàn | Khoản dự kiến, thực nhận, đang đối chiếu, đang hoàn và đã hoàn | Không thu/hoàn giả hoặc vượt quyền |
| Lý do không hợp lệ | Nhóm chặn, điều kiện, nguồn căn cứ và lựa chọn có thể đề nghị | Người mua biết sửa điều gì |

Không cần thu thập mọi thông tin có thể có. Dữ liệu người nhận và thanh toán chỉ cần đúng phần phục vụ giao dịch và quyền truy cập liên quan. Bên giao cần biết khoản phải thu của lần giao, không mặc nhiên được xem mọi quyền lợi, lịch sử điểm hay thông tin thanh toán không liên quan.

### 10.2. Sơ đồ quyết định

```mermaid
flowchart TD
    A["Nhận tập mua và lựa chọn của khách"] --> B{"Đã có ý định này?"}
    B -- "Có, cùng nội dung" --> C["Đọc cùng kết quả hoặc trạng thái"]
    B -- "Chưa có hoặc có nội dung khác" --> D{"Nội dung hợp lệ và không xung đột?"}
    D -- "Không" --> E["Giải thích xung đột, không nhân cam kết"]
    D -- "Có" --> F["Dựng đủ nhóm giao và tính tiền nhất quán"]
    F --> G{"Tổ hợp giao và trả tiền hợp lệ?"}
    G -- "Không" --> H["Nêu phần chặn và đề nghị lựa chọn mới"]
    G -- "Có" --> I{"Khách đồng ý đúng bản và còn hiệu lực?"}
    I -- "Không" --> H
    I -- "Có" --> J["Tái kiểm tra và giữ đủ hàng cùng quyền"]
    J --> K{"Đủ điều kiện nhận toàn bộ tập mua?"}
    K -- "Không" --> H
    K -- "Có" --> L["Nhận một đơn, bàn giao kế hoạch thu và giao"]
    L --> M["Đối chiếu từng khoản thu, giao và hoàn"]
```

Nhánh quay về lựa chọn mới không cho phép bỏ quên những chỗ giữ dở dang. Cơ chế xử lý chúng phải theo trạng thái và hạn của nghiệp vụ giữ, đồng thời trả đúng mức chắc chắn cho khách. Sơ đồ là mô hình quyết định, không chứng minh một hệ thống cụ thể đã xử lý nguyên tử hay đã được kiểm thử thực tế.

## 11. Ma trận tiêu chí nghiệm thu theo kết quả nhìn thấy được

Các ca CKP dùng dữ kiện mục 6, trừ khi ghi rõ nhánh thay thế. Mỗi ca độc lập được khôi phục dữ liệu trước chạy; không cộng tiền hoặc lượng giữa những nhánh loại trừ nhau.

| Mã | Điều kiện và hành động | Kết quả cần quan sát |
|---|---|---|
| CKP01 | Tính Q17 từ A:2/B:1/C:1/G:1 | Hàng ròng 1.080.000đ, phí ròng 70.000đ, tổng 1.150.000đ |
| CKP02 | Chọn COD cho cả ba nhóm | Chặn P2 vì K2 cần thu 380.000đ vượt 350.000đ; không tạo đơn K1/K3 riêng |
| CKP03 | Chọn P3 theo khả năng hỗn hợp đã hỗ trợ | Trả trước K2 380.000đ, COD K1 549.000đ và K3 221.000đ; khớp tổng |
| CKP04 | Môi trường khác không hỗ trợ hỗn hợp, khách chọn COD | Không tự phát sinh P3; chỉ đưa lựa chọn khả dụng để khách đồng ý |
| CKP05 | Tách K2 thành hai kiện nhưng không đổi đơn vị trần | Không dùng chia kiện để biến COD K2 thành hợp lệ |
| CKP06 | K2 không có dịch vụ nhanh, khách chọn nhanh toàn giỏ | Không xác nhận nhanh cho toàn giỏ; nếu có tổ hợp thì trình bày bản mới |
| CKP07 | Đổi từ Z1 sang địa chỉ chưa đủ vùng phục vụ | Không dùng F30/COD cũ để nhận đơn; trả yêu cầu bổ sung hoặc không phục vụ đúng nhóm |
| CKP08 | Chia K1 thành nhiều kiện vận hành sau nhận đơn | Tổng F30 vẫn 30.000đ; không nhân tổng hỗ trợ theo kiện |
| CKP09 | Giảm hoặc bỏ B trước nhận đơn | Tính lại M120/G và phí theo tập mới; không trừ cơ học 380.000đ từ Q17 |
| CKP10 | P1 và P3 cùng tổng nhưng khách đổi cách trả | Bản xác nhận nêu khác biệt trả trước/COD; không coi chỉ tổng là đủ đồng ý |
| CKP11 | Đủ mọi điều kiện và giữ nguồn thành công, nhận I17 09:01 | Một O17, giữ A:2/B:1/C:1/G:1; dự kiến thu chưa biến thành thực thu |
| CKP12 | Một nhóm không giữ đủ ở chính sách nhận toàn bộ | Không báo thành công toàn giỏ hoặc nhận một phần ngoài ý định; xử lý giữ dở theo quy tắc |
| CKP13 | Hai khách tranh B cuối | Chỉ một cam kết giữ B; người còn lại thiếu hàng, không hứa giao vượt lượng |
| CKP14 | G cuối thuộc khách khác trước nhận I17 | Không cam kết G giả hoặc tự bỏ G; không chấp nhận riêng nhóm còn lại |
| CKP15 | I17 cùng nội dung gửi lại sau mất phản hồi | Cùng O17 hoặc trạng thái xử lý; không thêm giữ, khoản thu hay lượt ưu đãi |
| CKP16 | I17 được gửi lại nhưng P3 đổi thành P1 | Báo xung đột nội dung; không trả thành công cho phương án khác với O17 |
| CKP17 | 09:03 K2 trả trước đủ, tác vụ hạn cũ chạy 09:13 | Giữ đã chuyển thực hiện không bị giải phóng; COD vẫn còn 770.000đ chưa thu |
| CKP18 | K2 giao sau khi đã trả trước | Số thu tại K2 là 0đ, không thu lại 380.000đ |
| CKP19 | K1 rồi K3 giao và thu đúng | Thực thu 929.000đ rồi 1.150.000đ; COD còn phải thu 221.000đ rồi 0đ |
| CKP20 | K1 không giao thành công và chưa thu COD, nhánh độc lập | Không ghi hoàn 549.000đ chưa từng thu; điều chỉnh nghĩa vụ theo căn cứ riêng |
| CKP21 | Hết/giải phóng giữ hợp lệ, B thuộc khách khác, nhận muộn K2 380.000đ | Ghi thực nhận và nghĩa vụ hoàn 380.000đ một lần; không thu COD hoặc hồi sinh B |
| CKP22 | B lỗi/G được nhận trả ở ca chính | Một quyền hoàn B 352.000đ; không hoàn giá B 400.000đ hoặc giá tham khảo G |
| CKP23 | RF-B17 còn chờ, khách/nhân viên gửi thêm cho cùng B-1 | Không cấp thêm quyền hoàn; phần chờ đã chiếm 352.000đ |
| CKP24 | RF-B17 thành công hai thông báo, B/G còn kiểm tra | Hoàn 352.000đ một lần, ròng 798.000đ; không tự tăng hàng bán được |

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả trong giao dịch | Cách sửa yêu cầu |
|---|---|---|
| Chỉ kiểm tra địa chỉ, dịch vụ và phương thức đều đã chọn | Nhận một tổ hợp không thực hiện được | Kiểm tra đồng thời trên đúng nhóm, nguồn, khoản phải thu và tập mua |
| Mỗi dòng có một phương thức hợp lệ nên cả giỏ hợp lệ | Không có kế hoạch thu chung được sản phẩm hỗ trợ | Nêu mô hình một phương thức hay hỗn hợp và điều kiện liên nhóm |
| So trần COD với tiền hàng nhưng bỏ phí | Cho nhóm vượt khoản thu thực tế | Chốt nền trần và kiểm tra đúng 380.000đ ở K2 |
| Tự chuyển nhóm bị chặn sang trả trước | Khách bất ngờ phải trả một khoản chưa đồng ý | Phát hành bản kế hoạch thu và lấy xác nhận đúng nội dung |
| Tách kiện để nhân trần hỗ trợ hoặc né trần COD | Tăng quyền không có căn cứ, sai đối soát | Định nghĩa phạm vi quyền/trần độc lập với số kiện hiển thị |
| Nhận trước vài nhóm trong chính sách toàn bộ | Giao một phần giỏ ngoài ý định khách | Giữ và chấp nhận theo ranh giới cam kết; xử lý phần dở dang rõ ràng |
| Xem quà giá 0 là không cần nguồn giao | Hứa một món không có để thực hiện | Quản lý quyền, lựa chọn và lượng quà thực sự riêng |
| Đồng ý cùng tổng là đồng ý mọi phương thức | Sai phần trả trước hoặc thu lại khi giao | Lưu bản nội dung theo nhóm, thời gian, tiền và cách trả |
| Mất phản hồi thì tạo một đơn mới | Nhân giữ, nhân nợ và nhân thu | Liên kết ý định và đọc lại cùng kết quả; xử lý xung đột nội dung |
| Hạn báo giá hết làm đơn đã nhận mất hiệu lực | Giải phóng hàng đang thực hiện | Tách hạn báo giá, hạn chờ thu/giữ và trạng thái thực hiện |
| Thấy “trả trước K2 thành công” là đã thu toàn đơn | Thiếu thu COD hoặc báo sai tình trạng | Lưu thực thu và phần COD chưa thu riêng theo nghĩa vụ |
| COD chưa thu nhưng hủy thì ghi hoàn ngay | Tạo hoàn tiền giả | Đối chiếu thực nhận trước khi cấp quyền hoàn |
| Hoàn B theo giá hiện tại hoặc tính lại giỏ đã giao | Hoàn sai 352.000đ và đổi quyền A/C | Dùng phân bổ lịch sử và chính sách theo nguyên nhân trả |
| Khoản hoàn chờ chưa phải thành công nên không chiếm quyền | Hai người hoàn cùng một đơn vị | Xét cả phần đang xử lý và đã thành công của cùng nghĩa vụ |

## Bài thực hành

Các bài sau độc lập với ca chính và với nhau. Chỉ dùng chính sách được nêu trong từng bài; không tự mang F30, ngưỡng G hay trần COD mục 6 sang.

### Bài 1. Chọn được từng phần nhưng có nhận được cả giỏ không?

Giỏ có X một chiếc 360.000đ và Y một chiếc 240.000đ. Không giảm tiền hàng, không quà. X ở nhóm DX có phí 30.000đ, Y ở DY có phí 20.000đ. Một quyền hỗ trợ phí cố định 10.000đ cho cả cam kết, phân bổ DX 6.000đ và DY 4.000đ. Trần COD xét trên cả hàng và phí ròng: DX 400.000đ, DY 250.000đ.

Sản phẩm A chỉ cho một phương thức chung, có trả trước toàn bộ hoặc COD toàn bộ. Sản phẩm B có cùng dữ kiện nhưng thêm khả năng trả trước nguyên nhóm và COD nguyên nhóm. Cả hai đều chỉ nhận toàn bộ tập mua.

Yêu cầu:

1. Tính tiền từng nhóm và tổng giỏ.
2. Kết luận lựa chọn COD toàn bộ ở cả hai sản phẩm.
3. Đưa một phương án hợp lệ của A và một phương án hỗn hợp hợp lệ của B; nêu số trả trước và COD.
4. Nếu khách chưa đồng ý trả trước DY, hệ thống B có được tự nhận DX bằng COD và DY trả trước không?

<details>
<summary>Tự đối chiếu bài 1</summary>

1. DX có phí ròng 24.000đ, tổng 384.000đ. DY có phí ròng 16.000đ, tổng 256.000đ. Tổng 640.000đ, gồm hàng 600.000đ và phí ròng 40.000đ.
2. COD toàn bộ không hợp lệ: DX 384.000đ không vượt 400.000đ, nhưng DY 256.000đ vượt 250.000đ. Kết quả ở cấp giỏ là chặn lựa chọn ấy, không nhận riêng DX.
3. A có thể đề nghị trả trước toàn bộ 640.000đ. B có thể đề nghị trả trước DY 256.000đ, COD DX 384.000đ. Tổng hai phần đúng 640.000đ; vẫn cần kiểm tra đủ nguồn và khách đồng ý.
4. Không. Khả năng hỗ trợ hỗn hợp không thay cho sự đồng ý của khách. Cần bản xác nhận nêu rõ 256.000đ trả trước và 384.000đ khi nhận; chưa đồng ý thì chưa được nhận cam kết ấy.

</details>

### Bài 2. Một đơn hỗn hợp và một lần trả hàng

Khách mua hai M giá 250.000đ/chiếc và một N giá 500.000đ. M/N cùng đủ điều kiện mã giảm cố định 100.000đ, chia theo giá trước giảm. Không quà. Nhóm DM giao hai M, phí 30.000đ; DN giao N, phí 50.000đ. Hỗ trợ phí toàn cam kết 20.000đ, đã phân bổ đúng chính sách DM 8.000đ và DN 12.000đ. Trần COD gồm phí ròng: DM 500.000đ, DN 450.000đ. Có hỗ trợ trả trước nguyên nhóm/COD nguyên nhóm.

Khách đồng ý trả trước DN và COD DM. Hệ thống giữ đủ, chấp nhận, nhận đủ khoản trả trước rồi giao/thu đủ các phần. Sau đó một M bị lỗi được nhận trả; chính sách bảo lưu món còn giữ và toàn bộ phí đã thực hiện, hoàn riêng tiền hàng ròng M. Khoản hoàn R-M còn chờ khi khách gửi lại.

Yêu cầu:

1. Lập phân bổ mã theo từng đơn vị và sổ tổng từng nhóm.
2. Chứng minh vì sao COD toàn bộ không hợp lệ và hỗn hợp được chọn hợp lệ.
3. Nêu thực thu sau khi DN trả trước, sau khi DM thu COD; số thu khi DN giao.
4. Tính quyền hoàn một M, kết quả gửi lại khi đang chờ và tiền ròng sau hoàn thành công.
5. Nếu M nhận về đang kiểm tra, tiền hoàn thành công có cho tăng ngay lượng M hứa bán không?

<details>
<summary>Tự đối chiếu bài 2</summary>

1. Hàng trước giảm 1.000.000đ. Hai M nhận tổng 50.000đ giảm, mỗi M giảm 25.000đ và ròng 225.000đ. N nhận 50.000đ giảm, ròng 450.000đ. DM có hàng 450.000đ, phí ròng 22.000đ, tổng 472.000đ. DN có hàng 450.000đ, phí ròng 38.000đ, tổng 488.000đ. Tổng giỏ 960.000đ.
2. DM COD 472.000đ không vượt 500.000đ, DN COD 488.000đ vượt 450.000đ. COD toàn bộ không hợp lệ. Trả trước DN 488.000đ cộng COD DM 472.000đ hợp lệ theo khả năng hỗn hợp, nếu các điều kiện còn lại đều đủ và khách đã đồng ý.
3. Sau DN trả trước, thực thu 488.000đ và COD chưa thu 472.000đ. Sau DM giao/thu, thực thu 960.000đ. DN giao không được thu thêm 488.000đ.
4. Quyền hoàn M là 225.000đ, không phải 250.000đ giá trước mã. Khi R-M đang chờ, chính phần quyền này đã bị chiếm; gửi lại đọc cùng nghĩa vụ, không thêm khoản. Sau thành công, tiền ròng 735.000đ, bằng M còn giữ 225.000đ + N 450.000đ + phí ròng đã thực hiện 60.000đ.
5. Không. Sổ hiện vật và trạng thái kiểm nhận quyết định khả dụng hứa bán. Hoàn tiền không chứng minh hàng đạt điều kiện bán lại.

</details>

### Bài 3. Món cuối, phương án cũ và tiền đến sau hạn

Giỏ có U một chiếc 400.000đ và V một chiếc 200.000đ, không mã giảm tiền hàng, không quà. Nhóm DU có phí ròng 30.000đ; DV có phí ròng 20.000đ. V không hỗ trợ COD. Sản phẩm có hỗn hợp theo nguyên nhóm; khách đồng ý Q9 trả trước DV 220.000đ và COD DU 430.000đ.

Q9 có hiệu lực đề nghị đến trước 15:05. I9 được chấp nhận lúc 15:03, giữ U:1/V:1 trong 10 phút chờ đủ khoản trả trước, tức trước 15:13. Chỉ khi xác nhận chưa thu và không còn kết quả chưa rõ cần đối chiếu tại hạn chờ, hệ thống mới giải phóng giữ hợp lệ và không tiếp tục đơn. Trong nhánh của bài, đã xác nhận chưa thu, giải phóng lúc 15:13; V cuối thuộc khách khác lúc 15:14. Khoản 220.000đ của I9 thực nhận lúc 15:15, thông báo đến hai lần. Không có hàng nào của I9 được giao và không có COD nào được thu.

Yêu cầu:

1. Q9 hết hạn lúc 15:05 có làm I9 đã nhận lúc 15:03 tự mất cam kết ngay không? Phân biệt các hạn.
2. Gửi lại I9 cùng nội dung lúc 15:04 phải có kết quả gì? Cùng I9 nhưng đổi sang trả trước toàn bộ 650.000đ thì sao?
3. Xác định thực thu, COD được thu tiếp và nghĩa vụ hoàn sau 15:15 theo nhánh đã nêu.
4. Có được lấy U vẫn còn rồi nhận một đơn chỉ U dưới sự đồng ý với Q9 không?
5. Nêu ba bằng chứng cần lưu để không hoàn 650.000đ hoặc giữ V lần nữa.

<details>
<summary>Tự đối chiếu bài 3</summary>

1. Không. I9 đã được nhận hợp lệ lúc 15:03. Hạn Q9 điều khiển quyền dùng đề nghị cho một lần nhận mới, không xóa cam kết đã nhận. Hạn chờ khoản trả trước/giữ đến 15:13 là điều kiện riêng của I9; còn việc giải phóng phải xét trạng thái thu thực tế và kết quả chưa rõ.
2. Cùng nội dung đọc cùng kết quả I9/đơn và trạng thái hiện tại, không tạo giữ hoặc khoản thu khác. Đổi sang trả trước 650.000đ dưới cùng I9 là xung đột nội dung, không được nhận là một lần gửi lại tương đương.
3. Thực thu là 220.000đ một lần. Chính sách nhánh không tiếp tục vì đã hết giữ và V đã thuộc cam kết khác; không thu COD 430.000đ. Một nghĩa vụ hoàn 220.000đ được tạo, xác nhận đến lặp không nhân thu/hoàn. Khi hoàn thành công, tiền ròng của nhánh về 0đ.
4. Không. Q9 là đồng ý với U/V và kế hoạch thu tương ứng. Nếu đề nghị mua riêng U, phải có bản phương án, phí, quyền và sự đồng ý mới; không chiếm lại V hoặc coi Q9 đã cho phép mua thiếu.
5. Cần lưu: bản Q9/I9 với tổng 650.000đ và kế hoạch trả trước 220.000đ/COD 430.000đ; lịch sử giữ đã giải phóng và việc V thuộc giao dịch khác; giao dịch thực nhận 220.000đ cùng định danh nghĩa vụ hoàn và trạng thái chưa giao/chưa thu COD. Các bằng chứng ấy phân biệt tiền từng dự kiến thu với tiền thật đã nhận.

</details>

### Bài 4. Thiết kế tổ hợp ba nhóm và hai hồ sơ hoàn khác trạng thái

Tình huống độc lập. Giỏ Z84 có H × 2 giá 225.000đ/chiếc, J × 1 giá 300.000đ và K × 1 giá 250.000đ. Không quà, không phụ phí khác. M80 giảm 80.000đ cho tập H/J có nền 750.000đ; chỉ H/J nhận giảm theo giá trước giảm. K không nhận giảm. DH giao hai H với phí gốc 30.000đ; DJ giao J phí 40.000đ; DK giao K phí 30.000đ. Hỗ trợ phí toàn cam kết 25.000đ được chia theo tỷ lệ phí gốc 30:40:30.

Trần COD gồm hàng ròng và phí khách trả: DH 450.000đ, DJ 290.000đ, DK 300.000đ. Sản phẩm chỉ hỗ trợ trả trước toàn bộ hoặc trả trước nguyên nhóm bị vượt trần và COD nguyên các nhóm còn đủ điều kiện; không hỗ trợ trả trước một mẩu của DJ để đưa phần còn lại xuống trần. Chỉ nhận toàn bộ tập mua, không tự bỏ J. Khách chọn phương án hỗn hợp phù hợp và đồng ý đúng bản Q84. Ca chính giữ đủ, nhận O84 rồi thu và giao đủ các phần đúng kế hoạch.

Sau giao, H-1 và J-1 đều bị lỗi, được nhận trả ở hai hồ sơ R-H và R-J khác nhau. Chính sách bảo lưu tiền H/K còn giữ cùng toàn bộ phí đã thực hiện, chỉ hoàn tiền hàng ròng của đơn vị được nhận trả. R-H hoàn về tài khoản đã được xác minh theo quy trình hoàn tiền từ khoản COD thực thu DH; đây là hoàn tiền thật, không ghi COD âm. R-J hoàn từ tiền trả trước DJ. R-H đang chờ khi R-J đã hoàn thành công; một hồ sơ khác cũng xin trả H-1. Sau đó cùng kết quả R-H thành công được gửi hai lần.

Nhánh L độc lập thay cho ca giao đủ: chỗ giữ của Q84 đã hết và giải phóng hợp lệ sau khi xác nhận chưa thu, không còn kết quả chưa rõ cần đối chiếu; J cuối thuộc khách khác. Phần trả trước DJ sau đó mới thực nhận và có hai thông báo; không có COD nào được thu, không có hàng nào được giao; chính sách không tiếp tục khi thiếu J.

Yêu cầu:

1. Lập phân bổ M80 đến từng đơn vị, hỗ trợ/phí ròng từng nhóm và tổng Q84.
2. Kết luận COD toàn bộ, tính kế hoạch hỗn hợp hợp lệ; nêu điều gì thay đổi nếu sản phẩm chỉ có một phương thức cho cả giỏ.
3. Lập sổ thực thu sau trả trước và sau thu COD đủ; tính quyền hoàn hai đơn vị, phần đã hoàn/đang chờ và tiền ròng ở hai mốc R-J xong rồi cả hai xong. Xử lý hồ sơ thứ hai cùng H-1 và hai thông báo R-H.
4. Giải nhánh L: số thực nhận, phần COD có được thu tiếp không, nghĩa vụ hoàn và kết quả tiền ròng khi hoàn thành công; phân biệt với lịch sử ca chính.
5. Đề xuất ba nhóm trường dữ liệu và ba ca Given–When–Then để chứng minh tổ hợp được đồng ý đúng nội dung, không thu lại nhóm trả trước và không hoàn trùng.

<details>
<summary>Tự đối chiếu bài 4</summary>

1. H/J có nền 750.000đ. Mỗi H nhận 80.000 × 225.000 / 750.000 = 24.000đ giảm, ròng 201.000đ; J nhận 32.000đ giảm, ròng 268.000đ; K ròng 250.000đ. Tổng giảm 24.000 + 24.000 + 32.000 = 80.000đ, hàng ròng 920.000đ. Hỗ trợ DH/DJ/DK là 7.500/10.000/7.500đ; phí khách trả 22.500/30.000/22.500đ, tổng 75.000đ. DH = 402.000 + 22.500 = 424.500đ; DJ = 268.000 + 30.000 = 298.000đ; DK = 250.000 + 22.500 = 272.500đ. Q84 tổng 995.000đ.
2. COD toàn bộ không hợp lệ vì DJ 298.000đ vượt 290.000đ; DH và DK đều trong trần. Phương án được hỗ trợ là trả trước DJ 298.000đ, COD DH 424.500đ và DK 272.500đ, COD tổng 697.000đ. Không tự đổi cách trả dưới cùng sự đồng ý với COD toàn bộ. Nếu sản phẩm chỉ hỗ trợ một phương thức chung, không được dựng hỗn hợp bằng suy luận; có thể đề nghị trả trước toàn bộ 995.000đ và lấy đồng ý mới, nếu các điều kiện khác cho phép.
3. Sau DJ trả trước, thực thu 298.000đ, COD chưa thu 697.000đ; DJ giao thu 0đ. Thu COD đủ đưa thực thu lên 995.000đ. R-H có quyền 201.000đ, R-J 268.000đ, không gồm phí giao. Khi R-J xong và R-H còn chờ: đã hoàn 268.000đ, đang chờ 201.000đ; tiền thực giữ ròng 727.000đ và vẫn có nghĩa vụ hoàn chờ, chưa được gọi 727.000đ là số giữ cuối. Hồ sơ thứ hai H-1 bị chặn/đối chiếu về quyền đã nhận, không cấp thêm 201.000đ. Khi R-H xong, tổng hoàn 469.000đ một lần, chờ 0đ, ròng 526.000đ = H còn giữ 201.000 + K 250.000 + phí 75.000đ. Nguồn DJ còn 30.000đ phí; nguồn COD 697.000đ sau hoàn 201.000đ còn 496.000đ; tổng 526.000đ. Hai thông báo R-H chỉ ghi một thành công; hiện vật H/J vẫn phải kiểm tra độc lập trước khi được bán lại.
4. L chỉ thực nhận 298.000đ từ DJ một lần, không phải 995.000đ; không thu tiếp COD 697.000đ hoặc lấy lại J của cam kết khác. Một nghĩa vụ hoàn 298.000đ, sau hoàn thành công ròng 0đ. Không cộng thêm hoàn H/J của ca chính vì nhánh L chưa giao hàng, chưa thu COD và không có hai hồ sơ trả ấy.
5. Ba nhóm trường có thể là: (a) bản đồng ý Q84 với tập đơn vị/nguồn, bản giá/phí và kế hoạch 298.000/697.000đ; (b) nghĩa vụ TT-DJ/COD-DH/COD-DK liên kết khoản thực thu, số đã thu/chưa thu; (c) đơn vị trả, quyền, nguồn hoàn và phần đã/đang thực hiện của từng nghĩa vụ. Ba GWT mẫu: đã đồng ý COD toàn bộ, khi DJ vượt trần, thì chặn và đề nghị hỗn hợp chứ không nhận tự động; DJ đã trả trước, khi giao DJ, thì số thu tại lần giao bằng 0đ; R-H 201.000đ đang chờ, khi hồ sơ thứ hai cùng H-1 hoặc thông báo thành công lặp tới, thì không cấp thêm quyền và chỉ ghi hoàn một lần. Chúng kiểm chứng nội dung, tiền thật và quyền còn lại thay vì chỉ kiểm tra tên phương thức.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mỗi nhóm có một phương thức khả dụng không đủ chứng minh có phương án hợp lệ cho toàn giỏ?
2. Trong PA-Q17, vì sao K2 vượt trần COD dù tiền hàng ròng và giá trước giảm đều đã biết? Tách K2 thành hai kiện có thay kết luận không?
3. Nếu P1 và P3 cùng tổng phải trả, điều gì vẫn phải được khách xác nhận và được lưu để người giao không thu lại?
4. Q17 hết hạn đề nghị sau khi O17 đã được nhận có làm giải phóng mọi hàng giữ ngay không? Mốc nào quyết định chuyển thực hiện?
5. Tại sao nhánh tiền K2 đến muộn chỉ hoàn 380.000đ, còn ca B lỗi sau giao chỉ hoàn 352.000đ, dù cả hai đều liên quan K2?
6. Phân biệt một khoản COD chưa thu với một khoản hoàn đang chờ. Vì sao không được xem cả hai là “chưa có tiền nên không cần theo dõi”?

<details>
<summary>Gợi ý trả lời câu hỏi tự kiểm tra</summary>

1. Các phương thức riêng có thể không kết hợp được ở cấp cam kết hoặc không bao phủ đủ lượng, quà và điều kiện liên nhóm. Sản phẩm phải hỗ trợ tổ hợp cụ thể, giữ đủ nguồn và có sự đồng ý đúng tập; không tự tách thành mua thiếu để che phần bị chặn.
2. Ca quy định nền trần là hàng ròng cộng phí ròng, nên K2 cần thu 352.000 + 28.000 = 380.000đ, vượt 350.000đ. Giá trước giảm không phải khoản sẽ thu. Tách kiện không đổi phạm vi trần ban đầu, do đó không tự biến phương án COD thành hợp lệ.
3. Phải xác nhận nhóm nào trả trước, nhóm nào COD, số từng khoản, điều kiện chuyển thực hiện và bản hàng/phí tương ứng. P1 và P3 cùng tổng nhưng khác thời điểm và đơn vị thu; lưu chỉ tổng không đủ để K2 biết số phải thu khi giao là 0đ.
4. Không. Hạn đề nghị giới hạn lần sử dụng báo giá để nhận mới, không xóa một O17 đã nhận hợp lệ. Ở ca chính, TT-K2 đủ trước 09:13 khiến hàng/quà chuyển thực hiện; hạn chờ cũ không được giải phóng trạng thái mới. Nếu chưa rõ kết quả thu phải đối chiếu, không suy hết thời gian màn hình là thất bại chắc chắn.
5. Nhánh muộn không tiếp tục, chỉ thực nhận 380.000đ và chưa giao hay thu COD, nên trả lại khoản thật đã nhận. Ca B lỗi đã thu/giao đủ và giữ lại phí thực hiện 28.000đ của K2, nên chỉ hoàn tiền hàng B 352.000đ theo chính sách. Đây là hai nhánh độc lập, không cộng khoản hoàn của chúng.
6. COD chưa thu là nghĩa vụ dự kiến còn có thể phải thu khi đủ điều kiện; nó chưa là tiền cửa hàng có để hoàn. Hoàn đang chờ xuất phát từ một quyền đã cấp trên tiền thật và đã chiếm hạn mức, dù tiền chưa về khách. Trộn hai trạng thái sẽ tạo hoàn giả ở COD hoặc hoàn trùng khi chờ.

</details>

## Checklist nghiệm thu

- [ ] Cố định được toàn bộ tập khách xác nhận, bao gồm thành phần/quà bắt buộc; mỗi đơn vị thuộc đúng một phạm vi thực hiện.
- [ ] Xác định riêng nhà bán, nguồn, nhóm giao, kiện vận hành và đơn vị thu; đổi cách nhóm không nhân lượng hoặc quyền.
- [ ] Lập ma trận phục vụ theo đúng địa chỉ, dịch vụ và tập hàng; không dùng phương án tưởng tượng khi thiếu tuyến phù hợp.
- [ ] Nêu rõ một phương thức chung hay tổ hợp hỗn hợp nào thực sự được hỗ trợ; chặn tự đổi cách trả hoặc mua thiếu ngoài ý định.
- [ ] Đối chiếu giá, giảm và hỗ trợ đúng phạm vi; nền trần COD dùng đủ cấu phần phí đã quy định, không né trần bằng tách kiện.
- [ ] Chứng minh PA-Q17 có tổng 1.150.000đ = trả trước K2 380.000đ + COD K1 549.000đ + COD K3 221.000đ; F30 chỉ 30.000đ.
- [ ] Ghi sự đồng ý đúng bản kế hoạch thu, kể cả khi hai phương án cùng tổng; thay địa chỉ/dịch vụ/phần mua phải xét lại quan hệ liên quan.
- [ ] Kiểm tra tranh B/quà cuối và giữ dở nhiều nguồn; kết quả không rõ không được báo thất bại chắc chắn rồi nhận lại trùng.
- [ ] Kiểm tra cùng I17/cùng nội dung, cùng I17/khác nội dung và hai tab; chỉ một kết quả nhận và một tập giữ cho cùng ý định.
- [ ] Tách hạn đề nghị khỏi hạn chờ thu/giữ; K2 thu đủ đúng hạn thì không bị giải phóng bởi tác vụ trạng thái cũ và giao K2 thu 0đ.
- [ ] Kiểm tra từng lần COD: thực thu tổng 1.150.000đ và COD còn 0đ sau giao đủ; nhóm không giao/chưa thu không có khoản hoàn giả.
- [ ] Ca B lỗi chỉ hoàn 352.000đ một lần, ròng 798.000đ; nhánh thu muộn chỉ hoàn 380.000đ thực nhận; khoản chờ chiếm quyền, hàng trả phải kiểm nhận riêng.

## Ghi nhớ

Một phương án chốt đơn chỉ đầy đủ khi có thể lần ngược từ mỗi đơn vị hàng tới nhóm giao, khoản phải trả, kết quả giữ và quyền hoàn của nó. Bảo toàn được các liên kết này giúp cửa hàng không chỉ hiển thị lựa chọn “hợp lệ”, mà còn thực hiện đúng lời hứa khi giao nhiều đợt, nhận kết quả muộn hoặc khách chỉ trả lại một phần đơn.

## Tài liệu tham khảo

Các nguồn sau là ví dụ tài liệu sản phẩm chính thức để tra cứu điều kiện và trạng thái. Bộ PA-Q17, các trần COD, khả năng hỗn hợp và chính sách hoàn trong bài là dữ kiện thiết kế của tình huống, không phải cam kết rằng các nền tảng dưới đây có sẵn đúng cách kết hợp ấy.

1. [WooCommerce — Conditional Shipping and Payments](https://woocommerce.com/document/woocommerce-conditional-shipping-and-payments/). Tra cứu ràng buộc giao, nơi nhận và phương thức theo nội dung giỏ, giá trị, vai trò khách và ngữ cảnh checkout; phân biệt quy tắc toàn cửa hàng với quy tắc sản phẩm.
2. [Shopify Help Center — Calculating shipping rates from different shipping profiles](https://help.shopify.com/en/manual/fulfillment/setup/shipping-profiles/combined-shipping-rates). Tra cứu cách cấu hình nhóm nguồn và hồ sơ giao ảnh hưởng phí tổng hợp; dùng để đặt câu hỏi đúng về phạm vi phí, không suy số kiện luôn bằng số lần tính phí.
3. [Shopify Help Center — Manual payment methods](https://help.shopify.com/en/manual/payments/manual-payments). Tra cứu COD, chuyển khoản và sự khác biệt giữa đặt bằng phương thức thủ công với thực sự nhận tiền; đối chiếu bước xác nhận đã thu trước khi dùng nhãn đã trả.
