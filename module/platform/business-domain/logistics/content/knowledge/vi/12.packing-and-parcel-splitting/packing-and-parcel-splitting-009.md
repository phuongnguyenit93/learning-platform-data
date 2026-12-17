# Xử lý phát hiện sai hàng sau khi đã in nhãn và đóng kiện

> **Trọng tâm bài học:** Khôi phục sự khớp đúng giữa hàng thực tế, nhu cầu giao, mã kiện và tiền khi phát hiện sai sau đóng gói. **Nguyên tắc cốt lõi:** Giữ đúng phạm vi nghi vấn, bảo toàn lịch sử và chỉ giải phóng kiện sau khi có bằng chứng kiểm hàng, định danh, bàn giao và COD nhất quán; in nhãn mới không tự tạo quyền xuất tiếp.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, nhãn, vận đơn và lần giao để xác định đúng đối tượng cần điều chỉnh.
- Xác định phạm vi giữ và bằng chứng cần có khi sai SKU, thiếu hàng hoặc nghi đổi chéo nhãn.
- Thiết kế quy tắc thay kiện, xử lý nhãn cũ và cổng giải phóng không làm giao trùng hoặc nhân đôi nhu cầu.
- Kiểm chứng chuyển trạng thái bằng nhật ký quét khi gửi lại, cập nhật sai thứ tự và mất kết nối.
- Tính tổng thu COD hợp lệ, nghĩa vụ chưa thu và chênh lệch thu nộp trong tình huống giao một phần.

## 1. Bối cảnh và phạm vi nghiệp vụ

Một kiện đã được đóng và in nhãn chưa chắc đã chứa đúng hàng. Nhân viên có thể phát hiện sai mã hàng khi đối chiếu ảnh đóng gói, sai số lượng khi kiểm cân, hoặc nhãn của hai kiện bị gắn nhầm trong lúc gom hàng. Nếu chỉ sửa màn hình rồi tiếp tục xuất kho, hàng sai vẫn có thể đi theo nhãn hợp lệ. Nếu chỉ thay hàng vật lý mà bỏ qua dữ liệu, kiện đúng hàng lại có thể bị tính thiếu, giao trùng hoặc thu sai tiền.

Trong nghiệp vụ logistics, xử lý sai hàng sau đóng kiện phải khôi phục đồng thời bốn sự khớp đúng:

- **Nhu cầu giao:** mặt hàng và số lượng còn phải giao theo phiên bản đơn được phép thực hiện.
- **Hàng thực tế:** vật phẩm đang nằm trong kiện nào, ở đâu và do bên nào giữ.
- **Định danh vận hành:** mã kiện, nhãn và vận đơn nào còn được sử dụng cho những bước tiếp theo.
- **Nghĩa vụ tài chính:** số tiền cần thu, đã thu và đã đối soát tương ứng với phần hàng được giao.

Bài học thuộc phạm vi BUSINESS_DOMAIN_LOGISTICS, tập trung vào cách kho, điều phối, giao nhận và đối soát phối hợp sửa sai có kiểm soát. Kiến thức phân tích nghiệp vụ cơ bản được giả định đã có. Các ví dụ dùng hàng thông thường, không nguy hiểm, và mọi thao tác điều chỉnh đều được người có trách nhiệm phê duyệt. Bài học không hướng dẫn che giấu sai sót hay làm mất dấu lịch sử bàn giao.

Sau bài học, người học cần xác định được phạm vi phải giữ lại, quyền quyết định mở kiểm và đóng lại kiện, cách xử lý nhãn cũ, điều kiện được xuất tiếp và bộ bằng chứng đủ để nghiệm thu. Quan trọng nhất là không đánh đồng “đã sửa dữ liệu”, “đã sửa hàng” và “đã được phép giao”.

## 2. Phân biệt các đối tượng trước khi sửa

| Đối tượng | Ý nghĩa trong xử lý sai hàng | Điều không được suy diễn |
|---|---|---|
| Đơn hàng | Nhu cầu thương mại được chấp thuận: SKU, số lượng, địa chỉ, giá và điều kiện giao | Sai một kiện không mặc nhiên làm toàn bộ đơn bị hủy |
| Dòng nhu cầu giao | Phần số lượng của một dòng hàng cần hoàn thành | Tạo kiện thay thế không tạo thêm nhu cầu bán hàng |
| Kiện hàng | Đơn vị vật lý được đóng gói, nhận dạng và bàn giao | Mã kiện không tự chứng minh hàng bên trong đúng |
| Nhãn kiện | Thông tin nhận dạng và điều hướng gắn với một phiên bản kiện | In lại không đồng nghĩa nhãn trước đã mất hiệu lực sử dụng |
| Vận đơn | Hồ sơ vận chuyển theo mô hình của đơn vị vận tải | Không mặc định một vận đơn luôn tương ứng đúng một kiện |
| Lần giao | Một lần thực hiện giao đối với phần hàng cụ thể | Giao thất bại một lần không đồng nghĩa hàng đã hoàn về kho |
| Vụ việc sai hàng | Hồ sơ liên kết phát hiện, bằng chứng, quyết định và kết quả sửa | Đóng vụ việc không thay thế xác nhận bàn giao hay chứng từ thu tiền |

Một hãng vận chuyển có thể nhận một vận đơn cho một kiện; hãng khác hỗ trợ nhiều kiện trong cùng một lô. Vì vậy, yêu cầu nghiệp vụ phải nêu quan hệ cụ thể của bên đang tích hợp. Nếu đối tác chỉ quản lý theo từng kiện, hệ thống nội bộ phải giữ được ánh xạ từ nhu cầu đơn sang từng mã vận chuyển tương ứng. Không ép quan hệ một-một chỉ vì biểu mẫu hiện tại có một ô “mã vận đơn”.

### 2.1. Bốn bất biến để đối chiếu

1. Một phần nhu cầu không được đồng thời nằm trong hai kế hoạch giao đang có hiệu lực, trừ khi có quyết định giao bổ sung riêng với lý do rõ ràng.
2. Một mã kiện đã bị thay thế không được dùng để khởi tạo lần bàn giao mới; lịch sử trước đó vẫn phải tra cứu được.
3. Hàng xuất khỏi vị trí tồn kho để thay vào kiện phải có căn cứ dịch chuyển, không được biến mất khỏi tồn chỉ bằng thao tác sửa mô tả kiện.
4. Tiền đã thu không được xóa hoặc tự chuyển thành chưa thu khi đổi kiện; mọi điều chỉnh cần liên kết tới khoản thu gốc và chứng từ phù hợp.

Các bất biến này áp dụng cả khi nhân viên thao tác trên giấy trong thời gian mất kết nối. Có thể chậm đồng bộ, nhưng không thể bỏ quan hệ giữa hàng, người giữ, nhu cầu và tiền.

## 3. Phát hiện sai: giữ đúng phạm vi trước khi kết luận

Phát hiện ban đầu thường là **nghi vấn**, chưa phải kết luận cuối cùng. Cân nặng lệch có thể do sai hàng, thiếu hàng hoặc sai thông tin bao bì; ảnh chụp khó đọc không đủ để kết luận một SKU cụ thể đang nằm trong kiện. Hệ thống cần cho phép giữ kiện để kiểm tra ngay cả khi chưa xác định được nguyên nhân.

| Nơi phát hiện | Việc cần làm trước | Phạm vi phải xem xét |
|---|---|---|
| Bàn đóng gói, chưa đưa vào khu xuất | Đặt giữ kiện, ghi lý do và vị trí, tách khỏi luồng xuất | Kiện nghi vấn và những kiện có khả năng bị tráo nhãn cùng lượt |
| Khu chờ xuất, chưa xác nhận bàn giao | Chặn đưa lên bảng kê mới hoặc khóa phần kiện trên bảng kê chưa chốt | Kiện, nhãn và dòng bàn giao liên quan |
| Đã có xác nhận bên vận tải nhận | Đề nghị giữ hoặc thu hồi qua đầu mối được phép, chờ phản hồi cụ thể | Kiện đang trong quyền quản lý của đối tác; không giả lập hàng còn ở kho |
| Đã chuyển qua trung chuyển | Xác định vị trí gần nhất có bằng chứng và đơn vị đang giữ | Chuỗi bàn giao, không chỉ lần quét mới nhất |
| Đã giao cho người nhận | Mở quy trình sai hàng sau giao: xác minh, thu hồi, đổi hoặc hoàn theo chính sách | Bằng chứng giao hàng, phản ánh của người nhận, hàng thu hồi và tiền |

