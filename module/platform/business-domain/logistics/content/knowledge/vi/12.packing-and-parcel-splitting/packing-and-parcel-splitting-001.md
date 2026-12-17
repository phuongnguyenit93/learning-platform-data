# Đối chiếu hàng đã lấy với yêu cầu đóng gói của đơn

> **Trọng tâm bài học:** Chứng minh hàng thực tế tại bàn đóng gói khớp từng dòng, thuộc tính và số lượng của yêu cầu có hiệu lực, thay vì chỉ kiểm tổng số món hoặc tin vào trạng thái đã lấy hàng. **Nguyên tắc cốt lõi:** Chỉ lượng đã được chấp nhận cho đúng phạm vi mới được chuyển sang nội dung kiện; mọi lượng thiếu, thừa, sai hoặc lỗi vẫn phải có bằng chứng và người chịu trách nhiệm.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt lượng đã lấy, bàn thực nhận, đối chiếu đạt, gán vào kiện và giao thành công trong cùng một đơn.
2. Lập bảng đối chiếu từng dòng theo phiên bản yêu cầu, đơn vị và thuộc tính bắt buộc; tính riêng thiếu, thừa và hàng không đạt.
3. Kiểm chứng bảo toàn lượng tại bàn qua nhận bổ sung, trả hàng và chuyển hàng vào kiện mà không đếm đôi.
4. Thiết kế cổng trạng thái và bằng chứng đóng ngoại lệ cho quét trùng, cập nhật sai thứ tự, thay đổi yêu cầu và mất kết nối.
5. Viết tiêu chí nghiệm thu nối kết kết quả kiểm với nội dung kiện, quyền giao một phần và nghĩa vụ COD mà không đánh đồng các bằng chứng.

## 1. Điểm quyết định trước khi đóng thùng

Hàng đã được lấy khỏi vị trí lưu trữ chưa có nghĩa là hàng đã sẵn sàng để đóng gói. Một xe đẩy có đủ số lượng nhìn bằng mắt vẫn có thể chứa sai mã hàng, sai lô, hàng thuộc đơn khác hoặc hàng không đáp ứng yêu cầu riêng của khách. Nếu bàn đóng gói chỉ đếm tổng số món rồi niêm phong, sai lệch của khâu lấy hàng sẽ chuyển thành một kiện hàng có nhãn vận chuyển hợp lệ nhưng nội dung sai.

Đối chiếu tại bàn đóng gói là việc xác nhận **tập hàng thực tế đang được kiểm soát tại bàn phù hợp với yêu cầu có hiệu lực của đúng đơn hàng**, trước khi cho phép dùng số hàng đó để tạo nội dung kiện. Kết quả cần trả lời được bốn câu hỏi:

1. Đang kiểm đơn nào, theo phiên bản yêu cầu nào?
2. Mỗi dòng cần hàng gì, bao nhiêu, theo đơn vị nào và với điều kiện nào?
3. Hàng thực tế nào đã được xác nhận đạt; hàng nào thiếu, thừa, sai hoặc cần giữ lại?
4. Có được chuyển sang đóng gói không; nếu chưa thì ai phải xử lý phần còn lại?

Trong bài này, hàng hóa là hàng thông thường, không nguy hiểm. Các mã hàng, số tiền, quyền phê duyệt và quy tắc xử lý bên dưới là **tình huống học tập giả định**, không phải quy tắc mặc định của mọi kho hay hãng vận chuyển. Trọng tâm là phân tích nghiệp vụ logistics, không phải thiết kế phần mềm quét mã hoặc lựa chọn vật liệu bao bì chi tiết.

### 1.1. Đầu vào và đầu ra của điểm kiểm soát

| Thành phần | Nội dung phải nhận diện | Ý nghĩa tại bàn đóng gói |
|---|---|---|
| Yêu cầu có hiệu lực | Mã đơn, phiên bản, dòng hàng, số lượng, điều kiện hàng và điều kiện chia kiện | Mốc để so sánh, không dùng một bản in bất kỳ làm chuẩn |
| Hàng bàn giao | Mã thùng luân chuyển hoặc xe đẩy, nơi gửi, người giao, bằng chứng bàn giao | Chứng minh hàng nào đã tới phạm vi kiểm soát của bàn |
| Kết quả lấy hàng | Dòng hàng đã lấy, lượng đã xác nhận lấy, ngoại lệ còn mở | Là dữ liệu đối chiếu, không thay thế kiểm tra hàng thực tế |
| Kết quả kiểm | Lượng đạt, lượng giữ lại, lượng thừa, lượng thiếu theo từng dòng | Cơ sở cho quyết định đóng gói hoặc xử lý sai lệch |
| Quyết định | Đạt toàn bộ, đạt một phần có điều kiện, chờ xử lý hoặc hủy phiên | Ngăn một lần quét bị hiểu thành đã đóng gói hoặc đã xuất kho |

Một kết quả tốt không chỉ ghi “không khớp”. Nó chỉ rõ **không khớp ở đâu, đang giữ vật gì, cần ai quyết định và khi nào được kiểm lại**.

## 2. Phân biệt các đối tượng để không đối chiếu nhầm

### 2.1. Đơn hàng, dòng hàng, kiện hàng, vận đơn và lần giao

- **Đơn hàng** thể hiện yêu cầu được thực hiện cho khách. Một đơn có nhiều dòng hàng và có thể được xử lý thành nhiều đợt theo thỏa thuận.
- **Dòng hàng** là đơn vị đối chiếu nhu cầu. Hai dòng cùng SKU vẫn có thể khác lô yêu cầu, chương trình tặng kèm, chủ hàng hoặc điều kiện xử lý; không tự gộp chỉ vì mã hàng giống nhau.
- **Kiện hàng** là đơn vị vật lý sau khi đóng gói. Một kiện chứa một phần hoặc toàn bộ các dòng của đơn theo quy tắc đã được duyệt. Trước niêm phong có thể mới chỉ là nội dung kiện dự kiến.
- **Vận đơn** là đối tượng quản lý vận chuyển. Quan hệ giữa vận đơn và kiện phụ thuộc quy ước tích hợp với đơn vị vận chuyển; phải ghi rõ quan hệ thực tế, không mặc định mỗi đơn chỉ có một kiện.
- **Lần giao** là một lần tổ chức giao nhận tới người nhận. Nó xảy ra sau khâu đóng gói; một lần giao thất bại không làm mất kết quả kiểm hàng trước đó.

“Cho phép chia thành hai kiện” không đồng nghĩa với “cho phép giao thiếu một dòng”. Tương tự, hai kiện đã có nhãn không chứng minh rằng khách đã nhận đủ hàng. Cần giữ riêng bằng chứng kiểm hàng tại kho, bằng chứng bàn giao vận chuyển và bằng chứng giao hàng cuối cùng.

### 2.2. Sáu lượng không được trộn lẫn

| Đại lượng | Câu hỏi nó trả lời | Không được suy ra trực tiếp |
|---|---|---|
| Lượng yêu cầu có hiệu lực | Đơn hiện cần bao nhiêu? | Không chứng minh hàng đã được lấy |
| Lượng xác nhận lấy | Bộ phận lấy hàng đã ghi nhận lấy bao nhiêu? | Không chứng minh bàn đóng gói nhận đúng số đó |
| Lượng bàn thực nhận | Bàn đang chịu trách nhiệm về bao nhiêu vật phẩm? | Không chứng minh tất cả đều đúng và đạt |
| Lượng đối chiếu đạt | Bao nhiêu đơn vị phù hợp, được chấp nhận cho phạm vi xử lý hiện tại? | Không đồng nghĩa đã nằm trong kiện niêm phong |
| Lượng đã gán vào kiện | Bao nhiêu đơn vị đang thuộc nội dung một kiện xác định? | Không chứng minh đã bàn giao vận chuyển |
| Lượng giao thành công | Người nhận đã nhận bao nhiêu theo bằng chứng giao? | Không sửa ngược lịch sử kiểm ở kho |

Ví dụ, bàn nhận chín quyển sổ cho dòng yêu cầu tám quyển. Lượng thực nhận là chín; lượng được chấp nhận tối đa cho phạm vi đó là tám nếu cả tám đều phù hợp. Quyển thứ chín vẫn cần được giữ riêng và hoàn trả có bằng chứng. Không biến lượng yêu cầu thành chín để làm hết cảnh báo.

