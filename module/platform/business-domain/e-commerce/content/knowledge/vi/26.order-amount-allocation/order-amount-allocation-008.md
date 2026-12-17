# Xác định dữ liệu phân bổ phải giữ nguyên để tính tiền hoàn về sau

> **Trọng tâm bài học:** Giữ căn cứ phân bổ đã chấp nhận đến từng phần lượng, từng nguồn và lần thực hiện để tính lại một quyền hoàn mà không đọc giá hay cấu hình hiện tại. **Nguyên tắc cốt lõi:** Không ghi đè lịch sử để khớp kết quả mới; mỗi thay đổi cần quan hệ tới bản gốc, còn một quyền chỉ được giải quyết đúng một lần.

## Mục tiêu học tập

- Phân biệt căn cứ giá bất biến, phân bổ có hiệu lực, sự thật tiền và tiến độ thực hiện quyền hoàn.
- Thiết kế bộ dữ liệu truy được từ dòng, phần lượng và phần dư đến nguồn đáp ứng cùng quyết định hủy hoặc trả.
- Tính số đã giải quyết, còn thiếu và đang dành khi hoàn nhiều nguồn hoặc chuyển hồ sơ sang hệ thống khác.
- Kiểm chứng sửa danh mục, tách kiện và gửi lại không làm đổi giá gốc, chọn thêm phần lượng hoặc nhân lần hoàn.
- Viết tiêu chí nghiệm thu cho đính chính có dấu vết, hoàn chưa rõ và tiền đến sau khi mất quyền sản phẩm cuối.

## 1. Vì sao còn tổng đơn nhưng vẫn không tính được tiền hoàn?

Khách mua ba chiếc cốc giống nhau và một ấm trà. Đơn có mã giảm toàn đơn, phí giao một lần và được trả bằng số dư quà tặng kết hợp thẻ. Sau đó khách hủy một cốc, rồi trả ấm sau khi nhận hàng. Trong thời gian ấy, danh mục đã đổi giá, chương trình giảm đã kết thúc và một lần hoàn thẻ còn chưa rõ kết quả.

Nếu hồ sơ chỉ giữ “tổng đã trả” và “đơn giá hiện tại”, nhà bán không trả lời được cốc bị hủy mang bao nhiêu đồng giảm, phần nào đã dùng số dư, phí nào được giữ và lần hoàn nào còn có thể thành công. Cùng một phép tính tổng có thể dẫn đến hoàn thiếu, hoàn thừa hoặc hoàn đúng tổng nhưng sai nguồn.

Bài này tập trung vào **dữ liệu phân bổ phải bảo toàn sau điểm chấp nhận**, để một quyết định hoàn được giải thích bằng thỏa thuận và sự thật tiền đã có. Không bắt buộc giữ nguyên mọi trường trạng thái: khoản thu có thể được xác minh thêm, đơn có thể được chấp nhận hủy một phần và lần hoàn có thể chuyển từ chờ sang thành công. Điều cần tránh là ghi đè căn cứ gốc khiến các thay đổi ấy không còn đối chiếu được.

Ba câu hỏi xuyên suốt:

- Khách đã chấp nhận giá và cơ cấu ưu đãi nào cho đúng phần hàng này?
- Phần giá trị ấy được đáp ứng bởi nguồn nào, đã giải quyết bao nhiêu và còn phần nào đang thực hiện?
- Nếu tính lại ngày mai, cùng dữ kiện và cùng quyết định có cho cùng quyền tiền mà không cần truy giá hôm nay không?

Một ảnh chụp giá đầy đủ là **căn cứ**, không phải lệnh tự động hoàn. Hoàn vẫn cần quyết định hủy/trả hợp lệ, khoản tiền hoặc quyền nguồn có thể hoàn, hạn mức còn lại và kết quả của những lần thực hiện trước.

## 2. Phân loại dữ liệu theo vai trò thay vì gọi tất cả là “snapshot”

### 2.1. Bốn nhóm thông tin phải liên kết nhưng không thay thế nhau

| Nhóm | Cần giữ điều gì? | Được bổ sung điều gì về sau? | Không được làm gì? |
|---|---|---|---|
| Thỏa thuận giá đã chấp nhận | Dòng, lượng, thành phần giá, giảm, phí, chính sách và phiên đã chấp nhận | Phiên điều chỉnh có căn cứ, quan hệ trước–sau | Ghi giá danh mục mới vào ảnh chụp cũ |
| Phân bổ đã chốt | Giá trị xuống dòng/phần lượng, nguồn giảm, phần dư và quan hệ nguồn đáp ứng | Điều chỉnh phân bổ được phép, có lý do và dấu vết | Chia lại im lặng chỉ vì màn hình tách thêm dòng |
| Sự thật tiền hoặc quyền nguồn | Khoản thu thật, sử dụng số dư hợp lệ, hoàn thành công, liên kết nguồn | Bằng chứng mới, tiến độ, nghiệp vụ điều chỉnh riêng | Xóa khoản thu để làm tổng bằng nghĩa vụ mới |
| Quyền lợi và lần thực hiện | Quyết định hủy/trả, lượng, giá trị được duyệt, nguồn, lần hoàn đang chờ | Kết quả cuối, lần thay thế hợp lệ của cùng nghĩa vụ | Coi mỗi lần khách hỏi lại là một quyền hoàn mới |

Một trường tổng hợp như “còn được hoàn 120.000” có thể là kết quả tính lại từ hồ sơ. Nó không thay thế các khoản và quyết định giải thích con số đó. Ngược lại, giữ mọi dữ liệu nhưng không xác định được phiên đang có hiệu lực cũng chưa đủ: người vận hành có thể lấy nhầm một phương án báo giá chưa được khách chấp nhận.

### 2.2. Giữ nguyên căn cứ không có nghĩa đóng băng sai sót

Nếu phát hiện phân bổ gốc sai, không buộc tiếp tục dùng một kết quả sai mà cũng không được sửa lịch sử như chưa từng sai. Cần giữ bản đã được chấp nhận, nêu chênh lệch, xác định thẩm quyền và chính sách đính chính, rồi ghi một quyết định điều chỉnh có quan hệ tới bản cũ. Quyền lợi đã giải quyết trước đó phải được đối chiếu riêng.

“Bất biến” trong bài có nghĩa **không ghi đè mất căn cứ và ý nghĩa ban đầu**. Phiên mới có thể trở thành căn cứ cho phần việc tiếp theo sau khi được chấp nhận hợp lệ; nó không làm những lần giao, thu hoặc hoàn trước đó tự biến mất.

Sơ đồ sau nối căn cứ đã chốt với một quyết định hoàn về sau. Các nhánh không đủ bằng chứng giữ công việc xác minh, không tạo một phép chia mới để làm hồ sơ có vẻ đã xong.

```mermaid
flowchart TD
    A["Nhận yêu cầu hủy hoặc trả của đúng đơn"] --> B{"Tìm được phiên đã chấp nhận và dòng gốc?"}
    B -->|Chưa| C["Xác minh hồ sơ; không dùng giá danh mục hôm nay"]
    B -->|Có| D["Đọc cấu phần giá, phần dư, phí và phần lượng ổn định"]
    D --> E{"Quyết định và phạm vi hủy hoặc trả hợp lệ?"}
    E -->|Chưa| F["Giữ căn cứ; chưa phát hành quyền hoàn"]
    E -->|Có| G["Đối chiếu nguồn thực sự đáp ứng và quyền đã giải quyết"]
    G --> H{"Cùng yêu cầu và nội dung đã tiếp nhận?"}
    H -->|Có| I["Trả cùng hồ sơ; chỉ tiếp tục tác động hợp lệ còn thiếu"]
    H -->|Không| J{"Phần lượng và quyền tiền còn được phép dùng?"}
    J -->|Không| K["Giữ ngoại lệ hoặc xung đột; không dùng lại phần đã kết thúc"]
    J -->|Có| L["Tính phần quyền theo giá gốc, chính sách và từng nguồn"]
    L --> M{"Có lần hoàn còn chưa rõ hoặc đang thực hiện?"}
    M -->|Có| N["Tra cùng lần; bảo vệ phần đang dành"]
    M -->|Không| O["Chỉ thực hiện phần còn được phép dưới cùng quyền"]
    I --> P["Ghi kết quả có căn cứ; giữ bản gốc và lịch sử trước sau"]
    N --> P
    O --> P
    P --> Q["Đối chiếu tiền, lượng và thông tin khách trước khi đóng"]
```

Bước D không chứng minh đã thu: G vẫn phải có bằng chứng nguồn riêng. P chỉ ghi đã giải quyết khi có kết quả phù hợp; một lần tra cứu hoặc lệnh vừa gửi không đủ. Nếu cần đính chính căn cứ gốc, giữ bản cũ và quyết định trước–sau như mục 11, không sửa số trực tiếp để đi qua bước L. Quyền giao và chất lượng hàng trả vẫn được kiểm riêng, không suy từ kết quả tiền.