**Giữ một kiện không nhất thiết giữ cả đơn.** Kho có thể cho phần hàng đúng tiếp tục nếu điều kiện giao một phần đã được chấp thuận, các kiện nhận dạng độc lập và số tiền cần thu của từng phần đã được xác định. Ngược lại, phải giữ cả nhóm khi chưa biết hai nhãn có bị đổi chéo hay không, khi hàng được cam kết giao đồng bộ, hoặc khi không thể tách nghĩa vụ COD một cách được chấp thuận.

Ví dụ, hai kiện đứng cạnh nhau bị nghi đổi nhãn. Chỉ giữ kiện bị phát hiện trước là chưa đủ: kiện còn lại có thể mang đúng nhãn nhưng chứa hàng của kiện thứ nhất. Phạm vi giữ phải theo quan hệ nghi vấn, không chỉ theo chiếc mã mà nhân viên vừa quét.

### 3.1. Dữ liệu tối thiểu khi ghi nhận

- Mã vụ việc, nguồn phát hiện và thời điểm phát hiện.
- Mã đơn, kiện, vận đơn và dòng hàng bị nghi vấn nếu đã biết.
- Vị trí vật lý, người đang giữ và trạng thái bàn giao gần nhất có bằng chứng.
- Dấu hiệu sai: ảnh, cân nặng, kết quả đếm, phản ánh từ bên nhận hoặc đối chiếu chứng từ.
- Phạm vi tạm giữ, người thực hiện và người có quyền quyết định bước tiếp theo.
- Những thông tin chưa xác minh, được ghi rõ là chưa xác minh.

Không yêu cầu nhân viên chọn nguyên nhân cuối cùng mới được giữ kiện. Nhưng trước khi kết luận đã khắc phục, phải xác định được sai ở hàng thực tế, ở nhãn, ở dữ liệu hay ở nhiều nơi cùng lúc.

## 4. Phân loại sai để chọn đúng cách xử lý

| Nhóm sai | Dấu hiệu minh họa | Cách xử lý chủ đạo | Rủi ro nếu sửa sai cách |
|---|---|---|---|
| Sai SKU hoặc biến thể | Đặt bình màu xanh, đóng bình màu đỏ | Kiểm tra thực tế, thay đúng hàng và ghi nhận dịch chuyển | Coi bằng giá là tương đương rồi giao sai cam kết |
| Thiếu hoặc thừa số lượng | Đặt ba quyển, kiện chứa hai hoặc bốn | Đếm lại, điều chỉnh nội dung và tồn liên quan | Sửa số lượng đơn để hợp thức hóa lượng đã đóng |
| Sai số sê-ri hoặc lô cần quản lý | Đúng tên hàng nhưng không đúng định danh được phân bổ | Xác minh quy tắc phân bổ và khả năng thay thế được chấp thuận | Mất truy vết bảo hành hoặc thu hồi |
| Gắn nhầm nhãn | Nội dung kiện A khớp đơn B | Giữ toàn bộ nhóm nghi vấn, đối chiếu và lập lại liên kết đúng | Chỉ đổi tên người nhận trên một nhãn, để kiện kia tiếp tục sai |
| Dữ liệu nội dung sai nhưng hàng đúng | Người đóng chọn nhầm mã trên màn hình | Xác minh thực tế và sửa bản ghi có lịch sử | Mở kiện không cần thiết hoặc điều chỉnh tồn hai lần |
| Đơn đã đổi sau khi đóng | Người mua đổi mặt hàng nhưng bản đóng gói theo phiên bản cũ | Xác nhận phiên bản đơn được phép, đánh giá lại giao và tiền | Nhầm thay đổi thương mại với lỗi thao tác kho |
| Không đủ bằng chứng xác định | Ảnh mờ, nhãn khó đọc, cân lệch chưa rõ | Giữ chờ kiểm có trách nhiệm và thời hạn xử lý | Giải phóng hàng bằng suy đoán |

Hàng thay thế chỉ hợp lệ khi đúng yêu cầu hiện hành hoặc có quyết định thay thế được chấp thuận. Nhân viên kho không được tự đổi sang SKU khác chỉ vì cùng giá, dễ lấy hơn hay không còn hàng đúng. Trường hợp thiếu hàng phải chuyển thành quyết định nghiệp vụ: chờ hàng, giao phần có sẵn, thay thế được chấp thuận hoặc hủy phần chưa thực hiện.

## 5. Luồng xử lý chuẩn và điều kiện chuyển bước

```mermaid
flowchart TD
    A[Phát hiện hoặc nhận phản ánh sai hàng] --> B[Giữ phạm vi nghi vấn và ghi bằng chứng]
    B --> C{Ai đang giữ hàng?}
    C -->|Kho còn giữ| D[Kiểm tra có phê duyệt]
    C -->|Đối tác đang giữ| E[Yêu cầu giữ hoặc thu hồi theo thẩm quyền]
    E --> F{Có xác nhận nhận lại hàng?}
    F -->|Chưa| G[Theo dõi ngoại lệ, chưa cho đóng lại tại kho]
    F -->|Có| D
    C -->|Đã giao| H[Xử lý sai hàng sau giao và phương án đổi hoàn]
    D --> I[Chốt sai lệch và phương án sửa]
    I --> J[Điều chỉnh hàng, nội dung, nhãn và tiền liên quan]
    J --> K[Kiểm tra độc lập và đối chiếu bàn giao]
    K --> L{Đủ điều kiện giải phóng?}
    L -->|Chưa| B
    L -->|Đủ| M[Xuất tiếp phần hợp lệ và đóng vụ việc có bằng chứng]
```

Sơ đồ tách yêu cầu thu hồi khỏi kết quả nhận lại. Một tin “đã gửi yêu cầu giữ” không cho phép kho ghi kiện đã về, cũng không làm mất trách nhiệm của bên đang giữ. Nếu hàng đã giao, không đưa trạng thái lùi về “đang đóng gói” để xử lý cho tiện. Phải giữ kết quả giao thực tế rồi liên kết hồ sơ đổi hoặc hoàn.

### 5.1. Trạng thái kiện và trạng thái vụ việc không phải một

Một kiện có thể đã được bàn giao cho đối tác nhưng đang có vụ việc sai hàng mở. Ngược lại, vụ việc có thể đã kết luận báo nhầm và đóng lại trong khi kiện vẫn chờ chuyến xuất. Vì vậy nên biểu diễn riêng:

- **Trạng thái vận hành của kiện:** đang đóng, đã đóng, sẵn sàng xuất, đã bàn giao, đang giao, đã giao, đang hoàn hoặc đã nhận hoàn theo quy trình thực tế.
- **Tình trạng giữ:** không giữ hoặc đang giữ, kèm lý do, phạm vi, chủ sở hữu và quyết định giải phóng.
- **Trạng thái vụ việc:** mới ghi nhận, đang xác minh, chờ quyết định, đang khắc phục, chờ kiểm tra, đã đóng.

Tên trạng thái có thể thay đổi theo doanh nghiệp. Điều bắt buộc là quét “đã đóng” đến muộn không được tự gỡ lệnh giữ, và đóng vụ việc không tự tạo xác nhận “đã giao”.

## 6. Kiểm tra, mở kiểm và đóng lại có trách nhiệm

Việc mở kiểm phải theo quy trình được phép của đơn vị đang giữ hàng. Trước khi mở, người xử lý ghi nhận tình trạng bên ngoài, mã kiện, nhãn đang gắn và người tham gia. Nếu kiện thuộc quyền quản lý của đối tác, cần thống nhất đầu mối và bằng chứng bàn giao hoặc kiểm tra; không tự ghi nhận đã tiếp quản.

Trong kiểm tra, đối chiếu từng dòng hàng với yêu cầu được phép thực hiện: SKU, biến thể, số lượng và định danh chi tiết nếu thuộc phạm vi quản lý. Ảnh hoặc biên bản nên chỉ ra kết quả kiểm chứ không chỉ chụp một thùng đã mở. Dữ liệu người nhận chỉ được hiển thị cho người cần xử lý; ảnh dùng cho kiểm hàng không nên chứa thông tin cá nhân không cần thiết.