## 3. Khóa đúng yêu cầu trước khi so sánh hàng

### 3.1. Xác định bản yêu cầu đang có hiệu lực

Một đơn có thể được sửa sau khi phát lệnh lấy hàng: đổi số lượng, hủy dòng, thêm quà tặng hoặc đổi dịch vụ giao. Tại thời điểm bắt đầu kiểm, bàn đóng gói phải biết bản nào được phép thực hiện và bản nào đã hết hiệu lực.

Tối thiểu cần biết:

- Mã đơn và mã chủ hàng nếu kho phục vụ nhiều chủ hàng.
- Phiên bản yêu cầu cùng thời điểm hoặc mốc nghiệp vụ bắt đầu hiệu lực.
- Mã dòng ổn định để liên kết kết quả kiểm dù thứ tự hiển thị thay đổi.
- Lượng cần xử lý trong phạm vi phiên này và phần đã xử lý hợp lệ ở các phiên trước.
- Điều kiện cho phép thay thế, tách đợt, giao một phần hoặc không được giao một phần.
- Các chặn đang mở: hủy đơn, thay đổi chưa duyệt, chờ xử lý hàng thiếu hoặc yêu cầu đặc biệt chưa được xác nhận.

Không dùng “bản cập nhật nhận về sau cùng” làm tiêu chí duy nhất khi các hệ thống gửi dữ liệu sai thứ tự. Cần so sánh phiên bản hoặc quan hệ sửa đổi được công nhận. Thời điểm máy chủ nhận thông điệp không nhất thiết là thời điểm yêu cầu nghiệp vụ có hiệu lực.

### 3.2. Biến lời ghi chú thành điều kiện kiểm được

| Ghi chú mơ hồ | Điều cần làm rõ để vận hành kiểm được | Bằng chứng gắn với kết quả |
|---|---|---|
| “Đóng đúng loại cho khách” | SKU, biến thể, đơn vị, lô hoặc serial nào bắt buộc? | Mã quét, mã dòng, dấu hiệu nhận dạng phù hợp |
| “Đủ bộ” | Bộ gồm những thành phần nào, mỗi thành phần bao nhiêu? | Bảng kiểm thành phần theo cấu hình bộ có hiệu lực |
| “Đừng chia đơn” | Cấm chia kiện hay chỉ cấm tách đợt giao? | Quy tắc được duyệt cho đơn và quyết định áp dụng |
| “Hàng đẹp” | Dấu hiệu loại trừ nào cần kiểm tại bàn: rách, ướt, móp, mất niêm phong? | Mã lỗi, mô tả, ảnh khi quy trình yêu cầu |
| “Có quà” | Quà thuộc dòng nào, lượng bao nhiêu, điều kiện nhận đã đạt chưa? | Dòng quà hoặc yêu cầu bổ sung được duyệt |

Bàn đóng gói không tự diễn giải một ghi chú chưa rõ thành quyền thay hàng hoặc giảm số lượng. Trường hợp chưa xác định được tiêu chí thì giữ chờ, chuyển đúng người có thẩm quyền và ghi phần đã kiểm được. Không vì một chi tiết chưa rõ mà xóa toàn bộ bằng chứng kiểm hợp lệ.

### 3.3. Không lấy tồn kho làm yêu cầu đóng gói

Tồn kho nói kho đang quản lý gì. Yêu cầu đóng gói nói đơn này được phép nhận gì. Có sẵn một màu khác, một quy cách lớn hơn hoặc một sản phẩm giá cao hơn không tự tạo quyền thay thế. Nếu được phép thay, phải có quyết định gắn đúng dòng và lượng thay; sau đó so sánh lại theo yêu cầu đã được duyệt.

## 4. Xác nhận danh tính và lượng hàng thực tế

### 4.1. Kiểm theo một phạm vi vật lý rõ ràng

Một phiên đối chiếu nên có ranh giới nhận biết được: một đơn, một bàn hoặc vùng bàn, một tập thùng luân chuyển và một người hoặc nhóm chịu trách nhiệm. Nếu hai đơn cùng hoạt động trên bàn, phải có cách phân tách vật lý và cách buộc mỗi lần kiểm vào đúng đơn. Việc màn hình vừa chuyển sang đơn mới không làm số hàng còn sót trên bàn tự thuộc về đơn mới.

Trước khi nhận hàng tiếp, cần biết:

1. Bàn có còn hàng, nhãn hoặc chứng từ của phiên trước không?
2. Mã thùng luân chuyển có đúng tuyến và đúng đơn cần xử lý không?
3. Có bàn giao lượng thực tế hay chỉ có trạng thái “đã chuyển” trên hệ thống?
4. Hàng đang chờ kiểm có bị lẫn với hàng đã đạt, hàng trả thừa hoặc hàng giữ lỗi không?

Màu khay hay vị trí đặt hàng có thể hỗ trợ thao tác nhưng không thay thế nhận dạng và ghi nhận trách nhiệm. Khi chuyển bàn, kết quả và hàng vật lý phải được bàn giao cùng nhau; không để hai bàn đồng thời dùng cùng một lượng đạt để tạo hai kiện.

### 4.2. Đối chiếu theo các lớp

| Lớp kiểm | Nội dung | Ví dụ sai lệch | Hướng xử lý ban đầu |
|---|---|---|---|
| Thuộc tính sở hữu | Đúng chủ hàng, đúng đơn hoặc lệnh gom được phép | Hàng cùng SKU nhưng thuộc chủ hàng khác | Giữ riêng, không hợp thức hóa bằng cách đổi nhãn đơn |
| Nhận dạng sản phẩm | SKU, biến thể, quy cách | Bút hộp xanh thay cho hộp đen | Ghi sai mã và yêu cầu cấp hàng đúng hoặc quyết định thay |
| Điều kiện truy xuất | Lô, serial, hạn dùng khi đơn có yêu cầu | Đúng SKU nhưng sai lô đã chỉ định | Chặn phần không phù hợp, giữ bằng chứng nhận dạng |
| Đơn vị và lượng | Cái, hộp, bộ; hệ số quy đổi có hiệu lực | Quét một hộp sáu cái như một cái | Xác minh đơn vị trước khi tính lượng |
| Tình trạng | Dấu hiệu chấp nhận tại bàn | Vỏ hàng ướt, mất niêm phong theo tiêu chí đơn | Giữ chờ phân loại, không tự trả về tồn tốt |
| Yêu cầu kèm theo | Phụ kiện, quà, tài liệu hoặc nhãn riêng | Thiếu phụ kiện bắt buộc trong bộ | Chưa đạt dòng hoặc bộ liên quan |

Không phải mọi đơn đều cần kiểm mọi thuộc tính. Cần xác định thuộc tính bắt buộc theo loại hàng và thỏa thuận. Tuy nhiên, bỏ qua một thuộc tính bắt buộc vì “thường không có vấn đề” là làm mất điều kiện nghiệm thu, không phải tối ưu thao tác.

### 4.3. Quy đổi đơn vị phải tường minh

Giả sử dòng yêu cầu 12 quyển, còn mã bao gói được xác nhận tương ứng một lốc sáu quyển. Hai lốc nguyên vẹn có thể được ghi nhận tương đương 12 quyển **chỉ khi** quy tắc quy đổi đó đúng với mã đang quét và cách kiểm tại kho cho phép. Một thùng có vẻ giống lốc sáu nhưng đã mở không được mặc định còn đủ sáu.

Kết quả nên giữ cả đơn vị thao tác và lượng quy đổi: `2 lốc × 6 quyển/lốc = 12 quyển`. Nếu sau đó một lốc được mở và tách ra, không được cộng thêm sáu lần quét đơn chiếc vào 12 quyển đã ghi nhận mà không đảo hoặc điều chỉnh giao dịch ban đầu tương ứng.

### 4.4. Quét mã là bằng chứng, không phải vật phẩm

Cần phân biệt hai trường hợp trông giống nhau trên màn hình:

- Một sự kiện kiểm được gửi lại do mạng chập chờn: phải nhận diện đó là cùng sự kiện và không cộng lượng lần nữa.
- Hai vật phẩm thật có cùng mã hàng được kiểm liên tiếp: có thể là hai đơn vị hợp lệ, không được loại một đơn vị chỉ vì mã hàng giống nhau.