## 3. Chốt đúng điểm lưu và đúng danh tính của ảnh chụp

### 3.1. Trước chấp nhận khác sau chấp nhận

Giỏ đang được chỉnh sửa có thể được tính lại theo phiên mới. Người mua bỏ bớt một món trước khi chấp nhận thì ngưỡng giảm, phí hoặc số phải trả có thể thay đổi theo chính sách đã công bố. Hồ sơ cần biết đó là báo giá chưa chốt, không phải khoản tiền đã được hứa hoàn.

Khi đơn hoặc phần mua được chấp nhận, phải xác định rõ bộ dữ kiện giá nào trở thành cam kết. Việc nhận tiền không nên tự chọn lại một phiên giỏ chỉ vì đó là phiên mới nhất trên màn hình. Nếu doanh nghiệp nhận cam kết theo từng phần, phải lưu điểm chấp nhận và phạm vi của từng phần tương ứng.

| Danh tính hoặc mốc | Ý nghĩa nghiệp vụ cần giữ |
|---|---|
| Mã đơn và mã nghĩa vụ giá | Xác định đúng việc mua và phạm vi tiền được đáp ứng |
| Phiên giỏ/báo giá đã chấp nhận | Không dùng bản nháp hay bản đã hết hiệu lực thay căn cứ gốc |
| Phiên chính sách giá và hậu mãi | Truy được quy tắc đã áp dụng cho đúng lần chấp nhận |
| Mã dòng gốc và phần lượng ổn định | Biết phần hàng nào mang quyền giá nào qua nhiều lần xử lý |
| Mốc khách chấp nhận và quyết định cửa hàng chấp nhận | Phân biệt yêu cầu được gửi với cam kết đã có hiệu lực |
| Tiền tệ và quy ước đơn vị | Không nhầm đồng với đơn vị nhỏ hơn hoặc ghép khác loại tiền |
| Quan hệ phiên thay thế/điều chỉnh | Nhìn được vì sao nghĩa vụ hiện hành khác nghĩa vụ ban đầu |

Mốc thu tại nguồn, mốc cửa hàng biết kết quả và mốc áp dụng quyết định cũng cần phân biệt khi có thu muộn. Chúng không thay mốc chốt giá bằng một ngày duy nhất gọi chung là “ngày thanh toán”.

### 3.2. Cùng yêu cầu phải tìm lại cùng kết quả

Khách gửi lại cùng yêu cầu đặt hàng và cùng nội dung đã chấp nhận không được sinh thêm ảnh chụp có hiệu lực như một việc mua mới, dùng mã thêm lần nữa hoặc giữ chiếc cuối thêm lần nữa. Cùng mã yêu cầu nhưng nội dung đổi cần được nhận diện là xung đột hoặc đi qua luồng thay đổi hợp lệ.

Cần phân biệt mã yêu cầu mua, mã lần thử trả tiền, mã khoản thu thật và mã hồ sơ hoàn. Một mã đơn có thể liên kết nhiều khoản thu thật; một khoản thu thật lại có thể được phát hiện qua nhiều thông báo. Nếu chỉ giữ một “mã thanh toán” chung, cả chống lặp lẫn phân bổ nguồn đều khó giải thích.

## 4. Dữ liệu của từng thành phần giá và ưu đãi

Một khoản giảm được quảng cáo ở đầu đơn vẫn cần được giải thích đến phạm vi nhận giảm. Bộ dữ liệu phải lưu không chỉ **kết quả giảm bao nhiêu** mà cả **quy tắc nào làm kết quả ấy có hiệu lực**.

| Dữ liệu phải có căn cứ | Câu hỏi cần trả lời khi tính hoàn |
|---|---|
| Giá gốc được dùng ở phiên chấp nhận | Đây có phải giá danh mục hôm nay hay giá khách đã chấp nhận? |
| Giảm riêng của dòng/đơn vị | Có bị trừ thêm lần nữa khi chia giảm chung không? |
| Từng chương trình giảm toàn đơn | Các chương trình có phạm vi, nguồn tài trợ và thứ tự khác nhau không? |
| Cơ sở và phạm vi phân bổ | Dòng nào nhận giảm, phí/quà có nằm trong mẫu số không? |
| Tổng giảm thực tế đã áp | Mệnh giá quảng cáo có bị giới hạn hoặc chưa đủ điều kiện không? |
| Thứ tự áp dụng | Khoản giảm sau dùng giá trước hay sau khoản giảm trước? |
| Giá trị phân bổ xuống dòng và phần lượng | Món khách hủy mang đúng bao nhiêu đồng giảm? |
| Quy tắc khi hủy/trả | Giữ giá đã chốt hay có điều chỉnh theo chính sách nào? |
| Nguồn tài trợ và quyền khôi phục | Hoàn tiền có đồng nghĩa cấp lại lượt mã không? |

Chỉ lưu tên `SALE10` là không đủ nếu mã ấy có thể được sửa cấu hình hoặc dùng lại cho chương trình khác. Cần truy được phiên hoặc nội dung quy tắc đã áp, cùng các tham số làm kết quả có thể kiểm chứng. Một đường dẫn tới cấu hình sống có thể hỗ trợ tra cứu nhưng không nên là căn cứ duy nhất nếu nội dung ở đó sẽ thay đổi.

Cũng không cần biến bài học thành yêu cầu sao chép toàn bộ hệ thống khuyến mãi. Mục tiêu là lưu **đủ bằng chứng liên quan đến thỏa thuận này**. Cách triển khai có thể giữ quy tắc đã phiên hóa, một bản diễn giải kiểm chứng được hoặc quan hệ tới kho chính sách bất biến; điều kiện là người có quyền vẫn tái lập và giải thích được kết quả.

Không dùng kết quả hoàn để suy ngược một quy tắc chưa từng chốt. Ví dụ thấy đã hoàn 90.000 cho một món không chứng minh rằng mọi món cùng loại đều mang quyền 90.000 nếu phần dư hoặc ưu đãi theo lượng làm chúng khác nhau.

## 5. Làm tròn: dữ liệu một đồng phần dư cũng phải ổn định

### 5.1. Bộ số liệu dùng xuyên suốt

Cửa hàng Nếp chấp nhận đơn `NEP-2608`, tiền tệ VND. Ca học tập dùng số nguyên đồng, không có cấu phần thuế riêng hoặc khoản thuế cần cộng thêm ngoài giá đã nêu. Có một khoản giảm hàng toàn đơn 100.001 đồng, áp dụng cho cả hai dòng theo tỷ trọng tiền hàng. Phí giao 30.000 không tham gia cơ sở giảm.

| Dòng | Số lượng | Đơn giá | Tiền hàng trước giảm |
|---|---:|---:|---:|
| L10: cốc | 3 | 199.000 | 597.000 |
| L20: ấm | 1 | 403.000 | 403.000 |
| Tổng hàng | 4 | Không áp dụng | 1.000.000 |

Chính sách làm tròn của ca: tính phần chính xác theo tỷ trọng, lấy phần nguyên đồng cho từng dòng rồi phân phối phần còn lại theo phần lẻ lớn hơn; nếu bằng nhau dùng mã dòng ổn định tăng dần. Không dùng vị trí dòng trên giao diện.

| Dòng | Phần giảm chính xác | Phần nguyên ban đầu | Phần lẻ | Giảm đã chốt | Giá ròng dòng |
|---|---:|---:|---:|---:|---:|
| L10 | 59.700,597 | 59.700 | 0,597 | 59.701 | 537.299 |
| L20 | 40.300,403 | 40.300 | 0,403 | 40.300 | 362.700 |
| Tổng | 100.001 | 100.000 | Không áp dụng | 100.001 | 899.999 |

Một đồng còn lại thuộc L10 theo đúng chính sách. Tổng phải trả là **899.999 + 30.000 = 929.999 đồng**. Lưu mỗi số giảm đã làm tròn mà không biết quan hệ với chính sách có thể giúp hoàn đúng số đã lưu, nhưng sẽ thiếu căn cứ giải thích vì sao không chia 59.700 và 40.301.

### 5.2. Xuống từng phần lượng

L10 có giảm 59.701 cho 3 cốc. Chính sách đơn vị của ca chia phần nguyên 19.900 cho mỗi cốc và gán một đồng còn lại cho phần lượng đầu tiên theo thứ tự ổn định U01, U02, U03.

| Phần lượng | Giá trước giảm | Giảm gắn phần lượng | Giá ròng được chấp nhận |
|---|---:|---:|---:|
| L10/U01 | 199.000 | 19.901 | 179.099 |
| L10/U02 | 199.000 | 19.900 | 179.100 |
| L10/U03 | 199.000 | 19.900 | 179.100 |
| Tổng L10 | 597.000 | 59.701 | 537.299 |

