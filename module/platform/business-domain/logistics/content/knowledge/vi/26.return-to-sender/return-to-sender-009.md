# Chốt tiền thu hộ và các khoản phí khi một phần hàng đã giao rồi hoàn

> **Trọng tâm bài học:** Chốt nghĩa vụ thu hộ và phí theo từng phần hàng đã giao hoặc hoàn, không suy ra số tiền từ một trạng thái tổng của vận đơn. **Nguyên tắc cốt lõi:** Mỗi thay đổi tiền phải nối được với chỉ dẫn có thẩm quyền, bằng chứng hàng hóa, giao dịch tiền và kỳ chốt; quét trùng hay dữ liệu đến muộn không được tạo thêm nghĩa vụ hoặc xóa lịch sử.

## Mục tiêu học tập

- Phân biệt tiền phải thu đã điều chỉnh, tiền thực thu, tiền thực nộp và số còn phải trả chủ hàng trong một vận đơn giao một phần.
- Tính số tiền chuyển chủ hàng và kiểm tra bảo toàn tiền sau khi phân bổ giá trị hàng, phí, khoản đã trả và tạm giữ.
- Xác định sự kiện, bằng chứng và bên trả làm căn cứ ghi từng loại phí chiều đi, thu hộ và chuyển hoàn.
- Thiết kế quy tắc xử lý quét trùng, cập nhật sai thứ tự, mất kết nối và lệch COD mà vẫn giữ trách nhiệm hàng, tiền.
- Viết tiêu chí nghiệm thu cho chốt tạm, chốt cuối, phí đến muộn và hoàn tiền cho hàng đã giao rồi trả lại.

Một vận đơn có hàng giao thành công và hàng chuyển hoàn không thể được chốt tiền chỉ bằng một trạng thái cuối. Người nhận có thể đã trả tiền cho phần giữ lại; phần bị từ chối vẫn đang trên đường về kho; phí chuyển hoàn chưa phát sinh đủ điều kiện; tiền nhân viên giao hàng nộp về lại có thể thiếu so với biên nhận. Nếu gộp các việc này thành “đã hoàn” rồi xóa tiền thu hộ, doanh nghiệp vừa sai nghĩa vụ với chủ hàng, vừa mất dấu trách nhiệm giữ tiền.

Bài học tập trung vào cách xác định số phải thu, số đã thu, khoản phải trả cho chủ hàng và phí được khấu trừ khi giao một phần rồi hoàn phần còn lại. Trường hợp hàng đã giao, đã thu tiền nhưng sau đó người nhận trả lại cũng được tách riêng vì không có cùng quy tắc tài chính với hàng chưa giao.

Các mức phí, thẩm quyền và thời điểm trong ví dụ là **giả định chính sách của tình huống học tập**, không phải biểu phí áp dụng chung. Khi phân tích thực tế, cần thay chúng bằng thỏa thuận dịch vụ, biểu phí và quy trình đã được doanh nghiệp phê duyệt.

## 1. Xác định phần hàng nào đã giao, phần nào thực sự được hoàn

### 1.1. Không lấy đơn hàng làm đơn vị ghi nhận mọi sự kiện

| Đối tượng | Ý nghĩa trong bài toán | Dữ liệu cần giữ để chốt tiền |
|---|---|---|
| Đơn hàng | Cam kết mua bán gồm các dòng hàng và giá trị thanh toán | Dòng hàng, số lượng, giá trị sau phân bổ giảm giá, trả trước, điều kiện giao một phần |
| Kiện hàng | Đơn vị hàng hóa vật lý được đóng gói và bàn giao | Mã kiện, nội dung kiện, số lượng thực nhận, niêm phong, người đang giữ |
| Vận đơn | Hồ sơ dịch vụ vận chuyển cho phạm vi hàng xác định | Danh sách kiện, người trả từng loại phí, yêu cầu thu hộ, phiên bản chỉ dẫn |
| Lần giao | Một lần nhân viên thực hiện giao hàng | Mã lần giao, thời điểm, kết quả theo kiện hoặc dòng hàng, lý do, bằng chứng và giao dịch thu tiền |
| Hồ sơ hoàn | Luồng đưa phần hàng xác định về địa điểm được phép nhận hoàn | Phần hàng hoàn, liên kết vận đơn gốc, các lần bàn giao, xác nhận nhận hoàn và phí liên quan |

Một đơn hàng có thể tách thành nhiều vận đơn. Một vận đơn có thể có nhiều kiện và nhiều lần giao. Một kiện chỉ được tách nội dung tại điểm giao nếu quy trình cho phép, có cách nhận diện phần giữ lại và phần hoàn, đồng thời có xác nhận phù hợp. Không suy ra “giao một nửa” chỉ vì một nửa số kiện đã giao: giá trị và điều kiện thu tiền của từng kiện có thể khác nhau.

Kết quả tài chính phải truy ngược được đến phần hàng cụ thể. Ví dụ, “đã giao 2 sản phẩm của dòng A” có giá trị hơn “đã giao 67% đơn”. Tỷ lệ số lượng không đủ để tính COD khi các sản phẩm có giá khác nhau.

### 1.2. Tách hai tình huống hay bị nhập làm một

**Tình huống A: giao một phần, hoàn phần chưa giao.** Người nhận chỉ nhận và trả tiền cho phần A. Phần B bị từ chối, chưa được người nhận chấp nhận và chưa thu tiền. Việc B về kho không tạo ra nghĩa vụ hoàn lại tiền mua B, bởi tiền đó chưa được thu.

**Tình huống B: đã giao, đã thu tiền, sau đó trả lại.** Hàng đã được chấp nhận trước đó có một giao dịch trả hàng mới. Việc nhận lại hàng không tự động chứng minh đã hoàn tiền. Cần chỉ rõ ai duyệt, ai trả tiền, trả cho ai, qua kênh nào và giao dịch nào chứng minh việc hoàn tiền hoàn tất.

Không sửa lịch sử giao thành công thành “chưa từng giao” trong tình huống B. Hệ thống phải giữ được cả hai sự thật: từng giao và thu tiền hợp lệ; sau đó phát sinh trả hàng hoặc hoàn tiền hợp lệ.

### 1.3. Phân biệt các loại trạng thái

Tối thiểu cần nhìn được các trục độc lập sau, dù giao diện có thể gom chúng để dễ vận hành:

- **Hàng hóa:** đã giao một phần, đang chuyển hoàn phần còn lại, đã nhận hoàn đủ, đang lệch số lượng.
- **Thu tiền:** chưa thu, đã thu một phần theo chỉ dẫn, đã thu đủ số phải thu đã điều chỉnh, có chênh lệch chưa xử lý.
- **Nộp tiền:** đang do nhân viên giữ, đã bàn giao tiền, đã ghi nhận vào tài khoản hoặc quỹ, còn thiếu hoặc thừa.
- **Đối soát với chủ hàng:** chưa đến kỳ, đang đối soát, đang giữ một khoản chờ xác minh, đã thanh toán một phần, đã thanh toán đủ.
- **Hoàn tiền:** không phát sinh, chờ duyệt, chờ nguồn tiền, đã thực hiện, thất bại hoặc cần xử lý lại.

“Đã nhận hoàn” là kết quả hàng hóa. Nó không được tự động biến thành “COD bằng 0”, “đã hoàn tiền” hay “đã tất toán”.

## 2. Chốt các quy tắc trước khi lập bảng đối soát

### 2.1. Quyền cho phép giao một phần

Trước khi nhân viên giao hàng thu số tiền thấp hơn yêu cầu ban đầu, cần có chỉ dẫn hợp lệ. Chỉ dẫn phải xác định được:

- Ai có quyền đồng ý giao một phần: chủ hàng, người được ủy quyền hoặc một chính sách đã thỏa thuận.
- Có được mở kiện, tách dòng hàng hoặc chỉ được giao nguyên kiện hay không.
- Phần hàng được nhận, số lượng, số tiền mới phải thu và bên chịu từng loại phí.
- Thời hạn hoặc lần giao áp dụng; phiên bản chỉ dẫn bị thay thế.
- Bằng chứng chấp thuận được chấp nhận trong vận hành và cách truy xuất khi có tranh chấp.

Không dùng một ghi chú tự do như “khách lấy ít hơn” làm căn cứ duy nhất để giảm COD. Nếu chưa có thẩm quyền điều chỉnh, đó là ngoại lệ cần xử lý; không được biến việc thu thiếu thành một lần giao một phần hợp lệ bằng cách sửa số tiền sau sự kiện.