Sau khi xác nhận sai, tách ba luồng vật lý:

1. **Hàng đúng giữ lại:** vẫn được tính vào phần nhu cầu đang thực hiện, không nhập rồi xuất lại giả tạo nếu thực tế không có dịch chuyển tương ứng.
2. **Hàng sai lấy ra:** chuyển tới vị trí chờ kiểm nhận phù hợp, xác nhận mã và tình trạng trước khi quyết định nhập lại tồn có thể bán.
3. **Hàng đúng lấy bổ sung:** xuất theo căn cứ thay thế hoặc điều chỉnh đóng gói; phải giữ liên kết với vụ việc và phần nhu cầu cần hoàn thành.

Không coi mọi hàng lấy khỏi kiện là tồn bán được ngay. Thiếu nhận dạng, hư hỏng, mất phụ kiện hoặc chưa có người kiểm nhận là lý do giữ ở khu chờ xử lý. Chỉ sau khi đủ điều kiện của quy trình tồn kho mới tăng tồn khả dụng.

### 6.1. Giữ mã kiện hay cấp mã thay thế?

Đây là lựa chọn theo chính sách định danh, không có một đáp án áp dụng cho mọi kho.

| Phương án | Khi có thể áp dụng | Quan hệ bắt buộc giữ |
|---|---|---|
| Giữ mã kiện, tạo phiên bản nội dung mới | Chính sách cho phép và đối tác có thể phân biệt phiên bản đã được xác nhận | Nội dung trước/sau, nhãn đang hiệu lực, người duyệt và kết quả kiểm tra |
| Hủy hiệu lực xuất tiếp của mã cũ, tạo kiện mới | Đổi đơn vị đóng gói, nhãn cũ đã phát tán hoặc cần định danh tách biệt để tránh nhầm | Mã thay thế cho mã nào, phần nhu cầu được chuyển, lý do và bằng chứng |
| Tách một kiện thành nhiều kiện mới | Phương án giao thay đổi và được chấp thuận | Phân bổ số lượng, cước và tiền cần thu cho từng kiện mới, không nhân đôi |

“Hủy hiệu lực” ở đây là chặn sử dụng cho các thao tác tương lai thuộc phạm vi đã quyết định. Không xóa kiện cũ, không xóa quét cũ và không giả định rằng việc hủy trên hệ thống nội bộ đã hủy dịch vụ ở phía hãng vận chuyển. Nếu hãng đã nhận yêu cầu tạo vận đơn hoặc đã tính phí, cần theo dõi riêng xác nhận hủy hay điều chỉnh của hãng.

## 7. Xử lý nhãn, bảng kê và lịch sử sự kiện

### 7.1. In lại nhãn chưa phải hoàn tất điều chỉnh

Quy trình cần phân biệt **in lại cùng thông tin** và **phát hành nhãn cho nội dung hoặc định danh mới**. Bản in lại dùng khi nhãn hỏng có thể giữ nguyên mã nếu quy tắc cho phép; phát hành cho kiện thay thế có thể cần mã mới. Cả hai đều cần biết bản nào được phép dùng ở lần xuất tiếp theo.

Bộ điều kiện trước khi giải phóng gồm:

- Mã đọc được trên kiện vật lý khớp đúng hồ sơ được duyệt.
- Không còn nhãn cũ gây nhầm hướng trên kiện được xuất; xử lý nhãn theo quy trình kho đã phê duyệt.
- Mã cũ bị chặn tại bước có nguy cơ tạo bàn giao hoặc giao trùng, nhưng vẫn tra được lịch sử.
- Bảng kê chưa chốt đã được cập nhật; bảng kê đã chốt được điều chỉnh bằng bản ghi bổ sung hoặc quy trình sửa có lưu vết.
- Đối tác đã xác nhận các thay đổi bắt buộc ở phía họ, hoặc kiện tiếp tục giữ nếu chưa đủ căn cứ xuất.

Không dùng một ảnh chụp nhãn mới để thay thế kết quả quét kiểm cuối. Nhãn đúng đặt cạnh kiện sai vẫn tạo ra ảnh có vẻ hợp lệ.

### 7.2. Sự kiện tối thiểu để tái dựng việc sửa sai

Mỗi sự kiện cần định danh sự kiện, đối tượng liên quan, thời điểm thực hiện, thời điểm hệ thống nhận, người hoặc thiết bị ghi nhận, địa điểm và căn cứ của hành động. Với sự kiện điều chỉnh, bổ sung mã vụ việc và phiên bản quyết định được áp dụng.

Ví dụ nhật ký minh họa, không phải mẫu API bắt buộc:

```text
EV-401 | K-02 | PACKED       | nội dung v1 | thực hiện 08:45 | nhận 08:45
EV-402 | K-02 | HOLD         | SC-88       | thực hiện 08:52 | nhận 08:52
EV-403 | K-02 | VERIFIED     | sai SKU     | thực hiện 09:00 | nhận 09:00
EV-404 | K-03 | REPLACED_FOR | K-02        | thực hiện 09:15 | nhận 09:15
EV-405 | K-03 | RELEASED     | nội dung v1 | thực hiện 09:25 | nhận 09:25
```

`REPLACED_FOR` biểu thị quan hệ thay thế trong ví dụ; nó không tự xác nhận đã giao. Một quét bàn giao hợp lệ vẫn phải xuất hiện nếu kiện thực sự rời kho.

### 7.3. Quét trùng, cập nhật sai thứ tự và mất kết nối

| Tình huống | Quy tắc nghiệp vụ | Bằng chứng nghiệm thu |
|---|---|---|
| Cùng một sự kiện gửi lại nhiều lần | Lưu nhận biết gửi lại; không tăng số kiện, lượng hàng hoặc tiền thu thêm | Một kết quả nghiệp vụ, các lần nhận lại tra cứu được |
| Hai lần quét khác nhau cùng mã | Kiểm tra loại thao tác và bối cảnh; không loại tất cả chỉ vì trùng mã kiện | Phân biệt quét kiểm, bàn giao và lần giao thực sự khác nhau |
| Quét đóng gói cũ đến sau lệnh giữ | Ghi nhận lịch sử, không tự gỡ giữ hoặc phục hồi nhãn đã thay thế | Trạng thái hiện hành vẫn bị chặn theo quyết định có hiệu lực |
| Quét bàn giao theo nhãn cũ sau khi có kiện thay | Đưa vào ngoại lệ để xác minh vật lý và trách nhiệm | Không tự gán cho kiện mới chỉ vì cùng đơn |
| Thiết bị mất mạng lúc sửa kiện | Dùng phương thức ghi nhận dự phòng đã được cho phép; giữ đối tượng chưa chứng minh đủ điều kiện | Nhật ký dự phòng, người xác nhận, mốc đồng bộ và kết quả đối chiếu |
| Giải phóng được ghi trên máy chưa nhận lệnh giữ | Không coi màn hình cũ là thẩm quyền vượt quyết định giữ | Lệnh bị từ chối hoặc chuyển duyệt sau khi đối chiếu trạng thái hiệu lực |

Không thể sắp xếp trạng thái chỉ bằng thời điểm máy chủ nhận bản tin. Thời gian trên thiết bị cũng có thể sai, nên khi hai sự kiện mâu thuẫn cần xét trình tự đã được chứng minh, phiên bản hồ sơ, chứng từ bàn giao và quyền của người thực hiện. Nếu chưa đủ bằng chứng, giữ ngoại lệ để xác minh thay vì tự chọn bản tin đến cuối.

Trong thời gian mất kết nối, phương án dự phòng phải được doanh nghiệp quy định từ trước. Bài học này không mặc định cho phép xuất hàng ngoại tuyến. Nếu điều kiện kiểm soát không bảo đảm loại được nhãn cũ hoặc xác định số tiền cần thu, lựa chọn an toàn về nghiệp vụ là giữ kiện chờ đối chiếu.

## 8. Quyền quyết định và cổng giải phóng kiện