Vì vậy, không chống trùng bằng quy tắc “cùng barcode thì chỉ tính một lần”. Với hàng không có serial riêng, thao tác đếm phải có quy tắc rõ ràng: mỗi hành động xác nhận tương ứng một vật phẩm hoặc một lượng nhập, có mã giao dịch để nhận biết lần gửi lại. Với hàng có serial bắt buộc, một serial không được đồng thời được chấp nhận hai lần trong cùng phạm vi sở hữu hàng đang xử lý.

## 5. Tính sai lệch mà không che mất hàng thừa

### 5.1. Đối chiếu theo từng dòng và thuộc tính bắt buộc

Với dòng `i`, xác định:

- `Q_i`: lượng phải thực hiện trong phạm vi đối chiếu hiện tại theo yêu cầu đã duyệt.
- `A_i`: lượng đúng danh tính, đúng điều kiện và đã được chấp nhận cho dòng đó trong phạm vi hiện tại.
- `Thiếu_i = max(Q_i − A_i, 0)`.

Phần vượt yêu cầu, sai mã, không đạt hoặc chưa xác định được không nằm trong `A_i`. Chúng vẫn thuộc lượng vật lý bàn đang giữ và cần được theo dõi riêng. Nếu hàng đúng danh tính tới nhiều hơn nhu cầu, chỉ lượng được phân bổ hợp lệ cho phạm vi đơn mới được đưa vào `A_i`; phần dư có giao dịch xử lý riêng.

Một bộ số liệu đối chiếu cần thể hiện đồng thời:

| Nhóm lượng | Cách hiểu | Quy tắc quan trọng |
|---|---|---|
| Đạt, được phân bổ | Phù hợp và được dùng cho nhu cầu đang kiểm | Không lớn hơn phần nhu cầu còn được phép thực hiện |
| Thừa đúng loại | Phù hợp về loại nhưng vượt phần được phép phân bổ | Không dùng để bù một dòng thiếu khác |
| Sai nhận dạng | Không phù hợp SKU, lô, serial hoặc chủ hàng bắt buộc | Không tính đạt dù tổng món vừa đủ |
| Không đạt tình trạng | Đúng loại nhưng không qua tiêu chí kiểm | Giữ riêng chờ quyết định xử lý |
| Chưa xác định | Chưa đủ bằng chứng để phân loại | Không tự xếp vào đạt hoặc tự coi là thiếu vật lý |

Các nhóm trên phải loại trừ nhau tại một thời điểm cho cùng một đơn vị hàng. Nếu vừa ghi một món là “sai mã” vừa ghi là “không đạt”, báo cáo có thể đếm đôi lượng đang giữ. Có thể lưu nhiều mô tả lỗi cho món đó, nhưng lượng vật lý chỉ nằm ở một nhóm kiểm soát chính.

### 5.2. Kiểm bảo toàn lượng tại bàn

Trong cùng một phạm vi và đơn vị quy đổi, có thể kiểm soát:

`Lượng đầu phiên + nhận bổ sung − bàn giao ra = lượng đang giữ cuối phiên`.

Lượng đang giữ phải phân rã được thành các nhóm đạt, thừa, sai, lỗi và chưa xác định. Khi lấy hàng đạt gán vào kiện, đó là đổi vị trí hoặc phạm vi quản lý trong kho, không phải làm hàng biến mất. Báo cáo phải nói rõ “đang giữ tại bàn” có bao gồm kiện đã đóng nhưng chưa rời bàn hay không để tránh trừ hai lần.

Việc sửa một bản ghi đếm không thay thế việc tìm vật phẩm. Nếu màn hình báo thừa một nhưng không ai tìm được món thừa, cần mở sai lệch đếm và kiểm lại, không tạo phiếu hoàn trả giả để làm cân số.

## 6. Luồng kiểm và các cổng trạng thái

```mermaid
flowchart TD
    A["Nhận đúng đơn và yêu cầu có hiệu lực"] --> B["Nhận bàn giao hàng thực tế"]
    B --> C["Kiểm nhận dạng, lượng và điều kiện"]
    C --> D{"Có sai lệch hoặc chặn?"}
    D -- Có --> E["Phân loại, giữ riêng, chỉ định người xử lý"]
    E --> F["Nhận xử lý hoặc yêu cầu đã duyệt"]
    F --> C
    D -- Không --> G["Chốt kết quả đối chiếu đạt cho phạm vi được phép"]
    G --> H["Gán hàng vào nội dung kiện"]
    H --> I["Kiểm và niêm phong theo quy trình đóng gói"]
```

Sơ đồ không cho phép đi tắt từ “đã quét đủ số lần” sang “đã niêm phong”. Một bản ghi đạt cần chỉ rõ phạm vi: đạt toàn đơn, đạt cho đợt nào, hay chỉ một phần đang chờ quyết định.

### 6.1. Điều kiện chuyển trạng thái

| Trạng thái nghiệp vụ | Điều kiện vào | Việc được phép | Điều chưa được suy ra |
|---|---|---|---|
| Đang đối chiếu | Đã xác định đơn, bản yêu cầu và phạm vi hàng nhận | Ghi bằng chứng, phân loại, yêu cầu kiểm lại | Chưa được khẳng định đủ hàng |
| Chờ xử lý sai lệch | Có thiếu, thừa, sai, lỗi hoặc điều kiện chưa rõ | Giữ hàng, giao xử lý cho đúng vai trò | Không tự giảm yêu cầu để bỏ chặn |
| Đối chiếu đạt toàn bộ | Mọi dòng thuộc phạm vi đều đạt, chặn đã đóng hợp lệ | Chuyển hàng đạt sang đóng gói | Chưa có nghĩa đã xuất hoặc đã giao |
| Đối chiếu đạt một phần | Quy trình cho phép ghi nhận phần đạt riêng | Bảo quản phần đạt và theo dõi phần còn lại | Chưa được giao phần đó nếu chưa có quyền giao một phần |
| Kết quả cần xác nhận lại | Yêu cầu thay đổi hoặc có sự kiện xung đột liên quan | Xác định phần nào vẫn hợp lệ rồi kiểm lại phần bị ảnh hưởng | Không giữ nguyên cờ đạt chỉ vì trước đó đã đạt |

Đơn có thể đã đạt ở một phiên cũ nhưng không đạt cho yêu cầu sửa mới. Cần bảo lưu lịch sử kết quả cũ, đánh dấu phạm vi bị thay thế và tạo quyết định mới. Không sửa thời gian của kết quả cũ cho giống một lần kiểm mới.

### 6.2. Ai được quyết định điều gì?

| Vai trò trong tình huống | Quyền và trách nhiệm cần nêu rõ | Giới hạn |
|---|---|---|
| Người kiểm tại bàn | Xác nhận vật thực nhận, ghi lượng đạt và ngoại lệ, giữ riêng hàng chưa đạt | Không tự chấp thuận thay thế hoặc giảm dòng |
| Người xử lý lấy hàng | Tìm và bàn giao bổ sung; nhận lại thừa theo chứng từ | Không đóng ngoại lệ của bàn nếu chưa có bằng chứng nhận thực tế |
| Giám sát kho | Phê duyệt kiểm lại, chuyển bàn, cách xử lý ngoại lệ thuộc quyền kho | Không tự đổi cam kết thương mại ngoài quyền được giao |
| Đầu mối đơn hàng | Cung cấp yêu cầu sửa đã duyệt, quyết định cho phép tách đợt theo thẩm quyền | Không chứng minh hàng đã ở bàn chỉ bằng cách sửa đơn |
| Người đóng gói | Dùng đúng tập hàng đạt để lập nội dung kiện; báo lại khi phát hiện thiếu hoặc lỗi | Không tự lấy hàng từ phiên khác để hoàn tất kiện |

Tên bộ phận có thể khác giữa các doanh nghiệp. Điều phải chốt là quyền quyết định, bằng chứng đóng ngoại lệ và trách nhiệm vật lý; không chỉ vẽ tên người trên sơ đồ.

## 7. Sản phẩm mẫu: đơn có đủ tổng món nhưng vẫn sai

### 7.1. Dữ kiện đầu vào

Đơn `LG-241`, chủ hàng `CH-A`, yêu cầu có hiệu lực `r4`, được đưa tới bàn `PK-03`. Tình huống có các quy tắc giả định:

- Được chia thành hai kiện nhưng phải bàn giao đủ đơn trong cùng đợt; chưa được giao một phần.
- Hàng phải đúng mã; không tự thay màu hoặc thay quy cách. Sách và sổ phải khô, không rách theo tiêu chí kiểm đã thống nhất cho đơn.
- Các dòng tính theo đơn vị bán; mỗi mã trong bảng tương ứng một đơn vị, không có quy đổi lốc.
- Giá trị hàng là 520.000 đồng, phí giao đã trả riêng. Khoản cần thu khi giao toàn bộ là 520.000 đồng. Bàn đóng gói không có quyền tự sửa khoản thu.

| Dòng | SKU | Hàng cần đóng | Yêu cầu | Đơn giá học tập | Thành tiền |
|---|---|---|---:|---:|---:|
| 10 | BK-A | Sách loại A | 6 quyển | 50.000 đồng | 300.000 đồng |
| 20 | NB-B | Sổ loại B | 8 quyển | 20.000 đồng | 160.000 đồng |
| 30 | PN-C | Bút loại C, hộp đen | 4 hộp | 15.000 đồng | 60.000 đồng |
| Tổng | | | 18 đơn vị bán | | 520.000 đồng |

Lệnh lấy hàng báo đã hoàn tất. Bàn thực nhận sáu sách `BK-A`, chín sổ `NB-B`, ba hộp `PN-C` đúng loại và một hộp `PN-D` màu xanh. Tổng là 19 đơn vị bán; tất cả đều khô và không thấy hư hỏng thuộc tiêu chí kiểm. Mã `PN-D` không phải hàng thay thế đã được duyệt.

### 7.2. Bảng đối chiếu ban đầu

| Dòng | Nhu cầu | Thực nhận đúng mã | Lượng đạt phân bổ | Thừa đúng mã | Thiếu đúng mã |
|---|---:|---:|---:|---:|---:|
| 10 | 6 | 6 | 6 | 0 | 0 |
| 20 | 8 | 9 | 8 | 1 | 0 |
| 30 | 4 | 3 | 3 | 0 | 1 |
| Tổng | 18 | 18 | 17 | 1 | 1 |

Ngoài bảng dòng yêu cầu còn một hộp `PN-D` sai mã. Kiểm bảo toàn vật lý: `17 đạt + 1 thừa NB-B + 1 sai PN-D = 19 đang giữ`. Tổng cột “thực nhận đúng mã” bằng 18 không làm đơn đạt, vì chín quyển sổ không bù được một hộp bút thiếu.

Kết quả phải là **chờ xử lý sai lệch**. Có ba công việc cụ thể: nhận lại một `NB-B` thừa, nhận lại một `PN-D` sai và cấp bổ sung một `PN-C` đúng. Phần 17 đơn vị đạt được giữ trong vùng nhận biết riêng, không đưa vào hàng tự do và không xuất một phần.

### 7.3. Đóng ngoại lệ bằng giao nhận thật

Giả sử người lấy hàng nhận lại một `NB-B` và một `PN-D`, sau đó giao bổ sung một `PN-C`. Bàn xác nhận đúng mã và đạt tình trạng trước khi bổ sung vào dòng 30. Các phiếu hoặc sự kiện phải liên kết được với sai lệch ban đầu.

Kiểm bảo toàn phiên: `19 thực nhận đầu − 2 trả ra + 1 nhận thêm = 18 còn lại`. Lượng đạt mới là `6 + 8 + 4 = 18`. Không còn lượng chờ xử lý và yêu cầu vẫn là `r4`, vì vậy mới được chốt đối chiếu đạt toàn bộ.

Nếu người lấy hàng chỉ nhấn “đã bổ sung” mà hàng chưa tới bàn, dòng 30 vẫn thiếu một. Nếu hàng đã tới nhưng chưa qua kiểm, ghi nhận đã nhận bổ sung nhưng chưa tăng lượng đạt. Hai tình huống cần hai thông điệp khác nhau cho vận hành.

### 7.4. Gán vào kiện mà không mất liên kết dòng

Nội dung dự kiến sau khi đạt:

| Kiện | Dòng 10: BK-A | Dòng 20: NB-B | Dòng 30: PN-C | Tổng đơn vị bán |
|---|---:|---:|---:|---:|
| `PK241-01` | 3 | 4 | 2 | 9 |
| `PK241-02` | 3 | 4 | 2 | 9 |
| Tổng gán | 6 | 8 | 4 | 18 |

Bảng chỉ chứng minh lượng gán vào hai kiện khớp tập hàng đạt; chưa chứng minh vật liệu, kích thước hay niêm phong đạt. Sau khi thực tế đóng, nội dung kiện cuối phải khớp hàng nằm trong kiện. Nếu chuyển một hộp bút từ kiện 01 sang kiện 02, cần sửa liên kết nội dung trước khi chốt; tổng đơn không đổi nhưng bằng chứng theo kiện đã thay đổi.

Khoản COD 520.000 đồng là của nghĩa vụ thu trong tình huống đã định. Không gán 520.000 đồng cho từng kiện rồi để cả hai kiện cùng thu. Nếu cơ chế vận chuyển yêu cầu phân bổ theo kiện, tổng phân bổ phải bằng khoản thu được duyệt và cách thu phải được quyết định rõ ở bước liên quan, không tự phát sinh từ số kiện.

### 7.5. Bản quyết định đầu-cuối để bàn giao cho vận hành

Bộ đầu ra của BA gồm bảng yêu cầu ở mục 7.1, bảng đối chiếu ở mục 7.2, giao nhận điều chỉnh ở mục 7.3, bảng nội dung kiện ở mục 7.4 và bảng quyết định dưới đây. Các mã quyết định là mã học tập, dùng để liên kết bằng chứng chứ không yêu cầu một phần mềm cụ thể.

| Mã | Điều kiện đã xác minh cho LG-241 | Quyết định và hành động | Bằng chứng tối thiểu để chuyển bước |
|---|---|---|---|
| QD-01 | Nhận 19 đơn vị theo r4; 17 đạt, 1 thừa NB-B, 1 sai PN-D; thiếu 1 PN-C | Giữ chờ sai lệch; tách hai món ngoài phạm vi, bảo quản 17 món đạt; chưa gán cả đơn là đạt | Kết quả theo dòng, vị trí từng nhóm, người giữ và người xử lý ba công việc |
| QD-02 | Người lấy hàng báo đã nhận lại và bổ sung nhưng bàn chưa xác nhận vật lý | Chưa đóng sai lệch; không tăng lượng đạt chỉ từ thông báo | Xác nhận thực nhận bổ sung và xác nhận bên nhận hàng trả theo quy trình |
| QD-03 | Hai món trả đã chuyển trách nhiệm; PN-C bổ sung đã kiểm đạt; r4 vẫn hiệu lực, không còn chặn | Chốt đạt toàn bộ 18 đơn vị; cho phép chuyển tập hàng đạt sang đóng gói | Liên kết sự kiện trả, nhận bổ sung và kiểm; phép cân 19 − 2 + 1 = 18; người chốt |
| QD-04 | Nội dung hai kiện khớp bảng 7.4 và khớp vật thực đóng | Chuyển sang kiểm niêm phong; giữ liên kết dòng–kiện; chưa ghi đã giao khách | Nội dung kiện cuối, xác nhận đóng thực tế và kết quả kiểm niêm phong ở bước tiếp theo |
| QD-05 | Trước khi chốt xuất hiện yêu cầu mới hoặc mất kiểm soát một món | Đưa phần bị ảnh hưởng về cần xác nhận lại; không dùng QD-03 cũ để vượt chặn | Yêu cầu mới hoặc biên bản sai lệch, phạm vi giữ lại và kết quả kiểm lại có liên kết |

QD-02 là nhánh ngoại lệ: một báo cáo hoàn tất từ bộ phận khác không đủ đóng trách nhiệm vật lý của bàn. QD-05 không xóa kết quả cũ; nó thay điều kiện sử dụng kết quả đó cho bước tiếp theo.

### 7.6. Vì sao chọn cách thiết kế này?

