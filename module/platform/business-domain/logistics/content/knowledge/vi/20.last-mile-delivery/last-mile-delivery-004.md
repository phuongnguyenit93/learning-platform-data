# Cho kiểm tra hàng trước khi nhận theo thỏa thuận của từng dịch vụ

> **Trọng tâm bài học:** Chuyển thỏa thuận cho kiểm tra hàng thành phạm vi thao tác, kết quả theo từng kiện và bằng chứng có thể đối soát ở điểm giao. **Nguyên tắc cốt lõi:** Kết quả kiểm tra, việc bàn giao hàng và việc thu tiền phải được ghi nhận riêng, liên kết đúng lần giao; không suy ra giao thành công hoặc thu đủ chỉ từ một lần mở kiện hay quét mã.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn, lần giao và phiên kiểm tra để gắn kết quả đúng đối tượng.
- Xác định điều kiện bắt đầu, giới hạn kiểm tra và quyền quyết định nhận theo phiên bản thỏa thuận dịch vụ.
- Thiết kế quy tắc chuyển trạng thái tách biệt kiểm tra, bàn giao và thu tiền, kể cả khi nhận một phần.
- Tính tiền phải thu, lệch thu và lệch nộp từ nghĩa vụ tiền gắn với phần hàng thực tế được nhận.
- Kiểm chứng nhật ký quét mã, bằng chứng giao hàng và bảng kê COD khi có quét trùng, cập nhật sai thứ tự hoặc mất kết nối.
- Xây dựng tiêu chí nghiệm thu việc đóng lại, bàn giao hàng từ chối và chuyển trách nhiệm về kho mà không suy diễn đã hoàn cho người gửi.

## 1. Bối cảnh và phạm vi nghiệp vụ

Trong giao hàng chặng cuối, người nhận có thể được xem hàng trước khi quyết định nhận nếu dịch vụ vận chuyển và thỏa thuận với bên gửi cho phép. Đây không phải quyền thao tác giống nhau cho mọi vận đơn. Có dịch vụ chỉ cho kiểm tra bên ngoài kiện, có dịch vụ cho mở bao bì vận chuyển và đối chiếu hàng, có dịch vụ cho thử trong một phạm vi xác định. Bài học này không khẳng định điều khoản của một hãng vận chuyển hay quy định pháp luật cụ thể; các chính sách, mã và số tiền dưới đây là dữ liệu minh họa để phân tích hệ thống logistics.

Bài toán của BA không chỉ là thêm nút **Cho kiểm tra hàng**. Cần chuyển thỏa thuận dịch vụ thành quy tắc vận hành để nhân viên giao hàng biết:

- Được mở lớp bao bì nào, xem những gì và dừng ở đâu.
- Ai có thể đồng ý kiểm tra hoặc xác nhận kết quả.
- Kiểm tra xong thì nhận toàn bộ, nhận một phần, từ chối hay chưa quyết định.
- Khi nào được ghi nhận giao thành công và khoản COD nào thực sự phải thu.
- Hàng đã mở nhưng bị từ chối được niêm phong, bàn giao và trả về thế nào.
- Bằng chứng nào chứng minh diễn biến khi ứng dụng mất kết nối hoặc sự kiện về hệ thống sai thứ tự.

**Nguyên tắc trung tâm:** kết quả kiểm tra hàng, kết quả bàn giao hàng và kết quả thu tiền là ba sự thật khác nhau. Hệ thống phải liên kết được chúng nhưng không được dùng một sự thật để tự suy ra hai sự thật còn lại.

Ví dụ: “Đã mở kiểm tra” không có nghĩa là “Đã nhận hàng”; “Đồng ý nhận” chưa có nghĩa là “Đã thu đủ COD”; “Đã thu COD” cũng không thay thế bằng chứng bàn giao.

## 2. Xác định đúng đối tượng đang được kiểm tra

| Đối tượng | Ý nghĩa trong quy trình | Điều cần tránh |
|---|---|---|
| Đơn hàng | Yêu cầu mua bán của người mua với bên bán; có thể gồm nhiều dòng hàng | Coi toàn bộ đơn đã giao khi mới nhận một kiện |
| Kiện hàng | Đơn vị vật lý được đóng gói, có mã kiện và được quét, kiểm đếm, bàn giao | Đồng nhất một mã kiện với một sản phẩm hoặc một dòng đơn |
| Vận đơn | Hồ sơ vận chuyển gắn với dịch vụ, bên gửi, điểm nhận, nghĩa vụ giao nhận và thu hộ; có thể quản lý một hoặc nhiều kiện theo mô hình doanh nghiệp | Mặc định một vận đơn luôn bằng một kiện |
| Lần giao | Một lần thực hiện giao tại điểm nhận, có người thực hiện, thời điểm, kết quả và bằng chứng riêng | Ghi đè lần giao cũ khi giao lại hoặc dùng cùng bằng chứng cho hai lần giao |
| Phiên kiểm tra | Hồ sơ của hoạt động kiểm tra trong một lần giao, trên một hoặc nhiều kiện được chỉ rõ | Gắn kết quả chung chung vào đơn mà không biết kiện nào được mở |
| Khoản phải thu | Nghĩa vụ thu tại lần giao, gồm phần thu hộ và phí do người nhận chịu theo thỏa thuận | Cộng số tiền khai báo của toàn đơn vào mọi lần giao |
| Bằng chứng giao hàng | Tài liệu hoặc xác nhận chứng minh người nào đã nhận những kiện nào và kết quả liên quan | Dùng ảnh kiện đã mở làm bằng chứng duy nhất rằng khách đã nhận |

Ví dụ một đơn `DH-410` gồm hai kiện `K-410-A`, `K-410-B`, cùng thuộc vận đơn `VD-410`. Lần giao `LG-410-01` có thể kết thúc với A được nhận, B bị từ chối sau kiểm tra. Trạng thái đơn là tổng hợp từ các phần đã giao và phần chưa hoàn tất, không phải một lựa chọn tùy ý của nhân viên giao hàng.

Một kiện chứa nhiều sản phẩm làm phát sinh vấn đề khác: “nhận một sản phẩm, trả một sản phẩm trong cùng kiện” là **tách nội dung kiện**, không đơn thuần là giao một phần các kiện của đơn. Năng lực này cần thỏa thuận, dữ liệu và quy trình riêng.

## 3. Chốt thỏa thuận trước khi đi giao

### 3.1. Thỏa thuận phải đủ cụ thể để thi hành

Không nên lưu một cờ `cho_xem_hang = true` rồi để từng nhân viên tự diễn giải. Một phiên bản chính sách có thể cần các thuộc tính sau:

| Nhóm thông tin | Nội dung phải làm rõ |
|---|---|
| Phạm vi áp dụng | Dịch vụ nào, bên gửi nào, loại hàng thông thường nào, vận đơn hoặc kiện nào được áp dụng |
| Mức kiểm tra | Quan sát bao bì; mở bao bì vận chuyển; đối chiếu mã, mẫu, số lượng; thử theo điều kiện đã duyệt |
| Điều cấm hoặc giới hạn | Không tháo bộ phận, không dùng sản phẩm, không bóc lớp niêm phong sản phẩm nếu nằm ngoài phạm vi dịch vụ |
| Điều kiện bắt đầu | Đúng điểm giao, xác minh người nhận theo dịch vụ, đồng ý mở, điều kiện an toàn và đủ khả năng ghi nhận bằng chứng |
| Cách xử lý bao bì | Ai mở, mở đến lớp nào, vật tư đóng lại, ghi nhận niêm phong cũ và mới |
| Kết quả được phép | Nhận tất cả; từ chối tất cả; nhận theo từng kiện; tách nội dung kiện nếu được cho phép riêng |
| Thời lượng | Khoảng kiểm tra được thỏa thuận, cách xử lý khi kéo dài; không tự biến hết thời lượng thành “khách từ chối” |
| COD và phí | Thành phần tiền gắn với kiện, cách phân bổ phí, điều kiện phát sinh phí, phạm vi được thay đổi |
| Bằng chứng | Các trường dữ liệu, ảnh, xác nhận hoặc chữ ký cần có; cách xử lý khi không lấy được một loại bằng chứng |
| Ngoại lệ | Ai được phê duyệt thay đổi, cách liên hệ điều phối, trạng thái chờ và quy tắc khi mất mạng |

Các mức dưới đây chỉ là tên dịch vụ nội bộ minh họa, không phải một chuẩn chung:

| Mã minh họa | Được làm | Không tự suy ra |
|---|---|---|
| `DV-NGOAI` | Kiểm tra ngoại quan kiện, mã và dấu hiệu bao bì | Không suy ra được mở bao bì vận chuyển |
| `DV-MO` | Mở bao bì vận chuyển để đối chiếu hàng trong phạm vi đã chốt | Không suy ra được sử dụng, thử hoặc bóc mọi lớp niêm phong sản phẩm |
| `DV-THEO-KIEN` | Kiểm tra và quyết định nhận theo từng kiện đã định danh | Không suy ra được lấy một món khỏi kiện còn lại rồi trả phần dư |

Một chính sách riêng có thể cho phép thử sản phẩm. Khi đó phải định nghĩa rõ phép thử, trách nhiệm với tình trạng hàng và bằng chứng trước/sau. BA không đưa quyền thử này vào tất cả dịch vụ chỉ vì chúng đều có nhãn “đồng kiểm”.

### 3.2. Phiên bản áp dụng là một phần của bằng chứng

Hồ sơ giao cần giữ mã và phiên bản thỏa thuận áp dụng, thời điểm hiệu lực, nguồn xác lập và các điều chỉnh đã được duyệt. Việc nhân viên mở ứng dụng sau khi chính sách mới được công bố không được âm thầm thay đổi điều kiện của vận đơn đang giao.

Doanh nghiệp phải chốt mốc khóa chính sách, chẳng hạn khi xác nhận dịch vụ hoặc khi bàn giao tuyến. Nếu cho phép sửa sau mốc đó, hệ thống cần lưu điều kiện cũ, điều kiện mới, người phê duyệt và phạm vi áp dụng; không sửa ngược lịch sử của phiên kiểm tra đã kết thúc.

Lời đề nghị tại cửa như “cứ mở đi, shop đồng ý rồi” chưa phải bằng chứng hệ thống có đủ thỏa thuận. Nhân viên tra cứu thông tin được xác thực hoặc chuyển điều phối xử lý theo quy trình. Không tự mở vượt phạm vi, tự thu thêm phí hoặc tự giảm COD để giải quyết tại chỗ.

## 4. Luồng vận hành tại điểm giao

```mermaid
flowchart TD
    A["Quét kiện và xác định lần giao"] --> B["Đối chiếu chính sách và tình trạng ban đầu"]
    B --> C{"Đủ điều kiện kiểm tra?"}
    C -->|Không| D["Ghi lý do chưa đủ điều kiện và chuyển điều phối"]
    C -->|Có| E["Xác nhận đồng ý và kiểm tra trong phạm vi được phép"]
    E --> F["Ghi kết luận quan sát riêng cho từng kiện"]
    F --> G{"Quyết định nhận theo chính sách?"}
    G -->|Nhận| H["Ghi bằng chứng bàn giao các kiện được nhận"]
    H --> I["Xác định nghĩa vụ và ghi tiền thực thu"]
    I --> J["Đối chiếu bằng chứng, tiền và điều kiện hoàn tất"]
    G -->|Từ chối| K["Kiểm đếm, đóng lại và ghi người đang giữ kiện"]
    K --> L["Bàn giao về điểm nhận tiếp có xác nhận"]
    G -->|Chưa quyết định| M["Ghi gián đoạn và giữ rõ trách nhiệm vật lý"]
```

Sơ đồ áp dụng theo từng kiện hoặc nhóm kiện được chính sách cho phép quyết định cùng nhau. Nếu nhận A và từ chối B, hai nhánh cùng tồn tại; nhánh tiền của A không làm B trở thành đã nhận, còn ghi nhận từ chối B không chứng minh kho đã tiếp nhận B.

### 4.1. Chuẩn bị phiên kiểm tra

1. **Quét đúng mã kiện.** Đối chiếu kiện thuộc vận đơn và lần giao hiện tại; kiểm tra không bị hủy hoặc đã hoàn tất ở lần khác.
2. **Hiển thị điều kiện dịch vụ.** Người giao phải thấy nội dung được phép kiểm tra, giới hạn và cách xử lý nhận một phần, không chỉ một biểu tượng.
3. **Xác minh người nhận theo dịch vụ.** Ghi nhận vai trò người nhận trực tiếp hoặc người được ủy quyền. Chỉ thu thông tin cần thiết; không mặc định chụp giấy tờ cá nhân.
4. **Ghi tình trạng ban đầu.** Mã kiện, dấu hiệu hư hỏng, tình trạng bao bì và niêm phong. Nếu kiện có dấu hiệu bất thường, tách sự cố đó khỏi lý do khách không thích sản phẩm.
5. **Giải thích phạm vi và nhận đồng ý kiểm tra.** Sự đồng ý này là đồng ý mở kiểm tra theo điều kiện, chưa phải chấp nhận hàng hay xác nhận COD.

Nếu phát hiện kiện không đúng người nhận hoặc không thuộc điểm giao, dừng trước khi mở. Nếu chính sách không rõ hoặc chưa đủ bằng chứng bắt buộc, ghi nhận “chưa đủ điều kiện kiểm tra” và chuyển xử lý, không ghi thành “khách từ chối hàng”.

### 4.2. Thực hiện kiểm tra có kiểm soát

Người giao thực hiện hoặc giám sát việc mở theo điều kiện đã thỏa thuận; các kiện và phần hàng vẫn nằm trong phạm vi kiểm soát bàn giao. Nội dung quan sát có thể gồm mã hàng, mẫu, số lượng hoặc tình trạng nhìn thấy được. Việc đối chiếu này không tự trở thành chứng nhận chất lượng hay bảo hành sản phẩm.

Với mỗi kiện, ghi nhận:

- Có mở hay không, mở đến lớp nào và ai tham gia.
- Nội dung đã đối chiếu được, nội dung không được phép hoặc không đủ điều kiện kiểm tra.
- Sai khác cụ thể nếu có: ví dụ sai mã sản phẩm, thiếu số lượng quan sát được, dấu hiệu hư hỏng.
- Bằng chứng liên quan và quyết định của người nhận sau kiểm tra.

Không dùng một ghi chú tự do “đã kiểm tra OK” cho toàn bộ một vận đơn nhiều kiện nếu thực tế chỉ mở một kiện. Cũng không biến lời đánh giá “không đúng kỳ vọng” thành kết luận “kho đóng sai” khi chưa có dữ liệu xác minh.

### 4.3. Chốt kết quả và xử lý vật lý

| Quyết định tại điểm giao | Xử lý hàng | Xử lý hồ sơ |
|---|---|---|
| Nhận toàn bộ phần được giao | Bàn giao đúng kiện, hoàn tất nghĩa vụ thu theo dịch vụ | Ghi bằng chứng nhận và tiền thực thu; kiểm tra điều kiện hoàn tất |
| Nhận một số kiện, từ chối các kiện khác | Tách rõ kiện đã bàn giao và kiện còn do đơn vị vận chuyển giữ | Kết quả riêng cho từng kiện, tổng hợp vận đơn là giao một phần |
| Từ chối sau kiểm tra | Không để hàng ở điểm nhận; kiểm đếm và đóng lại theo quy trình | Lý do từ chối, nội dung kiểm tra, niêm phong mới, trạng thái chờ xử lý hàng từ chối |
| Chưa quyết định hoặc kiểm tra bị gián đoạn | Giữ trách nhiệm vật lý rõ ràng, không tự để hàng lại | Ghi nguyên nhân chưa hoàn tất; chỉ tạo lịch giao tiếp nếu được duyệt |
| Phát hiện sai khác hoặc mất mát | Bảo toàn hàng và bằng chứng, chuyển điều phối xử lý | Mở hồ sơ sự cố liên kết; chưa quy kết trách nhiệm chỉ từ một mã lý do |

Hàng bị từ chối không tự động thành “đã hoàn về người gửi”. Từ điểm giao đến nhân viên giao hàng, điểm tập kết, kho hoàn rồi người gửi là những lần bàn giao khác nhau. Mỗi lần cần mã kiện, số lượng, tình trạng bao bì, người giao/nhận và thời điểm tiếp nhận.

Nếu đã mở, mã niêm phong mới phải liên kết được với kiện và bằng chứng trước khi mở. Không tái sử dụng trạng thái “nguyên niêm phong” cho kiện đã được mở hợp lệ.

## 5. Thiết kế trạng thái không trộn lẫn các chiều nghiệp vụ

### 5.1. Các chiều trạng thái song song