Đơn giá gần đúng 179.100 không thay thế bảng này. Nếu hoàn ba lần đều 179.100 thì tổng là 537.300, vượt một đồng so với giá ròng dòng. Nếu mỗi lần đều chọn U01 thì còn sai ở lượng: một phần giá trị bị dùng nhiều lần.

U01 không bắt buộc là số sê-ri vật lý. Với hàng đồng nhất không theo dõi từng chiếc, nó có thể là **phần lượng kế toán ổn định** dùng để xác định quyền giá. Quy tắc chọn phần lượng cho từng quyết định phải được công bố trong mô hình và được lưu vào hồ sơ quyết định; gửi lại cùng yêu cầu không được chọn phần mới.

Các triển khai dùng công thức lũy kế thay cho bản ghi từng đơn vị vẫn có thể đạt yêu cầu nếu giữ đủ đầu vào, thứ tự và phần lượng đã tiêu thụ để mọi lần xử lý tái lập được cùng kết quả. Không bắt buộc một thiết kế bảng cụ thể.

## 6. Giữ quan hệ dòng gốc khi chia kiện, gộp hiển thị hoặc đổi lượng

Tách L10 thành hai phiếu soạn hàng không tạo hai chương trình giảm mới. Gộp hai dòng giống sản phẩm trên màn hình cũng không cho phép làm mất việc chúng được mua ở hai phiên giá khác nhau.

| Thay đổi vận hành | Quan hệ cần bảo toàn | Sai lệch phải ngăn |
|---|---|---|
| Chia một dòng sang nhiều kiện | Dòng nguồn, phần lượng thuộc mỗi kiện | Mỗi kiện tự nhận toàn bộ giảm hoặc phí gốc |
| Gộp hiển thị các dòng giống sản phẩm | Giá và chính sách của từng dòng nguồn | Bình quân lại rồi hoàn sai món thuộc phiên cũ |
| Hủy một phần trước giao | Quyết định hủy và phần lượng giá đã chọn | Cùng yêu cầu hủy lần hai tiêu thụ cốc thứ hai |
| Trả một phần sau giao | Phần đã giao, phần được chấp nhận trả, quyền giá nguồn | Trả một món làm tất cả lượng của dòng bị coi đã trả |
| Đổi hàng theo phương án được duyệt | Hàng trả nguồn và hàng thay thế cùng điều chỉnh riêng | Dùng giá hàng mới ghi đè giá hàng cũ đã thu |
| Đính chính lượng thực giao | Bằng chứng thực tế và quyết định xử lý chênh lệch | Sửa lượng đặt gốc để che việc giao thiếu |

Ở NEP-2608, U01 được hủy trước giao, U02/U03 được giao. Nếu sau đó một cốc đã giao được trả thì phải chọn trong U02/U03 còn đủ điều kiện, không dùng lại U01 chỉ vì nó là phần lượng có giá thấp hơn.

Giá ròng của món là căn cứ tiền, không phải toàn bộ điều kiện được trả. Chính sách về mốc giao, điều kiện hàng và phạm vi hậu mãi vẫn cần được xét. Nhận tiền hoàn cũng không tự làm món đã trả trở thành hàng có thể bán: việc nhận hàng và kiểm chất lượng có dữ kiện riêng.

## 7. Phí, thuế và các khoản không được hòa vào đơn giá món

Phí giao, phí dịch vụ hoặc thuế nếu có phải giữ đúng bản chất, phạm vi và điều kiện điều chỉnh. Việc chia một khoản xuống dòng để đối chiếu không tự biến nó thành một quyền được hoàn theo tỷ lệ.

Với mỗi cấu phần, cần trả lời ít nhất:

- Khoản này thuộc hàng, kiện, lần giao, dịch vụ hay toàn đơn?
- Mức giá đã gồm khoản ấy hay còn phải cộng thêm?
- Cơ sở phân bổ là gì và tổng cấu phần đã chốt bao nhiêu?
- Hủy trước giao, giao một phần và trả sau giao làm thay đổi nghĩa vụ thế nào?
- Cần giữ riêng thành phần nào để lập chứng từ hoặc đối chiếu điều chỉnh về sau?

Trong ca Nếp, phí giao 30.000 được giữ khi vẫn thực hiện phần đơn còn lại; trả ấm sau giao không hoàn phí. Nếu hủy toàn bộ trước giao trong một nhánh độc lập, chính sách mẫu hoàn cả phí. Không chia 30.000 cho bốn món rồi tự hoàn 7.500 mỗi lần bỏ một món, vì đó không phải chính sách đã chấp nhận.

Nếu một bài toán có thuế, phải giữ chế độ giá gồm/chưa thuế, căn cứ, phiên quy tắc, kết quả và điều chỉnh liên quan theo phạm vi thực tế. Không lấy thuế suất hiện tại để tính lại lịch sử một cách mặc định. Chính sách phí và quy định thuế thật cần được kiểm theo bối cảnh áp dụng; bài này không đặt ra một thuế suất, thời hạn lưu hay kết luận pháp lý chung.

Một khoản hoàn thưởng nhận sau mua cũng cần phân loại riêng. Nó có thể là quyền lợi về sau thay vì khoản giảm trực tiếp trên giá đã trả. Không trừ nó vào giá hoàn của món chỉ vì có cùng đơn vị tiền, nếu thỏa thuận không quy định tác động đó.

## 8. Giữ nguồn đáp ứng nghĩa vụ để hoàn đúng nguồn

### 8.1. Bảng giá không chứng minh đã có tiền

Ảnh chụp NEP-2608 cho biết nghĩa vụ 929.999. Chỉ sau khi nguồn xác minh sử dụng số dư và khoản thu thẻ mới có căn cứ rằng nghĩa vụ đã được đáp ứng. Ca quy định số dư quà tặng là **nguồn thanh toán**, không phải mã giảm; khôi phục số dư là một cách giải quyết quyền theo nguồn, không đồng nghĩa chuyển tiền mặt cho khách.

Giả định hai nguồn đã thành công: `BAL-08` 200.000 và `CARD-08` 729.999. Chính sách phân bổ nguồn được chốt như sau. Không có khoản thu hoặc hoàn nào khác ở đầu ca.

| Phần nghĩa vụ | Giá trị | BAL-08 | CARD-08 |
|---|---:|---:|---:|
| L10/U01 | 179.099 | 60.000 | 119.099 |
| L10/U02 | 179.100 | 60.000 | 119.100 |
| L10/U03 | 179.100 | 60.000 | 119.100 |
| L20/U01 | 362.700 | 20.000 | 342.700 |
| Phí giao | 30.000 | 0 | 30.000 |
| Tổng | 929.999 | 200.000 | 729.999 |

Đây là **chính sách giả định của ca**, không phải quy tắc mọi nền tảng đều dùng tỷ lệ hay ưu tiên như nhau. Bảng chỉ được dùng như phân bổ đã đáp ứng sau khi có bằng chứng nguồn tương ứng. Nếu thẻ còn chưa rõ, không ghi mọi hàng trong cột CARD-08 như tiền chắc chắn đã nhận.

### 8.2. Dữ kiện nguồn cần truy lại được

Cần giữ loại nguồn, danh tính nghiệp vụ nguồn, tiền tệ, số đã đáp ứng, phần đã phân bổ, giới hạn và quan hệ với khoản thu gốc. Với số dư hoặc phiếu, cần biết đó là quyền nào được sử dụng và chính sách khôi phục được phép. Với nguồn ngoài, cần liên kết lần thử với khoản thu thật, không chỉ giữ mã thông báo nhận được.

Không vì một nguồn đang khó hoàn mà tự đổi toàn bộ quyền sang nguồn tiện hơn. Phương án chuyển nguồn nếu có phải qua quy trình được phép, xác minh người hưởng, thẩm quyền và tình trạng các lần hoàn đang tồn tại. Không dùng một tài khoản do ai đó gửi thêm làm đích mới mà bỏ căn cứ.

Cũng không cần lưu số thẻ đầy đủ hoặc mã bảo mật để giải thích phân bổ. Tham chiếu giao dịch và loại nguồn phù hợp thường là dữ kiện cần dùng; bí mật xác thực, dữ liệu thẻ nhạy cảm hay thông tin không phục vụ nhiệm vụ không được chép vào hồ sơ bài học hoặc ghi chú vận hành.

### 8.3. Hai khoản thu thật không nhân giá hoặc quyền hoàn hàng

Nếu khách bị thu thêm một khoản thẻ `CARD-EX` thật 929.999, cần ghi đủ tiền thật và nghĩa vụ trả phần vượt theo chính sách. Nó không làm mỗi cốc có giá gấp đôi, không tạo một đơn thứ hai và không nhân lượt ưu đãi.

Quyền hoàn thừa liên kết CARD-EX khác quyền do hủy U01 liên kết BAL-08/CARD-08. Không lấy việc đã hoàn CARD-EX để từ chối hoàn món đã hủy; cũng không gộp mọi khoản phải trả thành một lệnh vượt số đã thu của một nguồn.