### 2.2. Phân bổ giá trị hàng và khoản trả trước

Để tính tiền phần được nhận, cần một ảnh chụp dữ liệu thương mại tại thời điểm chấp thuận:

1. Giá trị từng dòng hàng và số lượng.
2. Giảm giá riêng từng dòng.
3. Phân bổ giảm giá chung của đơn theo quy tắc đã thống nhất.
4. Tiền trả trước, điểm hoặc khoản thanh toán khác được phân bổ cho phần hàng nào.
5. Phí người nhận phải trả và người thực sự được hưởng khoản phí đó.
6. Điều kiện ưu đãi có bị thay đổi khi nhận ít hơn hay không.

Không mặc định phân bổ mọi khoản theo tỷ lệ số lượng. Nếu điều kiện ưu đãi thay đổi khi giao một phần, chủ hàng phải xác nhận lại giá trị phải thu; đơn vị vận chuyển không tự tính lại giá bán để bù phí. Bản tính phải lưu phiên bản, để lần quét hoặc lần đồng bộ sau không lấy giá đơn hàng mới ghi đè một lần giao đã đối soát.

Với tiền có quy tắc làm tròn, xác định đơn vị tiền và thứ tự làm tròn. Tổng tiền đã phân bổ cho các phần phải bằng tổng tiền gốc. Phần dư do làm tròn được gán theo một quy tắc cố định, không tùy người thao tác và không sinh thêm tiền khi tách kiện.

### 2.3. Mỗi khoản phí cần một căn cứ phát sinh

Một khoản phí đủ điều kiện ghi nhận phải có: loại phí, bên trả, bên hưởng, đơn vị tính, sự kiện làm phát sinh, mức phí hoặc phiên bản biểu phí, bằng chứng, thời điểm hiệu lực và quy tắc điều chỉnh.

| Khoản cần làm rõ | Câu hỏi nghiệp vụ phải trả lời |
|---|---|
| Phí vận chuyển chiều đi | Tính theo vận đơn, kiện, khối lượng hay phần đã giao? Phần không giao có làm giảm phí không? |
| Phí chuyển hoàn | Bắt đầu có nghĩa vụ khi yêu cầu hoàn, khi bàn giao chuyến về hay khi nơi nhận hoàn xác nhận? Có thu theo từng kiện không? |
| Phí thu hộ | Tính trên tiền yêu cầu, tiền thực thu hợp lệ hay số tiền đã nộp? Thu một lần hay mỗi giao dịch? |
| Phí giao lại | Điều kiện nào tạo thêm lần tính phí? Lần giao phát sinh do lỗi vận hành có được thu không? |
| Phí người nhận trả | Khoản này thuộc chủ hàng hay đơn vị vận chuyển? Đã nằm trong số yêu cầu thu hộ hay phải thu riêng? |
| Miễn, giảm hoặc hoàn phí | Ai duyệt? Điều chỉnh khoản phí gốc nào? Có áp dụng sau khi đã trả tiền cho chủ hàng không? |

**Không đồng nhất “có thể tính phí” với “đã được ghi phí”.** Phí ước tính phục vụ dự kiến đối soát phải được phân biệt với phí chính thức. Nếu hợp đồng cho phép ghi nhận trước khi nhận hoàn, phải ghi đúng căn cứ đó; không dựng thêm bằng chứng nhận hoàn chưa xảy ra.

Người nhận trả tiền vận chuyển không có nghĩa khoản đó luôn là doanh thu của đơn vị vận chuyển. Đó cũng có thể là khoản chủ hàng thu từ người mua. Nếu không xác định chủ sở hữu của từng khoản thu, rất dễ cộng sai tiền chuyển cho chủ hàng hoặc thu phí hai lần.

## 3. Sản phẩm mẫu: hai kiện, một kiện giao và một kiện hoàn

### 3.1. Dữ kiện và chính sách của ví dụ

Đơn `DH-2609` có một vận đơn `VD-2609` gồm hai kiện nguyên vẹn. Chủ hàng cho phép giao riêng từng kiện, không tách sản phẩm trong kiện tại lần giao này.

| Kiện | Nội dung | Giá trước giảm | Giảm giá đã phân bổ | Tiền hàng phải thu nếu được nhận |
|---|---|---:|---:|---:|
| `K-A` | 2 sản phẩm A, mỗi sản phẩm 300.000 đồng | 600.000 | 60.000 | 540.000 |
| `K-B` | 1 sản phẩm B | 400.000 | 40.000 | 360.000 |
| **Tổng** | 3 sản phẩm | **1.000.000** | **100.000** | **900.000** |

Các số tiền trong ví dụ là số dùng để thu và đối soát; không có tiền trả trước, không phát sinh tính thuế bổ sung và không có phí riêng thu từ người nhận. Giảm giá đã được chủ hàng chốt cho từng phần, không tính lại khi người nhận chỉ nhận `K-A`.

Thỏa thuận phí giả định:

- Phí chiều đi: **40.000 đồng cho cả vận đơn**, do chủ hàng trả, ghi một lần khi dịch vụ chiều đi đã hoàn thành theo điều kiện thỏa thuận; giao một phần không làm phát sinh thêm phí chiều đi.
- Phí thu hộ: **8.000 đồng cho vận đơn có phát sinh thu hộ hợp lệ**, do chủ hàng trả, ghi một lần, không ghi lại khi nộp tiền hoặc đồng bộ dữ liệu.
- Phí chuyển hoàn: **20.000 đồng cho mỗi kiện không giao được và đã được điểm nhận hoàn xác nhận**, do chủ hàng trả. Trong ví dụ chỉ `K-B` thuộc khoản phí này.
- Các khoản phí được phép khấu trừ vào tiền chuyển cho chủ hàng. Không có khoản bù trừ khác và không có khoản đang bị giữ.

### 3.2. Diễn biến cần có bằng chứng

| Mốc | Hàng hóa và bằng chứng | Tiền và trách nhiệm |
|---|---|---|
| D1, trước lần giao `LG-01` | Chủ hàng xác nhận người nhận được giữ `K-A`, hoàn `K-B`; chỉ dẫn thu mới là 540.000 đồng | Yêu cầu thu 900.000 đồng ban đầu được thay thế cho đúng phạm vi lần giao, không xóa lịch sử |
| D1, tại điểm giao | Bằng chứng giao nhận xác định `K-A` được nhận đủ; `K-B` bị từ chối, nhân viên tiếp tục giữ | Biên nhận `TH-01` ghi đã thu 540.000 đồng cho `VD-2609` và phần `K-A` |
| D1, cuối tuyến | Nhật ký bàn giao xác nhận `K-B` quay về điểm khai thác, chưa phải nơi nhận hoàn cuối | Nhân viên nộp 540.000 đồng; phiếu nộp và bảng kê liên kết `TH-01`, không tạo lần thu người nhận mới |
| D2 | Nơi nhận hoàn được chỉ định nhận đủ `K-B`; có mã hồ sơ hoàn và bằng chứng bàn giao | Đủ điều kiện ghi phí chuyển hoàn 20.000 đồng theo chính sách ví dụ |
| D2, kỳ chốt | Không có tranh chấp số lượng hoặc lệch tiền | Đối soát và chuyển tiền cho chủ hàng theo bảng bên dưới |

Khi `K-A` đã giao nhưng `K-B` mới về điểm khai thác, phải thể hiện “đã giao một phần, phần còn lại đang hoàn”. Không ghi `K-B` đã trả cho chủ hàng chỉ vì đã quét ở một kho trung gian.

### 3.3. Bảng chốt đúng sau khi nhận hoàn

| Thành phần | Giá trị (đồng) | Giải thích |
|---|---:|---|
| COD yêu cầu ban đầu | 900.000 | Giá trị trước khi có chỉ dẫn giao một phần |
| Giảm yêu cầu thu do `K-B` không được nhận | 360.000 | Không phải giao dịch hoàn tiền vì chưa thu phần này |
| COD phải thu đã điều chỉnh | 540.000 | Tương ứng phần `K-A` được nhận |
| COD thực thu hợp lệ | 540.000 | Có biên nhận `TH-01` và bằng chứng giao hàng |
| Tiền thực nộp đã xác nhận | 540.000 | Không còn trách nhiệm giữ tiền trên tuyến cho khoản này |
| Phí chiều đi của chủ hàng | 40.000 | Một khoản phí ở cấp vận đơn |
| Phí thu hộ của chủ hàng | 8.000 | Một khoản phí ở cấp vận đơn |
| Phí chuyển hoàn `K-B` | 20.000 | Một khoản phí ở cấp kiện hoàn |
| **Tiền phải chuyển cho chủ hàng** | **472.000** | **540.000 − 40.000 − 8.000 − 20.000** |