Một thiết kế minh họa có thể dùng các giá trị sau. Tên thực tế tùy hệ thống, nhưng ý nghĩa cần được giữ tách biệt:

| Chiều trạng thái | Giá trị minh họa | Ý nghĩa |
|---|---|---|
| Phiên kiểm tra | Chưa bắt đầu / Đang kiểm tra / Đã kết thúc / Bị gián đoạn | Hoạt động kiểm tra diễn ra tới đâu |
| Kết luận kiểm tra | Phù hợp trong phạm vi kiểm tra / Có sai khác / Không kết luận | Những gì đã quan sát được, không phải quyết định nhận |
| Kết quả lần giao theo kiện | Đã nhận / Từ chối / Chưa hoàn tất | Kết quả bàn giao tại lần giao đó |
| Thu tiền | Không phát sinh / Chưa thu / Thu đủ / Thu thiếu / Thu thừa / Chờ xác minh | Tình trạng thực hiện nghĩa vụ tiền, không phải trạng thái vật lý |

Có thể có “kết luận kiểm tra phù hợp nhưng người nhận từ chối”. Cũng có thể có “có sai khác nhưng người nhận đồng ý nhận” trong phạm vi quy trình cho phép. Hệ thống phải ghi được diễn biến, không ép người giao chọn sai lý do chỉ để qua bước tiếp theo.

### 5.2. Quy tắc chuyển trạng thái

- `BR-01`: Chỉ mở phiên kiểm tra khi kiện thuộc lần giao hiện tại, chưa có kết quả cuối xung đột và chính sách cho phép thao tác yêu cầu.
- `BR-02`: Một phiên không được coi là hoàn tất chỉ vì có sự kiện quét mã. Phải có kết quả kiểm tra hoặc lý do gián đoạn trên các kiện thuộc phiên.
- `BR-03`: Nếu người nhận không dùng quyền kiểm tra, lưu “không thực hiện theo lựa chọn của người nhận”, không tạo giả kết quả “đã kiểm tra phù hợp”. Việc giao tiếp tục theo điều kiện của dịch vụ.
- `BR-04`: Không chuyển kiện sang “đã nhận” chỉ từ sự kiện đóng phiên kiểm tra. Cần xác nhận bàn giao đáp ứng điều kiện bằng chứng của dịch vụ.
- `BR-05`: Giao thành công hoàn tất là kết quả đáp ứng cả điều kiện bàn giao và điều kiện tiền của dịch vụ. Nếu hàng đã thực tế bàn giao nhưng tiền thiếu, phải phản ánh hàng đã bàn giao và sự cố tiền, không đổi sự thật vật lý thành “chưa giao”.
- `BR-06`: Nhận một phần chỉ được thực hiện ở đơn vị mà chính sách cho phép. Không có quyền nhận một phần thì không hiển thị thao tác tự tách kiện hoặc tự giảm tiền.
- `BR-07`: Kiện bị từ chối vẫn do bên đang giữ thực tế chịu trách nhiệm cho tới khi có bàn giao tiếp theo; kết quả từ chối không xóa nghĩa vụ quản lý hàng.
- `BR-08`: Sửa kết quả cuối cần thao tác điều chỉnh có lý do, thẩm quyền và dấu vết; không xóa sự kiện ban đầu hoặc sửa trực tiếp số tiền đã thu.

Một vận đơn nhiều kiện có thể có kết quả “giao một phần”, nhưng trạng thái tổng hợp không thay thế chi tiết từng kiện. Tiêu chí “tất cả kiện đã giao”, “một số kiện đã giao” và “còn kiện chờ xử lý” phải được định nghĩa trước, gồm cả trường hợp kiện đã được chấp thuận hủy khỏi phạm vi giao.

## 6. Giao một phần và kiểm soát COD

### 6.1. Không đồng nhất ba kiểu nhận một phần

1. **Nhận một số kiện của đơn:** mỗi kiện đã có định danh, nội dung và nghĩa vụ thu được phân bổ. Đây là trường hợp dễ kiểm soát hơn.
2. **Nhận một phần nội dung trong một kiện:** phải biết phần lấy ra, phần còn lại, tiền tương ứng, cách đóng lại, mã theo dõi và trách nhiệm. Nếu hệ thống chỉ biết tổng giá trị kiện, không thể suy ra đúng COD bằng cách chia đều theo số món.
3. **Nhận hàng nhưng chưa thanh toán đủ:** đây là ngoại lệ tiền, không phải giao một phần hàng. Không giảm số lượng đã giao để làm sổ khớp.

Nếu cho tách nội dung kiện tại điểm giao, phải có quy trình được duyệt để định danh phần nhận và phần trả, cập nhật quan hệ với kiện gốc, xác nhận của các bên liên quan và đường bàn giao về kho. Nếu chưa có năng lực đó, giữ đơn vị quyết định ở cấp kiện. Việc hệ thống cho nhập một số tiền bất kỳ không chứng minh dịch vụ có quyền tách hàng.

### 6.2. Công thức phải phản ánh đúng thỏa thuận

Một cách diễn đạt nghiệp vụ:

> Tiền phải thu tại lần giao = thu hộ của phần hàng được chấp nhận + phí người nhận phải trả phát sinh ở lần này theo thỏa thuận − khoản đã thanh toán hoặc điều chỉnh hợp lệ được phân bổ cho đúng phần nghĩa vụ đó.

Mỗi thành phần cần có mã nghĩa vụ để không bị áp dụng hai lần. Không lấy “số tiền còn lại của đơn” làm số tiền phải thu mặc định nếu phần hàng còn lại đã bị từ chối hoặc chưa tới điểm giao.

### 6.3. Ví dụ có số liệu

Vận đơn `VD-410` của đơn `DH-410` dùng chính sách minh họa `CS-KIEN-v3`:

- Cho mở bao bì vận chuyển và đối chiếu; cho nhận theo từng kiện, không cho tách nội dung một kiện.
- `K-410-A`: thu hộ tiền hàng 300.000 đồng.
- `K-410-B`: thu hộ tiền hàng 200.000 đồng.
- Phí giao người nhận chịu: 20.000 đồng, thu một lần khi có kiện đầu tiên được nhận. Mã nghĩa vụ phí là `PHI-410`.
- Không có thanh toán trước, giảm giá tại cửa hoặc phí từ chối trong ví dụ này.

Tại `LG-410-01`, người nhận nhận A, từ chối B sau khi kiểm tra. Không có điều chỉnh từ bên gửi.

| Thành phần | Phải thu ở lần giao này | Kết quả |
|---|---:|---|
| Tiền hàng kiện A | 300.000 | Thu hộ cho phần đã nhận |
| Tiền hàng kiện B | 0 | Không thu cho kiện bị từ chối |
| Phí `PHI-410` | 20.000 | Phát sinh một lần theo điều kiện minh họa |
| **Tổng** | **320.000** | Đối chiếu với tiền thực nhận |

Nếu nhận đúng 320.000 đồng, sổ lần giao có 300.000 đồng thu hộ và 20.000 đồng phí, không gộp toàn bộ thành tiền hàng. Kiện B được đóng lại và đi theo luồng xử lý hàng từ chối. Chênh lệch 200.000 đồng so với tổng dự kiến ban đầu 520.000 đồng không phải thiếu tiền: nghĩa vụ thu tại lần giao đã thay đổi do kết quả nhận một phần hợp lệ.

Nếu thực nhận chỉ 300.000 đồng, chênh lệch thiếu so với nghĩa vụ của lần giao là 20.000 đồng. Không tự bỏ phí hoặc ghi “thu đủ” để đóng tuyến. Nếu thực nhận 330.000 đồng, phải ghi thừa 10.000 đồng và xử lý theo quy trình tiền; không tự chuyển thành phí mới.

Nếu sau đó có một lần giao mới đã được duyệt cho B, số tiền thu không được tự cộng lại `PHI-410` đã hoàn tất. Phải xét thỏa thuận còn áp dụng, khoản phí đã thu và có phát sinh nghĩa vụ mới hợp lệ hay không. Không tạo lần giao mới chỉ để hợp thức hóa một giao dịch thu trùng.

## 7. Dữ liệu và bằng chứng cần nối được với nhau

### 7.1. Bản ghi tối thiểu cho việc phân tích