| Vai trò | Trách nhiệm chính | Không được thay thế bằng |
|---|---|---|
| Người phát hiện | Ghi nghi vấn, giữ đúng phạm vi trong thẩm quyền, bảo toàn bằng chứng | Tự kết luận mọi nguyên nhân và tự xóa lỗi |
| Người kiểm hàng | Xác nhận hàng thực tế, lượng sai và tình trạng | Chỉ đọc nội dung khai báo trên hệ thống |
| Quản lý kho hoặc người được ủy quyền | Duyệt phương án sửa, kiểm soát hàng và giải phóng theo quyền | Chỉ đạo miệng không có căn cứ truy lại |
| Điều phối vận chuyển | Làm rõ bên đang giữ, cập nhật phương án vận chuyển và bảng kê | Ghi “đã thu hồi” ngay khi gửi yêu cầu |
| Bộ phận quản lý đơn | Phê duyệt thay đổi thương mại, thay SKU hoặc giao một phần khi cần | Kho tự sửa giá và số lượng đặt |
| Thu ngân, đối soát | Xác nhận nghĩa vụ thu, khoản thu và chênh lệch | Cân nặng hoặc trạng thái kiện |

Với sai lệch có rủi ro cao theo chính sách, người kiểm tra cuối phải khác người sửa. Đơn vị nhỏ có thể bố trí người có quyền rà soát sau bằng chứng, nhưng không nên tuyên bố “kiểm tra độc lập” khi một người tự xác nhận toàn bộ. Quy tắc phân quyền phải phản ánh cách vận hành thực tế.

### 8.1. Cổng giải phóng gồm sáu nhóm kiểm tra

1. **Đơn:** biết rõ phiên bản nhu cầu được thực hiện; thay thế hàng và giao một phần đã được phép nếu có.
2. **Vật lý:** hàng thực tế đã kiểm đúng; vật tư đóng gói phù hợp với hàng; kết quả đóng lại có bằng chứng.
3. **Định danh:** mã kiện, nhãn, nội dung và vận đơn tương ứng; mã cũ không còn tạo được thao tác xuất mới ngoài phương án được duyệt.
4. **Tồn kho:** hàng lấy ra và hàng thêm vào đã có ghi nhận thích hợp; không tăng tồn khả dụng của hàng chờ kiểm.
5. **Bàn giao:** bảng kê và đầu mối nhận hàng khớp; không tồn tại hai bên cùng được ghi đang giữ cùng kiện do lỗi điều chỉnh.
6. **Tiền:** số tiền cần thu được phân bổ đúng; khoản đã thu không bị nhân đôi hoặc mất liên kết khi thay kiện.

Nếu một nhóm chưa đạt, phải nêu rõ ai đang xử lý và phần nào còn giữ. Không dùng trạng thái “đã sửa” chung chung để che một điều kiện chưa hoàn tất.

## 9. Ví dụ hoàn chỉnh: sai hàng trong kiện thứ hai

### 9.1. Dữ kiện và giả định vận hành

Đơn `DH-48126` gồm hai dòng. Cước đã được thanh toán riêng, không thu thêm khi giao và không đưa vào các phép tính bên dưới.

| Dòng hàng | Nhu cầu | Đơn giá | Thành tiền | Kiện ban đầu |
|---|---:|---:|---:|---|
| Sổ A5, SKU `SO-A5` | 2 quyển | 60.000 đồng | 120.000 đồng | `K-01` |
| Bình nước xanh, SKU `BINH-X` | 1 chiếc | 180.000 đồng | 180.000 đồng | `K-02` |
| Tổng | | | **300.000 đồng** | |

Đơn được phép giao một phần và thu theo từng kiện đúng nội dung. Đối tác trong tình huống hỗ trợ một hồ sơ vận chuyển `VD-48126` chứa nhiều kiện và có bằng chứng giao, thu tiền theo từng kiện. Đây là giả định riêng của bài, phải kiểm tra lại khi áp dụng cho đối tác khác.

Sau khi in nhãn và đóng hai kiện, kiểm tra phát hiện `K-02` thực tế chứa một cốc `COC-T`, không phải bình `BINH-X`. Hai mặt hàng tình cờ cùng giá 180.000 đồng; điều đó không làm cốc trở thành hàng thay thế hợp lệ. `K-01` đã được kiểm đúng và chưa có bằng chứng liên quan đến lỗi nhãn chéo. Cả hai kiện vẫn ở kho, chưa có xác nhận bàn giao.

### 9.2. Quyết định xử lý

- Mở vụ việc `SC-88`, giữ `K-02` và kiểm tra phạm vi liên quan. Sau xác minh không có dấu hiệu đổi nhãn với `K-01`, giữ riêng `K-02`.
- Cho `K-01` tiếp tục xuất nếu cổng giải phóng của kiện này đạt; số tiền cần thu của nó vẫn là 120.000 đồng.
- Theo chính sách của kho trong tình huống, mọi kiện phải đóng lại sau lỗi sai SKU được cấp mã thay thế. Tạo `K-03` thay `K-02`, không dùng thêm như một kiện giao bổ sung.
- Kiểm nhận cốc lấy ra; chuyển vào vị trí chờ kiểm rồi mới quyết định nhập lại tồn khả dụng. Lấy một bình đúng SKU, ghi dịch chuyển phù hợp và đóng vào `K-03`.
- Chuyển phần nhu cầu một bình và nghĩa vụ thu 180.000 đồng từ kế hoạch của `K-02` sang `K-03`. Không tạo thêm dòng bán hàng và không tăng tổng COD lên 480.000 đồng.
- Chặn `K-02` cho bước xuất tiếp, giữ quan hệ thay thế và lịch sử; cập nhật bảng kê chưa chốt từ `K-02` sang `K-03`.
- Kiểm độc lập nội dung và nhãn `K-03`, xác nhận đủ điều kiện rồi mới cho bàn giao.

### 9.3. Đối chiếu số lượng trước và sau

| Góc nhìn | Trước phát hiện | Sau khắc phục hợp lệ |
|---|---|---|
| Nhu cầu sổ | 2 quyển | Vẫn 2 quyển, trên `K-01` |
| Nhu cầu bình | 1 chiếc | Vẫn 1 chiếc, chuyển sang `K-03` |
| Cốc trong luồng giao | Có 1 chiếc sai trong `K-02` | Không còn trong kế hoạch giao của đơn này |
| Kiện được phép xuất | `K-01`, `K-02` trước khi biết lỗi | `K-01`, `K-03` sau kiểm tra và duyệt |
| Mã lịch sử cần tra | `K-01`, `K-02` | Cả ba mã; `K-02` chỉ còn vai trò lịch sử theo phạm vi thay thế |
| Tổng tiền cần thu | 300.000 đồng | Vẫn 300.000 đồng |

Số lượng mã kiện từng tồn tại là ba, nhưng số kiện hợp lệ cần giao trong phương án sau sửa là hai. Báo cáo năng suất đóng gói có thể ghi nhận thêm lượt đóng lại, trong khi báo cáo hoàn thành đơn không được cộng thêm hàng đã bán. Cần nêu rõ mỗi chỉ tiêu đang đếm mã, lượt thao tác hay kiện thực sự giao.

### 9.4. Nhánh giao một phần và COD

Lần giao đầu, `K-01` được giao thành công và thu 120.000 đồng. Người nhận chưa nhận `K-03`, nên lần giao của kiện đó thất bại. Kết quả đúng ở thời điểm này là:

- Đã giao 2 quyển sổ, còn phải xử lý giao 1 bình.
- Đã thu 120.000 đồng, còn nghĩa vụ thu 180.000 đồng nếu phần bình tiếp tục được giao theo đơn.
- Chưa được kết luận thiếu quỹ 180.000 đồng vì chưa có khoản thu thực tế tương ứng.
- `K-03` có một lần giao thất bại; không được ghi đã hoàn kho nếu chưa nhận lại.

Lần sau, `K-03` giao thành công, có bằng chứng nhận và biên nhận thu 180.000 đồng. Tổng thu thực tế hợp lệ của đơn là 300.000 đồng. Bản tin khoản thu 180.000 đồng bị gửi lại một lần với cùng mã biên nhận, làm dữ liệu thô cộng được 480.000 đồng. Đối soát phải nhận diện gửi lại và giữ tổng khoản thu duy nhất là 300.000 đồng, không lấy số tổng thô làm công nợ.

Trong ví dụ này không có phí khấu trừ hay điều chỉnh được duyệt. Nếu tiền thực nộp theo chứng từ chỉ là 290.000 đồng, chênh lệch cần xử lý là:

```text
Khoản thu thực tế hợp lệ: 120.000 + 180.000 = 300.000 đồng
Tiền thực nộp được xác nhận:                   290.000 đồng
Chênh lệch chưa giải trình:                    10.000 đồng
```

Đó là chênh lệch thu nộp, không phải lỗi số lượng kiện. Không sửa COD của `K-03` còn 170.000 đồng để làm bảng cân. Khi chưa xác định nguyên nhân, giữ khoản chênh lệch mở với người chịu trách nhiệm xác minh; không kết luận người giao đã chiếm dụng chỉ dựa trên một dòng thiếu tiền.

### 9.5. Nhánh sự kiện cũ đến muộn

Sau khi `K-03` được giải phóng, thiết bị cũ đồng bộ một quét “đã đóng `K-02`” thực hiện trước lúc phát hiện lỗi. Hệ thống vẫn lưu sự kiện để tái dựng hoạt động, nhưng không phục hồi quyền xuất của `K-02`. Nếu tiếp đó xuất hiện bản quét bàn giao mang mã cũ, phải xác minh có kiện vật lý nào thực sự rời kho, ai đã nhận và bảng kê nào được dùng. Không tự chuyển quét đó thành bàn giao `K-03`.

### 9.6. Sản phẩm mẫu bàn giao và cơ sở thiết kế

Bộ hồ sơ dưới đây là đầu ra nghiệp vụ cho nhánh xử lý thành công: hai kiện đã giao, hai khoản thu đã đối chiếu và tiền nộp đủ 300.000 đồng. Nhánh nộp thiếu 10.000 đồng ở mục 9.4 là trường hợp thay thế để kiểm thử, không cộng thêm vào nhánh thành công này. Bảng số lượng mục 9.3 cùng các tiêu chí AC-01 đến AC-12 ở mục 10 là phần kiểm chứng của bộ hồ sơ.

| Thành phần đầu ra | Nội dung phải ghi nhận cho `DH-48126` |
|---|---|
| Hồ sơ sai hàng | `SC-88`: sai SKU trong `K-02`, hàng vẫn tại kho lúc phát hiện; phạm vi giữ đã xác minh không bao gồm `K-01` |
| Quan hệ thay thế | `K-03` thay `K-02` cho đúng 1 bình `BINH-X`; `K-02` không có phần nhu cầu/COD hiệu lực để xuất tiếp; lịch sử `K-02` vẫn truy vấn được |
| Đối chiếu vật lý và tồn | Có kết quả kiểm 1 bình trong `K-03`, ghi nhận xuất bình bổ sung; cốc lấy ra có vị trí chờ kiểm và người nhận, chỉ nhập tồn khả dụng nếu kiểm đạt |
| Định danh và bàn giao | `VD-48126` liên kết các kiện hiệu lực `K-01`, `K-03`; bảng kê cập nhật, nhãn cũ không dùng để xuất; có xác nhận bàn giao thực tế cho từng kiện |
| Giao nhận | Bằng chứng giao 2 sổ của `K-01`; `K-03` có một lần thất bại và lần sau thành công với bằng chứng riêng, không biến lần thất bại thành hoàn kho |
| COD và kết thúc | Hai biên nhận duy nhất 120.000 và 180.000 đồng; tổng thu/nộp 300.000 đồng; bản gửi lại không cộng tiền; người có quyền xác nhận đủ điều kiện đóng `SC-88` |

Các quyết định thiết kế chính và lý do:

1. **Tách giữ kiện khỏi trạng thái vận hành:** Kho vẫn biết kiện ở đâu và ai giữ trong khi chặn xuất, nên không cần bịa trạng thái hoàn kho để ngăn giao sai.
2. **Chuyển phân bổ thay vì thêm nhu cầu:** Quan hệ `K-02 → K-03` giữ tổng một bình và tổng COD 300.000 đồng, đồng thời cho phép truy ngược nhãn từng được phát hành.
3. **Đối chiếu theo từng kiện, lần giao và biên nhận:** Bằng chứng giao một phần không hoàn thành cả đơn; gửi lại biên nhận không tạo tiền mới. Nhờ vậy phân biệt được 180.000 đồng chưa thu với 10.000 đồng đã thu nhưng nộp thiếu.
4. **Giữ quyết định hiện hành khi có bản tin cũ:** Nhật ký vẫn chứa quét đóng `K-02` đến muộn, nhưng quyền xuất đã bị thay thế không phục hồi. Quét bàn giao mã cũ hoặc mất kết nối được giữ ở ngoại lệ để xác minh, không tự gán sang `K-03`.

Các mã `K-*` là định danh nội bộ minh họa, không mặc định là SSCC. Nếu doanh nghiệp dùng SSCC trên nhãn logistics, phải áp dụng thêm quy tắc cấp và quản lý định danh của GS1, không suy ra rằng quyền sửa mã nội bộ cho phép giữ mọi mã tiêu chuẩn.

## 10. Bộ tiêu chí nghiệm thu theo tình huống

Các tiêu chí sau dùng tên trạng thái của bài để minh họa. Khi triển khai, cần ánh xạ sang thuật ngữ của kho và hãng vận chuyển, nhưng giữ nguyên ý nghĩa nghiệp vụ.

| Mã | Cho trước | Khi | Kết quả phải quan sát được |
|---|---|---|---|
| AC-01 | Kiện đã đóng, chưa bàn giao, có nghi vấn sai SKU | Nhân viên có quyền đặt giữ | Kiện bị chặn xuất trong phạm vi được quyết định; lưu lý do, người và bằng chứng ban đầu |
| AC-02 | Hai kiện có khả năng đổi nhãn cho nhau | Chỉ một kiện được kiểm đúng | Kiện còn lại không tự được giải phóng; phạm vi nghi vấn phải được xác minh đầy đủ |
| AC-03 | `K-02` thay bằng `K-03` theo quyết định hợp lệ | Chuyển phần nhu cầu và COD | Một bình chỉ nằm trong một kế hoạch giao hiệu lực; tổng COD vẫn 300.000 đồng |
| AC-04 | Nhãn cũ đã bị chặn cho xuất tiếp | Có người quét mã cũ tại điểm bàn giao | Không tạo thêm bàn giao hợp lệ; hiện hướng xử lý ngoại lệ, vẫn tra được lịch sử |
| AC-05 | Kiện đang giữ vì sai hàng | Bản tin đóng gói cũ đến sau | Không gỡ giữ, không phục hồi nội dung cũ thành hiện hành |
| AC-06 | Một xác nhận kiểm hàng đã được tiếp nhận | Thiết bị gửi lại cùng sự kiện | Không sinh thêm lượt nhập xuất tồn hoặc thêm kiện |
| AC-07 | Đã gửi đề nghị thu hồi kiện đang do hãng giữ | Chưa có bằng chứng nhận lại | Kho không được nhận trạng thái đã về chỉ vì đề nghị đã gửi |
| AC-08 | `K-01` giao xong, `K-03` giao thất bại | Tổng hợp hoàn thành và tiền | Đơn giao một phần, đã thu 120.000 đồng; chưa ghi thiếu quỹ 180.000 đồng chưa thu |
| AC-09 | Hai khoản thu duy nhất tổng 300.000 đồng | Khoản 180.000 đồng gửi lại cùng biên nhận | Tổng hợp lệ vẫn 300.000 đồng; lần gửi lại truy vết được |
| AC-10 | Hàng sai lấy ra chưa qua kiểm nhận | Người xử lý đóng xong kiện thay | Hàng sai chưa tự tăng tồn khả dụng; có vị trí và người chịu trách nhiệm |
| AC-11 | Hàng đã giao với bằng chứng hợp lệ | Xác nhận giao sai hàng | Giữ lịch sử giao, mở xử lý sau giao; không đổi ngược thành chưa xuất kho |
| AC-12 | Thiết bị chưa đồng bộ quyết định giữ | Người dùng yêu cầu giải phóng trên dữ liệu cũ | Không xuất chỉ dựa vào trạng thái cũ; đối chiếu hiệu lực hoặc giữ ngoại lệ theo quy trình |