Kiểm tra bảo toàn tiền trong phạm vi ví dụ: **540.000 đồng đã thu = 472.000 đồng chuyển chủ hàng + 68.000 đồng phí**. Số 360.000 đồng của `K-B` không đi qua dòng tiền và không được ghi là đã thu rồi hoàn lại.

Một vận đơn tổng có thể hiển thị kết quả cuối là “giao một phần, hoàn phần còn lại”. Tuy vậy, bảng tiền vẫn phải giữ chi tiết `K-A`, `K-B`, `TH-01` và các khoản phí. Một nhãn tổng không đủ làm căn cứ khấu trừ.

### 3.4. Giải thích thiết kế và nhánh ngoại lệ

Bộ đầu ra hoàn chỉnh của tình huống gồm chỉ dẫn thu mới ở mục 3.2, kết quả theo từng kiện cùng biên nhận, bảng chốt ở mục 3.3 và các tiêu chí kiểm chứng ở mục 8. Khi lưu vào hồ sơ đối soát, cần gắn các đầu ra này với cùng phiên bản kỳ chốt, thay vì chỉ xuất con số ròng.

| Quyết định thiết kế | Vì sao chọn | Kết quả phải kiểm chứng trong mẫu |
|---|---|---|
| Tính tiền theo phần hàng, không theo tỷ lệ kiện | Hai kiện có giá trị ròng khác nhau | Giao một trong hai kiện nhưng thu 540.000 đồng, không phải 450.000 đồng |
| Tách giao dịch thu, nộp và trả chủ hàng | Mỗi bước đổi người giữ tiền và có bằng chứng riêng | Biên nhận 540.000 đồng không tự xác nhận đã nộp hoặc đã chuyển 472.000 đồng |
| Ghi phí theo đúng phạm vi và sự kiện nguồn | Phí chiều đi, thu hộ thuộc vận đơn; phí hoàn thuộc kiện được nhận hoàn | Một vận đơn có 40.000 + 8.000 đồng phí cố định và một kiện có 20.000 đồng phí hoàn, không nhân đôi theo số quét |
| Giữ phiên bản đã chốt và tạo dòng điều chỉnh | Hàng và tiền có thể hoàn tất ở các thời điểm khác nhau | Có thể giải thích số dư mới mà vẫn truy được giao dịch trả tiền cũ |

**Nhánh biên của chính mẫu:** Nếu tới giờ chốt D1, `K-B` mới ở kho trung gian, phí hoàn 20.000 đồng còn là dự kiến. Nếu chính sách cho phép trả sớm và không tạm giữ, bảng D1 ghi quyền hưởng 492.000 đồng sau 48.000 đồng phí đủ điều kiện, thanh toán thành công 492.000 đồng và ghi rõ hồ sơ hàng hoàn còn mở. Sang D2, nhận hoàn cuối mới tạo phí 20.000 đồng; số dư phải thu lại hoặc bù trừ là 20.000 đồng. Đây là chốt từng phần theo chính sách, không phải tất toán toàn bộ ở D1; không sửa ngược giao dịch D1. Nếu D1 chưa được phép trả sớm thì giữ hồ sơ chờ điều kiện, không tự áp dụng nhánh này.

## 4. Tách sổ theo dõi để không lẫn tiền, phí và hàng

### 4.1. Ba đối chiếu độc lập

**Đối chiếu hàng:** phần được phép giao = phần người nhận chấp nhận + phần không được chấp nhận tại lần giao, có xét những phần chưa xử lý. Sau đó, phần phải hoàn phải được nối tiếp qua các lần bàn giao đến điểm nhận hoàn. Hàng đang ở giữa luồng không biến mất khỏi trách nhiệm của bên đang giữ.

**Đối chiếu tiền trên tuyến:** tiền nhân viên đã thu hợp lệ, cộng hoặc trừ các điều chỉnh được duyệt, phải khớp với tiền đã bàn giao và tiền còn phải giải trình. Tiền thu không đồng nghĩa tiền đã nộp. Một phiếu nộp có thể gộp nhiều biên nhận; việc phân bổ phiếu nộp phải bảo toàn tổng và không ghi nhận cùng một khoản tiền hai lần.

**Đối chiếu với chủ hàng:** quyền hưởng của chủ hàng, trừ phí được phép khấu trừ và các khoản đã thanh toán, phải khớp với khoản còn phải trả hoặc phải thu lại. Phí và tiền tạm giữ cần có cột riêng, không dùng “phí khác” để làm bảng tự cân.

### 4.2. Khung tính số còn phải thanh toán

Dùng các đại lượng có cùng kỳ chốt và cùng đơn vị tiền:

```text
Quyền hưởng lũy kế của chủ hàng
  = Tiền thuộc chủ hàng đã được ghi nhận hợp lệ
  + Khoản ghi có được duyệt cho chủ hàng
  - Hoàn tiền đã thực hiện thay chủ hàng và được phép ghi nợ
  - Phí của chủ hàng được phép khấu trừ
  +/- Điều chỉnh có căn cứ khác

Số còn phải thanh toán tại kỳ này
  = Quyền hưởng lũy kế của chủ hàng
  - Tiền đã thanh toán cho chủ hàng
  - Khoản tạm giữ còn hiệu lực được phép áp dụng
```

“Tiền thuộc chủ hàng đã được ghi nhận hợp lệ” không bao gồm khoản thu thừa chưa xác định chủ sở hữu hoặc phí thuộc đơn vị vận chuyển. Nếu doanh nghiệp cam kết ứng trả khi có lệch tiền, khoản ứng hoặc ghi có bảo đảm phải thể hiện thành căn cứ riêng, không giả lập là tiền nhân viên đã nộp.

Công thức cho biết số dư nghĩa vụ; lệnh trả tiền còn phải qua điều kiện phê duyệt, nguồn tiền và kiểm tra rủi ro của doanh nghiệp. Kết quả âm là một khoản phải thu lại hoặc bù trừ kỳ sau theo thỏa thuận, không phải “COD âm” để yêu cầu người nhận thanh toán.

### 4.3. Đóng hồ sơ bằng số dư, không chỉ bằng trạng thái

Một hồ sơ đủ điều kiện chốt cuối cần trả lời được:

- Mỗi phần hàng đã có kết quả cuối hoặc ngoại lệ được duyệt chưa?
- Biên nhận thu, tiền nộp và chênh lệch trên tuyến đã được giải thích chưa?
- Có phí chờ xác nhận, khoản hoàn tiền, tranh chấp hoặc điều chỉnh chưa duyệt không?
- Số đã chuyển, số tạm giữ, số còn phải trả hoặc phải thu lại có khớp không?
- Ai xác nhận kỳ chốt và bằng chứng nào được dùng?

Có thể kết thúc xử lý hàng trước khi tất toán tiền; cũng có thể trả trước một phần tiền khi phần hàng hoàn còn đang di chuyển. Cần gọi rõ đây là **chốt tạm hoặc thanh toán từng phần**, không đánh dấu tất toán toàn bộ.

## 5. Xử lý các ngoại lệ làm sai tiền chốt

### 5.1. Đã chuyển COD trước khi phí hoàn đủ điều kiện

Nếu D1 chủ hàng đã nhận **492.000 đồng = 540.000 − 40.000 − 8.000**, còn D2 mới phát sinh phí hoàn 20.000 đồng, thì tại D2:

- Quyền hưởng lũy kế sau phí là 472.000 đồng.
- Đã trả 492.000 đồng.
- Số dư là **−20.000 đồng**: cần thu phí riêng hoặc bù trừ một kỳ khác nếu được thỏa thuận.

Không sửa giao dịch trả 492.000 đồng thành 472.000 đồng, và không ghi COD thực thu còn 520.000 đồng để làm khớp. Lịch sử tiền đã chuyển và tiền đã thu vẫn giữ nguyên; khoản phí mới là một bút ghi bổ sung có liên kết.