## 9. Ví dụ hoàn chỉnh: hủy cốc rồi trả ấm mà không viết lại phân bổ

### 9.1. Chính sách và đầu vào

Dùng toàn bộ ảnh chụp, phần dư và hai nguồn của NEP-2608 ở mục 5–8. Chính sách mẫu giữ giá món sau hủy/trả, không xét lại ngưỡng giảm. Phí giao không hoàn khi phần đơn được thực hiện. Ban đầu kho giữ hợp lệ ba cốc và một ấm cuối; chưa giao và chưa có hoàn.

Khách được chấp nhận hủy một cốc trước khi kho nhận xử lý. Theo quy tắc phần lượng, quyết định `CAN-08` chọn L10/U01. Sau đó cửa hàng giao U02, U03 và ấm L20/U01. Khách được chấp nhận trả ấm theo `RET-08`. Đây là chuỗi liên tiếp của ca chính, không cộng với nhánh hủy toàn bộ hoặc thu thừa.

### 9.2. Nhật ký quyền và tiến độ tiền

| Bước | Bằng chứng hoặc quyết định | Đã giải quyết theo nguồn | Phần còn phải giải quyết | Giá trị phần đơn được giữ hợp lệ |
|---|---|---|---|---:|
| P1 | Chấp nhận ảnh chụp v1, quyền hàng hợp lệ | Chưa có | Chưa có quyền hoàn chỉ từ giá | 929.999 |
| P2 | BAL-08 và CARD-08 xác minh thành công | Nguồn đáp ứng tổng 929.999 | Chưa có | 929.999 |
| P3 | CAN-08 chấp nhận hủy U01 | Chưa hoàn thành công | 60.000 số dư và 119.099 thẻ | 750.900 |
| P4 | Khôi phục số dư 60.000 xong; hoàn thẻ RF-C1 chưa rõ | BAL đã trả 60.000 | CARD còn 119.099, giữ cùng RF-C1 | 750.900 |
| P5 | Kiểm quyền hiện hành, giao U02/U03 và ấm | Không có hoàn mới do giao | RF-C1 vẫn được theo dõi | 750.900 |
| P6 | RF-C1 hoàn thẻ 119.099 thành công | Tổng đã giải quyết 179.099 | 0 cho CAN-08 | 750.900 |
| P7 | RET-08 chấp nhận trả ấm đã giao | Chưa cộng thêm chỉ từ quyết định | Thêm 20.000 số dư và 342.700 thẻ | 388.200 |
| P8 | Hai phần của RET-08 được xác nhận hoàn thành | BAL tổng 80.000; CARD tổng 461.799 | 0 trong ca | 388.200 |
| P9 | CAN-08, RET-08 và các tin thu/hoàn đến lại | Không tăng các tổng | Không tạo quyền hoặc lần hoàn độc lập mới | 388.200 |

Ở P4, số tiền/quyền nguồn đã trả lại là 60.000, còn 119.099 đang phải giải quyết. Không được nói đã hoàn đủ 179.099. Phần giá trị còn thuộc nghĩa vụ thực hiện là 750.900, không phải 869.999 còn giữ thực tế sau khi mới khôi phục số dư. Chính sách ca cho xét giao phần còn lại khi đã dành đủ quyền hoàn và kiểm quyền hàng; không cần giả định RF-C1 đã thành công để làm phép tính khớp.

Sau P8:

```text
Giá trị đơn ban đầu:                        929.999
Hủy L10/U01:                               179.099
Trả L20/U01:                               362.700
Tổng quyền đã giải quyết:                   541.799
Giá trị được giữ:                           388.200

Theo hàng và phí:
L10/U02:                                   179.100
L10/U03:                                   179.100
Phí giao không hoàn:                         30.000
Tổng:                                      388.200

Theo nguồn còn đáp ứng phần giữ:
BAL-08: 200.000 - 80.000 =                   120.000
CARD-08: 729.999 - 461.799 =                 268.200
Tổng:                                      388.200
```

Không lấy 388.200 so với tổng gốc để tạo một khoản nợ giả 541.799 cho khách. Quyền giá của U01 đã dùng cho hủy, quyền của ấm đã dùng cho trả. Hai cốc còn lại vẫn giữ đúng 179.100 mỗi phần lượng, không chia lại giảm của các phần đã kết thúc.

Bảng bàn giao ngắn sau dùng đúng chuỗi P1–P9, không cộng nhánh dừng toàn bộ. Mỗi kết quả phải có tham chiếu tới v1, phần lượng và nguồn tương ứng:

| Mã | Cho trước – Khi | Kết quả và dữ kiện cần giữ |
|---|---|---|
| VM1 | v1 được chấp nhận, danh mục đã đổi; CAN-08 chọn U01 | Quyền 179.099 từ giá gốc; BAL 60.000 và CARD 119.099; lưu U01 đã dùng, không làm tròn thành 179.100 |
| VM2 | P4 đã giải quyết BAL 60.000, RF-C1 còn chưa rõ; chuyển hồ sơ hoặc khách gửi lại | Đích vẫn nhận diện RF-C1 và 119.099 đang dành; đã giải quyết chỉ 60.000, phần được mở thêm độc lập bằng 0 |
| VM3 | RET-08 trả ấm sau khi U01 đã hủy và U02/U03 đã giao | Quyền mới 362.700 gồm BAL 20.000, CARD 342.700; không dùng kết quả CAN-08 để đóng RET-08 và không hoàn phí 30.000 |
| VM4 | P8 đã có kết quả hai nguồn rồi tin thu, hoàn hoặc quyết định cũ tới lại | Tổng giải quyết giữ 541.799, phần giữ 388.200; U01 không bị hủy thêm và U02/U03 không mất quyền giá đã chốt |

### 9.3. Những lựa chọn thiết kế cần giải thích được

1. **Giữ phần dư ở đúng phần lượng:** CAN-08 dùng 179.099 thay vì lấy đơn giá gần đúng 179.100. Khi xử lý hết dòng, mọi quyền cộng lại vẫn khớp 537.299.
2. **Giữ nguồn đến phần nghĩa vụ:** khoản hủy 179.099 gồm 60.000 BAL và 119.099 CARD, nên trạng thái P4 có thể giải thích đúng phần đã xong và phần chưa xong.
3. **Tách quyết định khỏi lần hoàn:** CAN-08 chỉ tạo một quyền; RF-C1 là nỗ lực thực hiện phần thẻ của quyền ấy. Mất phản hồi không tạo CAN-08 thứ hai hoặc cốc hủy thứ hai.
4. **Giữ phí như cấu phần riêng:** trả ấm không kéo theo một phần tư phí vì chính sách đã chấp nhận không quy định vậy.
5. **Tách giá, nguồn và quyền hàng:** đủ tiền không cho phép giao lại cốc hủy; hoàn ấm không tự chứng minh ấm đã về và đủ chất lượng để bán.

### 9.4. Nhánh thay thế: không thực hiện đơn sau khi mất quyền ấm cuối

Nhánh này thay P2–P9, **không nối tiếp ca đã giao rồi trả ấm**. Giả sử quyết định hết hạn hợp lệ dừng toàn bộ đơn trước khi chốt tiếp tục, quyền hàng đã giải phóng và ấm cuối được khách khác giữ. Sau đó mới đủ bằng chứng về hai nguồn BAL-08/CARD-08 đã đáp ứng 929.999.

Theo chính sách nhánh hủy toàn bộ trước giao, giá trị được giữ bằng 0 và phải giải quyết đủ **929.999**, gồm BAL 200.000 và CARD 729.999. Không chỉ hoàn 179.099 của một cốc; không cộng thêm các quyền 179.099 và 362.700 của chuỗi chính vào tổng 929.999.

Giữ ảnh chụp v1 để giải thích nguồn và thành phần tiền, đồng thời giữ quyết định dừng để không phục hồi hàng từ tiền muộn. Không lấy lại ấm của khách sau, không cấp lại mã giảm từ một thông báo thu lặp và không tự chuyển số tiền phải trả sang một đơn mua mới chưa được khách chấp nhận.

## 10. Bộ dữ liệu tối thiểu phải bàn giao cho việc hoàn về sau

Không có một danh sách cột chung thay thế được chính sách của mọi doanh nghiệp. Tuy nhiên bản phân tích cần chứng minh được các quan hệ sau bằng dữ liệu có thể truy lại.