1. **Đối chiếu theo dòng thay vì theo tổng:** 19 món nhận không chứng minh đủ 18 món cần. Giữ NB-B thừa và PN-D sai riêng giúp người lấy hàng nhận đúng vật phải thu hồi, không bù nhầm PN-C thiếu.
2. **Tách nhận hàng khỏi kiểm đạt:** một PN-C đã tới bàn vẫn cần được xác nhận đúng mã và tình trạng. Nếu gộp hai bước, thông báo bổ sung hoặc lần quét tiếp nhận có thể mở cổng đóng gói sớm.
3. **Giữ yêu cầu r4 và dấu vết điều chỉnh:** quyết định đạt chỉ có giá trị cho bản yêu cầu đã kiểm. Khi thay đổi đến muộn, lịch sử chỉ ra phần nào có thể dùng lại và phần nào phải kiểm lại, thay vì ghi đè toàn phiên.
4. **Giữ liên kết dòng–kiện và nghĩa vụ thu riêng:** tổng hàng và tổng COD đều có thể đúng trong khi một kiện sai nội dung hoặc thu trùng. Mã kiện phục vụ truy nguyên nội dung; bằng chứng giao và giao dịch thu mới phục vụ kết luận giao nhận, tiền thu hộ.

## 8. Xử lý các ngoại lệ dễ bị bỏ qua

### 8.1. Thiếu hàng nhưng được phép giữ phần đạt

Một phần đạt có thể được ghi nhận để tránh kiểm lại mọi thứ khi hàng bổ sung tới. Tuy nhiên phải xác định:

- Phần đạt nằm ở đâu, có mã nhận dạng nào và ai đang giữ?
- Đã gán vào kiện hay vẫn còn trong khay? Kiện có được niêm phong khi còn chờ không?
- Thay đổi yêu cầu nào buộc kiểm lại phần đó?
- Khi chuyển ca, người nhận có xác nhận lượng vật lý và ngoại lệ chưa đóng không?

Nếu doanh nghiệp cho phép xử lý một phần, phải tách “cho phép chuẩn bị phần đạt” khỏi “cho phép bàn giao phần đạt ra vận chuyển”. Hai quyền không nhất thiết đi cùng nhau. Phần thiếu phải tiếp tục có người chịu trách nhiệm và trạng thái riêng; không đóng toàn bộ đơn chỉ vì một kiện đã hoàn tất.

### 8.2. Đúng số lượng nhưng sai lô hoặc serial

Giả sử đơn yêu cầu hai thiết bị quét mã không pin, serial được chỉ định `S101` và `S102`. Bàn nhận `S101` và `S109`. Tổng hai chiếc là đủ về đếm nhưng chỉ một chiếc phù hợp với yêu cầu serial. Nếu doanh nghiệp cho phép đổi serial, phải có quyết định được ghi nhận rồi đối chiếu theo bản mới; không sửa chữ trên yêu cầu cũ để che sai lệch.

Với hàng theo lô, cũng không chỉ so sánh tổng lượng theo SKU. Một dòng yêu cầu ba đơn vị lô `L-A` không được xem đạt bằng hai đơn vị lô `L-A` và một đơn vị lô `L-B` khi chưa có quyền đổi lô. Phân tích cần chỉ ra lô là điều kiện bắt buộc trong trường hợp nào, thay vì bắt mọi mặt hàng đều mang cùng mức truy xuất.

### 8.3. Đếm lại sau khi đã chốt đạt

Khi phát hiện hàng rơi khỏi khay, nhầm đơn hoặc hư hỏng trước niêm phong, mở lại phần kết quả bị ảnh hưởng theo quyền quy định. Giữ lịch sử lượng đã chốt, lý do mở lại, người thực hiện và lượng mới. Không thêm một lần kiểm đầy đủ vào tổng cũ; đó là kết quả thay thế hoặc điều chỉnh có liên kết.

Nếu kiện đã niêm phong thì việc mở kiện phải đi qua luồng kiểm soát kiện, đồng thời cập nhật nội dung kiện và kết quả kiểm liên quan. Không chỉ sửa số trên đơn trong khi nhãn kiện vẫn mô tả nội dung cũ.

### 8.4. Lẫn hai đơn cùng SKU trên một bàn

Hai đơn `A` và `B` cùng cần hai quyển sổ không làm bốn quyển trên bàn tự chia thành hai phần đã đạt. Cần biết mỗi lượng được nhận, phân bổ và gán vào phiên nào. Nếu phát hiện lẫn sau kiểm, ngừng chốt hai phạm vi liên quan, xác định lại hàng vật lý và giữ bằng chứng điều chỉnh. Không sao chép cùng một tập quét sang cả hai đơn.

## 9. Nhật ký quét, cập nhật sai thứ tự và mất kết nối

### 9.1. Nhật ký phải giải thích được quyết định

| Trường hoặc bằng chứng | Mục đích nghiệp vụ |
|---|---|
| Mã sự kiện, tham chiếu sự kiện gốc nếu là điều chỉnh | Phân biệt thao tác mới, lần gửi lại và sửa kết quả |
| Mã đơn, dòng, phiên bản yêu cầu, phiên kiểm | Biết kết quả được chốt cho phạm vi nào |
| Mã bàn, người thực hiện, thùng luân chuyển hoặc kiện liên quan | Xác định nơi giữ hàng và trách nhiệm bàn giao |
| SKU, lô, serial khi bắt buộc; đơn vị và lượng | Tái dựng nhận dạng và lượng được kiểm |
| Loại thao tác: nhận, xác nhận đạt, giữ lỗi, trả ra, nhận bổ sung, đảo kết quả | Không cộng mọi sự kiện thành lượng đã đạt |
| Thời điểm phát sinh và thời điểm tiếp nhận | Phát hiện thông điệp đến muộn, không đoán thứ tự chỉ bằng thời điểm nhận |
| Kết quả và lý do ngoại lệ | Giải thích vì sao được chốt hoặc vì sao còn chặn |

Ảnh là một phần bằng chứng khi quy trình yêu cầu, nhưng ảnh chụp chung một xe hàng thường không đủ chứng minh từng dòng đã đúng mã và đủ lượng. Ngược lại, một bản ghi quét thành công cũng không chứng minh vật phẩm đã được đặt vào đúng kiện nếu luồng thao tác không kiểm soát điều đó.

### 9.2. Ba tình huống phải mô tả riêng

| Tình huống | Cách diễn giải đúng | Điều kiện quyết định |
|---|---|---|
| Sự kiện `E15` xác nhận một đơn vị xuất hiện qua ba lần truyền | Một thao tác, ba lần truyền | Chỉ áp dụng tác động lượng một lần; vẫn có thể lưu dấu vết truyền |
| Sự kiện nhận bổ sung tới sau sự kiện chốt gửi sớm | Có thể là đảo thứ tự truyền hoặc thiếu tiền điều kiện | Không chấp nhận chốt chỉ vì nó đã tới; cần xác minh chuỗi sự kiện và lượng thực tế |
| Bàn kiểm theo `r4` khi mất mạng, trung tâm đã duyệt `r5` | Kết quả cục bộ có thể đúng với bản cũ nhưng chưa được công nhận cho bản mới | Giữ chờ đối soát phiên bản, xác định phần phải kiểm lại trước khi mở cổng tiếp theo |

Không dùng quy tắc “thông điệp đến sau ghi đè thông điệp trước” cho mọi trường hợp. Một sự kiện gửi chậm có thể chỉ là bản cũ; ghi đè sẽ làm đơn trở lại trạng thái không phản ánh thực tế.

### 9.3. Mất kết nối không được tạo quyền nghiệp vụ mới

Quy trình phải nêu rõ bàn có được kiểm khi mất mạng không, được giữ bằng chứng gì và được làm tới cổng nào. Một cấu hình có thể cho phép ghi nhận cục bộ và đặt hàng vào khay chờ, nhưng không cho chốt để bàn giao ra vận chuyển trước khi đồng bộ. Cấu hình khác chỉ cho phép tiếp tục với các đơn đã được khóa yêu cầu hợp lệ. Đây là quyết định vận hành cần được phê duyệt, không phải mặc định của máy quét.

Khi kết nối lại, cần kiểm tra ít nhất: sự kiện trùng, yêu cầu đã đổi, lượng đã được xử lý ở bàn khác và các chặn phát sinh trong thời gian mất mạng. Kết quả “đã đồng bộ” chỉ nói dữ liệu đã trao đổi; không thay cho kết quả “đã đối soát và đủ điều kiện tiếp tục”.