Một lựa chọn khác là giữ lại 20.000 đồng từ D1 nếu chính sách được chủ hàng chấp thuận. Khi đó D1 chuyển 472.000 đồng, ghi rõ **20.000 đồng tạm giữ**, chưa coi là phí đã thu. D2, phí hoàn 20.000 đồng được xác nhận và khoản tạm giữ được giải tỏa để thanh toán phí đó. Không vừa dùng khoản giữ lại vừa khấu trừ thêm 20.000 đồng ở kỳ sau. Nếu không phát sinh phí, khoản giữ phải được trả lại hoặc đưa vào kỳ thanh toán theo thời hạn đã thỏa thuận.

### 5.2. Biên nhận 540.000 đồng nhưng chỉ nộp 530.000 đồng

Đây là lệch tiền nộp **10.000 đồng**, chưa phải bằng chứng người nhận chỉ trả 530.000 đồng. Cần đối chiếu biên nhận, bảng kê tuyến, phiếu bàn giao quỹ hoặc giao dịch ngân hàng và người đã nhận tiền tại từng mốc.

Không được tự biến 10.000 đồng thành giảm giá cho người nhận hoặc phí của chủ hàng. Chỉ quy trách nhiệm sau khi xác minh: có thể nhân viên giao hàng nộp thiếu, người nhận tiền tại điểm bàn giao ghi sai, phân bổ phiếu nộp nhầm hoặc có bằng chứng giao dịch cần kiểm tra lại.

Khoản phải trả chủ hàng sau phí trong ví dụ vẫn là 472.000 đồng nếu căn cứ quyền hưởng không thay đổi. Cách thực hiện phụ thuộc chính sách đã duyệt:

- Nếu được phép giữ 10.000 đồng chờ xử lý, chuyển 462.000 đồng và vẫn theo dõi 10.000 đồng còn phải trả, kèm lý do và hạn xử lý.
- Nếu doanh nghiệp ứng trả phần lệch, chuyển đủ 472.000 đồng và theo dõi 10.000 đồng phải thu hoặc chờ xác minh ở luồng trách nhiệm tiền; không ghi thành tiền đã nộp.

Không lựa chọn hai cách cùng lúc. Nếu chưa có chính sách giữ hoặc ứng, chuyển hồ sơ sang ngoại lệ có người xử lý, thay vì tự giảm nghĩa vụ với chủ hàng.

### 5.3. Thu 550.000 đồng trong khi chỉ được thu 540.000 đồng

Khoản thừa 10.000 đồng phải được tách là tiền chờ xác minh hoặc nghĩa vụ hoàn lại, không tự trở thành doanh thu phí hoặc tiền hàng của chủ hàng. Xác định người đã nộp thừa, biên nhận, cách trả lại được phép và bằng chứng trả thành công. Không lấy khoản thu thừa của người nhận này để bù khoản thiếu của vận đơn khác chỉ vì cùng nhân viên giao hàng.

### 5.4. Thu ít hơn chỉ dẫn nhưng chưa có phê duyệt

Nếu chỉ thu 500.000 đồng cho `K-A` dù chỉ dẫn hợp lệ là 540.000 đồng, cần mở ngoại lệ 40.000 đồng. Có bằng chứng giao hàng không làm khoản thiếu tự trở thành hợp lệ. Cũng không được đổi kết quả hàng thành “không giao” để che khoản tiền thiếu.

Quyết định sau xác minh có thể là chủ hàng duyệt giảm, doanh nghiệp chịu trách nhiệm theo thỏa thuận hoặc tiếp tục thu khoản còn thiếu bằng luồng được phép. Mỗi cách tạo ra căn cứ và số dư khác nhau. BA phải chỉ ra người có thẩm quyền, chứng từ cần có và tác động đến kỳ chốt; không cho phép một thao tác sửa số COD tùy ý giải quyết tất cả trường hợp.

### 5.5. Hàng đã giao sau đó được trả lại

Giả sử sau khi đã chuyển 472.000 đồng cho chủ hàng, người nhận trả lại **một sản phẩm A** trong `K-A`. Theo ảnh chụp giá trị của ví dụ, giá trị ròng của sản phẩm đó là **270.000 đồng**. Đây là hồ sơ trả hàng mới, không phải phần `K-B` đã hoàn trước đó.

- Xác nhận hàng được phép trả, số lượng, tình trạng và số tiền được duyệt hoàn. Không dùng giá niêm yết 300.000 đồng thay cho giá trị ròng 270.000 đồng nếu chưa có thỏa thuận khác.
- Nếu **chủ hàng tự hoàn 270.000 đồng cho người nhận**, đơn vị vận chuyển không tiếp tục hoàn thêm và không tự khấu trừ thêm 270.000 đồng như thể đã trả thay. Có thể lưu tham chiếu để kết thúc phối hợp theo phạm vi cần thiết.
- Nếu **đơn vị vận chuyển được ủy quyền hoàn thay**, phải có phê duyệt người nhận tiền, nguồn tiền và phương thức. Chỉ ghi giảm nghĩa vụ với chủ hàng khi giao dịch hoàn tiền đã đạt điều kiện ghi nhận, không chỉ khi tạo yêu cầu.
- Khoản đã chuyển 472.000 đồng vẫn là giao dịch đã xảy ra. Khoản hoàn thay 270.000 đồng được ghi nợ riêng cho chủ hàng theo thỏa thuận hoặc yêu cầu cấp nguồn trước khi trả; không tự thu hồi một giao dịch ngân hàng đã hoàn tất.
- Phí chiều đi, phí thu hộ và phí cho chuyến nhận trả mới được xét riêng theo điều kiện dịch vụ. Không tự động hoàn toàn bộ phí cũ hoặc dùng lại phí hoàn `K-B` cho một luồng hàng khác.

Nếu lệnh hoàn tiền thất bại, trạng thái phải là chưa hoàn thành hoặc chờ xử lý lại. Không vừa giảm tiền chủ hàng vừa báo đã trả khách chỉ dựa trên một lệnh chưa thành công.

## 6. Nhật ký quét mã, bằng chứng giao hàng và bảng kê COD

### 6.1. Dữ liệu tối thiểu để đối soát một trường hợp

| Nhóm | Nội dung cần liên kết |
|---|---|
| Phần hàng | Mã đơn, vận đơn, kiện, dòng hàng, số lượng đã giao và hoàn, liên kết hồ sơ hoàn |
| Chỉ dẫn | Mã và phiên bản cho phép giao một phần, người duyệt, phạm vi, số tiền mới, thời điểm hiệu lực |
| Lần giao | Mã lần giao, kết quả từng phần, lý do từ chối, bằng chứng nhận hàng, người thực hiện |
| Thu hộ | Mã giao dịch hoặc biên nhận thu, số tiền, phương thức, người trả, phần hàng được áp dụng, khoản thuộc bên nào |
| Nộp tiền | Mã phiếu nộp hoặc giao dịch nhận tiền, người bàn giao và nhận, phân bổ cho biên nhận, số tiền được xác nhận |
| Hoàn hàng | Mã sự kiện quét, điểm quét, thời điểm sự kiện và tiếp nhận, người đang giữ, bằng chứng nơi nhận hoàn |
| Phí | Mã khoản phí, loại phí, đối tượng tính, bên trả, biểu phí, sự kiện nguồn, khoản điều chỉnh hoặc miễn giảm |
| Thanh toán | Mã kỳ đối soát, chi tiết phải trả, đã trả, tạm giữ, bù trừ, giao dịch chuyển tiền và trạng thái thực tế |

Bảng kê COD cần cho phép đi từ một dòng thanh toán về từng khoản thu, phí và bằng chứng. Chỉ có cột “COD ròng” sẽ không đủ để giải thích vì sao vận đơn ban đầu 900.000 đồng lại chỉ chuyển 472.000 đồng.

Không cần sao chép toàn bộ ảnh hoặc thông tin cá nhân vào mọi bảng xuất. Cần giữ tham chiếu bằng chứng ổn định và quyền truy cập đúng vai trò, để người đối soát kiểm tra được mà không phát tán dữ liệu người nhận không cần thiết.

### 6.2. Quét trùng không được tạo thêm tiền hoặc phí

Quét mã cho biết một sự kiện hàng hóa; nó không thay thế giao dịch thu tiền. Quét lại `K-A` không có nghĩa người nhận trả thêm 540.000 đồng. Quét lại `K-B` tại điểm nhận hoàn không tạo thêm phí hoàn 20.000 đồng.

Quy tắc chống trùng cần chỉ rõ khóa nghiệp vụ:

- Cùng mã sự kiện nguồn được gửi lại: ghi nhận một lần, lưu được dấu vết gửi lại nếu cần vận hành.
- Cùng một biên nhận thanh toán xuất hiện ở hai lần đồng bộ: không ghi thêm một khoản thu.
- Cùng khoản phí chiều đi của `VD-2609`: không được tạo lại vì đơn chuyển từ giao một phần sang hoàn hoàn tất.
- Hai lần thu tiền thật sự khác nhau: được ghi nhận riêng nếu có căn cứ phân biệt; không xóa nhầm chỉ vì cùng số tiền và gần thời gian.

Nếu hai bản ghi có mã khác nhau nhưng cùng tham chiếu biên nhận thực tế, đưa vào kiểm tra trùng theo căn cứ nghiệp vụ. Không dùng quy tắc “cùng tiền là trùng” vì người nhận có thể thanh toán nhiều đợt hợp lệ.

### 6.3. Cập nhật sai thứ tự và mất kết nối

Thiết bị giao hàng có thể lưu kết quả và biên nhận khi mất mạng, rồi đồng bộ sau. Một quét nhận hoàn từ kho có thể đến trung tâm trước kết quả giao một phần từ thiết bị trên tuyến. Cần tách **thời điểm sự kiện thực tế** và **thời điểm hệ thống nhận dữ liệu**.

Yêu cầu vận hành nên bao gồm:

1. Lưu sự kiện đến muộn cùng mã gốc, phần hàng và bằng chứng; không tự tạo một lần giao hay khoản thu mới.
2. Không dùng nguyên tắc “bản cập nhật đến sau thắng” để đưa `K-A` từ đã giao về đang giao hoặc xóa tiền đã thu.
3. Nếu thiếu mắt xích, hiển thị trạng thái chờ đối chiếu hoặc áp dụng quy tắc nguồn bằng chứng có thẩm quyền đã định nghĩa; không suy diễn đủ hàng, đủ tiền chỉ từ thứ tự nhận dữ liệu.
4. Dữ liệu ngoại tuyến chưa đồng bộ phải hiện rõ là chưa đủ để chốt tự động nếu chính sách yêu cầu xác minh tập trung.
5. Bản ghi tiền về sau giờ khóa sổ đi vào kỳ bổ sung hoặc điều chỉnh theo quy tắc kỳ chốt; không âm thầm thay đổi bảng đã duyệt và đã chuyển tiền.

Tính năng đồng bộ có giá trị khi giảm nhập lại và vẫn giữ được trách nhiệm hàng, tiền. Nó không được đánh đổi bằng việc ghi nhận hai lần, bỏ mất biên nhận hoặc đóng hồ sơ trước khi nhận đủ bằng chứng.

## 7. Quy trình đối soát có điểm dừng rõ ràng

Sơ đồ dưới đây mô tả các điểm kiểm soát khi lập bảng chốt; nhánh có khoản chưa đủ căn cứ chỉ được thanh toán từng phần nếu chính sách cho phép và tách được phạm vi.

```mermaid
flowchart TD
    A["Khóa phần giao, phần hoàn và chỉ dẫn thu"] --> B{"Đủ quyền và bằng chứng?"}
    B -- "Không" --> X["Ngoại lệ: tạm dừng nhánh tiền bị ảnh hưởng"]
    B -- "Có" --> C["Đối chiếu số phải thu, thực thu và thực nộp"]
    C --> D{"Khớp tiền hoặc có xử lý lệch được duyệt?"}
    D -- "Không" --> X
    D -- "Có" --> E["Xét phí theo mốc hoàn; tách khoản chưa đủ căn cứ"]
    E --> F["Lập bảng quyền hưởng, phí, đã trả và tạm giữ"]
    F --> G["Duyệt phiên bản kỳ chốt"]
    G --> H["Gửi lệnh thanh toán"]
    H --> I{"Giao dịch thành công?"}
    I -- "Có" --> J["Ghi số đã trả và kiểm tra số dư"]
    I -- "Không" --> K["Giữ nghĩa vụ, xử lý lại không trả trùng"]
    X --> L["Bổ sung bằng chứng hoặc quyết định có thẩm quyền"]
    L --> B
```

Một khoản đang chờ xác minh phải có người xử lý và hạn theo dõi; việc đi vào nhánh ngoại lệ không tự tạo quyền giữ tiền của chủ hàng. Chỉ sau khi nhận đủ căn cứ hoặc có quyết định được phép áp dụng mới tiếp tục nhánh tiền liên quan.

### Bước 1: Khóa phạm vi hàng và chỉ dẫn thu

Người phụ trách đối soát lấy danh sách phần hàng đã được nhận và phần phải hoàn; nối từng phần với chỉ dẫn có hiệu lực. Nếu thiếu quyền cho phép giao một phần hoặc giá trị phân bổ không khớp tổng, dừng nhánh tiền bị ảnh hưởng để làm rõ. Phần khác chỉ được tiếp tục nếu tách được độc lập theo chính sách.

### Bước 2: Đối chiếu thu tiền với bằng chứng giao

So số phải thu đã điều chỉnh với từng giao dịch thực thu. Giao đủ nhưng thiếu tiền, nhận ít nhưng thu đủ giá trị ban đầu, thu thừa và chưa có biên nhận là các ngoại lệ khác nhau. Không dùng một nhãn “lệch COD” mà không ghi số tiền và nguyên nhân cần kiểm tra.

### Bước 3: Đối chiếu tiền đang giữ và tiền đã nộp

Lập đường đi của tiền từ người thu đến người nhận bàn giao và quỹ hoặc tài khoản. Với phiếu nộp gộp, tổng phân bổ không được vượt số tiền của phiếu, và mỗi phần phân bổ chỉ được dùng một lần. Ghi riêng chênh lệch cùng người hoặc bộ phận đang chịu trách nhiệm xử lý, chưa mặc định đó là bên có lỗi cuối cùng.

### Bước 4: Xác nhận phí và khoản chưa đủ căn cứ

Đối chiếu từng khoản với sự kiện phát sinh và người trả. Phí ước tính, miễn giảm chờ duyệt, phí đang tranh chấp và phí chính thức phải tách biệt. Không lấy trạng thái vận đơn làm công thức phí duy nhất khi trong vận đơn có cả hàng giao và hàng hoàn.

### Bước 5: Lập và duyệt bảng tiền

Bảng cần thể hiện giá trị ban đầu, điều chỉnh do giao một phần, thực thu, phí theo loại, đã thanh toán, tạm giữ và số dư kỳ này. Người duyệt kiểm tra các khoản ngoại lệ và thẩm quyền điều chỉnh. Bảng đối soát được gắn phiên bản hoặc dấu chốt để biết phiên bản nào là căn cứ lập lệnh chuyển tiền.

### Bước 6: Xác nhận giao dịch và xử lý phần còn lại

“Đã gửi lệnh” chưa phải “chủ hàng đã được thanh toán”. Liên kết kết quả chuyển tiền thực tế với bảng đã duyệt. Nếu giao dịch thất bại hoặc chỉ thành công một phần, số dư phải trả vẫn còn tương ứng. Điều chỉnh đến muộn được mở thành dòng mới có liên kết kỳ gốc, không chỉnh xóa số đã trả trong lịch sử.

Phân công trách nhiệm nên tách người sửa chỉ dẫn hoặc đề nghị miễn giảm, người duyệt và người xác nhận thanh toán theo mô hình kiểm soát của doanh nghiệp. Bộ phận kho xác nhận hàng hoàn; bộ phận tiền xác nhận tiền nhận; không bộ phận nào tự xác nhận thay tất cả bằng một thao tác “hoàn tất”.

## 8. Tiêu chí nghiệm thu cho luồng giao một phần rồi hoàn

Các tiêu chí dưới đây gắn trực tiếp với dữ kiện `VD-2609`; chúng kiểm tra kết quả vận hành, không chỉ kiểm tra nút bấm hoặc tên trạng thái.