| Hồ sơ | Thành phần tối thiểu có ý nghĩa | Phép kiểm nghiệp vụ |
|---|---|---|
| Phiên giá đã chấp nhận | Mã/phiên nghĩa vụ, tiền tệ, lượng, giá, mốc chấp nhận, trạng thái hiệu lực | Không lấy báo giá chưa chấp nhận để hoàn |
| Thành phần giảm | Chương trình/phiên, nguồn, phạm vi, cơ sở, thứ tự, mức giảm thực tế | Tổng giảm đúng, không trừ cùng lợi ích hai lần |
| Phân bổ dòng | Dòng nguồn, tổng cơ sở, giá trị trước/sau giảm, phần dư | Tổng dòng khớp nghĩa vụ theo chính sách |
| Phần lượng | Dòng gốc, phạm vi lượng ổn định, giá và phần giảm tương ứng | Trả hết khớp dòng, gửi lại không dùng lượng mới |
| Phí và thuế nếu có | Bản chất, phạm vi, giá gồm/chưa gồm, quy tắc điều chỉnh, số đã chốt | Phân bổ không bị hiểu nhầm là tự có quyền hoàn |
| Nguồn đáp ứng | Loại nguồn, khoản thu/quyền nguồn, bằng chứng, số đã đáp ứng, quan hệ phần lượng | Giá không bị dùng thay bằng chứng tiền |
| Quyết định hủy/trả | Lý do, thẩm quyền, phiên, phần lượng, cấu phần tiền được duyệt | Không hoàn cả dòng khi chỉ duyệt một đơn vị |
| Nghĩa vụ hoàn | Quyền gốc, nguồn, tổng cần giải quyết, phần đã xong/còn lại | Không gộp hai nguyên nhân khác nhau chỉ vì bằng tiền |
| Lần thực hiện | Danh tính, số tiền, nguồn, tình trạng, bằng chứng kết quả | Chưa rõ không bị coi thất bại hoặc hoàn xong |
| Điều chỉnh | Căn cứ, trước–sau, người/nguồn quyết định, quan hệ tới bản gốc | Sửa đúng mà không xóa lịch sử đã có |

Một màn hình hỗ trợ nên nối được đường đi: **món khách hỏi → phần lượng gốc → cơ cấu giá → nguồn đã đáp ứng → quyền được duyệt → lần thực hiện → phần còn thiếu**. Không bắt người hỗ trợ suy bằng cách lấy tổng thu trừ một tổng hoàn không phân loại.

Cũng cần phân biệt “dữ liệu có thể tái lập” với “mọi người đều được đọc mọi thứ”. Người kho cần phạm vi lượng và quyết định được giao; người xử lý tiền cần nguồn và hạn mức phù hợp; không vì tiện tra cứu mà mở toàn bộ bằng chứng thanh toán nhạy cảm cho mọi vai trò.

## 11. Thay đổi sau chốt: thêm phiên hoặc sự kiện, không sửa lén căn cứ

### 11.1. Bốn tình huống phải phân loại

| Tình huống | Cách xử lý có thể giải thích | Không nên làm |
|---|---|---|
| Danh mục tăng giá sau mua | Giữ giá đã chấp nhận cho quyền của đơn cũ | Lấy giá mới thay số 179.099 khi hoàn |
| Hủy/trả theo chính sách giữ giá | Ghi quyết định và phần lượng; giữ phân bổ gốc | Chia lại giảm sang các món còn giữ |
| Chính sách cho phép điều chỉnh giá sau thay đổi | Ghi phiên điều chỉnh, điều kiện, sự chấp nhận và quan hệ trước–sau | Tự chọn chính sách có lợi hơn sau khi đã thấy kết quả |
| Phát hiện sai dữ liệu gốc | Giữ bằng chứng sai, phê duyệt đính chính và xử lý hậu quả | Ghi đè để báo cáo như chưa từng có sai lệch |

Nếu một món đã được hoàn theo v1, việc lập v2 không cho phép hoàn lại chính phần ấy như chưa được giải quyết. Phải biết phần nào đã kết thúc, phần nào còn có thể điều chỉnh và quyền lợi bổ sung nếu có xuất phát từ quyết định nào.

### 11.2. Phân bổ nguồn có thể được điều chỉnh nhưng phải truy được

Một khoản chuyển ban đầu chưa ghép đơn có thể được nhận diện về sau. Tổng tiền thật ở nguồn không tăng chỉ vì ghép được. Việc gỡ một liên kết sai cũng không xóa giao dịch nguồn; cần dấu vết thay đổi phân bổ và cách xử lý hậu quả nếu trước đó đã giao hoặc hoàn nhầm.

Nếu nguồn đáp ứng cho một phần lượng được chuyển theo quyết định hợp lệ, phải đối chiếu cả lần hoàn còn có thể thành công. Không chuyển phần tiền sang bảo đảm món khác rồi để lần hoàn cũ tiếp tục chạy ngoài kiểm soát, khiến cùng giá trị vừa được dùng cho hàng vừa được trả lại.

## 12. Gửi lại, cạnh tranh và hoàn chưa rõ: dữ liệu phải bảo vệ kết quả

Một hồ sơ đầy đủ nhưng được đọc trên trạng thái cũ vẫn có thể dẫn đến hai quyết định cùng tiêu thụ một quyền. Bản phân tích không cần chỉ định công nghệ khóa, nhưng phải đặt kết quả cần nghiệm thu ở đúng phạm vi.

- Hai người cùng chấp nhận trả U02 không tạo hai phần lượng trả độc lập cho cùng một quyền đã được nhận diện.
- Hai tiến trình cùng thấy “còn hoàn 119.099” không được phát hai khoản độc lập cùng sử dụng toàn bộ hạn mức đó.
- Cùng khoản thu được báo bằng mã tin khác vẫn chỉ là một sự thật tiền; khoản thu khác thật phải được ghi đủ.
- Tin thu cũ sau hủy không ghi đè ảnh chụp hiện hành để mở lại lượng đã hủy.
- Kết quả hoàn thành công được nhận lại không tăng số đã giải quyết lần hai.

Với một quyền hoàn đã duyệt 179.099 trong ca, cần phân biệt:

```text
Quyền đã duyệt:                        179.099
Đã giải quyết bằng khôi phục số dư:      60.000
Còn phải giải quyết:                   119.099
Trong phần còn lại, đã dành RF-C1:      119.099
Phần có thể mở thêm độc lập:                 0
```

“Đã dành” là phần của số còn phải giải quyết, không phải nghĩa vụ cộng thêm. Khi RF-C1 thành công, phần thẻ chuyển sang đã giải quyết, số còn lại và số đang dành cùng giảm tương ứng. Nếu RF-C1 thất bại có kết luận và không còn khả năng tác động, việc thử lại vẫn thực hiện cùng quyền còn thiếu, không tạo quyền hoàn mới.

Nếu RF-C1 chỉ hết thời gian chờ ở phía cửa hàng, chưa đủ kết luận để mở một khoản thay thế độc lập. Cần tra cùng hồ sơ, giữ người phụ trách và tiến độ theo chính sách. Dữ liệu nguồn, danh tính lần thực hiện và bằng chứng tính cuối là một phần của khả năng tính hoàn an toàn, không phải chi tiết có thể bỏ sau khi bấm nút.

## 13. Vận hành, chuyển hệ thống và giới hạn dữ liệu

### 13.1. Tái lập được khi danh mục hoặc chương trình không còn

Người vận hành phải có thể giải thích đơn cũ khi sản phẩm đã bị ẩn, mã giảm đã hết hạn hoặc cấu hình đã đổi. Không bắt phép hoàn phụ thuộc vào việc khôi phục một chương trình đang sống chỉ để lấy lại con số cũ.

Nếu chuyển hệ thống, cần mang theo đủ quan hệ gốc hoặc bản chuyển đổi được đối chiếu: dòng, phần lượng, cấu phần giảm, nguồn đáp ứng, quyết định hủy/trả, số đã giải quyết và các lần còn chưa rõ. Chuyển mỗi tổng đơn và tổng hoàn sẽ làm mất quyền đang thực hiện theo từng nguồn.

Ở NEP-2608, nếu chuyển tại P4 thì hồ sơ đích phải biết 60.000 số dư đã xong, RF-C1 119.099 còn chưa rõ và U01 đã hủy. Không được nhập thành “đã hoàn 179.099” hay “chưa hoàn gì”, vì một cách có thể bỏ tiền khách, cách còn lại có thể khôi phục số dư lần hai.

### 13.2. Giữ đủ, giữ đúng và cho đúng người truy cập

Bản phân tích cần nêu trách nhiệm quản lý phiên, quyền đính chính, quyền xem bằng chứng và cách truy quyết định. Thời hạn lưu thực tế phải được xác định theo nhu cầu nghiệp vụ, nghĩa vụ áp dụng và chính sách bảo vệ dữ liệu; không đặt một con số tùy ý cho mọi hồ sơ.

Không lưu bí mật xác thực để chứng minh tính duy nhất. Không để ghi chú chứa số thẻ đầy đủ, mã bảo mật hoặc dữ liệu cá nhân của khách khác chỉ vì hai khoản chuyển đang cần đối chiếu. Truy vết tài chính cần đủ danh tính nghiệp vụ và căn cứ, không cần mở rộng thu thập vô hạn.