Nghiệm thu cần bao gồm quan sát hàng và chứng từ, không chỉ xem trạng thái giao diện. Ví dụ AC-03 phải kiểm cả kế hoạch giao, bảng kê, phân bổ COD và khả năng quét mã cũ. Màn hình hiện `K-03` không đủ chứng minh `K-02` không còn được đưa vào một bảng kê khác.

## 11. Những quyết định phải chốt trước khi đưa vào vận hành

- Ai có quyền giữ kiện ngay khi có nghi vấn, và ai được gỡ giữ sau mỗi loại sai lệch?
- Trường hợp nào giữ mã kiện, trường hợp nào cấp mã mới, và đối tác có chấp nhận sửa định danh hoặc nội dung sau khi tạo vận đơn không?
- Đã gửi thông tin vận đơn nhưng chưa bàn giao vật lý thì cần xác nhận hủy hay sửa ở phía nào?
- Khi nghi đổi nhãn, phạm vi kiểm tra được xác định bằng ca đóng gói, vị trí hay nhóm kiện nào? Ai chịu trách nhiệm chứng minh phạm vi đã đủ?
- Có được giao phần hàng đúng trước không? Nếu được, người nhận đã chấp thuận chưa và COD từng phần được phân bổ ra sao?
- Tài liệu nào chứng minh nhận lại từ đối tác? Chỉ quét vào kho có đủ hay cần đối chiếu bảng kê và tình trạng kiện?
- Khi mất kết nối, được phép làm những bước nào; bước nào phải chờ? Ai chịu trách nhiệm nhập lại và đối chiếu hồ sơ dự phòng?
- Nếu không còn hàng đúng để thay, thời hạn chờ và đầu mối quyết định hủy, đổi hoặc giao một phần là gì?
- Sai hàng sau giao được nối với đơn đổi trả nào, và số tiền đã thu được hoàn hoặc điều chỉnh theo chứng từ nào?

Các câu trả lời phải được chuyển thành quy tắc vận hành có người chịu trách nhiệm. Không để nhân viên tự đoán mỗi ca, nhưng cũng không dựng quy tắc cứng trái khả năng của đối tác.

## 12. Chỉ tiêu theo dõi để phát hiện sửa chưa dứt điểm

| Chỉ tiêu | Cách hiểu hữu ích | Điều cần tránh |
|---|---|---|
| Số vụ sai hàng sau đóng | Đếm vụ việc theo nguyên tắc gộp đã định, phân loại nguyên nhân | Đếm mỗi bản tin gửi lại thành một vụ |
| Thời gian giữ đến quyết định | Đo từ lúc giữ có hiệu lực đến quyết định được duyệt | Gộp mọi ca chờ khách, chờ hãng, chờ hàng mà không phân loại |
| Số kiện xuất bằng mã đã thay thế | Ngoại lệ cần điều tra, không phải năng suất xuất hợp lệ | Cộng vào số kiện giao của đơn rồi chỉ loại ở cuối tháng |
| Tỷ lệ phải sửa lần hai | Cho biết hiệu quả kiểm tra trước giải phóng | Xóa vụ cũ rồi tạo vụ mới để tỷ lệ trông thấp |
| Chênh lệch tiền của ca sửa kiện | Phân biệt chưa thu, đã thu chưa nộp và điều chỉnh được duyệt | Gộp mọi số tiền chưa vào tài khoản thành mất tiền |
| Hàng lấy ra chờ kiểm quá hạn | Cho biết tồn bị giữ và nguy cơ thất lạc | Nhập toàn bộ vào tồn bán được để giảm báo cáo chờ |

Thời hạn xử lý và ngưỡng cảnh báo do doanh nghiệp quy định theo cam kết vận hành. Khi báo cáo chậm, cần chỉ rõ thời gian nằm ở khâu kiểm hàng, phê duyệt, đối tác hay đối soát; không quy mọi thời gian giữ cho nhân viên đóng gói.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Coi quét đúng nhãn là bằng chứng hàng bên trong đúng | Nhãn chỉ nhận dạng; kiện có thể vẫn chứa sai SKU sau khi đổi nhãn | Đối chiếu kiểm thực tế từng dòng với nhu cầu được phép, lưu kết quả rồi quét kiểm nhãn gắn trên chính kiện đó |
| Cho rằng kiện chưa rời kho thì không cần hỏi trạng thái phía hãng | Vận đơn hoặc bảng kê có thể đã truyền; nội bộ sửa xong nhưng hãng vẫn dùng dữ liệu cũ | Kiểm thông tin đã gửi, yêu cầu điều chỉnh theo quyền và lưu xác nhận đối tác trước khi xuất nếu thay đổi đó là điều kiện bắt buộc |
| Tạo kiện thay như một kiện giao bổ sung, không chặn kế hoạch cũ | Cùng nhu cầu có hai đường giao và hai nghĩa vụ thu | Sai: thêm `K-03` với COD 180.000 đồng bên cạnh `K-02`. Đúng: chuyển đúng phần nhu cầu/COD sang `K-03`, nối quan hệ thay thế và chặn xuất mã cũ |
| Đánh đồng giữ, hủy và hoàn hàng | Gửi yêu cầu giữ bị hiểu thành đã nhận hàng về, làm sai người đang giữ và tồn kho | Tách giữ là chặn thực hiện tiếp, hủy là dừng theo quyết định, hoàn là luồng hàng trả lại; chỉ xác nhận hoàn về bằng bằng chứng nhận lại, không dùng yêu cầu thu hồi để nhập tồn |
| Đổi trạng thái thành “đã sửa” rồi tự tăng tồn bán được | Không chứng minh được hàng sai ở đâu, hàng thay xuất từ đâu; có nguy cơ lệch tồn | Ghi dịch chuyển hàng lấy ra và hàng bổ sung, giữ hàng chưa kiểm ở vị trí chờ; chỉ tăng tồn khả dụng sau kiểm nhận đạt |
| Luôn để bản tin đến cuối ghi đè trạng thái hiện hành | Quét đóng gói cũ đến muộn có thể làm sống lại mã đã thay | Lưu cả thời điểm thực hiện/tiếp nhận, đối chiếu quyết định hiệu lực và chứng từ; giữ quyền xuất bị chặn khi quét cũ tới |
| Gộp mọi tiền trong đơn mà bỏ qua lần giao và mã biên nhận | Giao một phần bị báo đủ, hoặc khoản thu gửi lại bị tính thành thiếu quỹ | Phân bổ COD theo phần giao; khử gửi lại cùng khoản thu, đối chiếu bằng chứng giao, biên nhận và bảng kê nộp trước khi tính chênh lệch |
| Đóng vụ việc ngay khi dán nhãn mới | Hàng, tồn, bảng kê hoặc COD có thể còn sai; màn hình “đã sửa” che việc chưa xong | Kiểm đủ sáu nhóm ở cổng giải phóng; chỉ đóng khi hoàn tất phạm vi hoặc chuyển giao phần còn mở bằng hồ sơ có người nhận trách nhiệm |

## Bài thực hành

### Bài 1: Hai kiện nghi gắn nhầm nhãn

Đơn `DH-A` có một bộ hộp đựng thực phẩm, COD 240.000 đồng. Đơn `DH-B` có một đèn bàn, COD 360.000 đồng. Hai kiện được đóng liên tiếp ở cùng bàn. Kiểm tra tại khu chờ xuất thấy ảnh nội dung của kiện mang nhãn `DH-A` lại là đèn bàn. Cả hai kiện chưa bàn giao và chưa có xác nhận của người kiểm độc lập. Nhân viên đề xuất đổi riêng nhãn của kiện đang cầm sang `DH-B`, rồi xuất cả hai.

Yêu cầu:

1. Xác định phạm vi giữ và bằng chứng còn thiếu.
2. Giải thích vì sao đề xuất của nhân viên chưa đủ.
3. Viết ba điều kiện giải phóng có thể kiểm chứng, gồm một điều kiện liên quan đến tiền.

### Bài 2: Đã bàn giao nhưng chưa được xác nhận thu hồi

Kiện `K-R1` chứa sai biến thể, có bảng kê ký nhận của bên vận tải. Điều phối đã gửi yêu cầu giữ lại. Một giờ sau, hệ thống nội bộ hiển thị “đã gửi yêu cầu”; chưa có phản hồi của hãng, chưa có quét hoặc biên bản nhận lại. Kho muốn tạo `K-R2` và xuất ngay cho cùng nhu cầu, vì khách đang chờ.