| Hồ sơ | Trường quan trọng |
|---|---|
| Thỏa thuận áp dụng | Mã chính sách, phiên bản, phạm vi kiện/vận đơn, quyền kiểm tra, quyền nhận một phần, cách tính tiền, thời điểm khóa |
| Phiên kiểm tra | Mã phiên, mã lần giao, các mã kiện, người thao tác, vai trò người nhận, thời điểm bắt đầu/kết thúc, phạm vi đã kiểm tra |
| Kết quả theo kiện | Kết luận quan sát, quyết định nhận, lý do từ chối hoặc gián đoạn, tình trạng hàng/bao bì, tham chiếu bằng chứng |
| Nhật ký sự kiện | Mã sự kiện, loại, đối tượng, nguồn phát, thời điểm xảy ra, thời điểm hệ thống nhận, quan hệ với phiên và lần giao |
| Bằng chứng bàn giao | Kiện và số lượng được nhận, phương thức xác nhận, người xác nhận theo vai trò, thời điểm, tham chiếu ảnh/chữ ký nếu cần |
| Giao dịch tiền | Mã giao dịch, mã nghĩa vụ, tiền phải thu, thực thu, phương thức, trạng thái xác nhận, mã điều chỉnh hoặc hoàn tiền nếu có |
| Bàn giao hàng từ chối | Mã kiện, số lượng hoặc phần hàng theo mô hình được phép, tình trạng, niêm phong mới, người giữ trước/sau, điểm nhận tiếp |

Thời điểm xảy ra sự kiện và thời điểm máy chủ tiếp nhận là hai trường khác nhau. Dữ liệu từ thiết bị khi mất mạng có thể về muộn; dữ liệu đồng hồ thiết bị cũng có thể không đáng tin. BA cần quy định nguồn nào dùng để sắp xếp, nguồn nào chỉ là bằng chứng hỗ trợ và khi nào cần xác minh thủ công.

### 7.2. Bằng chứng phải phù hợp mục đích

- Ảnh bao bì trước mở hỗ trợ chứng minh tình trạng bên ngoài, không chứng minh bên trong đủ số lượng.
- Ảnh hàng sau mở hỗ trợ ghi nhận phần được quan sát, không tự chứng minh người nhận đã đồng ý nhận.
- Xác nhận nhận hàng phải liên kết đúng kiện hoặc phần hàng đã bàn giao và kết quả cuối, không chỉ một chữ ký không có ngữ cảnh.
- Biên nhận tiền hoặc giao dịch thanh toán phải đối chiếu đúng nghĩa vụ, không chỉ dựa vào ảnh thông báo chuyển khoản chưa được xác nhận.
- Hồ sơ đóng lại hàng từ chối cần thể hiện phần còn giữ và tình trạng mới, tránh dùng lại ảnh trước mở như thể chưa có thay đổi.

Chỉ ghi nhận dữ liệu cần cho vận hành, đối soát và giải quyết tranh chấp. Phân quyền xem bằng chứng theo vai trò, hạn chế lưu thông tin cá nhân không cần thiết và quy định thời hạn lưu theo chính sách đã được doanh nghiệp xác lập. Nhân viên không tự chia sẻ ảnh người nhận hoặc hàng hóa ra ngoài hồ sơ được phép.

## 8. Ngoại lệ: quét trùng, sai thứ tự và mất kết nối

### 8.1. Quét trùng không tạo thêm một hoạt động nghiệp vụ

Một lần quét mã để tra cứu không đồng nghĩa với bắt đầu phiên kiểm tra. Nếu thiết bị gửi lại cùng sự kiện do chưa nhận được phản hồi, máy chủ nhận diện mã sự kiện để không tạo thêm phiên, bằng chứng hoặc giao dịch tiền.

Hai bản tin khác mã nhưng cùng mô tả “đã nhận kiện” cũng cần kiểm tra trùng theo kiện, lần giao và hành động. Tuy nhiên, không được loại một lần quét thật ở lần giao tiếp theo chỉ vì trùng mã kiện. Cần phân biệt **gửi lại bản tin**, **quét lại để kiểm đếm** và **một hoạt động mới**.

### 8.2. Bản tin đến trước không có nghĩa nghiệp vụ xảy ra trước

Ví dụ, thiết bị ghi nhận các bước:

```text
E01: Bắt đầu phiên KT-410-01, kiện K-410-A, chính sách CS-KIEN-v3
E02: Kết thúc kiểm tra, người nhận chọn nhận K-410-A
E03: Xác nhận bàn giao K-410-A, tham chiếu KT-410-01
E04: Thu 320.000 đồng, gắn nghĩa vụ tiền hàng A và PHI-410
```

Do mất mạng, máy chủ nhận E03 trước E02, rồi nhận E04 hai lần. Hệ thống không được bỏ E03 và tự coi hàng chưa bàn giao, cũng không được cộng thành 640.000 đồng.

Cách xử lý cần được đặc tả: tiếp nhận bản tin gốc, đánh dấu chờ đủ quan hệ tiền đề, ghép về đúng phiên, kiểm tra bằng chứng và chống xử lý tiền lặp. Khi đủ dữ liệu hợp lệ, cập nhật trạng thái nghiệp vụ. Nếu E02 không về hoặc dữ liệu mâu thuẫn, đưa vào hàng đợi xác minh với người chịu trách nhiệm và thời hạn xử lý đã chốt. Không tự tạo một kết quả kiểm tra còn thiếu.

Nếu đã có xác nhận từ chối cùng kiện ở một nguồn khác, đây không còn là chuyện sắp xếp thời gian đơn thuần. Cần giữ cả hai bản ghi và khóa kết luận tự động cho đến khi xác minh; không lấy bản tin đến sau ghi đè bản tin đến trước.

### 8.3. Quy tắc mất mạng phải gắn với rủi ro vận hành

Doanh nghiệp cần quyết định rõ hoạt động nào được làm ngoại tuyến, không để nhân viên tự lựa chọn tại cửa:

- Được sử dụng chính sách đã tải trước khi còn hợp lệ và xác định đúng vận đơn hay không.
- Cách lưu bằng chứng trên thiết bị và giữ liên kết với kiện, phiên, lần giao.
- Có được ghi nhận tiền mặt ngoại tuyến không; loại thanh toán nào phải chờ xác nhận từ hệ thống.
- Điều kiện nào phải dừng mở kiện, dừng thu hoặc liên hệ điều phối.
- Cách hiển thị “đã lưu trên thiết bị, chờ đồng bộ” khác với “máy chủ đã xác nhận”.

Ví dụ một dịch vụ cho phép làm ngoại tuyến theo dữ liệu tuyến đã khóa thì lần kiểm tra có thể tiếp tục trong phạm vi đó. Nhưng nếu người nhận yêu cầu đổi sang nhận một phần mà bản chính sách cục bộ không cho phép, mất mạng không tạo thêm quyền thay đổi. Khi đồng bộ, hệ thống phải kiểm tra lại dữ liệu theo phiên bản đã được phép dùng, không thay bằng phiên bản mới nhất một cách âm thầm.

Nếu thiết bị hỏng hoặc không thể lưu bằng chứng bắt buộc, dùng quy trình dự phòng đã được duyệt. Không yêu cầu người giao ghi trạng thái giả để giải phóng màn hình.

## 9. Trách nhiệm và đối soát cuối tuyến

| Vai trò | Trách nhiệm chính |
|---|---|
| Bên gửi/chủ hàng | Xác lập phạm vi kiểm tra và cách xử lý nhận một phần trong dịch vụ; cung cấp thông tin và phân bổ giá trị cần thiết |
| Nhân viên giao hàng | Làm đúng chính sách hiện hành cho vận đơn; giữ hàng, ghi diễn biến, thu đúng nghĩa vụ và bàn giao hàng/tiền |
| Người nhận hoặc người được ủy quyền | Đồng ý hoặc không dùng quyền kiểm tra; quyết định nhận trong phạm vi cho phép; xác nhận kết quả thực tế |
| Điều phối/hỗ trợ | Xử lý trường hợp thiếu điều kiện, thay đổi được phép và mâu thuẫn dữ liệu; không yêu cầu ghi sai để hoàn tất chỉ tiêu |
| Điểm tập kết/kho hoàn | Nhận đúng kiện từ chối, kiểm đếm tình trạng và niêm phong, xác nhận thời điểm tiếp nhận trách nhiệm |
| Bộ phận đối soát | So tiền phải thu đã được xác định với tiền thực thu, tiền nộp và điều chỉnh; tách thu hộ với phí |

Cuối tuyến, cần nối ba tập dữ liệu:

1. **Nhật ký quét và kiểm tra:** kiện nào được mang đi, mở, nhận hoặc từ chối.
2. **Bằng chứng giao hàng và bàn giao lại:** kiện nào đã rời trách nhiệm người giao; kiện nào kho đã nhận về.
3. **Bảng kê COD:** nghĩa vụ thu nào phát sinh, số thực thu nào đã xác nhận, số tiền nào đã nộp hoặc còn chênh lệch.

Trong ví dụ `VD-410`, bảng kê đúng phải có A đã bàn giao, tiền hàng 300.000 đồng, phí 20.000 đồng; B vẫn được theo dõi ở luồng từ chối cho đến khi điểm nhận tiếp xác nhận. Nếu kho chưa nhận B, không kết luận “đã hoàn kho” chỉ vì người giao chọn từ chối trên ứng dụng. Nếu người giao nộp 310.000 đồng dù đã khai nhận 320.000 đồng, đó là chênh lệch nộp tiền 10.000 đồng, khác với chênh lệch thu tại điểm giao.

Các chênh lệch cần người phụ trách và bằng chứng xử lý riêng. Không bù số tiền thừa của một vận đơn sang thiếu của vận đơn khác để làm tổng tuyến bằng không khi chưa có nghiệp vụ điều chỉnh hợp lệ.

## 10. Tiêu chí nghiệm thu theo tình huống

Các tiêu chí dưới đây sử dụng chính sách và dữ liệu minh họa của bài; khi áp dụng thực tế cần thay bằng thỏa thuận của doanh nghiệp.

| Tình huống | Điều kiện và thao tác | Kết quả cần nghiệm thu |
|---|---|---|
| Không cho mở | Kiện dùng `DV-NGOAI`, người nhận yêu cầu mở bao bì vận chuyển | Không có thao tác mở hợp lệ; ghi yêu cầu ngoài phạm vi và hướng xử lý, không tự ghi khách từ chối |
| Bắt đầu kiểm tra | Đúng kiện, đúng lần giao, đủ điều kiện và người nhận đồng ý | Tạo một phiên gắn đúng phiên bản chính sách, lưu tình trạng trước mở |
| Không dùng quyền kiểm tra | Dịch vụ cho mở nhưng người nhận chọn nhận không kiểm tra | Ghi rõ không thực hiện kiểm tra; vẫn cần bằng chứng bàn giao và xử lý tiền theo dịch vụ |
| Chỉ kết thúc kiểm tra | Đã ghi kết quả quan sát nhưng chưa xác nhận nhận | Không tự chuyển thành giao thành công, không tự tạo giao dịch thu tiền |
| Nhận theo kiện | A được nhận, B bị từ chối theo `CS-KIEN-v3` | A và B có kết quả riêng; phải thu 320.000 đồng; B vẫn có người giữ và luồng bàn giao lại |
| Tách nội dung không được phép | Người nhận muốn lấy một món trong B và trả phần còn lại | Không cho tự tách hoặc nhập COD tùy ý; chuyển hướng xử lý đã được duyệt |
| Thu thiếu | Phải thu 320.000 đồng, thực thu 300.000 đồng | Ghi thiếu 20.000 đồng; không tự giảm phí, không đánh dấu thu đủ; giữ sự thật hàng đã bàn giao nếu đã xảy ra |
| Quét/gửi lại trùng | E04 thu 320.000 đồng được gửi lại cùng mã sự kiện | Chỉ một giao dịch hợp lệ; tổng thực thu không tăng; có thể tra được lần nhận bản tin lặp |
| Nhận bản tin sai thứ tự | E03 về trước E02 | E03 được giữ chờ kiểm tra quan hệ; không bịa E02, không bỏ dữ liệu gốc; đủ điều kiện mới chốt |
| Ngoại tuyến | Chính sách cục bộ không cho nhận một phần, người nhận yêu cầu tách | Không tự cấp quyền nhận một phần; trạng thái chờ đồng bộ hiển thị rõ, có hướng xử lý vận hành |
| Xung đột kết quả | Có bằng chứng nhận và từ chối cùng kiện trong một lần giao | Giữ cả bản ghi, ngăn ghi đè tự động, có hồ sơ xác minh và người phụ trách |
| Đóng lại kiện từ chối | B đã mở kiểm tra rồi từ chối | Có tình trạng sau mở, phần hàng còn giữ, niêm phong mới nếu quy trình yêu cầu, bàn giao lại có xác nhận |
| Nộp tiền thiếu | Thực thu xác nhận 320.000 đồng, nộp 310.000 đồng | Phát sinh lệch nộp 10.000 đồng, không sửa thực thu tại điểm giao thành 310.000 đồng |

Nghiệm thu cần xem đồng thời giao diện thao tác, lịch sử sự kiện, bằng chứng, trạng thái theo kiện và bảng kê tiền. Một màn hình hiển thị đúng nhưng sổ COD bị nhân đôi sau đồng bộ vẫn là lỗi nghiệp vụ.

## 11. Sản phẩm mẫu: hồ sơ nghiệm thu một lần giao có kiểm tra

### Bối cảnh và đầu vào

Tiếp tục dữ liệu minh họa `DH-410`, `VD-410`, `LG-410-01`, chính sách đã khóa `CS-KIEN-v3` ở mục 6.3: A có tiền hàng 300.000 đồng, B có tiền hàng 200.000 đồng; phí `PHI-410` là 20.000 đồng, phát sinh một lần khi có kiện đầu tiên được nhận. Không có khoản trả trước hoặc điều chỉnh. Dịch vụ cho mở bao bì vận chuyển, nhận theo từng kiện, không cho tách nội dung kiện.

Tại điểm giao, cả hai kiện đúng danh sách, người nhận đồng ý kiểm tra trong phạm vi cho phép. Phiên `KT-410-01` ghi A phù hợp với nội dung đối chiếu; B có mẫu quan sát không khớp. Người nhận nhận A, từ chối B. Người giao có xác nhận bàn giao A, thu tiền mặt 320.000 đồng, đóng lại B theo quy trình và bàn giao B cho kho cuối tuyến. Kho kiểm đếm, xác nhận tình trạng và tiếp nhận; người giao nộp đủ 320.000 đồng. Đây là kịch bản hoàn chỉnh của lần giao và bàn giao về kho, chưa phải hoàn tất trả B cho người gửi.

### Bộ kết quả đầu ra

| Hồ sơ | Kết quả đã chốt và liên kết bắt buộc |
|---|---|
| Phiên `KT-410-01` | Đã kết thúc; gắn `LG-410-01`, A, B, `CS-KIEN-v3`; có tình trạng trước mở, phạm vi đối chiếu và kết luận riêng mỗi kiện |
| Bàn giao A | A đã nhận; bằng chứng người nhận xác nhận đúng A và lần giao; không lấy kết luận kiểm tra thay cho xác nhận bàn giao |
| Hàng B tại cửa | B từ chối sau kiểm tra; ghi sai khác quan sát, tình trạng sau kiểm tra và tham chiếu niêm phong mới theo quy trình; người giao tiếp tục giữ B |
| Tiếp nhận B ở kho | Một bàn giao mới gắn B, người giao/nhận, thời điểm, số lượng kiểm đếm, tình trạng và xác nhận kho; trách nhiệm vật lý chuyển sang kho sau xác nhận |
| Tổng hợp lần giao | Giao một phần: A đã nhận, B từ chối và đã bàn giao về kho; chưa có bằng chứng người gửi nhận lại B |

Bảng kê tiền có thể nghiệm thu trực tiếp như sau. Đơn vị: đồng.

| Nghĩa vụ | Phải thu tại `LG-410-01` | Thực thu được phân bổ | Nộp được phân bổ | Lệch thu | Lệch nộp |
|---|---:|---:|---:|---:|---:|
| Tiền hàng A | 300.000 | 300.000 | 300.000 | 0 | 0 |
| Tiền hàng B bị từ chối | 0 | 0 | 0 | 0 | 0 |
| `PHI-410` | 20.000 | 20.000 | 20.000 | 0 | 0 |
| **Tổng** | **320.000** | **320.000** | **320.000** | **0** | **0** |

Ở đây, lệch thu = thực thu − phải thu; lệch nộp = tiền nộp được đối chiếu − thực thu phải nộp. Số âm biểu thị thiếu. Dòng B bằng 0 chỉ nói nghĩa vụ thu tại lần giao này, không xóa giá trị hàng B hay coi phần hàng đó đã thanh toán.