Khi một hồ sơ thiếu dữ kiện, kết quả đúng có thể là “chưa đủ căn cứ tính phần hoàn an toàn” cùng danh sách thiếu và người xử lý. Không tự lấy đơn giá hiện tại, chia đều tổng đơn hoặc gán nguồn tiện nhất để tạo một câu trả lời có vẻ hoàn tất.

## 14. Bộ tiêu chí nghiệm thu theo tiền, lượng và dấu vết

Các ca dưới đây dùng chính sách NEP-2608 trừ khi nêu nhánh thay thế. Người kiểm tra phải quan sát số tiền, nguồn và phạm vi quyền, không chỉ một nhãn trạng thái.

| Mã | Cho trước – Khi | Kết quả phải kiểm chứng |
|---|---|---|
| AC01 | v1 đã chấp nhận; danh mục đổi giá cốc; tính hủy U01 | Giá căn cứ vẫn 179.099; truy được v1, không đọc giá mới thay ảnh chụp |
| AC02 | Chương trình 100.001 kết thúc hoặc cấu hình đổi; tính lại căn cứ đơn cũ | Vẫn giải thích được L10 giảm 59.701 và L20 giảm 40.300 theo phiên đã áp |
| AC03 | Giữ nguyên dữ kiện; sắp xếp dòng theo tên rồi theo giá | Một đồng phần dư không chuyển từ L10 sang L20 |
| AC04 | L10 đã chia U01/U02/U03; xử lý hết ba phần theo các hồ sơ hợp lệ | Tổng giá trị phần lượng đúng 537.299, không thành 537.300 |
| AC05 | CAN-08 đã chọn U01; cùng yêu cầu gửi lại | Trả cùng quyết định, không chọn U02, không thêm quyền hoàn hoặc nhả thêm cốc |
| AC06 | Chỉ có ảnh chụp 929.999, chưa có bằng chứng nguồn; đề nghị hoàn | Không coi giá là đã thu; phải kiểm sự thật tiền và quyền nguồn trước thực hiện |
| AC07 | Hai nguồn đã đáp ứng như bảng; chấp nhận hủy U01 | Quyền 179.099 phân 60.000 BAL và 119.099 CARD, không hoàn toàn bộ bằng thẻ |
| AC08 | Số dư đã khôi phục 60.000, RF-C1 chưa rõ; khách hỏi lại | Chỉ báo đã giải quyết 60.000 và còn 119.099; không phát khoản hoàn độc lập mới |
| AC09 | RF-C1 thành công rồi kết quả tới lặp | Tổng CAN-08 đã giải quyết vẫn 179.099; số dư không được khôi phục lần nữa |
| AC10 | U02/U03 được tách hai kiện; tra tiền hoàn một cốc đã giao | Giá nguồn mỗi phần vẫn 179.100; không chia lại giảm theo số kiện |
| AC11 | RET-08 trả ấm sau khi hoàn hủy xong | Quyền mới 362.700 gồm BAL 20.000 và CARD 342.700; không dùng kết quả CAN-08 để đóng RET-08 |
| AC12 | RET-08 hoàn tất; kiểm tiền cuối ca | Tổng giải quyết 541.799; phần giữ 388.200, gồm BAL 120.000 và CARD 268.200 |
| AC13 | Trả ấm hợp lệ, phí không hoàn theo ca; người xử lý chia phí cho bốn món | Không hoàn tự động 7.500; giữ căn cứ phí 30.000 riêng |
| AC14 | Hai người cùng mở hoàn phần CARD của CAN-08 | Chỉ một phạm vi 119.099 được dành theo kết quả có hiệu lực; không hai khoản độc lập cùng tiêu thụ quyền |
| AC15 | Có CARD-EX thật 929.999 ngoài hai nguồn gốc | Ghi đủ tiền và nghĩa vụ thu thừa riêng; không tăng giá món, lượng hoặc lượt ưu đãi |
| AC16 | Nhánh dừng toàn bộ đã thắng, ấm cuối thuộc khách khác; tiền được biết muộn | Giữ quyết định hàng, giải quyết đủ 929.999 theo hai nguồn; không phục hồi đơn hoặc lấy lại ấm |
| AC17 | Chuyển hệ thống tại P4; khách hỏi tiếp trạng thái hoàn | Đích biết U01 đã hủy, BAL đã xong 60.000, RF-C1 119.099 còn chưa rõ; không thực hiện lại toàn bộ |
| AC18 | Phát hiện lỗi phân bổ sau một lần hoàn; người có thẩm quyền đính chính | Giữ bản gốc và quyền đã giải quyết, có quyết định trước–sau; không ghi đè để mất căn cứ hoặc tạo hoàn trùng |

Với kiểm thử lỗi nguồn, có thể nghiệm thu đạt hành vi chờ an toàn khi đã chứng minh không mở hoàn chồng và có đường tra cứu đúng. Không được từ đó kết luận giao dịch cuối cùng thành công nếu chưa có bằng chứng tương ứng.

## 15. Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Chỉ lưu tổng đã trả | Không xác định món hủy mang giảm và nguồn nào | Giữ cấu phần giá, phần lượng và quan hệ nguồn |
| Lưu tên mã nhưng không giữ phiên/quy tắc đã áp | Cấu hình mới làm lịch sử đổi nghĩa | Có căn cứ phiên hoặc nội dung chính sách kiểm chứng được |
| Hoàn theo giá danh mục hiện tại | Hoàn cả phần khách chưa trả hoặc thiếu quyền gốc | Dùng ảnh chụp đã chấp nhận và điều chỉnh có căn cứ |
| Làm tròn lại mỗi lần hoàn | Trả hết lệch tổng dòng | Giữ phân bổ ổn định hoặc quy tắc lũy kế tương đương |
| Cấp phần dư theo thứ tự màn hình | Cùng đơn đổi quyền một đồng khi sắp xếp | Dùng thứ tự danh tính ổn định đã chốt |
| Gửi lại hủy lại chọn phần lượng kế tiếp | Một yêu cầu hủy nhiều món | Gắn yêu cầu với cùng quyết định và phần lượng đã nhận |
| Tách kiện thành chia lại giảm | Giá hoàn phụ thuộc cách đóng gói | Giữ quan hệ dòng/phần lượng nguồn, phí theo chính sách riêng |
| Coi số dư quà tặng là giảm giá | Giảm nghĩa vụ hai lần và mất nguồn khôi phục | Phân loại nguồn thanh toán và ưu đãi theo hợp đồng |
| Giá đã phân bổ được coi là đã thu | Hoàn từ tiền chưa có hoặc giao quá sớm | Liên kết bằng chứng nguồn và phần thực sự đáp ứng |
| Chuyển hoàn sang nguồn tiện nhất | Sai đích, sai giới hạn hoặc còn lần cũ có thể thành công | Theo nguồn gốc; thay đổi cần xác minh và quyết định được phép |
| Gửi hoàn là xóa nghĩa vụ | Hồ sơ đóng khi khách chưa được trả đủ | Giữ phần chưa giải quyết và tiến độ từng lần |
| Trừ cả nghĩa vụ còn lại lẫn phần đang dành | Tiền bảo đảm giảm giả, chặn sai phần còn giao | Định nghĩa phần đang dành là tập con, không cộng thành nghĩa vụ thứ hai |
| Hai khoản thu thật làm nhân quyền giá | Nhân hàng hoặc dùng mã thêm | Giữ một nghĩa vụ mua, xử lý thu thừa riêng theo nguồn |
| Sửa bản gốc để khớp kết quả mới | Mất dấu quyền đã giải quyết và khó truy sai lệch | Ghi điều chỉnh có quan hệ, giữ lịch sử trước–sau |
| Chuyển hệ thống chỉ mang tổng thu/hoàn | Mất lần chưa rõ và hoàn chồng hoặc bỏ sót | Chuyển quyền, phần lượng, nguồn và tiến độ cùng đối chiếu |
| Tiền hoàn xong là nhập hàng bán được | Bán lại hàng chưa nhận hoặc chưa đạt chất lượng | Tách hoàn tiền với nhận trả và kết luận chất lượng |

## 16. Bài thực hành

Các bài là bốn hồ sơ độc lập. Không cộng dữ kiện của bài trước vào bài sau, không dùng số nguồn của NEP-2608 nếu đề không chỉ định.

### Bài 1. Giá mới không thay một đồng phần dư cũ

Đơn A gồm L1 có 3 bút giá 101.000 mỗi chiếc, L2 có một hộp 197.000. Giảm toàn đơn 50.001 theo tỷ trọng tiền hàng, không giảm phí; phí giao 20.000. Tính phần nguyên đồng theo dòng rồi cấp phần dư theo phần lẻ lớn nhất, hòa thì mã dòng tăng dần. Trong một dòng, chia giảm đều phần nguyên rồi cấp dư cho thứ tự phần lượng ổn định.