Yêu cầu:

1. Phân biệt những điều đã biết và chưa biết.
2. Nêu rủi ro nếu `K-R1` vẫn được giao trong khi `K-R2` cũng đi.
3. Đề xuất phương án có điều kiện, không giả nhận hàng đã về và không tự tăng nghĩa vụ thu tiền.

### Bài 3: Sai thứ tự đồng bộ và chênh lệch COD

Một đơn có hai kiện hợp lệ sau sửa: `K-C1` thu 150.000 đồng, `K-C2` thu 250.000 đồng; không có cước phải thu thêm hay phí được khấu trừ. Mã cũ `K-C0` đã bị thay thế bởi `K-C2`. Cả hai kiện mới giao thành công, có hai biên nhận khác nhau. Bản tin biên nhận của `K-C2` gửi lại thêm một lần với cùng mã. Sau đó mới nhận được bản quét “đã đóng `K-C0`” có thời điểm thực hiện trước lệnh giữ. Tiền nộp được xác nhận là 390.000 đồng.

Yêu cầu:

1. Tính tổng dữ liệu tiền thô, tổng thu hợp lệ và chênh lệch chưa giải trình.
2. Xác định bản quét cũ có được phục hồi quyền xuất của `K-C0` không.
3. Nêu hai lỗi có thể xảy ra nếu chỉ xử lý “bản tin đến cuối thắng”.

### Bài 4: Thiết kế kiểm soát khi sửa kiện trong lúc mất kết nối

Đơn độc lập `DH-O4` gồm 4 quyển sổ, 25.000 đồng/quyển, tổng COD 100.000 đồng, chưa giao và chưa thu tiền. Kiện `K-O1` đã in nhãn. Nhật ký có các dữ kiện sau:

| Mốc | Dữ kiện |
|---|---|
| 09:05 | Thiết bị ghi `E-O1: PACKED`, khai 4 quyển; bản tin chưa đồng bộ |
| 09:10 | Máy chủ ghi quyết định giữ `H-O1` vì ảnh kiểm gợi ý thiếu hàng |
| 09:12 | Thiết bị mất mạng, chưa nhận `H-O1`; người dùng yêu cầu giải phóng trên bản nội dung cũ |
| 09:25 | Kiểm vật lý theo phiếu dự phòng được phép: có 3 quyển, bổ sung 1 quyển từ vị trí `VT-SO`; lưu người thực hiện và người kiểm |
| 09:40 | Có mạng lại; `E-O1` được gửi hai lần cùng mã sự kiện, phiếu kiểm và phiếu bổ sung được nộp để đối chiếu |

Chính sách tình huống cho phép kiểm và chuẩn bị đóng lại bằng phiếu dự phòng, nhưng cấm giải phóng ngoại tuyến. Mọi kiện đóng lại sau thiếu hàng được cấp mã thay thế `K-O2`; quản lý phải duyệt gỡ giữ sau đồng bộ và kiểm cuối. Chưa có duyệt này, chưa có bảng kê bàn giao.

Yêu cầu:

1. Lập bảng kết quả sau đồng bộ cho sáu phần: quyền xuất của hai mã, nhu cầu giao, dịch chuyển tồn, COD, người đang giữ và hồ sơ còn thiếu để giải phóng.
2. Viết ba tiêu chí Cho trước–Khi–Thì để kiểm thử yêu cầu giải phóng ngoại tuyến, gửi lại `E-O1` và cổng xuất `K-O2` sau đối chiếu.
3. Nêu ai cần quyết định tiếp và bằng chứng phải thu trước lần bàn giao đầu tiên; không tự giả định lệnh giữ đã được gỡ.

## Câu hỏi tự kiểm tra

1. Vì sao kiện đúng mã và vận đơn hợp lệ vẫn có thể phải giữ để kiểm hàng?
2. Trường hợp nào giữ một kiện là chưa đủ, phải mở rộng sang cả nhóm?
3. Khác nhau thế nào giữa in lại nhãn bị rách và phát hành nhãn cho kiện thay thế?
4. Vì sao gửi yêu cầu thu hồi không chứng minh kho đã nhận lại hàng?
5. Hai lần quét cùng mã kiện có luôn là quét trùng phải loại một lần không?
6. Đóng vụ việc sai hàng có tự chứng minh đã giao đủ và đã nộp đủ COD không?

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

### Bài 1

1. Giữ cả hai kiện vì có bằng chứng về khả năng đổi nhãn trong cùng nhóm. Cần kiểm nội dung thực tế từng kiện, đối chiếu với đơn được phép, ảnh đóng gói, nhãn đang gắn và bảng kê. Ảnh của một kiện chưa chứng minh nội dung kiện còn lại.
2. Đổi riêng nhãn đang cầm có thể khiến cả hai cùng mang nhãn `DH-B`, hoặc để kiện thứ hai vẫn sai. Chưa có kết quả kiểm độc lập cho cả nhóm nên chưa đủ điều kiện xuất.
3. Ba điều kiện phù hợp: từng kiện đã được xác minh đúng hàng và đúng người nhận; mỗi kiện chỉ có một liên kết nhãn hiệu lực cho lần xuất tiếp theo, bảng kê tương ứng đã cập nhật; COD của `DH-A` vẫn 240.000 đồng và `DH-B` vẫn 360.000 đồng, không hoán đổi chỉ vì đổi vị trí kiện. Nếu chính sách yêu cầu cấp mã mới sau xử lý, cần bổ sung quan hệ thay thế và chặn mã cũ.

### Bài 2

1. Đã biết hàng từng được bên vận tải nhận và đã có yêu cầu giữ. Chưa biết hãng đã giữ được hay chưa, kiện đang ở đâu, có thể ngăn giao hay không, và hàng đã quay về kho chưa. Vì vậy chưa được ghi nhận hoàn về kho hay nhập tồn hàng đó.
2. Xuất một kiện thay ngay mà không có quyết định riêng có thể tạo hai lần giao, hai khoản thu, phát sinh phí và làm lẫn trách nhiệm thu hồi, vì `K-R1` chưa được chứng minh đã ngừng luồng giao.
3. Phương án thông thường là theo dõi xác nhận giữ hoặc nhận lại trước khi giải phóng phần thay thế. Có thể chuẩn bị hàng thay trong phạm vi cho phép nhưng giữ chưa bàn giao. Nếu doanh nghiệp quyết định gửi thay khẩn cấp trước khi nhận lại, phải có người có quyền phê duyệt rủi ro, phương án ngăn giao hoặc thu hồi kiện cũ, liên kết hai luồng và quy tắc thu tiền không trùng. Không suy ra quyền này chỉ từ việc khách đang chờ.

### Bài 3

1. Kết quả tính tiền:

   ```text
   Tổng dữ liệu tiền thô = 150.000 + 250.000 + 250.000 = 650.000 đồng
   Tổng thu hợp lệ       = 150.000 + 250.000           = 400.000 đồng
   Tiền thực nộp          =                              390.000 đồng
   Chênh lệch chưa rõ     = 400.000 - 390.000           =  10.000 đồng
   ```

   Bản gửi lại cùng biên nhận không tạo thêm khoản thu. Chênh lệch 10.000 đồng cần hồ sơ xác minh, không tự quy kết nguyên nhân.
2. Bản quét đóng gói cũ là lịch sử; nó không phục hồi quyền xuất của `K-C0` đã bị thay thế, vì không phải quyết định cấp quyền xuất mới.
3. Nếu bản tin đến cuối luôn thắng, hệ thống có thể làm sống lại mã cũ và tạo giao trùng, hoặc tính thu tiền trùng rồi báo thiếu quỹ 260.000 đồng thay vì chênh lệch thực đang cần giải trình 10.000 đồng.

### Bài 4