### Tiêu chí nghiệm thu Given–When–Then

| Mã | Given — Điều kiện | When — Sự kiện | Then — Kết quả cần kiểm chứng |
|---|---|---|---|
| AC-01 | Đúng A, B trong lần giao và chính sách đã khóa cho phép kiểm tra | Mở phiên theo đồng ý hợp lệ | Chỉ một phiên gắn đủ hai mã kiện và phiên bản; chưa tạo kết quả đã nhận hoặc giao dịch tiền |
| AC-02 | Đã có kết luận quan sát riêng, chưa có xác nhận nhận | Kết thúc kiểm tra | Phiên đã kết thúc, nhưng chưa tự chốt giao thành công; A chỉ thành đã nhận khi đủ bằng chứng bàn giao |
| AC-03 | Chính sách cho nhận từng kiện, người nhận nhận A và từ chối B | Xác lập nghĩa vụ lần giao | Phải thu 320.000 đồng, tách 300.000 tiền hàng và 20.000 phí; không coi 200.000 của B là thiếu thu |
| AC-04 | B đã được đóng lại và người giao đang giữ | Kho xác nhận tiếp nhận B cùng dữ liệu kiểm đếm | Ghi một bàn giao mới chuyển người giữ sang kho; không đổi thành đã hoàn cho người gửi |
| AC-05 | Giao dịch thu đã xác nhận 320.000 đồng | Thiết bị gửi lại cùng mã giao dịch/sự kiện | Chỉ một tác động tài chính, vẫn thu 320.000 đồng; lưu được dấu vết bản tin lặp |
| AC-06 | Nghĩa vụ 320.000 đồng nhưng thực thu 300.000 đồng trong nhánh ngoại lệ độc lập | Người giao xác nhận số thực thu | Ghi thiếu 20.000 đồng và hồ sơ xử lý; không tự giảm phí, không phủ nhận việc đã bàn giao A |

### Vì sao thiết kế như vậy?

1. **Quyết định ở cấp kiện:** A và B có định danh và tiền riêng nên quyết định nhận một phần kiểm chứng được. Không tách sản phẩm bên trong B vì dịch vụ không cấp quyền và chưa có hồ sơ phần nhận/phần trả.
2. **Tách quan sát khỏi chấp nhận:** B có sai khác quan sát là đầu vào xử lý sự cố, không phải kết luận ai gây lỗi. A kiểm tra phù hợp vẫn cần người nhận xác nhận bàn giao, tránh đóng phiên là tự giao thành công.
3. **Tiền theo mã nghĩa vụ:** Phí `PHI-410` được ghi một lần, khác tiền hàng. Giao lại B nếu được duyệt phải đọc nghĩa vụ còn lại thay vì cộng lại phí đã thu, nhờ đó tránh thu trùng.
4. **Trách nhiệm có điểm chuyển rõ:** Kết quả từ chối không chuyển hàng khỏi người giao. Xác nhận kho là bằng chứng chuyển trách nhiệm tiếp theo, còn hoàn cho người gửi cần bàn giao riêng.

Nhánh biên AC-06 thay thế số thực thu của kịch bản cơ sở, không cộng thêm vào 320.000 đồng đã thu. Nếu máy chủ nhận xác nhận bàn giao trước kết quả kiểm tra, giữ bản ghi chờ đủ quan hệ, kiểm tra phiên bản và bằng chứng rồi mới chốt; nếu xuất hiện kết quả từ chối xung đột thì chuyển xác minh, không chọn bản tin đến sau để ghi đè.

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Nguyên nhân hoặc hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Một cờ “cho xem hàng” được diễn giải là được thử mọi thứ | Thiếu phạm vi và phiên bản khiến người giao thực hiện vượt thỏa thuận | Sai: mọi vận đơn đều có nút thử. Đúng: hiển thị mức kiểm tra, đối tượng, giới hạn và phiên bản đã khóa; ngoài phạm vi thì dừng và chuyển xử lý |
| Đóng phiên kiểm tra là cập nhật đã giao, thu đủ | Trộn sự thật kiểm tra, bàn giao và tiền; dễ ghi nhận thành công dù khách từ chối | Tách ba chiều; chỉ xác nhận đã nhận khi có bằng chứng bàn giao và chỉ xác nhận thu đủ sau đối chiếu nghĩa vụ với tiền hợp lệ |
| A được nhận nhưng toàn đơn và cả B đều thành đã giao | Tổng hợp trực tiếp ở cấp đơn, mất chi tiết kiện và lần giao | Ghi kết quả A/B riêng; tính vận đơn giao một phần; chưa đánh dấu toàn đơn hoàn tất nếu B chưa có kết quả nghiệp vụ cuối được duyệt |
| Thu 320.000 đồng rồi vẫn báo thiếu 200.000 đồng của B | Dùng tổng COD dự kiến 520.000 làm mẫu số dù B bị từ chối hợp lệ | Tái xác lập nghĩa vụ theo phần nhận: A 300.000 + phí 20.000; B bằng 0 ở lần này; giữ lịch sử thay đổi nghĩa vụ |
| Gửi lại sự kiện thu tạo thêm một dòng tiền hoặc phí | Không phân biệt bản tin lặp với giao dịch mới, COD tăng ảo khi có mạng trở lại | Dùng mã sự kiện/giao dịch cùng liên kết nghĩa vụ để chống tác động lặp; kiểm thử tổng thu vẫn là 320.000 sau nhiều lần nhận cùng bản tin |
| Chọn bản tin đến sau là kết quả cuối hoặc tự tạo sự kiện kiểm tra còn thiếu | Nhầm thứ tự tiếp nhận với thứ tự nghiệp vụ; có thể ghi đè bằng chứng nhận/từ chối | Giữ thời điểm xảy ra và tiếp nhận; chờ quan hệ tiền đề; xung đột thì giữ cả hai và giao người xác minh, không tự bịa dữ liệu |
| Chọn “từ chối” là coi đã hoàn kho; lấy tiền nộp thay thực thu | Bỏ qua bàn giao vật lý và trộn hai mốc đối soát, che mất hàng/tiền còn do người giao giữ | Chỉ chuyển người giữ khi có xác nhận tiếp nhận; ghi thực thu 320.000 và nộp 310.000 thành lệch nộp thiếu 10.000, không sửa thực thu về 310.000 |

## Bài thực hành

Các bài dưới đây là tình huống độc lập, không cộng tiền, sự kiện hay nghĩa vụ giữa các bài. Các quy tắc dịch vụ đều là giả định đã được doanh nghiệp phê duyệt để luyện phân tích.

### Bài 1. Xác định phạm vi trước khi mở

**Đầu vào:** `VD-501` có một kiện `K-501`, áp dụng `DV-NGOAI` đã khóa cho lần giao `LG-501-01`; chỉ được quan sát ngoại quan và mã kiện. Đúng người nhận, bao bì không có dấu hiệu bất thường. Người nhận nói cửa hàng đồng ý cho mở nhưng hồ sơ không có điều chỉnh được xác thực; chưa có xác nhận bàn giao, chưa thu tiền.

**Yêu cầu đầu ra:** Ghi quyết định có được mở hay không, ba nhóm thông tin cần lưu và kết quả nào không được tự gán cho lần giao. Nêu bước tiếp theo nếu người nhận vẫn muốn mở.

### Bài 2. Tính tiền khi nhận từng kiện

**Đầu vào:** `VD-520` cho nhận từng kiện, không tách nội dung. X có tiền hàng 150.000 đồng, Y có tiền hàng 250.000 đồng. Phí `PHI-520` là 15.000 đồng, chỉ thu một lần ở lần đầu có kiện được nhận. Người nhận đã thanh toán trước 30.000 đồng được xác nhận và phân bổ riêng vào nghĩa vụ tiền hàng X; chưa thu phí. Tại `LG-520-01`, X được nhận, Y bị từ chối; thực thu tiền mặt 135.000 đồng và nộp đủ 135.000 đồng, không có điều chỉnh khác.

**Yêu cầu đầu ra:** Lập bảng tiền hàng X, Y, phí và tổng phải thu tại lần giao; tính lệch thu, lệch nộp theo quy ước của sản phẩm mẫu. Nêu số phí cũ được cộng lại nếu Y được duyệt giao ở lần sau và không có nghĩa vụ phí mới.

### Bài 3. Đồng bộ mất mạng và bản tin lặp