## 10. Liên kết với giao hàng và thu hộ mà không vượt phạm vi

Đối chiếu đúng ở kho giúp truy nguyên khi sau này khách báo thiếu, nhưng không đủ để kết luận lỗi thuộc về ai. Cần đối chiếu thêm nội dung kiện đã niêm phong, các lần bàn giao và bằng chứng giao hàng. Khách nhận một trong hai kiện là một kết quả giao nhận, không phải bằng chứng kho chỉ kiểm một nửa đơn.

Trong tình huống `LG-241`:

- Nhật ký kiểm chứng minh 18 đơn vị đạt tại bàn sau xử lý sai lệch.
- Bảng nội dung kiện chứng minh cách 18 đơn vị được phân bổ vào hai kiện, nếu đã được xác nhận khi đóng thực tế.
- Nhật ký bàn giao chứng minh từng kiện đã chuyển trách nhiệm cho bên nào.
- Bằng chứng giao hàng xác định kiện nào thực sự được giao, nhận một phần hay bị từ chối.
- Bảng kê COD đối chiếu nghĩa vụ thu, lần thu thực tế và lần nộp tiền; không lấy số lần quét “giao thành công” để nhân khoản phải thu.

Nếu một bản cập nhật giao hàng trùng làm khoản thu xuất hiện hai lần, đó là sai lệch cần xử lý theo bằng chứng giao và giao dịch thu. Không sửa lượng hàng đã kiểm tại kho để làm số tiền khớp. Nếu đơn được duyệt giảm lượng sau này, lưu sự thay đổi và nghĩa vụ mới theo luồng được phép, không viết lại lịch sử như thể ban đầu đã đóng lượng thấp hơn.

## 11. Tiêu chí nghiệm thu cho điểm đối chiếu

Các tiêu chí dưới đây dùng để kiểm tra quyết định vận hành, không phải yêu cầu phải tự động hóa mọi thao tác.

| Mã | Cho trước | Khi | Kết quả mong đợi |
|---|---|---|---|
| AC-01 | Đúng đơn, đúng bản yêu cầu, mọi dòng đạt, không còn chặn | Chốt đối chiếu | Ghi phạm vi đạt và cho phép bước đóng gói tương ứng; chưa ghi đã giao |
| AC-02 | Tổng món đủ nhưng một SKU thiếu, SKU khác thừa | Chốt đối chiếu | Không đạt toàn bộ; hiển thị riêng thiếu và thừa, không bù chéo |
| AC-03 | Một dòng yêu cầu lô hoặc serial cụ thể | Kiểm món đúng SKU nhưng sai thuộc tính bắt buộc | Không tính món đó vào lượng đạt của dòng |
| AC-04 | Một sự kiện đã được áp dụng | Nhận lại cùng mã sự kiện và cùng nội dung | Không tăng lượng; không tạo thêm một lần nhận vật lý |
| AC-05 | Hai món thật cùng mã hàng, không có serial riêng | Hai thao tác kiểm hợp lệ có nhận dạng giao dịch riêng | Ghi đúng hai món theo quy tắc đếm, không loại trùng theo SKU |
| AC-06 | Ngoại lệ thiếu đã mở | Bộ phận lấy hàng báo hoàn tất nhưng bàn chưa nhận | Giữ thiếu; chưa đóng ngoại lệ nhận bổ sung |
| AC-07 | Đơn cấm giao một phần, có 17/18 đơn vị đạt | Người dùng muốn bàn giao phần đạt | Chặn bàn giao phần đó theo quy tắc đơn; giữ người xử lý phần thiếu |
| AC-08 | Bản yêu cầu thay đổi liên quan lượng khi phiên kiểm chưa chốt | Người dùng chốt theo bản cũ | Yêu cầu đối soát phiên bản; không dùng cờ đạt cũ để bỏ qua thay đổi |
| AC-09 | Hai bàn cùng tham chiếu một thùng hàng | Cả hai định phân bổ cùng lượng đạt | Không cho hình thành hai tập kiện sử dụng trùng hàng; chuyển xử lý xung đột |
| AC-10 | Đã ghi trả hàng thừa nhưng không có xác nhận nhận lại theo quy trình | Kết thúc phiên | Không coi trách nhiệm vật lý đã chuyển xong; chỉ rõ phần bàn còn chịu trách nhiệm |

Thông báo chặn nên giúp người vận hành hành động, chẳng hạn: “Dòng 30 thiếu 1 hộp PN-C; 1 hộp PN-D đang ở khay sai mã PK-03; chờ bộ phận lấy hàng nhận lại và bổ sung”. “Đơn lỗi” không đủ để biết phải tìm hàng ở đâu.

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Hệ quả tại kho | Cách sửa cụ thể |
|---|---|---|
| Chỉ so tổng số món nhận với tổng số món cần | Sổ thừa che bút thiếu; kiện đủ số nhưng sai nội dung | Đối chiếu theo mã dòng và thuộc tính bắt buộc; ghi riêng đạt, thừa, sai và thiếu như bảng LG-241 |
| Coi trạng thái lấy hàng hoàn tất là bằng chứng bàn đã nhận đủ | Hàng còn ở xe đẩy hoặc bàn khác nhưng đã được phép đóng gói | Ghi bàn giao vật lý, vị trí và người nhận; chỉ tăng lượng đạt sau kiểm thực tế |
| Loại trùng theo SKU hoặc cộng cả lần truyền lại | Bỏ mất món thật cùng mã hoặc tạo thêm hàng trên dữ liệu | Dùng mã sự kiện để nhận diện gửi lại; giữ quy tắc một thao tác mới tương ứng lượng vật lý đã xác nhận |
| Giảm lượng yêu cầu hoặc đổi mã hàng để hết cảnh báo | Hợp thức hóa giao thiếu hoặc thay hàng trái quyền | Giữ yêu cầu có hiệu lực; chỉ áp dụng sửa đổi đã duyệt và liên kết quyết định thay thế đúng dòng |
| Cho hàng lỗi quay về tồn tốt chỉ vì phần tốt đã đủ | Hàng ướt có thể bị lấy tiếp cho đơn sau; mất người chịu trách nhiệm | Giữ riêng với mã lỗi, vị trí và bên nhận xử lý; đóng ngoại lệ bằng chuyển giao thật, không bằng sửa cột đếm |
| Đồng bộ xong là chốt luôn kết quả kiểm theo bản cũ | Bản r2 đến muộn có thể vượt qua r3, dẫn tới đóng thừa | Đối soát phiên bản, sự kiện trùng và phân bổ ở bàn khác; xác nhận lại phần bị ảnh hưởng trước khi mở cổng |
| Hiểu quyền chia kiện là quyền giao một phần hoặc nhân COD theo số kiện | Giao trái cam kết; hai kiện có thể cùng đòi thu toàn khoản | Ghi riêng quyền chia kiện, quyền tách đợt và nghĩa vụ thu; tổng phân bổ thu phải khớp quyết định được duyệt |

## Bài thực hành

Các bài tập độc lập với tình huống xuyên suốt, không cộng lượng hoặc tiền giữa các bài. Tự lập kết quả trước khi xem phần gợi ý.

### Bài 1. Hàng lỗi không bù bằng hàng thừa

Đơn `EX-01` yêu cầu năm quyển sách `B1` và bốn hộp bút `P1`, không được thay thế, không được bàn giao một phần. Bàn nhận sáu `B1`, trong đó một quyển bị ướt và không đạt; đồng thời nhận ba `P1`. Không còn hàng nào khác trên bàn.

Yêu cầu:

1. Tính lượng đạt, thiếu, thừa đúng loại còn đạt và lượng không đạt.
2. Có được chốt đạt toàn đơn không?
3. Nêu bằng chứng cần có để đóng các ngoại lệ mà không làm mất trách nhiệm với sách ướt.

### Bài 2. Quét trùng khác với hai món cùng mã

Đơn `EX-02` cần ba đơn vị SKU `N1`. Hàng không có serial riêng; quy trình đếm quy định mỗi thao tác xác nhận một món vật lý. Nhật ký có:

| Sự kiện | Nội dung | Quan sát |
|---|---|---|
| `K01` | Kiểm đạt 1 N1 | Một món được đặt sang khay đạt |
| `K01` gửi lại | Kiểm đạt 1 N1 | Cùng sự kiện, do mất xác nhận truyền |
| `K02` | Kiểm đạt 1 N1 | Món thứ hai được đặt sang khay đạt |
| `K03` | Kiểm đạt 1 N1 | Món thứ ba được đặt sang khay đạt |

Yêu cầu:

1. Tính lượng đạt từ nhật ký, nêu các sự kiện được tính.
2. Nêu hai cách tính sai thường gặp và số lượng sai tương ứng.
3. Sau đó giả sử kiểm thực tế chỉ thấy hai món trong khay dù có ba thao tác mới: có được giữ nguyên kết quả đạt không, và cần làm gì?

### Bài 3. Yêu cầu đổi trong lúc mất kết nối

Đơn `EX-03` phiên bản `r2` cần tám quyển sổ. Bàn được phép kiểm cục bộ khi mất mạng nhưng phải đồng bộ và đối soát trước khi chuyển sang đóng gói. Bàn đã kiểm đủ tám quyển theo `r2`. Trong thời gian đó, đầu mối đơn hàng duyệt `r3` giảm còn sáu quyển. `r3` chưa từng có phiên xử lý khác, không có dòng mới và không đổi điều kiện hàng.

Yêu cầu:

1. Khi nối mạng, có tự chốt tám quyển theo `r2` được không?
2. Sau khi xác minh `r3` có hiệu lực, hai quyển dư được xử lý thế nào?
3. Cần lưu những gì để người ca sau hiểu vì sao từng có kết quả tám quyển nhưng chỉ sáu quyển được chuyển đóng gói?

### Bài 4. Thiết kế điểm chốt cho đợt được phép thực hiện một phần

Đơn `EX-04`, yêu cầu `r6`, cần 4 quyển sách `C1` và 2 hộp bút `C2`, giá lần lượt 40.000 đồng/quyển và 20.000 đồng/hộp. Chưa có hàng đóng hoặc giao ở đợt trước. Đầu mối có thẩm quyền đã duyệt đợt `D1` gồm 3 C1 và 2 C2, được chia hai kiện và bàn giao phần này; 1 C1 còn lại phải theo dõi ở đợt sau. Nghĩa vụ thu đã duyệt riêng cho D1 là 160.000 đồng; bàn đóng gói không tự phân bổ COD theo kiện.

Bàn `PK-08` nhận đúng 3 C1 và 2 C2, tất cả đã kiểm đạt theo r6. Sự kiện `V31` xác nhận đạt 1 C1 đã được áp dụng rồi gửi lại cùng nội dung. Một đề nghị chốt D1 đến nơi tiếp nhận trước bản tin nhận hàng C2. Bằng chứng nhận vật lý C2 ở bàn là có thật, nhưng liên kết với D1 chưa được đối soát; cổng quy trình yêu cầu đối soát đầy đủ trước chốt.

Yêu cầu:

1. Lập bảng theo SKU cho nhu cầu toàn đơn, phạm vi D1, lượng đạt D1 và lượng còn ở đợt sau; nêu vì sao không báo thiếu D1 một C1.
2. Viết bảng quyết định cho ba nhánh: V31 gửi lại; đề nghị chốt tới sớm; đã đối soát đủ sự kiện và không còn chặn.
3. Đề xuất nội dung hai kiện của D1, kiểm tổng từng SKU; ghi điều không được tự suy ra về COD, vận đơn và lần giao từ hai kiện này.
4. Viết hai tiêu chí nghiệm thu Given–When–Then, một tiêu chí chặn trước đối soát và một tiêu chí cho phép sau đối soát. Cả hai phải giữ riêng phần còn lại của toàn đơn.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Đáp án bài 1

1. Năm quyển `B1` còn tốt đáp ứng đủ dòng sách: đạt 5, thiếu 0, thừa tốt 0, không đạt 1. Dòng `P1` đạt 3, thiếu 1, thừa 0, không đạt 0. Quyển ướt không đồng thời là một quyển thừa tốt. Tổng vật lý là chín món, gồm tám đạt và một không đạt; yêu cầu tổng cũng chín nhưng đơn vẫn thiếu một hộp bút.
2. Chưa chốt đạt toàn bộ vì P1 chưa đủ, dù dòng sách đã đạt. Quyền bàn giao một phần không được cấp trong dữ kiện.
3. Cần bằng chứng giữ riêng sách ướt, người tiếp nhận xử lý và quyết định phân loại; đồng thời có nhận bổ sung một `P1` thật và kiểm đạt. Chỉ khi sách ướt được bàn giao ra có xác nhận và dòng bút đủ mới đóng các ngoại lệ liên quan. Không trả sách ướt vào tồn tốt chỉ để hết chặn.

### Đáp án bài 2

1. Ba sự kiện mới `K01`, `K02`, `K03` tương ứng ba thao tác hợp lệ, nên lượng đạt theo nhật ký là 3. Lần truyền lại `K01` không cộng lượng vì không phải thao tác với vật phẩm mới.
2. Tính cả bốn bản tin sẽ ra 4, còn loại trùng theo SKU sẽ chỉ còn 1; cả hai đều sai vì nhầm sự kiện, lần truyền và vật phẩm.
3. Nếu chỉ còn hai món thực tế, không giữ nguyên cờ đạt để chốt. Mở sai lệch, dừng chốt và kiểm lại nơi đặt hàng, giao dịch chuyển ra hoặc khả năng xác nhận nhầm. Điều chỉnh theo bằng chứng với liên kết tới kết quả cũ; không thêm một món ảo và không tự kết luận hệ thống sai mà bỏ qua kiểm vật lý.

### Đáp án bài 3

1. Không được dùng kết quả cũ để chốt tám quyển vì quy trình yêu cầu đối soát trước đóng gói và r3 có hiệu lực đã giảm nhu cầu.
2. Sau khi đối soát `r3`, ghi phần sáu quyển phù hợp cho yêu cầu mới theo quy tắc xác nhận lại; giữ riêng hai quyển không còn được phân bổ và bàn giao hoàn trả có bằng chứng. Bàn hết giữ hai quyển chỉ khi trách nhiệm đã chuyển thực tế theo quy trình.
3. Bảo lưu yêu cầu `r2`, kết quả kiểm tám quyển, yêu cầu `r3` có hiệu lực, quyết định dùng lại hoặc xác nhận lại phần sáu quyển, cùng giao dịch xử lý hai quyển dư. Không sửa nhật ký thành “ngay từ đầu chỉ nhận sáu”, vì sẽ mất giải thích nguồn gốc hàng và trách nhiệm bàn.

### Đáp án bài 4

1. Bảng phạm vi phải như sau; một C1 còn lại không thuộc nhu cầu D1 đã được duyệt nên không phải thiếu của D1, nhưng vẫn là nghĩa vụ chưa hoàn thành của toàn đơn.

| SKU | Nhu cầu toàn đơn | Phạm vi D1 | Đạt D1 | Thiếu D1 | Còn đợt sau |
|---|---:|---:|---:|---:|---:|
| C1 | 4 | 3 | 3 | 0 | 1 |
| C2 | 2 | 2 | 2 | 0 | 0 |

2. Bảng quyết định giữ lượng vật lý đúng nhưng không vượt cổng bằng chứng:

| Nhánh | Tác động lượng | Quyết định |
|---|---|---|
| V31 gửi lại cùng nội dung | Không tăng lượng; D1 vẫn 3 C1 và 2 C2 | Lưu dấu vết gửi lại nếu cần, giữ kết quả gốc |
| Đề nghị chốt tới trước liên kết nhận C2 | Không tự giảm hay tăng C2 đã kiểm thực tế | Giữ đề nghị chờ đối soát; xác minh và liên kết sự kiện nhận vào đúng D1 trước chốt |
| Đã đối soát đầy đủ, r6 và quyền D1 còn hiệu lực, không còn chặn | Công nhận 3 C1 và 2 C2 đạt cho D1 | Cho D1 sang đóng gói và bàn giao theo quyền; chưa đóng toàn bộ đơn vì còn 1 C1 |