| Tình huống kiểm tra | Kết quả phải quan sát được |
|---|---|
| Nhận `K-A`, từ chối `K-B`, có chỉ dẫn hợp lệ | Phải thu 540.000 đồng; giữ lịch sử yêu cầu 900.000 đồng; không tạo giao dịch hoàn tiền 360.000 đồng |
| Có bằng chứng giao `K-A` nhưng chưa có thu tiền | Không tự ghi đã thu 540.000 đồng; tạo ngoại lệ theo chính sách giao hàng và thu tiền |
| `K-B` mới về kho trung gian | Hiển thị đang hoàn; chưa ghi phí hoàn theo điều kiện nhận hoàn cuối của ví dụ |
| Nơi nhận hoàn xác nhận đủ `K-B` | Ghi đúng một khoản phí hoàn 20.000 đồng gắn với `K-B` và bằng chứng nguồn |
| Gửi lại cùng quét nhận hoàn nhiều lần | Không tăng phí, không tăng số lượng hàng nhận hoàn |
| Gửi lại cùng biên nhận `TH-01` sau mất mạng | COD thực thu vẫn 540.000 đồng, không thành 1.080.000 đồng |
| Phiếu nộp gộp được phân bổ lại do thao tác lặp | Không ghi tăng tiền đã nộp hoặc giải trách nhiệm tiền hai lần |
| Sự kiện giao đến sau sự kiện nhận hoàn | Vẫn giữ kết quả theo từng phần hàng; không xóa COD của `K-A`, không coi toàn bộ vận đơn là chưa giao |
| Biên nhận 540.000 đồng, nộp 530.000 đồng | Tạo lệch 10.000 đồng ở luồng tiền; không đổi giá trị `K-A` hoặc tự thêm phí chủ hàng |
| Thu 550.000 đồng | Tách khoản thừa 10.000 đồng chờ xác minh; không tăng tiền hàng hoặc doanh thu phí |
| Thu 500.000 đồng khi chỉ dẫn là 540.000 đồng | Ghi ngoại lệ 40.000 đồng; không tự hợp thức hóa bằng giảm giá hoặc chuyển toàn bộ sang giao thất bại |
| D2 chốt sau khi nhận hoàn và nộp đủ | Phí tổng 68.000 đồng, phải chuyển 472.000 đồng, bảng có đủ căn cứ đối soát |
| D1 đã chuyển 492.000 đồng, D2 phát sinh phí hoàn | Theo dõi số phải thu hoặc bù trừ 20.000 đồng; không sửa số tiền đã chuyển trước |
| Đã giữ 20.000 đồng và D2 dùng để trả phí hoàn | Khoản giữ được giải tỏa đúng một lần; không trừ thêm phí ở kỳ sau |
| Một sản phẩm A đã giao được trả lại | Mở hồ sơ trả hàng mới; tham chiếu giá trị ròng 270.000 đồng và bên thực hiện hoàn tiền; giữ nguyên lịch sử thu 540.000 đồng |
| Chủ hàng đã tự trả người nhận 270.000 đồng | Không tạo thêm khoản hoàn thay và khấu trừ 270.000 đồng lần nữa |
| Lệnh chuyển chủ hàng hoặc hoàn người nhận thất bại | Chưa báo đã thanh toán; giữ số dư nghĩa vụ và cho xử lý lại có kiểm soát trùng |
| Điều chỉnh hợp lệ đến sau kỳ đã chốt | Có dòng điều chỉnh ở kỳ phù hợp, liên kết kỳ gốc, không âm thầm đổi bảng đã thanh toán |

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Đổi cả vận đơn sang đã hoàn rồi đặt COD bằng 0 | Gộp kết quả hàng với nghĩa vụ tiền, làm mất khoản đã thu cho phần giao thành công | Giữ kết quả từng phần hàng; Sai: hoàn `K-B` nên xóa 540.000 đồng → Đúng: giữ thu `K-A` và giảm yêu cầu chưa thu 360.000 đồng |
| Giao một trong hai kiện nên thu một nửa COD | Dùng số kiện thay cho giá trị dòng hàng, dễ thu sai khi giá trị không bằng nhau | Chốt ảnh phân bổ giá và chỉ dẫn có thẩm quyền; với mẫu phải thu 540.000 đồng, không phải 450.000 đồng |
| Lấy biên nhận làm bằng chứng đã nộp đủ | Nhầm người nhận đã trả với tiền đã về quỹ, che khuất người đang giữ khoản thiếu | Đối chiếu riêng biên nhận, phiếu nộp và phân bổ bảng kê; 540.000 đồng thu và 530.000 đồng nộp phải mở lệch 10.000 đồng |
| Mỗi quét nhận hoàn lại ghi thêm phí | Thiếu khóa nghiệp vụ cho khoản phí; gửi lại sau mất mạng bị coi là phát sinh mới | Khóa phí theo loại, phạm vi và sự kiện đủ điều kiện; cùng kiện hoàn đã xác nhận chỉ có một khoản 20.000 đồng trong mẫu |
| Dùng bản cập nhật đến sau để thay toàn bộ kết quả | Không tách thời điểm thực tế với lúc tiếp nhận; bản cũ đến muộn xóa mất giao hoặc tiền hợp lệ | Giữ mã sự kiện và thời điểm thực tế, đối chiếu theo kiện; dữ liệu thiếu đi vào chờ xác minh, không tự đặt COD về 0 |
| Ghi khoản giữ dự kiến thành phí rồi khấu trừ tiếp | Không có sổ giải tỏa tạm giữ, dẫn tới thu hai lần hoặc không trả khoản giữ hết hiệu lực | Ghi lý do, quyền giữ, hạn và số dư; khi phí được xác nhận thì dùng khoản giữ đúng một lần, không phát sinh thì giải tỏa theo thỏa thuận |
| Hàng đã nhận trả lại hoặc vừa tạo lệnh hoàn tiền là coi đã trả tiền | Trộn kết quả kho, phê duyệt và kết quả chuyển tiền; có thể giảm tiền chủ hàng khi khách chưa nhận hoặc hoàn hai lần | Mở hồ sơ trả hàng mới, xác định bên hoàn tiền; chỉ ghi hoàn thay khi có kết quả đạt điều kiện, liên kết các lần thử với một yêu cầu để chặn trả trùng |

## Bài thực hành

Các bài dưới đây độc lập, không cộng dồn số dư giữa các bài hoặc giữa các nhánh. Mọi khoản đều tính bằng đồng; chỉ dùng hàng thông thường trong phạm vi giao một phần đã được cho phép. Trừ điều kiện được nêu riêng, không có trả trước, thuế bổ sung, phí người nhận trả riêng, tạm giữ hay khoản đã chuyển chủ hàng.

1. **Lập bảng chốt cơ bản.** Vận đơn `VD-TH01` có kiện `K11` trị giá ròng 420.000 và kiện `K12` trị giá ròng 180.000. Chỉ dẫn được chủ hàng duyệt cho nhận nguyên `K11`, hoàn nguyên `K12`; biên nhận thu và phiếu nộp đã xác nhận đều 420.000. Điểm nhận hoàn cuối đã xác nhận đủ `K12`. Phí chiều đi 30.000/vận đơn, thu hộ 6.000/vận đơn có thu hợp lệ, hoàn 12.000/kiện nhận hoàn cuối; tất cả đã đủ điều kiện, chủ hàng trả và được khấu trừ. **Đầu ra:** bảng gồm yêu cầu ban đầu, giảm yêu cầu thu, phải thu mới, thực thu, thực nộp, từng phí và số phải chuyển; một phương trình bảo toàn tiền và kết luận có hay không hoàn tiền 180.000.

2. **Đọc nhật ký gửi lại và đến sai thứ tự.** `VD-TH02` gồm `K21` giá ròng 360.000 và `K22` giá ròng 240.000. Chỉ dẫn hợp lệ có sẵn tại trung tâm trước lần giao: nhận `K21`, hoàn `K22`, thu 360.000. Nhật ký như sau:

   | Bản tin | Sự kiện thực tế | Thời điểm thực tế | Trung tâm nhận |
   |---|---|---|---|
   | `HH22` | Điểm nhận hoàn cuối nhận đủ `K22` | D2 08:00 | D2 08:05 |
   | Gửi lại `HH22` | Cùng sự kiện, không có kiện bổ sung | D2 08:00 | D2 08:06 |
   | `GH21` và `TH21` | Giao đủ `K21`, thu 360.000, lưu bằng chứng ngoại tuyến | D1 15:00 | D2 10:00 |
   | Gửi lại `TH21` | Cùng biên nhận, không có lần thu mới | D1 15:00 | D2 10:01 |
   | `PN21` | Quỹ xác nhận nộp đủ 360.000, phân bổ cho `TH21` | D1 18:00 | D2 11:00 |

   Phí chiều đi là 24.000/vận đơn đã đủ điều kiện, phí thu hộ 6.000/vận đơn khi có thu hợp lệ, phí hoàn 15.000/kiện khi nhận hoàn cuối. Chủ hàng trả, được khấu trừ, mỗi khoản chỉ ghi một lần. Chính sách chưa cho chốt tự động khi thiếu bằng chứng thu và nộp tại trung tâm. **Đầu ra:** mô tả trạng thái được phép kết luận lúc D2 08:06 và D2 11:00; liệt kê khóa chống trùng theo sự kiện, biên nhận và khoản phí; tính thực thu, thực nộp, tổng phí, số chuyển khi đủ dữ liệu.