**Đầu vào:** Một kiện Z trong `LG-530-01` dùng chính sách cho kiểm tra ngoại tuyến đã tải hợp lệ. Thiết bị lưu `EV-1` bắt đầu phiên, `EV-2` kết thúc kiểm tra với quyết định nhận, `EV-3` bàn giao có xác nhận và `EV-4` thu tiền mặt 100.000 đồng cho nghĩa vụ duy nhất 100.000 đồng. Các bằng chứng đều liên kết đúng phiên. Máy chủ nhận theo thứ tự `EV-3`, `EV-4`, `EV-4`, `EV-1`, `EV-2`. Không có bản ghi mâu thuẫn.

**Yêu cầu đầu ra:** Nêu xử lý khi mới nhận `EV-3`, quy tắc với hai bản tin `EV-4` và trạng thái/tiền sau khi đủ cả bốn sự kiện. Phân biệt thông báo trên thiết bị khi mới lưu với trạng thái máy chủ đã xác nhận.

### Bài 4. Thiết kế xử lý xung đột hàng và tiền

**Đầu vào:** `LG-540-01` có một kiện Q, COD hợp lệ 180.000 đồng. Hệ thống nhận một bản ghi đã nhận kèm xác nhận bàn giao Q và một bản ghi từ chối Q trong cùng lần giao; chưa xác minh bản nào đúng. Có giao dịch tiền mặt 180.000 đồng đã ghi nhận duy nhất, người giao nộp 170.000 đồng. Kho chưa xác nhận tiếp nhận Q. Quy trình quy định điều phối xác minh hàng, đối soát xác minh tiền; mọi sửa kết quả cuối phải có phê duyệt và dấu vết.

**Yêu cầu đầu ra:** Viết ba tiêu chí Given–When–Then cho xung đột, trách nhiệm vật lý và lệch nộp. Nêu thông tin còn thiếu trước khi chốt người giữ Q; không giả định ai đang giữ chỉ từ một trạng thái mâu thuẫn.

### Bài 5. Tổng hợp hồ sơ cuối tuyến

**Đầu vào:** Dùng đúng `DH-410`, `VD-410`, `CS-KIEN-v3` và các giá trị ở mục 6.3. Trong `LG-410-01`:

- Người nhận kiểm tra cả hai kiện, nhận A, từ chối B vì mẫu quan sát được không khớp với thông tin đối chiếu.
- Ứng dụng mất kết nối sau khi mở phiên; ghi nhận bằng chứng kiểm tra và bàn giao A trên thiết bị. Trong bài này, chính sách đã tải hợp lệ cho phép kiểm tra và ghi nhận tiền mặt ngoại tuyến.
- Người giao thực thu tiền mặt 320.000 đồng. B được đóng lại, vẫn do người giao giữ.
- Máy chủ nhận sự kiện bàn giao A trước sự kiện kết thúc kiểm tra. Sự kiện thu tiền sau đó được gửi lại hai lần với cùng mã.
- Cuối tuyến, kho nhận B với xác nhận đầy đủ. Người giao nộp 310.000 đồng.

**Yêu cầu đầu ra:** (a) Lập trạng thái theo kiện, lần giao và nghĩa vụ tiền; (b) tính phải thu, thực thu, lệch thu, lệch nộp; (c) liệt kê bằng chứng chuyển trách nhiệm B về kho; (d) đặc tả cách xử lý sai thứ tự và bản tin lặp; (e) kết luận có đủ căn cứ quy lỗi đóng hàng hoặc xác nhận đã hoàn cho bên gửi hay chưa, kèm lý do.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–5</summary>

1. **Bài 1:** Chưa được mở vì `DV-NGOAI` không cấp quyền mở bao bì vận chuyển và lời nói chưa là điều chỉnh hợp lệ. Lưu mã kiện/lần giao và chính sách áp dụng; tình trạng ngoại quan đã quan sát; yêu cầu của người nhận cùng lý do chưa đủ điều kiện và hướng xử lý. Không tự gán “đã kiểm tra bên trong”, “khách từ chối”, “đã nhận” hoặc “thu đủ”. Tra cứu điều chỉnh được xác thực hoặc chuyển điều phối; chỉ tiếp tục theo phạm vi đã được duyệt, vì thiếu quyền không đồng nghĩa khách đã từ chối hàng.
2. **Bài 2:** X còn phải thu 150.000 − 30.000 = 120.000 đồng; Y phải thu 0 ở lần này; phí là 15.000 đồng; tổng tiền còn thu tại lần giao là 135.000 đồng. Thực thu 135.000 nên lệch thu bằng 0; nộp đủ 135.000 nên lệch nộp bằng 0. Khoản trả trước không phải tiền mặt người giao cần nộp lần này. Nếu giao lại Y không phát sinh phí mới, cộng lại phí cũ là 0 đồng vì `PHI-520` đã được thu đủ; không thu lại 15.000 đồng chỉ vì có lần giao mới.
3. **Bài 3:** Lưu nguyên `EV-3` ở trạng thái chờ kiểm tra đủ liên kết/tiền đề, không bỏ xác nhận bàn giao và không tự tạo `EV-2`. Hai bản tin cùng `EV-4` chỉ tạo một tác động thu 100.000 đồng. Khi đủ dữ liệu, kiểm tra chính sách và bằng chứng: phiên đã kết thúc, Z đã nhận, nghĩa vụ 100.000 được thu đủ, lệch thu 0. Trước đồng bộ, thiết bị hiển thị “đã lưu trên thiết bị, chờ đồng bộ”; chỉ sau xác nhận hợp lệ mới hiển thị máy chủ đã chốt. Phân biệt này tránh người dùng coi lưu cục bộ là đối soát xong.
4. **Bài 4:** Ba tiêu chí có thể viết như sau:
   - Given có hai kết quả nhận/từ chối xung đột cùng Q và lần giao, When xử lý tổng hợp, Then giữ cả hai bản ghi, không tự ghi đè theo thời điểm nhận, tạo hồ sơ điều phối xác minh trước khi chốt kết quả cuối.
   - Given kho chưa xác nhận Q và bằng chứng bàn giao đang xung đột, When tra cứu người giữ, Then hiển thị chưa xác minh được nơi giữ hiện tại, giữ trách nhiệm bàn giao chưa được giải trừ của bên giao theo hồ sơ và yêu cầu đối chiếu người nhận, người giao, bằng chứng cùng kiểm đếm thực tế; không tự chuyển sang kho. Cần xác minh hiệu lực xác nhận nhận hàng và nơi Q thực sự đang có mặt, vì thiếu xác nhận kho không tự chứng minh người giao vẫn có hàng.
   - Given thực thu ghi nhận 180.000 đồng và nộp 170.000 đồng, When đối soát tiền đã ghi nhận, Then ghi lệch nộp −10.000 đồng, giao bộ phận đối soát xử lý, không sửa thực thu về 170.000. Chưa chốt kết luận nghĩa vụ thu cuối cùng nếu phụ thuộc kết quả xác minh nhận/từ chối; mọi điều chỉnh hoặc hoàn tiền sau đó phải có căn cứ và dấu vết.
5. **Bài 5:** Kết quả gồm:
   - A được nhận và có bằng chứng bàn giao; B từ chối sau kiểm tra, sau đó có một sự kiện bàn giao B về kho. Lần giao là giao một phần. Kết quả kiểm tra, kết quả bàn giao và tiền được lưu riêng nhưng liên kết. Khi chưa đủ sự kiện tiền đề, máy chủ thể hiện chờ xác minh/đồng bộ, không ghi đè sự thật từ thiết bị bằng kết quả tự tạo.
   - Phải thu 320.000 đồng, thực thu 320.000 đồng, lệch thu 0. Nộp 310.000 đồng nên lệch nộp −10.000 đồng, tức thiếu nộp 10.000 đồng. Thu hộ tiền hàng là 300.000 đồng, phí là 20.000 đồng; 200.000 đồng của B không phải khoản thu thiếu.
   - Bàn giao B cần mã B, tình trạng và nội dung kiểm đếm theo phạm vi quy trình, liên kết niêm phong sau kiểm tra, người giao, người nhận kho, thời điểm và xác nhận bàn giao. Chọn trạng thái từ chối ở cửa chưa chứng minh kho đã nhận.
   - Giữ sự kiện bàn giao A chờ ghép đúng phiên và kiểm tra điều kiện. Khi kết thúc kiểm tra về, đối chiếu rồi mới chốt theo quy tắc. Các lần nhận bản tin thu tiền cùng mã chỉ có một tác động tài chính, không biến số thực thu thành 640.000 đồng hay tăng thêm theo số lần gửi.
   - Chưa đủ cơ sở quy kết bên gửi đóng sai chỉ từ lời từ chối hoặc quan sát chưa được xác minh theo quy trình sự cố. Kho nhận B cũng chưa đồng nghĩa bên gửi nhận lại, vì còn cần các bàn giao tiếp theo trong luồng hoàn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một phiên kiểm tra phải gắn với lần giao và danh sách kiện, không chỉ mã đơn hàng?