3. Một phương án hợp lệ là kiện `EX04-01`: 2 C1 và 1 C2; kiện `EX04-02`: 1 C1 và 1 C2. Tổng gán là 3 C1 và 2 C2, không vượt lượng đạt. Hai kiện không tự quyết định có một hay hai vận đơn, không chứng minh đã có lần giao thành công và không sinh hai khoản COD 160.000 đồng. Khoản D1 là `3 × 40.000 + 2 × 20.000 = 160.000 đồng`; cách thu theo kiện phải do bước có thẩm quyền quyết định, không do bàn suy từ số kiện.
4. Hai tiêu chí nghiệm thu có thể viết:
   - **AC-D1-01:** Given D1 được duyệt với 3 C1 và 2 C2 nhưng liên kết nhận C2 chưa đối soát; When đề nghị chốt tới trước bản tin nhận; Then giữ chờ, không mở cổng đóng gói, không tính lại V31 và vẫn theo dõi 1 C1 ở đợt sau.
   - **AC-D1-02:** Given bằng chứng nhận và kiểm đã đối soát đủ, r6 cùng quyền thực hiện D1 còn hiệu lực và không còn chặn; When người có quyền chốt D1; Then ghi đạt đúng 3 C1 và 2 C2 cho D1, cho bước tiếp theo theo quy trình, giữ 1 C1 chưa thực hiện của toàn đơn và không ghi đã giao khách.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao lượng xác nhận lấy không thể thay thế lượng bàn thực nhận hoặc lượng đối chiếu đạt?
2. Một món vừa sai màu vừa bị ướt nên được tính vào mấy nhóm lượng chính? Làm sao vẫn giữ đủ mô tả lỗi?
3. Vì sao quyền chia hai kiện không chứng minh quyền bàn giao một phần đơn?
4. Khi gán hàng đạt vào kiện nhưng kiện còn ở bàn, điều gì cần được quy định để phép cân lượng không trừ hai lần?
5. Một ảnh xe hàng và một lần quét thành công còn thiếu gì để chứng minh nội dung đúng của một kiện cụ thể?
6. Khi khách nhận một trong hai kiện và bảng kê COD lệch, vì sao không sửa lại lượng đã kiểm ở kho để làm tiền khớp?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Xác nhận lấy là lời ghi nhận của khâu lấy hàng; hàng có thể chưa bàn giao, sai loại hoặc chưa qua kiểm. Bàn phải xác nhận vật thực nhận, rồi chỉ tính phần đáp ứng yêu cầu vào lượng đạt, vì ba lượng trả lời ba câu hỏi khác nhau.
2. Chỉ tính một lần vào một nhóm kiểm soát lượng chính theo quy tắc phân loại đã chốt. Vẫn có thể lưu đồng thời lỗi sai màu và ướt như thuộc tính hoặc mã lỗi, vì nhiều mô tả không có nghĩa là nhiều vật phẩm.
3. Chia kiện mô tả cách tổ chức hàng vật lý; giao một phần làm thay đổi phạm vi thực hiện cam kết ở một đợt. Cần quyền riêng cho phần được bàn giao và trách nhiệm với phần còn lại, không suy từ số thùng.
4. Phải chốt phạm vi “đang giữ tại bàn” có bao gồm kiện chưa rời bàn không. Nếu có, chuyển khay vào kiện chỉ đổi vị trí nội bộ; chỉ trừ khi hàng thực sự ra khỏi phạm vi theo bằng chứng bàn giao.
5. Cần liên kết đúng đơn, phiên bản, dòng, lượng và kiện; bằng chứng vật phẩm đã được đặt vào kiện cùng kết quả xác nhận nội dung thực tế. Ảnh chung khó xác định từng dòng, còn quét đúng không bảo đảm đã đặt đúng kiện.
6. Kiểm kho, giao nhận và thu tiền là ba chuỗi bằng chứng khác nhau. Cần tra nội dung kiện, bàn giao, bằng chứng giao hàng, giao dịch thu và bảng kê nộp tiền; sửa lịch sử kiểm sẽ che nguồn lệch mà không chứng minh khách đã nhận hay đã trả bao nhiêu.

</details>

## Checklist nghiệm thu

- [ ] Mỗi kết quả chốt gắn đúng mã đơn, dòng, phiên bản yêu cầu và phạm vi đợt còn phải thực hiện.
- [ ] Quy tắc SKU, biến thể, lô/serial bắt buộc và quy đổi đơn vị đều kiểm được trên dữ kiện nhận thực tế.
- [ ] Bảng sai lệch tách đạt, thừa, sai, lỗi và chưa xác định; một vật phẩm không bị cộng vào hai nhóm lượng chính.
- [ ] Phép cân nhận đầu, nhận thêm, bàn giao ra và lượng còn giữ khớp; phạm vi có/không gồm kiện tại bàn được nêu rõ.
- [ ] Thử tổng món đủ nhưng sai cơ cấu dòng vẫn bị chặn, không bù thừa SKU này cho thiếu SKU khác.
- [ ] Cùng sự kiện gửi lại không tăng lượng; hai món thật cùng SKU với hai thao tác hợp lệ vẫn được tính đủ.
- [ ] Sửa yêu cầu, cập nhật sai thứ tự hoặc kết nối lại đều đi qua đối soát trước khi mở cổng được quy định.
- [ ] Mỗi ngoại lệ có vị trí giữ hàng, người xử lý và bằng chứng chuyển trách nhiệm; không đóng chỉ bằng thông báo hoàn tất.
- [ ] Tổng lượng gán vào các kiện không vượt lượng đạt và đối chiếu được từng dòng với nội dung thực tế sau đóng.
- [ ] Quyền chia kiện, quyền bàn giao một phần, bằng chứng giao và nghĩa vụ COD được kiểm riêng; không nhân khoản thu theo số kiện.

## 12. Những điểm cần chốt khi phân tích quy trình kho

Trước khi nghiệm thu luồng đối chiếu, cần thống nhất ở mức đủ cụ thể để người vận hành trả lời giống nhau:

- Mốc yêu cầu có hiệu lực và phạm vi lượng còn phải thực hiện, đặc biệt khi đã có đợt xử lý trước.
- Thuộc tính nhận dạng bắt buộc, quy tắc quy đổi đơn vị và tiêu chí loại trừ về tình trạng.
- Ranh giới giữa hàng đang nhận, hàng đã đạt, hàng gán vào kiện và hàng đã bàn giao ra.
- Cách xử lý riêng cho thiếu, thừa, sai, lỗi và chưa xác định; ai được đổi yêu cầu, ai nhận hàng trả lại.
- Quyền ghi nhận phần đạt khác với quyền giao một phần; quy tắc chia kiện khác với tách đợt giao.
- Cách giữ bằng chứng khi quét trùng, sửa kết quả, cập nhật sai thứ tự hoặc mất mạng.
- Liên kết từ kết quả kiểm sang nội dung kiện để phục vụ điều tra giao thiếu, không đánh đồng với bằng chứng giao hàng hay tiền COD.

Nguyên tắc cốt lõi là: **chỉ chuyển hàng sang đóng gói theo đúng lượng và đúng điều kiện đã được chấp nhận cho yêu cầu có hiệu lực; mọi phần chênh lệch vẫn phải có vị trí, bằng chứng và người chịu trách nhiệm**. Một cờ “đủ hàng” không thay thế được việc chứng minh từng dòng đã khớp và từng món ngoài phạm vi đã được xử lý.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây dùng để tra cứu luồng vận hành và định danh; các quyền phê duyệt, lượng và số tiền trong ví dụ vẫn là giả định học tập, không phải quy tắc áp dụng chung.

1. [Microsoft Learn — Pack containers for shipment](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/packing-containers): Tra cứu bước kiểm loại và lượng hàng tại khu đóng gói trước khi gán vào kiện, đóng kiện và chuyển ra khu xuất.
2. [Microsoft Learn — Packing work for packing outbound containers and processing shipments](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/packing-work): Tra cứu cách quản lý phần đã đóng, phần còn chưa đóng và tình huống xuất một phần được cấu hình rõ; không coi chức năng sản phẩm là quyền mặc định của mọi đơn.
3. [GS1 Việt Nam — Mã Công-ten-nơ vận chuyển theo Sê-ri (SSCC)](https://gs1.gov.vn/vi/standards/identify/sscc): Tra cứu định danh đơn vị logistics và liên kết thông tin nội dung, phục vụ phân biệt mã kiện với yêu cầu đơn hàng và truy nguyên qua bàn giao.