3. **Tách hai loại lệch tiền.** Với `VD-TH03`, yêu cầu ban đầu 1.000.000; chỉ dẫn hợp lệ cho giao phần 720.000 và hoàn phần 280.000 chưa thu. Hàng đã giao và đã nhận hoàn đủ. Phí chiều đi 30.000, thu hộ 5.000, hoàn 15.000 đều hợp lệ, do chủ hàng trả và được khấu trừ. Xử lý **riêng từng nhánh**: (A) Biên nhận 720.000 nhưng phiếu nộp xác nhận 710.000; đã có phê duyệt tạm giữ 10.000 từ tiền chủ hàng, có người xử lý và hạn giải tỏa. (B) Biên nhận và tiền nộp đều 730.000; xác minh 10.000 là khoản người nhận nộp thừa, chưa hoàn lại và không có thỏa thuận chuyển khoản này cho chủ hàng. **Đầu ra:** cho mỗi nhánh, lập quyền hưởng sau phí, số có thể chuyển chủ hàng hiện tại, khoản còn theo dõi và phương trình giải thích tiền thực nộp. Viết một tiêu chí Given–When–Then cho mỗi nhánh để ngăn sửa sai COD hoặc thu phí không có căn cứ.

4. **Thiết kế điều chỉnh qua nhiều kỳ và thử lại hoàn tiền.** `VD-TH04` có COD ban đầu 900.000; nhận phần 600.000 và hoàn kiện `K42` trị giá 300.000 chưa thu theo chỉ dẫn hợp lệ. Đã thu, nộp đủ 600.000. D1 đủ điều kiện ghi phí chiều đi 30.000 và thu hộ 5.000; đã chuyển thành công 565.000 cho chủ hàng, không giữ lại. D2 nhận hoàn cuối `K42`, phát sinh phí hoàn 15.000. D3 một sản phẩm thuộc phần đã giao được trả lại theo hồ sơ mới, giá trị ròng được duyệt hoàn 200.000. Chủ hàng chưa tự hoàn; đơn vị vận chuyển được ủy quyền hoàn thay, được phép ứng nguồn và ghi nợ chủ hàng khi hoàn tiền thành công. Ngoài ba khoản phí đã nêu, không có phí mới hoặc hoàn phí cũ. Lần thử `RF04-a` thất bại; lần thử `RF04-b` của cùng yêu cầu `HT04` thành công. Sau đó có bản tin gửi lại kết quả thành công của `RF04-b`. **Đầu ra:** tính quyền hưởng lũy kế, số đã chuyển và số dư với chủ hàng ở D1, D2, sau lần thử thất bại và sau thành công; lập ít nhất bốn quy tắc/tiêu chí nghiệm thu cho phí đến muộn, không ghi nợ khi hoàn thất bại, không trả trùng và giữ lịch sử. Không lập lệnh thanh toán thật.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** Yêu cầu ban đầu 600.000; giảm yêu cầu 180.000; phải thu mới = thực thu = thực nộp = 420.000. Phí lần lượt 30.000, 6.000, 12.000, tổng 48.000; phải chuyển 372.000. Kiểm tra: **420.000 = 372.000 + 48.000**. Không hoàn tiền 180.000 vì phần `K12` chưa từng được thu; đây là giảm yêu cầu thu có thẩm quyền, không phải khoản chi hoàn.

2. **Bài 2:** Lúc D2 08:06 chỉ khẳng định nhận hoàn đủ `K22` một lần và có căn cứ cho một phí hoàn 15.000; chưa có bằng chứng tập trung để xác nhận thu, nộp hoặc chốt tự động. Không kết luận cả vận đơn không giao và không đặt COD về 0. Lúc D2 11:00 đối chiếu được giao `K21`, thu 360.000, nộp 360.000 và hoàn `K22`. Khóa sự kiện dùng mã nguồn `HH22`/`GH21`; khóa thu dùng biên nhận `TH21`; khóa phân bổ nộp liên kết `PN21` với `TH21`; khóa phí nhận diện loại phí, vận đơn hoặc kiện tính phí và lần phát sinh hợp lệ. Bản gửi lại không tạo kết quả mới. Tổng phí **24.000 + 6.000 + 15.000 = 45.000**, chuyển **315.000**; **360.000 = 315.000 + 45.000**. D1/D2 là thời gian thực tế của bằng chứng, không bị thay bằng thứ tự bản tin đến.

3. **Bài 3:** Cả hai nhánh có quyền hưởng sau phí **720.000 − 50.000 = 670.000**.
   - **A:** Chuyển hiện tại 660.000, còn phải trả chủ hàng 10.000 dưới khoản giữ được duyệt; đồng thời theo dõi lệch thu–nộp 10.000, chưa kết luận người có lỗi. Tiền đã vào quỹ **710.000 = 660.000 dự kiến chuyển + 50.000 phí**; quyền hưởng **670.000 = 660.000 dự kiến chuyển + 10.000 còn giữ**. Hai khoản 10.000 ở hai sổ có quan hệ nhưng không phải một khoản phí. *Given* biên nhận 720.000 và nộp 710.000, *When* chốt theo phê duyệt giữ 10.000, *Then* vẫn giữ thực thu 720.000, nộp 710.000, chuyển 660.000 và còn nghĩa vụ 10.000 với chủ hàng, không tự giảm giá hàng.
   - **B:** Chuyển chủ hàng 670.000; theo dõi nghĩa vụ hoàn người nhận 10.000, không tăng quyền hưởng hoặc doanh thu phí. **730.000 = 670.000 dự kiến chuyển + 50.000 phí + 10.000 chờ hoàn người nhận**. *Given* chỉ dẫn 720.000 nhưng thu/nộp 730.000 đã xác minh thừa, *When* lập bảng, *Then* tách 10.000 vào khoản phải hoàn, không dùng làm phí hoặc bù nhánh A. Đây là hai ca độc lập. Các phương trình ở bài 3 là phân bổ tiền dự kiến; chỉ tăng số đã trả sau khi khoản chuyển chủ hàng thành công.

4. **Bài 4:** Bảng số dư sau đây không cộng phí hoặc tiền hoàn thất bại:

   | Mốc | Quyền hưởng lũy kế | Đã chuyển chủ hàng | Số dư với chủ hàng |
   |---|---:|---:|---:|
   | D1 sau trả tiền | 600.000 − 35.000 = 565.000 | 565.000 | 0 |
   | D2 sau phí hoàn | 600.000 − 50.000 = 550.000 | 565.000 | −15.000 |
   | D3 sau `RF04-a` thất bại | 550.000 | 565.000 | −15.000 |
   | D3 sau `RF04-b` thành công | 550.000 − 200.000 = 350.000 | 565.000 | −215.000 |

   Số âm là khoản phải thu/bù trừ của chủ hàng theo thỏa thuận; thực thu và thực nộp vẫn là 600.000, không phải COD âm. Nguồn ứng 200.000 cần chứng từ riêng, không sửa quỹ nộp gốc. Bốn tiêu chí mẫu:
   - *Given* D1 đã chuyển 565.000, *When* có bằng chứng nhận hoàn D2, *Then* thêm phí 15.000 liên kết kiện `K42` và kỳ gốc, không sửa giao dịch D1.
   - *Given* yêu cầu `HT04` được duyệt, *When* `RF04-a` thất bại, *Then* còn chờ hoàn 200.000, chưa ghi hoàn thành và chưa ghi nợ chủ hàng 200.000.
   - *Given* lần thử `RF04-b` đã thành công, *When* bản kết quả được gửi lại, *Then* số hoàn thay ghi nhận vẫn 200.000 và số dư vẫn −215.000; không tạo một giao dịch trả khác.
   - *Given* hàng đã giao sau đó được nhận trả, *When* mở `HT04`, *Then* giữ lịch sử thu 600.000, hồ sơ nhận trả liên kết phần hàng gốc, người duyệt và kết quả tiền thực tế; chỉ kết thúc nghĩa vụ hoàn khi đủ bằng chứng thành công.