2. “Kiểm tra phù hợp”, “đồng ý nhận” và “thu đủ” khác nhau thế nào về bằng chứng?
3. Nếu người nhận không sử dụng quyền kiểm tra, có nên tạo kết luận “đã kiểm tra phù hợp” không? Vì sao?
4. Vì sao nhận một số kiện khác với nhận một số sản phẩm trong cùng kiện?
5. Khi nào quét lại cùng mã kiện là hoạt động mới, thay vì bản tin trùng cần bỏ tác động lặp?
6. Chính sách mới được công bố khi thiết bị đang ngoại tuyến có tự thay phiên bản đã khóa cho vận đơn không?
7. Vì sao ảnh kiện đã đóng lại không đủ để xác nhận hàng đã hoàn về người gửi?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–7</summary>

1. Một đơn có thể có nhiều kiện và nhiều lần giao với điều kiện, người tham gia, quyết định khác nhau. Liên kết đúng lần giao/kiện giúp không áp nhầm kết quả hoặc tái sử dụng bằng chứng của lần trước.
2. Kiểm tra phù hợp là kết luận quan sát trong phạm vi đã phép; đồng ý nhận cần xác nhận bàn giao đúng phần hàng; thu đủ cần nghĩa vụ tiền và thực thu đã xác nhận khớp nhau. Không loại bằng chứng nào trong ba loại tự thay thế hai loại còn lại.
3. Không. Ghi “không thực hiện theo lựa chọn người nhận” vì chưa có quan sát kiểm tra; vẫn thực hiện bàn giao và nghĩa vụ tiền theo dịch vụ. Tạo kết luận phù hợp sẽ làm sai lịch sử nếu có tranh chấp sau đó.
4. Nhận theo kiện dùng định danh, giá trị và đường quản lý đã có của từng kiện. Tách sản phẩm cần thêm quyền, phân bổ tiền, định danh phần nhận/phần trả và quy trình đóng lại; không thể tự chia tiền đều chỉ vì biết số món.
5. Một lần quét ở lần giao mới hoặc để kiểm đếm trong một bàn giao khác có ngữ cảnh nghiệp vụ mới. Bản tin gửi lại của chính sự kiện cũ không có ngữ cảnh mới; cần đối chiếu mã sự kiện, kiện, lần giao và loại thao tác thay vì loại tất cả theo mã kiện.
6. Không tự thay. Phiên bản đã khóa là căn cứ của hoạt động; thay đổi phải có điều kiện hiệu lực và phê duyệt theo quy trình. Nếu dữ liệu cục bộ không đủ điều kiện tiếp tục, chuyển xử lý thay vì coi mất mạng là quyền mở rộng kiểm tra.
7. Ảnh đóng lại chỉ hỗ trợ chứng minh tình trạng bao bì ở một thời điểm, không chứng minh ai đã nhận hoặc hàng đi hết luồng hoàn. Cần các xác nhận bàn giao liên tiếp tới người gửi để kết luận đã hoàn về người gửi.

</details>

## Checklist nghiệm thu

- [ ] Mỗi phiên kiểm tra truy ra được mã lần giao, toàn bộ kiện thuộc phiên và phiên bản chính sách đã khóa.
- [ ] Với chính sách chỉ cho ngoại quan, kiểm thử yêu cầu mở bị chặn đúng phạm vi mà không tự gán khách từ chối.
- [ ] Luồng không dùng quyền kiểm tra lưu đúng lý do, không tạo kết luận quan sát giả hoặc bỏ qua bằng chứng giao hàng.
- [ ] Kết thúc kiểm tra không tự sinh kết quả đã nhận, giao thành công hoặc thu đủ khi chưa đạt các điều kiện riêng.
- [ ] Nhận A, từ chối B cho kết quả từng kiện đúng; nhận từng kiện không mở quyền tự tách nội dung một kiện.
- [ ] Bảng kê phân biệt tiền hàng, phí, khoản trả trước và điều chỉnh; mỗi nghĩa vụ phí chỉ phát sinh/được thu theo đúng điều kiện đã chốt.
- [ ] Ca thu thiếu hoặc thừa giữ đúng số thực thu, sinh chênh lệch và đầu mối xử lý, không sửa sự thật hàng đã bàn giao.
- [ ] Gửi lại cùng sự kiện quét hoặc thu tiền nhiều lần không nhân đôi phiên, bằng chứng, nghĩa vụ hay giao dịch tiền.
- [ ] Sự kiện đến sai thứ tự được lưu và chờ kiểm tra quan hệ; xung đột nhận/từ chối không bị ghi đè tự động và có người xác minh.
- [ ] Ngoại tuyến chỉ dùng quyền đã được duyệt, lưu đủ liên kết bằng chứng và hiển thị rõ chờ đồng bộ khác máy chủ đã xác nhận.
- [ ] Kiện từ chối có tình trạng sau kiểm tra, nội dung còn giữ và xác nhận bàn giao tiếp theo trước khi đổi người giữ; kho nhận chưa đồng nghĩa người gửi nhận.
- [ ] Cuối tuyến đối chiếu được nhật ký quét, bằng chứng giao/bàn giao lại và bảng kê COD; tách lệch thu với lệch nộp, phân quyền và hạn chế dữ liệu cá nhân trong bằng chứng.

## 12. Điểm BA cần chốt trước khi triển khai

Trước khi thống nhất yêu cầu, phải trả lời được: **dịch vụ nào cho kiểm tra gì, trên đối tượng nào, ai được quyết định, bằng chứng nào đủ và tiền thay đổi ra sao**. Nếu chưa có phân bổ COD theo đơn vị được phép nhận, chưa có đường quản lý kiện đã mở hoặc chưa có quyền xử lý ngoại lệ, không nên che khoảng trống bằng một ô ghi chú tự do.

Một thiết kế tốt giúp người giao làm đúng ngay tại cửa, người kho nhận đúng hàng bị từ chối, người đối soát giải thích được từng đồng và người hỗ trợ dựng lại được lịch sử. Công nghệ chỉ có giá trị khi giữ nguyên được các sự thật vận hành đó, kể cả lúc quét trùng, mất mạng hoặc dữ liệu về không đúng thứ tự.

## Tài liệu tham khảo

Các nguồn dưới đây là nơi tra cứu chính thức, không phải căn cứ để coi mọi dịch vụ đều cho kiểm tra hoặc nhận một phần. Khi phân tích triển khai, cần lấy đúng văn bản/thỏa thuận của sản phẩm dịch vụ, bên gửi và thời điểm hiệu lực; các mã và số tiền trong bài vẫn chỉ là minh họa.

1. [GHN — Trang chính thức](https://ghn.vn/): Tra mục chính sách dịch vụ, điều kiện giao nhận và hướng dẫn kiểm tra/đồng kiểm áp dụng cho dịch vụ đang dùng; đối chiếu phạm vi mở, quyết định nhận và xử lý hàng từ chối.
2. [Giao Hàng Tiết Kiệm — Trang chính thức](https://ghtk.vn/): Tra điều kiện dịch vụ và hướng dẫn giao nhận/đối soát của sản phẩm được lựa chọn; dùng để chốt quyền kiểm tra, xử lý giao không toàn bộ và trách nhiệm hàng/tiền theo thỏa thuận cụ thể.
3. [Vietnam Post — Trang chính thức](https://vnpost.vn/): Tra điều kiện chấp nhận, phát bưu gửi và dịch vụ thu hộ tương ứng; đối chiếu phạm vi xác nhận bàn giao, thu tiền và xử lý bưu gửi không phát được, không suy ra quyền mở cho mọi bưu gửi.
4. [GS1 — EPCIS](https://www.gs1.org/standards/epcis): Tra mô hình sự kiện truy xuất về đối tượng, thời gian, địa điểm và ngữ cảnh nghiệp vụ để thiết kế liên kết nhật ký quét/bàn giao; tiêu chuẩn sự kiện không tự quy định quyền kiểm tra hàng của một hãng.