1. Bảng kết quả chấp nhận được:

   | Phần đối chiếu | Kết quả sau đồng bộ |
   |---|---|
   | Quyền xuất | `K-O1` bị giữ và sẽ bị chặn theo quan hệ thay thế; `K-O2` chỉ ở bước chuẩn bị, chưa được xuất do thiếu duyệt gỡ giữ/kiểm cuối/bảng kê |
   | Nhu cầu | Vẫn 4 sổ của `DH-O4`, không thành 8; chỉ chuyển kế hoạch hiệu lực sau quyết định thay thế được duyệt |
   | Tồn | Ghi bổ sung 1 sổ từ `VT-SO` vào luồng đóng lại, liên kết phiếu dự phòng; 3 sổ còn lại không nhập-xuất giả tạo |
   | COD | Vẫn 100.000 đồng cần thu, 0 đồng đã thu; không tạo thêm nghĩa vụ cho mã cũ và chưa có thiếu quỹ |
   | Người giữ | Kho vẫn giữ; chưa có bằng chứng nào cho phép ghi bên vận tải đã nhận |
   | Hồ sơ để giải phóng | Đối chiếu phiếu dự phòng với sự kiện, duyệt phương án thay/gỡ giữ, kiểm đủ 4 sổ và nhãn `K-O2`, chặn mã cũ và lập bảng kê phù hợp |

   Mất mạng chỉ cho phép các thao tác dự phòng đã quy định, không bỏ cổng giải phóng. Bổ sung đúng 1 sổ khắc phục thiếu vật lý nhưng chưa hoàn tất quyền xuất.

2. Ba tiêu chí mẫu:
   - **Cho trước** thiết bị ngoại tuyến chưa nhận `H-O1`, **Khi** yêu cầu giải phóng lúc 09:12, **Thì** không cho xuất và giữ yêu cầu để đối chiếu; trạng thái cũ không vượt được chính sách cấm giải phóng ngoại tuyến.
   - **Cho trước** `E-O1` được gửi hai lần cùng định danh, **Khi** đồng bộ, **Thì** chỉ có một hiệu lực nghiệp vụ, không nhân đôi lượng sổ hoặc tự gỡ `H-O1`; hai lần tiếp nhận vẫn tra cứu được.
   - **Cho trước** `K-O2` đủ 4 sổ nhưng chưa có phê duyệt cuối, **Khi** quét để bàn giao, **Thì** từ chối xuất. Chỉ chấp nhận sau khi duyệt, kiểm nhãn/nội dung, chuyển phân bổ, chặn mã cũ và bảng kê khớp; phải có sự kiện bàn giao riêng khi hàng thực sự rời kho.
3. Quản lý kho có quyền quyết định thay kiện và gỡ giữ sau đối chiếu; người kiểm xác nhận độc lập nội dung/nhãn. Cần phiếu kiểm 3+1 sổ, phiếu xuất bổ sung, nhật ký gửi lại, quyết định hiệu lực, kết quả kiểm cuối và bảng kê. Điều phối tiếp nhận xác nhận người nhận bàn giao, vì chuẩn bị hàng chưa chứng minh đã giao cho hãng.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. Mã chỉ nhận dạng hồ sơ vận hành, không xác nhận vật phẩm bên trong. Nghi vấn sai SKU hoặc thiếu lượng cần bằng chứng kiểm thực tế trước khi giải phóng dù vận đơn vẫn hợp lệ.
2. Phải giữ cả nhóm khi có khả năng đổi chéo nhãn, khi cam kết không được giao tách, hoặc chưa phân bổ được COD hợp lệ cho từng phần. Chỉ kiểm một kiện chưa loại rủi ro ở các kiện liên quan.
3. In lại nhãn rách có thể giữ cùng dữ liệu và định danh theo quy tắc áp dụng; phát hành cho kiện thay phản ánh đối tượng hoặc nội dung mới và có thể cần mã mới. Cả hai đều phải kiểm nhãn hiệu lực và tránh để bản cũ tạo xuất trùng.
4. Yêu cầu thu hồi là một đề nghị, chưa là bàn giao vật lý. Cần xác nhận bên đang giữ, bằng chứng trả nhận và tình trạng hàng mới được ghi nhận hàng đã về kho.
5. Không. Quét kiểm, quét bàn giao và quét trong lần giao khác nhau có thể đều hợp lệ. Cần xét định danh sự kiện, loại thao tác và chứng từ để phân biệt gửi lại với hai hoạt động thật.
6. Không. Vụ việc chỉ phản ánh phạm vi sai hàng đã xử lý; hoàn thành giao cần bằng chứng theo từng phần hàng/lần giao, hoàn thành COD cần biên nhận và đối chiếu nộp tiền. Một vụ việc đóng không thay được các hồ sơ đó.

</details>

## Checklist nghiệm thu

- [ ] Phạm vi giữ liệt kê đủ các kiện nghi đổi nhãn, có người giữ và vị trí vật lý xác định.
- [ ] Nội dung thực tế được đối chiếu từng SKU, biến thể và số lượng với phiên bản đơn được phép thực hiện.
- [ ] Quyết định mở kiểm, thay kiện và giải phóng có đúng người có quyền và bằng chứng truy lại được.
- [ ] Kiện thay chỉ nhận phần nhu cầu chuyển sang; mã cũ không còn kế hoạch giao/COD song song ngoài quyết định được duyệt.
- [ ] Nhãn gắn trên chính kiện được kiểm cuối; nhãn cũ không gây nhầm hướng và quét mã cũ không tạo bàn giao hợp lệ mới.
- [ ] Hàng lấy ra có vị trí chờ kiểm, hàng bổ sung có căn cứ dịch chuyển; không tự tăng tồn khả dụng trước kiểm nhận.
- [ ] Bảng kê và ánh xạ kiện–vận đơn đã cập nhật; thay đổi bắt buộc phía đối tác có xác nhận trước xuất.
- [ ] Kiểm thử gửi lại sự kiện/biên nhận cho ra một hiệu lực nghiệp vụ; quét cũ đến muộn không gỡ giữ hay phục hồi mã đã thay.
- [ ] Khi mất kết nối, thao tác ngoài phạm vi dự phòng bị chặn; mọi phiếu dự phòng được đối chiếu trước khi giải phóng.
- [ ] Kết quả giao một phần, bằng chứng từng lần giao, COD chưa thu và khoản thu/nộp được tách riêng; chênh lệch có người chịu trách nhiệm xác minh.

## Kết luận vận hành

Sai hàng sau in nhãn và đóng kiện không được giải quyết bằng một thao tác sửa nhãn đơn lẻ. Cần giữ đúng phạm vi, xác minh hàng và bên đang giữ, phê duyệt cách sửa, nối lịch sử kiện cũ với kiện hợp lệ, rồi kiểm lại hàng, nhãn, tồn, bàn giao và tiền trước khi xuất tiếp.

Quy tắc dễ nhớ là: **giữ để tránh sai tiếp; kiểm để biết sai ở đâu; sửa cả vật lý lẫn hồ sơ; chỉ giải phóng khi bằng chứng khớp nhau**. Khi chưa có xác nhận nhận lại, chưa được coi là hàng đã về. Khi chưa có khoản thu, chưa được coi là thiếu quỹ. Khi mã cũ đã bị thay thế, một quét đến muộn không được làm nó trở lại thành kiện có quyền xuất.

## Tài liệu tham khảo

1. [GS1 Vietnam – Mã Công-ten-nơ vận chuyển theo Sê-ri (SSCC)](https://gs1.gov.vn/vi/standards/identify/sscc)
   - Tra cứu nhận dạng đơn vị logistics và liên kết giữa đơn vị vật lý với dữ liệu; dùng khi chốt quy tắc định danh kiện, không coi mã nội bộ minh họa là SSCC.
2. [GS1 UK – Creating SSCCs and logistics labels](https://www.gs1uk.org/knowledge-hub/barcodes/how-do-i-create-ssccs-and-logistics-labels)
   - Tra cứu tạo SSCC và nhãn logistics, cùng tài liệu hướng dẫn GS1 liên quan để rà soát việc phát hành/in lại nhãn sau đóng lại kiện.
3. [GS1 – EPCIS and CBV Implementation Guideline 2.0](https://ref.gs1.org/guidelines/epcis-cbv/2.0.0/)
   - Tra cứu mô hình sự kiện theo đối tượng, thời gian, địa điểm và bước nghiệp vụ để thiết kế nhật ký quét, kiểm hàng và bàn giao có truy vết.

Các nguồn trên hỗ trợ chuẩn hóa định danh, nhãn và sự kiện; quyền giữ/giải phóng, chính sách cấp mã nội bộ và COD của bài là quy tắc tình huống cần được doanh nghiệp cùng đối tác xác nhận, không phải quy định COD do các nguồn này ấn định.