</details>

## Câu hỏi tự kiểm tra

Với câu 1–4, dùng dữ kiện mẫu `VD-2609`: thực thu và thực nộp 540.000, phí chiều đi 40.000, phí thu hộ 8.000, phí hoàn đủ điều kiện 20.000, không có khoản khác.

1. Nếu chưa chuyển khoản nào cho chủ hàng và không tạm giữ, số phải chuyển cuối cùng là bao nhiêu? Vì sao không lấy 900.000 làm cơ sở chuyển?
2. Nếu D1 đã trả 492.000, D2 mới đủ điều kiện ghi phí hoàn, có được sửa giao dịch D1 thành 472.000 không? Số dư cần xử lý là gì?
3. Nếu nhân viên gửi lại cùng biên nhận sau khi có mạng, những số liệu nào không được tăng và cần phân biệt điều gì với một lần thu mới?
4. Nếu nhận quét hoàn `K-B` trước dữ liệu giao `K-A`, có được đặt COD toàn vận đơn về 0 không? Bằng chứng nào cần đối chiếu tiếp?
5. Vì sao tỷ lệ số kiện giao thành công không đủ để tính tiền thu hộ của phần được nhận?
6. Hàng đã giao được trả lại và lệnh hoàn tiền đã được tạo nhưng thất bại. Vì sao chưa được coi là đã hoàn tiền hoặc tự xóa lịch sử giao, thu?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **472.000 đồng**, bằng 540.000 thực thu hợp lệ trừ 68.000 phí. Yêu cầu 900.000 đã được thay bằng chỉ dẫn 540.000 cho phần được nhận; 360.000 chưa thu không phải tiền đang giữ để trả chủ hàng.
2. **Không sửa lịch sử.** Quyền hưởng sau phí là 472.000, đã trả 492.000 nên còn **−20.000 đồng**, xử lý thu phí riêng hoặc bù trừ kỳ sau theo thỏa thuận. Đó là nghĩa vụ bổ sung, không làm thay đổi số tiền đã chuyển thật.
3. Không tăng COD thực thu, tiền đã nộp hay phí thu hộ do chính bản tin lặp; một biên nhận cũng không tự chứng minh có tiền nộp mới. Dùng mã và tham chiếu nghiệp vụ để phân biệt gửi lại với lần thu thật sự khác, không chỉ so số tiền giống nhau.
4. **Không.** Quét hoàn chỉ chứng minh tình trạng `K-B` ở điểm liên quan, không phủ định giao và thu tiền cho `K-A`. Cần đối chiếu chỉ dẫn, kết quả theo kiện, bằng chứng giao, biên nhận và tiền nộp, giữ chờ xác minh phần còn thiếu thay vì suy diễn.
5. Giá mỗi kiện, giảm giá, trả trước hoặc phí được phân bổ có thể khác nhau. Mẫu có hai kiện nhưng giá ròng 540.000 và 360.000; tỷ lệ 1/2 không cho ra số tiền đúng của kiện được nhận.
6. Nhận lại hàng, duyệt hoàn và trả tiền thành công là ba sự kiện khác nhau. Lệnh thất bại vẫn để lại nghĩa vụ cần xử lý lại; giữ cả lịch sử giao/thu và hồ sơ trả mới để tránh ghi nợ chủ hàng sai hoặc trả tiền người nhận hai lần.

</details>

## Checklist nghiệm thu

- [ ] Mỗi phần giao/hoàn liên kết đúng đơn hàng, vận đơn, kiện hoặc dòng hàng, lần giao và hồ sơ hoàn; tổng số lượng không mất hoặc bị nhân đôi.
- [ ] Chỉ dẫn giao một phần có người duyệt, phạm vi, số phải thu và phiên bản hiệu lực; không dùng ghi chú tự do để hợp thức hóa thu thiếu.
- [ ] Giá trị ròng, giảm giá, trả trước và phần dư làm tròn được phân bổ khớp tổng; không tính COD chỉ theo số kiện.
- [ ] Bằng chứng giao, biên nhận thu, phiếu nộp và phân bổ bảng kê được đối chiếu riêng; mọi lệch có số tiền, người xử lý và hạn theo dõi.
- [ ] Mỗi phí có bên trả/bên hưởng, phạm vi, sự kiện nguồn và biểu phí được duyệt; không ghi phí nhận hoàn cuối chỉ bằng quét kho trung gian.
- [ ] Phí dự kiến, phí chính thức, tạm giữ và miễn giảm chờ duyệt có cột riêng; dùng khoản giữ trả phí chỉ một lần và có quy tắc giải tỏa.
- [ ] Thử gửi lại cùng sự kiện, biên nhận, phân bổ nộp và kết quả chuyển tiền không làm tăng hàng, thu, nộp, phí hoặc số đã thanh toán.
- [ ] Thử dữ liệu ngoại tuyến đến sai thứ tự không xóa giao/thu hợp lệ; thiếu bằng chứng thì chờ đối chiếu theo phạm vi, không tự kết luận đủ tiền.
- [ ] Bảng chốt ghi rõ quyền hưởng lũy kế, đã trả, tạm giữ, số dư và phiên bản; khoản đến sau kỳ đã chốt đi qua dòng điều chỉnh có liên kết.
- [ ] Thu thừa, nộp thiếu và thu thiếu theo chỉ dẫn có cách xử lý khác nhau; không tự lấy chênh lệch làm phí hoặc bù chéo không được phép.
- [ ] Hàng đã giao rồi trả có hồ sơ mới và xác định bên hoàn tiền; chuyển/hoàn thất bại chưa ghi hoàn thành, thử lại có kiểm soát trả trùng.
- [ ] Bộ kiểm thử có ca chốt tạm và chốt cuối, bảo toàn tiền trong từng phạm vi; bảng xuất chỉ chứa tham chiếu bằng chứng và dữ liệu người nhận cần thiết, đúng quyền truy cập.

## Tổng kết

Điểm cốt lõi của bài toán là giữ được mối nối **phần hàng → lần giao → bằng chứng → giao dịch tiền → khoản phí → kỳ thanh toán**. Khi mối nối này rõ ràng, giao một phần, chuyển hoàn, quét trùng hoặc đồng bộ muộn không còn là lý do để mất lịch sử hay chốt sai nghĩa vụ với chủ hàng.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu khái niệm và cách tách căn cứ nghiệp vụ. Biểu phí, lịch đối soát và trình tự riêng của từng nhà vận chuyển không thay thế các giả định đã nêu trong bài; khi áp dụng phải kiểm tra hợp đồng và phiên bản chính sách đang có hiệu lực.

1. [GHTK: Tăng tỉ lệ chốt đơn thành công với dịch vụ giao hàng 1 phần](https://ghtk.vn/blog/giao-hang-1-phan/)
   - Tra phần quy trình xác nhận hàng được nhận, điều chỉnh COD và đối soát hàng đã giao, hàng hoàn cùng số tiền thực thu.
2. [GHTK: Rút tiền thu hộ từ GHTK như thế nào?](https://ghtk.vn/hoi-dap/thanh-toan-va-doi-soat/rut-tien-thu-ho-tu-ghtk-nhu-the-nao/)
   - Tra quan hệ giữa tiền thu hộ, phí dịch vụ khấu trừ và kỳ chuyển tiền cho người gửi; không suy ra một lịch chuyển chung cho mọi doanh nghiệp.
3. [GHN: Cước phí vận chuyển của đơn hàng giao một phần được tính như thế nào?](https://ghn.vn/blogs/giao-1-phan-tra-1-phan/cuoc-phi-van-chuyen-cua-don-hang-giao-mot-phan-duoc-tinh-nhu-the-nao)
   - Tra cách tách phí giao với phụ phí cho phần hàng trả về trong dịch vụ giao một phần; mức phí trong bài vẫn là giả định riêng, không lấy biểu phí này áp ngược.
4. [GS1 EPCIS Standard, Release 2.0](https://ref.gs1.org/standards/epcis/2.0.0/)
   - Tra `eventTime`, `recordTime`, địa điểm và ngữ cảnh sự kiện để đặc tả bằng chứng quét đến muộn hoặc gửi lại; đây là chuẩn dữ liệu truy vết, không quy định công thức chốt COD hoặc biểu phí hoàn.