Đơn đã được chấp nhận và thu đủ. Chính sách giữ giá sau hủy; phí không hoàn nếu còn giao phần khác. Ngày hôm sau giá danh mục bút tăng lên 110.000. Khách được chấp nhận hủy phần lượng đầu tiên của L1 trước giao, chưa có hoàn khác.

Nộp bảng giảm theo dòng và theo ba bút; tổng đơn đã thu, quyền hoàn của bút đầu và giá trị còn thực hiện. Nêu những dữ liệu cần giữ để yêu cầu hủy gửi lại không chọn bút thứ hai, và vì sao giá 110.000 không tham gia phép hoàn.

<details>
<summary>Tự đối chiếu Bài 1</summary>

Tiền hàng 303.000 + 197.000 = 500.000. Phần giảm chính xác L1 là 30.300,606, L2 là 19.700,394. Phần nguyên cộng 50.000 nên một đồng dư thuộc L1. Giảm đã chốt L1 = 30.301; L2 = 19.700. Giá ròng L1 = 272.699; L2 = 177.300; tổng phải trả kể phí = **469.999**.

Trong L1, giảm mỗi bút ban đầu 10.100, dư một đồng thuộc phần lượng đầu. Bút thứ nhất giá ròng 90.899; bút thứ hai và thứ ba mỗi phần 90.900. Hủy bút đầu tạo quyền hoàn **90.899**, giá trị phần còn thực hiện **379.100** = 90.900 + 90.900 + 177.300 + 20.000.

Giữ phiên giá/chính sách, L1/L2, thứ tự phần lượng, phần giảm và quyết định hủy gắn bút đầu. Cùng yêu cầu hủy nhận lại cùng kết quả, không tiêu thụ phần mới. Giá 110.000 là dữ kiện danh mục sau chấp nhận, không thay giá gốc của đơn A. Không hoàn 110.000 hoặc tính lại 10% trên giá mới.

</details>

### Bài 2. Một quyền hoàn có hai nguồn và một lần chưa rõ

Đơn B được đáp ứng đầy đủ; một món được chấp nhận trả với giá trị thực trả 240.000. Ảnh chụp nguồn gắn món đó với số dư 60.000 và thẻ 180.000. Chính sách ca yêu cầu khôi phục/hoàn theo các nguồn ấy. Không có thu thừa hoặc quyền hoàn khác.

Khôi phục số dư 60.000 đã thành công. Hồ sơ hoàn thẻ R-B 180.000 được nguồn tiếp nhận nhưng chưa có kết quả cuối. Khách gửi lại cùng yêu cầu trả. Nhân viên đề xuất xóa trạng thái cũ, hoàn 240.000 bằng thẻ cho nhanh và ghi lại nguồn của món là toàn bộ thẻ.

Nêu phần đã giải quyết, phần còn thiếu, phần đang dành và phần được mở thêm độc lập. Chỉ ra các thay đổi dữ liệu không được tự làm. Viết ba tiêu chí nghiệm thu cho bản gửi lại, kết quả thẻ thành công và trường hợp thẻ chỉ hết thời gian chờ phía cửa hàng.

<details>
<summary>Tự đối chiếu Bài 2</summary>

Quyền gốc 240.000; đã giải quyết 60.000 số dư; còn 180.000; toàn bộ 180.000 đang dành cho R-B. Phần được mở thêm độc lập bằng **0**. Không ghi lại phân bổ món thành toàn bộ thẻ để che đường đi nguồn, không xóa phần số dư đã xong và không mở thêm 240.000 trong khi R-B vẫn có thể thành công.

Ba tiêu chí mẫu: (1) cùng yêu cầu trả trả lại hồ sơ cũ, lượng trả không tăng, tổng đã giải quyết vẫn 60.000; (2) R-B thành công thì tổng quyền đã giải quyết thành 240.000, số còn thiếu và đang dành về 0, nhận lại cùng kết quả không tăng nữa; (3) hết thời gian chờ chỉ giữ tình trạng chưa rõ, tra R-B, chưa mở khoản thay thế độc lập và chưa báo đã hoàn đủ.

Nếu R-B thất bại có kết luận cuối, quyền 180.000 chưa giải quyết vẫn tồn tại. Lần thực hiện thay thế theo chính sách phải tiếp tục cùng quyền và nguồn được phép; thất bại không tạo quyền mới hoặc tự chuyển thành toàn bộ tiền mặt.

</details>

### Bài 3. Chia kiện không chia lại ưu đãi và phí

Đơn C đã chấp nhận gồm 2 áo, mỗi áo giá ròng 270.000, và một bình giá ròng 180.000. Tổng phí giao 30.000; tổng đã thu một nguồn 750.000. Giá ròng đã chứa phân bổ giảm, không có thuế hoặc khoản phải cộng thêm trong đề. Chính sách giữ giá món khi hủy/trả, phí không hoàn nếu có thực hiện đơn.

Dòng áo có hai phần lượng ổn định A1/A2. A1 cùng bình nằm ở kiện K1, A2 ở kiện K2. Trước giao, A1 được chấp nhận hủy và hoàn 270.000 đã thành công. K1 sau điều chỉnh chỉ giao bình; K2 giao A2. Sau đó A2 đủ điều kiện trả; chưa có hoàn cho A2.

Người vận hành muốn gộp hai kiện về một dòng “áo đã hoàn”, chia lại phí theo số món hiện tại và dùng hồ sơ A1 để đóng yêu cầu A2. Nộp bảng quyền tiền, lượng đã hủy/đã giao/được trả, tổng giải quyết cuối nếu A2 hoàn đủ và giá trị còn được giữ. Chỉ ra quan hệ dữ liệu phải bảo toàn.

<details>
<summary>Tự đối chiếu Bài 3</summary>

A1 hủy trước giao và đã hoàn 270.000; A2 đã giao rồi mới được chấp nhận trả nên tạo một quyền khác 270.000. Không lấy kết quả A1 đóng A2 chỉ vì cùng dòng hàng và cùng số tiền. Giá ròng mỗi phần vẫn 270.000, không chia lại ưu đãi theo số kiện hay số món hiện tại.

Khi A2 hoàn đủ: tổng giải quyết 540.000; giữ lại **210.000** = bình 180.000 + phí 30.000. Tồn và chất lượng của áo trả được xử lý riêng. Không có bằng chứng A1 từng được giao; A2 có bằng chứng đã giao và đang trả. Gộp hiển thị được phép nếu vẫn truy được hai phần nguồn và hai quyết định khác nhau.

Giữ dòng giá gốc, A1/A2, quan hệ từng phần tới K1/K2, quyết định hủy A1, quyết định trả A2, nguồn tiền và các lần hoàn. Phí 30.000 theo chính sách của đơn, không tự được phân lại thành tiền phải hoàn khi chỉ còn bình được giữ.

</details>

### Bài 4. Chuyển hệ thống khi đơn dừng và hoàn còn mở

Đơn D có tổng giá đã chấp nhận 620.000, gồm hàng 600.000 và phí 20.000. Hai nguồn đã đáp ứng thật: số dư 120.000 và thẻ 500.000. Theo chính sách ca, quyết định hủy toàn bộ trước giao đã có hiệu lực, quyền hàng đã nhả và sản phẩm cuối đã cấp khách khác. Phải giải quyết đủ cả phí, không phục hồi đơn tự động.

Tại lúc chuyển hệ thống, số dư 120.000 đã khôi phục thành công; hoàn thẻ R-D 500.000 đang chưa rõ. Hệ thống mới chỉ nhập tổng giá 620.000, tổng đã giải quyết 120.000 và giá danh mục hôm nay 650.000, không nhập danh tính R-D. Sau đó tin thu thẻ gốc tới lại và khách hỏi mua lại.

Nêu dữ liệu còn thiếu, hành động cần chặn và kết quả đúng khi R-D cuối cùng thành công. Viết bốn tiêu chí nghiệm thu kiểm tra chuyển hồ sơ, tin thu lặp, kết quả hoàn và quyền sản phẩm cuối. Có được dùng 500.000 đang hoàn làm tiền bảo đảm cho đơn mới ngay không?

<details>
<summary>Tự đối chiếu Bài 4</summary>

Thiếu ít nhất phiên giá/phí/chính sách gốc, quyết định hủy và phạm vi lượng, quan hệ nguồn, danh tính và bằng chứng tiến độ R-D, quan hệ khoản thu thẻ gốc với đơn, cùng dấu vết quyền hàng đã nhả. Tổng 120.000 không đủ nói phần nào đã xong nếu mất nguồn; số còn thiếu 500.000 cũng không đủ để cho mở một khoản hoàn mới khi R-D vẫn có thể tác động.

Chặn việc dùng giá 650.000 tính lại đơn cũ, mở hoàn độc lập 500.000 do thiếu hồ sơ, phục hồi sản phẩm của khách sau hoặc dùng ngay tiền đang hoàn cho đơn mới. Phải khôi phục liên kết và tra R-D từ bằng chứng được phép. Mua lại cần quyết định mới, nguồn hàng hợp lệ, giá/điều kiện được chấp nhận và quan hệ tiền không chồng lặp; đề không cấp phép tự chuyển tiền.

Khi R-D thành công: tổng đã giải quyết **620.000**, nghĩa vụ còn lại 0, giá trị được giữ của đơn dừng bằng 0. Hai nguồn được giải quyết đúng 120.000/500.000. Tin thu hoặc hoàn đến lại không tăng các số và không tạo quyền giao.

Bốn tiêu chí: (1) chuyển tại mốc đang chờ vẫn nhận diện được cùng R-D và phần 500.000 đã dành; (2) tin của khoản thẻ cũ không tạo thu mới hoặc mở lại đơn; (3) R-D hoàn thành thì tăng phần thẻ đã giải quyết đúng một lần, không khôi phục số dư lần hai; (4) đơn D không lấy lại sản phẩm cuối hoặc được hứa có hàng chỉ vì khách muốn mua lại. Chưa đủ bằng chứng thì giữ công việc xác minh có người phụ trách, không sửa số để tuyên bố đã đóng.

</details>

## 17. Câu hỏi tự kiểm tra

1. Vì sao giữ nguyên căn cứ phân bổ khác với bắt mọi trạng thái của đơn phải đứng yên?
2. Có đủ tổng giảm của dòng nhưng chỉ giữ đơn giá bình quân đã làm tròn thì thiếu điều gì để tính hoàn nhiều lần?
3. Vì sao giữ tên mã giảm cùng đường dẫn tới cấu hình đang sống chưa chắc giải thích được quyền của đơn cũ?
4. Một phần lượng đã chốt giá nhưng nguồn thẻ còn chưa rõ có được ghi như đã đáp ứng đủ và cho hoàn ngay không?
5. Khi phát hiện phân bổ gốc sai sau một lần hoàn thành công, cần giữ điều gì trước khi dùng một phiên điều chỉnh?
6. Vì sao dữ liệu truy vết đầy đủ không đồng nghĩa cần lưu mọi dữ liệu thẻ hoặc cho mọi vai trò xem cùng bằng chứng?

<details>
<summary>Mở đáp án 6 câu hỏi tự kiểm tra</summary>

1. Căn cứ gốc cần giữ ý nghĩa và dấu vết để giải thích cam kết. Đơn vẫn có thể bị hủy, khoản thu được xác minh và lần hoàn thành công; những thay đổi này bổ sung quyết định hoặc kết quả có liên kết, không ghi đè quá khứ như chưa từng xảy ra.
2. Thiếu quan hệ phần dư với phần lượng đã được giải quyết. Với L10 của ca, ba lần dùng 179.100 sẽ vượt một đồng; cần các phần giá ổn định hoặc quy tắc lũy kế tương đương, cùng dấu vết phần đã dùng để không hoàn lại U01.
3. Tên có thể được dùng lại và cấu hình có thể đổi. Cần phiên hoặc nội dung quy tắc đã áp cùng phạm vi, cơ sở, thứ tự và kết quả phân bổ; đường dẫn hiện tại chỉ hỗ trợ tra cứu, không tự bảo toàn nội dung đã được chấp nhận.
4. Không. Giá là nghĩa vụ, không phải bằng chứng tiền. Phải biết nguồn đã đáp ứng thật, quyền hủy/trả có hiệu lực, hạn mức và lần hoàn trước; khi chưa rõ thì theo dõi cùng hồ sơ, chưa ghi đã thu hoặc mở hoàn từ số dự kiến.
5. Giữ bản đã chấp nhận, các phần lượng và quyền đã giải quyết, bằng chứng sai lệch cùng quyết định đính chính trước–sau có thẩm quyền. Phiên mới không biến phần đã hoàn thành thành chưa hoàn; quyền bổ sung nếu có cần căn cứ riêng, tránh sửa lịch sử rồi hoàn lần hai.
6. Cần đủ danh tính nghiệp vụ, quan hệ và bằng chứng phù hợp nhiệm vụ, không phải bí mật xác thực hay số thẻ đầy đủ. Quyền xem phải theo vai trò; cùng khả năng truy lại kết quả vẫn có thể tách dữ liệu kho, tài chính và hỗ trợ để không lộ thông tin không cần thiết.

</details>

## 18. Checklist nghiệm thu

- [ ] Truy được phiên giỏ, nghĩa vụ và chính sách đã chấp nhận; danh mục hoặc chương trình hiện tại không thay căn cứ cũ.
- [ ] Lưu riêng từng cấu phần giá, nguồn giảm, phạm vi, cơ sở và thứ tự; tổng giảm thực tế đối chiếu được đến dòng.
- [ ] Tái lập được phần dư và giá từng phần lượng; xử lý hết dòng qua nhiều lần vẫn khớp tổng đã chốt.
- [ ] Gắn cùng yêu cầu với cùng quyết định và phần lượng; gửi lại không chọn món kế tiếp hoặc tạo thêm quyền hoàn.
- [ ] Tách quan hệ kiện/hiển thị khỏi dòng giá gốc; tách kiện không tự phân lại ưu đãi hoặc nhân phí.
- [ ] Giữ phí và thuế nếu có theo cấu phần, mốc và chính sách; bảng quy thuộc không tự biến thành quyền hoàn vô điều kiện.
- [ ] Liên kết từng phần nghĩa vụ với bằng chứng nguồn đã đáp ứng; nguồn dự kiến hay chưa rõ không được coi là tiền đã thu.
- [ ] Đối chiếu quyền được duyệt, phần đã giải quyết, phần còn thiếu và phần đang dành theo từng nguồn, không đếm phần đang dành thành quyền thứ hai.
- [ ] Tra lần hoàn đang xử lý trước khi thử lại; chỉ kết quả phù hợp mới tăng phần đã giải quyết đúng một lần.
- [ ] Đính chính có bản gốc, căn cứ, thẩm quyền và quan hệ trước–sau; không làm mất quyền hoặc lần hoàn đã kết thúc.
- [ ] Chuyển hệ thống mang theo phần lượng, nguồn và danh tính lần chưa rõ; thử tin lặp sau chuyển mà không phát lại thu hoặc hoàn.
- [ ] Kiểm quyền sản phẩm cuối và chất lượng hàng trả độc lập; chỉ cho đúng vai trò đọc dữ kiện cần thiết, không lưu bí mật thẻ.

## 19. Chốt bản phân tích bằng khả năng giải thích một quyền tiền

Bản bàn giao tốt phải đi từ một phần hàng cụ thể đến giá đã chấp nhận, cơ cấu giảm, phí liên quan, nguồn đã đáp ứng và phần quyền đã giải quyết mà không cần đoán từ danh mục hiện tại. Nó cũng phải giải thích được vì sao chưa cho hoàn thêm khi một lần thực hiện còn chưa rõ.

Giữ nguyên dữ liệu phân bổ không có nghĩa phủ nhận thay đổi. Nó tạo một nền tảng ổn định để ghi đúng thay đổi: hủy đúng lượng, trả đúng giá, hoàn đúng nguồn và đính chính có dấu vết. Khi khách gửi lại, kho tách kiện hoặc hệ thống được thay thế, cùng một quyền vẫn chỉ được giải quyết đúng một lần; không vì có tiền mà tự tạo thêm hàng, cũng không vì đơn đã dừng mà bỏ trách nhiệm với tiền thật.

## 20. Tài liệu tham khảo

Các nguồn dưới đây minh họa các đối tượng cần nối trong hồ sơ. Chúng không quy định mọi nền tảng phải dùng phần dư, nguồn quà tặng hoặc chính sách hậu mãi giống NEP-2608; khi triển khai phải đối chiếu phiên giao diện và hợp đồng đang áp dụng.

1. [Shopify GraphQL Admin — DiscountAllocation](https://shopify.dev/docs/api/admin-graphql/latest/objects/DiscountAllocation): Tra khoản giảm thực tế theo dòng và quan hệ tới chương trình nguồn; phân biệt quy tắc ưu đãi với kết quả phân bổ cần truy lại.
2. [Shopify GraphQL Admin — RefundLineItem](https://shopify.dev/docs/api/admin-graphql/latest/objects/RefundLineItem): Tra liên kết phần hoàn về dòng gốc, lượng, giá, thuế và thông tin nhập lại hàng; dùng để tách quan hệ tiền khỏi việc xử lý tồn.
3. [Shopify GraphQL Admin — OrderTransaction](https://shopify.dev/docs/api/admin-graphql/latest/objects/OrderTransaction): Tra loại, trạng thái, tiền tệ và quan hệ giao dịch cha; dùng để thiết kế dấu vết nguồn thu–hoàn và không gộp mọi lần xử lý vào một nhãn trên đơn.
