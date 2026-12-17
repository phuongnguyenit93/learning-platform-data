# Liên kết ảnh, chữ ký và mã xác nhận với đúng kiện và đúng lần giao

> **Trọng tâm bài học:** Liên kết ảnh, chữ ký và kết quả kiểm tra mã xác nhận với đúng kiện, đúng lần giao và đúng phạm vi người nhận đã chấp thuận. **Nguyên tắc cốt lõi:** Chỉ chốt kết quả trên bộ bằng chứng đã được kiểm tra trong phạm vi đó; không mở rộng xác nhận sang kiện khác, kế thừa bằng chứng lần trước hoặc suy ra đã thu đủ COD chỉ từ POD hợp lệ.

## Mục tiêu học tập

- Phân biệt đơn hàng, vận đơn, kiện và lần giao để xác định đúng đối tượng mà từng bằng chứng xác nhận.
- Thiết kế liên kết kiện–lần giao–phạm vi–bằng chứng có kiểm tra quyền và phiên bản, tránh hoàn tất nhầm kiện.
- Lập bộ quy tắc chấp nhận ảnh, chữ ký và mã xác nhận khi nhận một phần số kiện hoặc thay đổi phạm vi xác nhận.
- Kiểm chứng kết quả xử lý quét trùng, gửi lại, mất kết nối và cập nhật sai thứ tự bằng tiêu chí nghiệm thu cụ thể.
- Đối chiếu POD với bảng kê COD để phát hiện lệch tiền mà không sửa sự thật bàn giao hoặc làm rộng quyền xem bằng chứng.

Phạm vi là hàng hóa thông thường trong chặng giao đến người nhận. Các ví dụ dùng mã giả lập, không dùng ảnh, chữ ký, số điện thoại hay mã xác nhận của người thật. Những chính sách như loại bằng chứng bắt buộc, thời hạn mã và quyền duyệt ngoại lệ là giả định thiết kế phải được doanh nghiệp chốt, không phải quy định chung cho mọi đơn vị vận chuyển.

## 1. Vì sao có bằng chứng nhưng vẫn có thể giao sai?

Một ảnh chụp kiện hàng có thể hoàn toàn rõ nét nhưng nằm ở hồ sơ của kiện khác. Một chữ ký có thể do đúng người nhận ký, nhưng chỉ xác nhận một trong hai kiện. Một mã xác nhận có thể hợp lệ cho lần giao buổi sáng, không có giá trị cho lần giao lại hôm sau.

Vấn đề nghiệp vụ không chỉ là “đã tải ảnh lên hay chưa”, mà là chuỗi liên kết:

> Đối tượng được giao → lần giao cụ thể → phạm vi người nhận xác nhận → bằng chứng → kết quả nghiệp vụ được phép ghi nhận.

Nếu thiếu một mắt xích, hệ thống có thể gây ra các sai lệch sau:

- Gắn ảnh của kiện A vào kiện B vì nhân viên vừa chuyển màn hình.
- Dùng lại chữ ký lần giao thất bại để hoàn tất lần giao lại.
- Xác nhận cả vận đơn trong khi khách chỉ nhận một kiện.
- Đánh dấu đã thu toàn bộ COD chỉ vì có chữ ký nhận hàng.
- Ghi “đã giao” hai lần sau khi thiết bị gửi lại dữ liệu lúc có mạng.
- Xóa dấu vết liên kết sai khi sửa, khiến bộ phận khiếu nại không giải thích được quyết định trước đó.

BA cần làm rõ **phạm vi xác nhận** trước khi lựa chọn giao diện chụp ảnh, ký nhận hay nhập mã.

## 2. Phân biệt đơn hàng, kiện hàng, vận đơn và lần giao

| Khái niệm | Ý nghĩa trong bài | Không được suy diễn |
|---|---|---|
| Đơn hàng | Nhu cầu mua/giao hàng ở cấp thương mại, có thể gồm nhiều dòng hàng | Một đơn luôn chỉ có một kiện hoặc một lần giao |
| Kiện hàng | Đơn vị hàng hóa vật lý được định danh để quét và bàn giao | Nhận một kiện đồng nghĩa đã nhận đủ đơn |
| Vận đơn | Hồ sơ vận chuyển liên kết hàng hóa, các bên và dịch vụ vận chuyển | Mọi kiện thuộc vận đơn có cùng kết quả giao |
| Lần giao | Một lần thực hiện nghiệp vụ giao cho một kiện cụ thể, có mã định danh riêng | Cứ có ảnh mới là một lần giao mới; hoặc mọi lần thử giao cùng kiện là một lần |
| Lượt ghé | Nhóm thao tác tại một điểm dừng, có thể gồm nhiều kiện và nhiều lần giao cấp kiện | Một lượt ghé chỉ có một người nhận, một kết quả hoặc một bằng chứng chung |
| Bằng chứng giao nhận | Dữ liệu hỗ trợ xác nhận hành vi bàn giao hoặc kết quả không bàn giao trong phạm vi được khai báo | Bất cứ ảnh/chữ ký/mã nào cũng đủ chứng minh đã nhận hàng và đã trả tiền |

Trong bài, mã lần giao được tạo ở cấp kiện. Ví dụ, lượt ghé `V-01` gồm lần giao `A-01` cho `K-01` và `A-02` cho `K-02`. Giao lại `K-02` tạo `A-03`, không sử dụng lại `A-02`. Doanh nghiệp có thể đặt tên khác hoặc lưu một lần giao chung với nhiều dòng kiện, nhưng vẫn phải định danh được **dòng kết quả theo từng kiện trong từng lần**.

Quan hệ đơn hàng, vận đơn và kiện không nên bị đóng cứng thành một-một. Đơn có thể được chia thành nhiều chuyến; đơn vị vận chuyển có thể quản lý một vận đơn nhiều kiện. Khi tách kiện, đổi mã hoặc đóng gói lại, phải có quan hệ chuyển đổi được phê duyệt, không lấy bằng chứng cũ tự động gắn cho kiện mới.

### Giao một phần có hai nghĩa khác nhau

1. **Một phần số kiện:** vận đơn có hai kiện, nhận một kiện và hẹn kiện còn lại. Có thể ghi nhận kết quả riêng cho từng kiện.
2. **Một phần hàng trong một kiện:** người nhận lấy hai trong ba sản phẩm bên trong. Chỉ hỗ trợ khi quy trình cho phép mở kiện, xác định được dòng hàng/số lượng nhận, phần còn lại và COD tương ứng. Không thể chỉ thêm ảnh rồi đánh dấu nguyên kiện “đã giao đủ”.

Nếu dịch vụ không hỗ trợ nhận một phần bên trong kiện, hệ thống phải hướng dẫn quy trình từ chối hoặc xử lý ngoại lệ được duyệt. Không để một nút “giao một phần” có cả hai nghĩa mà không phân biệt.

## 3. Mỗi loại bằng chứng thực sự xác nhận điều gì?

### 3.1. Ảnh

Ảnh có thể hỗ trợ quan sát tình trạng bao bì, kiện được đặt tại vị trí bàn giao hoặc danh sách kiện xuất hiện trong khung hình. Ảnh một kiện ở cửa không tự chứng minh người nhận đã chấp thuận nhận; ảnh nhãn kiện không tự chứng minh kiện đã được bàn giao.

Cần ghi rõ mục đích ảnh: ảnh tình trạng, ảnh bàn giao, ảnh vị trí đặt hàng được cho phép hay ảnh phục vụ ngoại lệ. Không dùng ảnh ngoại lệ “không giao được” để thỏa điều kiện ảnh giao thành công chỉ vì cùng định dạng tệp.

Một ảnh chứa hai kiện chỉ được dùng làm bằng chứng chung nếu quy trình cho phép và cả hai kiện đều được khai báo trong phạm vi ảnh. Nếu nhãn không đọc được hoặc không xác định được kiện nào, ảnh có thể phải chụp lại hoặc đưa vào kiểm tra, không tự nhận diện bằng suy đoán.

### 3.2. Chữ ký

Chữ ký số hóa trên thiết bị xác nhận nội dung người nhận đã được trình bày và chấp thuận trong quy trình. Màn hình ký cần cho biết tối thiểu danh sách kiện hoặc số lượng nhận, kết quả nhận và thông tin tiền nếu chữ ký có phạm vi xác nhận tiền.

Một nét ký không gắn với nội dung xác nhận cụ thể là bằng chứng yếu về phạm vi. Không dùng chữ ký của người nhận một kiện để suy ra người đó đã nhận kiện khác cùng đơn. Nếu thay đổi danh sách kiện, số lượng nhận hoặc nội dung xác nhận sau khi ký, phải yêu cầu xác nhận lại theo chính sách, không chuyển chữ ký sang nội dung mới.

Tên hiển thị và vai trò người ký có thể cần cho giải quyết khiếu nại, nhưng chữ ký trên màn hình không tự bảo đảm danh tính pháp lý. Không khẳng định giá trị pháp lý chung của mọi hình thức ký; yêu cầu đó phải được xác nhận riêng nếu hợp đồng hoặc loại hàng đòi hỏi.

### 3.3. Mã xác nhận dùng một lần

Mã xác nhận dùng một lần, thường gọi OTP, thể hiện việc người có quyền sử dụng kênh nhận mã đã thực hiện bước xác nhận trong phạm vi được thiết kế. Mã phải gắn với một yêu cầu xác nhận cụ thể, không chỉ gắn với số điện thoại hoặc vận đơn.

Yêu cầu xác nhận nên xác định:

- Lần giao hoặc tập các lần giao cấp kiện được xác nhận.
- Danh sách kiện và kết quả dự kiến, chẳng hạn “nhận K-01, chưa nhận K-02”.
- Nội dung tiền nếu thật sự yêu cầu xác nhận đã trả một khoản tiền xác định.
- Thời điểm hết hiệu lực, trạng thái chưa dùng/đã dùng/hủy/hết hạn và phiên bản phạm vi.

Hồ sơ POD lưu mã tham chiếu yêu cầu, kết quả kiểm tra và thời điểm xác thực. Không lưu mã bí mật dạng rõ trong ghi chú, nhật ký ứng dụng hoặc báo cáo vận hành. Không hiển thị mã thật trong ví dụ kiểm thử dùng chung.

OTP thành công không tự chứng minh hàng đúng tình trạng, người cầm điện thoại là người có quyền nhận thay hay tiền đã được nộp về bưu cục. Nếu cần chứng minh các nội dung đó, phải có bước nghiệp vụ tương ứng.

### 3.4. Không mặc định cả ba loại đều bắt buộc

Hồ sơ đủ bằng chứng phụ thuộc loại dịch vụ và tình huống. Có nơi yêu cầu ảnh cùng chữ ký; có nơi dùng mã xác nhận thay chữ ký; giao tại điểm nhận được cho phép có thể dùng bộ bằng chứng khác. BA cần mô tả rõ tổ hợp nào đủ cho từng kết quả, ai được duyệt thay thế và trường hợp nào không được thay thế.

“Có ít nhất một tệp” không phải một chính sách đủ rõ để nghiệm thu.

## 4. Mô hình liên kết tối thiểu

Có thể diễn đạt mô hình bằng các thực thể nghiệp vụ sau. Đây là mô hình khái niệm, không bắt buộc tên bảng hoặc cách triển khai.

| Thực thể | Trường cần làm rõ | Mục đích nghiệp vụ |
|---|---|---|
| Kiện | `parcel_id`, mã quét, liên kết vận đơn, trạng thái/phiên bản hiện hành | Xác định đúng đơn vị vật lý và ngữ cảnh xử lý |
| Lần giao cấp kiện | `attempt_id`, `parcel_id`, lượt ghé, người thực hiện, kết quả, thời điểm | Tách lần giao hiện tại khỏi lần trước |
| Phạm vi xác nhận | `scope_id`, phiên bản, tập cặp kiện–lần giao, số lượng nhận, nội dung cần xác nhận | Cố định điều người nhận đã được yêu cầu xác nhận |
| Tệp bằng chứng | `evidence_id`, loại, vị trí lưu nội bộ, đặc tính tệp, thời điểm thu nhận và tải lên | Quản lý một ảnh hoặc dữ liệu chữ ký độc lập với tên tệp |
| Liên kết bằng chứng | `binding_id`, bằng chứng, phạm vi hoặc cặp kiện–lần giao, vai trò bằng chứng, trạng thái | Chỉ ra tệp được phép chứng minh cho đối tượng nào |
| Kết quả kiểm tra mã | Mã tham chiếu yêu cầu, phạm vi, kết quả, thời điểm kiểm tra | Chứng minh bước xác nhận đã được kiểm tra đúng ngữ cảnh |
| Quyết định kiểm tra | Bộ bằng chứng/phiên bản đã xét, kết quả duyệt, lý do, người duyệt | Giải thích vì sao hệ thống chấp nhận hoặc từ chối hoàn tất |
| Sự kiện nghiệp vụ | Mã sự kiện, đối tượng, người/thiết bị gửi, thời điểm xảy ra và tiếp nhận | Chống ghi nhận lặp và tái dựng diễn biến |

### Những ràng buộc không được thiếu

1. `attempt_id` chỉ thuộc một kiện trong mô hình của bài. Liên kết khai `K-02` nhưng lần giao thuộc `K-01` phải bị từ chối.
2. Kiện phải hợp lệ trong ngữ cảnh bàn giao và thuộc trách nhiệm của người/tuyến đang thực hiện hoặc có ngoại lệ được duyệt. Quét đúng mã nhưng không thuộc nhiệm vụ không có nghĩa là được phép giao.
3. Bằng chứng phải có loại và mục đích phù hợp với kết quả được đề nghị.
4. Một liên kết chỉ được tính vào độ đầy đủ khi tệp đã được tiếp nhận, có thể đọc và qua các kiểm tra bắt buộc. Mã tệp được tạo trước khi tải xong chưa đủ.
5. Quyết định hoàn tất phải tham chiếu phiên bản bộ bằng chứng đã được đánh giá. Thay thế bằng chứng có thể làm phát sinh đánh giá lại.
6. Không tự kế thừa liên kết từ lần giao trước, từ vận đơn hoặc từ kiện khác trong cùng đơn.
7. Tất cả đối tượng phải thuộc đúng phạm vi tổ chức và quyền truy cập. Biết được mã kiện không được xem là đủ quyền xem ảnh hoặc chữ ký.

### Một tệp dùng cho nhiều kiện

Không nhất thiết sao chép một ảnh thành nhiều tệp. Có thể giữ một `evidence_id` và nhiều liên kết, nhưng phải khai báo chính xác mỗi cặp kiện–lần giao mà ảnh bao phủ.

Đối với chữ ký hoặc mã xác nhận chung, cần một **phạm vi xác nhận đã cố định** gồm danh sách các lần giao được người nhận xác nhận. Không đánh dấu mã đã dùng lần lượt trên từng kiện bằng những thao tác rời rạc dễ dở dang; kết quả xác nhận phải áp dụng cho đúng tập đã được phê duyệt và không được mở rộng tập đó sau khi dùng mã.

Nếu người nhận đổi từ nhận hai kiện sang một kiện trước khi xác nhận, hủy phạm vi cũ và tạo phiên bản/yêu cầu mới. Nếu thay đổi sau khi đã xác nhận, đi theo quy trình điều chỉnh có dấu vết và xác nhận lại phần bị thay đổi khi cần. Không sửa lặng lẽ nội dung đã ký.

### Dấu vân tay tệp không thay thế ngữ cảnh

Giá trị băm của tệp có thể giúp phát hiện tệp bị thay đổi hoặc trùng nội dung. Nó không chứng minh ảnh được chụp ở nơi khai báo, đúng người nhận hay đúng lần giao. Cùng nội dung băm xuất hiện ở hai lần giao là dấu hiệu cần đánh giá theo ngữ cảnh, không tự động kết luận gian lận; một ảnh chung có thể được liên kết hợp lệ với nhiều kiện trong cùng phạm vi.

## 5. Luồng nghiệp vụ từ quét kiện đến chốt kết quả

```mermaid
flowchart TD
    A["Quét kiện"] --> B["Kiểm tra kiện, nhiệm vụ và lần giao đang mở"]
    B --> C["Chọn kết quả và phạm vi nhận thực tế"]
    C --> D["Thu nhận ảnh, chữ ký hoặc xác nhận mã theo chính sách"]
    D --> E["Tiếp nhận dữ liệu và kiểm tra liên kết"]
    E --> F{"Đủ bằng chứng và không xung đột?"}
    F -->|Có| G["Chấp nhận kết quả cho từng kiện và lần giao"]
    F -->|Thiếu| H["Chờ bổ sung hoặc duyệt ngoại lệ"]
    F -->|Mâu thuẫn| I["Tạm giữ kết quả để xử lý xung đột"]
    G --> J["Cập nhật tổng hợp vận đơn và đối chiếu COD riêng"]
```

### Bước 1: Xác lập đúng ngữ cảnh

Nhân viên quét kiện, không chỉ mở danh sách vận đơn rồi tải ảnh. Màn hình cần thể hiện mã kiện, số thứ tự trong nhóm nếu có, mã lần giao và kết quả lần trước đủ để tránh nhầm. Hệ thống kiểm tra kiện có thuộc nhiệm vụ, có lần giao đang mở phù hợp và có xung đột đã hoàn tất ở nơi khác hay không.

Quét lại một kiện trong cùng lượt không tự tạo lần giao mới. Tạo lần giao mới phải dựa trên sự kiện nghiệp vụ có nghĩa, chẳng hạn lần trước đã đóng thất bại và có nhiệm vụ giao lại.

### Bước 2: Chốt phạm vi trước khi xin xác nhận

Nhân viên chọn những kiện người nhận thực sự nhận và kết quả của các kiện còn lại. Phần người nhận thấy phải khớp với phạm vi hệ thống ghi nhận. Khi giao một phần, số tiền COD và nội dung ký/xác nhận phải được tính lại theo quy tắc đã duyệt trước khi thu xác nhận.

Không chọn sẵn toàn bộ vận đơn rồi để người nhận ký vào màn hình chỉ hiện “Tôi đã nhận hàng” nếu thực tế chỉ giao một kiện.

### Bước 3: Thu nhận và gắn bằng chứng

Mỗi thao tác chụp/ký được giữ trong ngữ cảnh đã khóa của lần giao hoặc phạm vi xác nhận. Nếu chuyển sang kiện khác khi ảnh còn đang tải, tác vụ tải vẫn giữ ngữ cảnh gốc, không lấy mã kiện đang hiển thị ở thời điểm tải xong.

Nếu cho phép chọn ảnh có sẵn, phải phân biệt nguồn ảnh và áp dụng chính sách kiểm tra phù hợp. Không âm thầm coi ảnh có sẵn là ảnh chụp tại thời điểm bàn giao. Mọi yêu cầu chụp người, giấy tờ hoặc không gian riêng phải có mục đích nghiệp vụ hợp lệ và giới hạn rõ.

### Bước 4: Đánh giá và ghi nhận

Máy chủ kiểm tra đồng thời quyền thực hiện, liên kết kiện–lần giao, phiên bản phạm vi, tình trạng tệp và tổ hợp bằng chứng. Giao diện báo “đã lưu trên thiết bị” hoặc “đã gửi” phải khác “đã được chấp nhận”.

Nếu hai thiết bị cùng chốt một kiện, không được để yêu cầu gửi sau ghi đè kết quả trước chỉ vì đến sau. Kết quả phải dựa trên quy tắc xung đột và phiên bản hiện hành; trường hợp không giải quyết tự động được chuyển kiểm tra.

### Bước 5: Tổng hợp có kiểm soát

Kết quả vận đơn được tính từ các kiện thuộc phạm vi giao hiện hành, không từ việc tồn tại một ảnh ở hồ sơ vận đơn. Đơn hàng thương mại chỉ được cập nhật theo quy tắc phối hợp đã thống nhất với hệ thống nguồn.

COD có sổ theo dõi riêng: số phải thu, số báo đã thu, giao dịch thu được chấp nhận và số đã đối soát/nộp. Hoàn tất POD không tự hoàn tất các bước tiền này.

## 6. Không gộp bốn loại trạng thái thành một

| Trục trạng thái | Ví dụ giá trị | Câu hỏi được trả lời |
|---|---|---|
| Kết quả bàn giao | Đã bàn giao, không bàn giao, bàn giao một phần được hỗ trợ | Chuyện gì đã xảy ra với hàng? |
| Độ đầy đủ bằng chứng | Chờ tải, thiếu, đủ theo chính sách | Đã có đủ dữ liệu cần thiết chưa? |
| Kết quả kiểm tra | Chưa xét, chấp nhận, từ chối, chờ xử lý xung đột | Bộ bằng chứng và phạm vi có được chấp nhận không? |
| Tình trạng COD | Không áp dụng, chờ thu, báo đã thu, lệch, đã đối soát | Nghĩa vụ tiền đang ở bước nào? |

Ví dụ, nhân viên đã thực tế bàn giao hàng nhưng ảnh chưa đồng bộ. Hệ thống có thể ghi nhận “báo đã bàn giao, POD chờ tải” ở vận hành. Việc công bố trạng thái cuối “giao thành công đã xác minh”, tính chỉ tiêu hay cho phép thanh toán phải tuân theo điều kiện chốt riêng.

Không được sửa lịch sử thành “chưa giao hàng” chỉ để che việc thiếu ảnh. Ngược lại, cũng không được gọi bộ POD là hoàn chỉnh khi mới có báo cáo bàn giao từ thiết bị.

Đối với giao thất bại, ảnh và ghi chú thất bại phải liên kết với lần giao thất bại tương ứng. Tạo lần giao mới không làm mất hồ sơ lần cũ. Nếu sự kiện cũ đến muộn, nó có thể bổ sung lịch sử lần cũ nhưng không kéo trạng thái hiện hành quay về thất bại sau khi lần mới đã được chấp nhận thành công.

## 7. Quy tắc quyết định cho các tình huống dễ sai

| Tình huống | Quy tắc cần có | Kết quả mong đợi |
|---|---|---|
| Ảnh khai cho K-01 nhưng lần giao thuộc K-02 | Kiểm tra cặp định danh ở phía tiếp nhận, không chỉ giao diện | Từ chối liên kết; không tính ảnh vào POD của kiện nào do suy đoán |
| Hai kiện, người nhận chỉ nhận một | Phạm vi xác nhận chỉ gồm kiện nhận; kiện còn lại có kết quả riêng | Không hoàn tất toàn bộ vận đơn |
| Mã được tạo cho phạm vi hai kiện, sau đó chỉ nhận một | Phạm vi thay đổi làm yêu cầu cũ không còn phù hợp | Tạo yêu cầu xác nhận mới cho phạm vi thực tế |
| Ảnh chung thể hiện hai kiện và được phép dùng chung | Có liên kết tường minh đến cả hai lần giao trong cùng phạm vi | Một tệp, hai liên kết hợp lệ; không lan sang kiện thứ ba |
| Gửi lại cùng sự kiện vì chập mạng | Nhận diện bằng mã sự kiện/yêu cầu ổn định | Trả lại kết quả trước, không thêm lần giao hay giao dịch tiền |
| Cùng mã yêu cầu nhưng nội dung khác | Không coi là gửi lại hợp lệ | Báo xung đột, không ghi đè dữ liệu cũ |
| Ảnh tải sau khi lần giao đã đóng thất bại | Đánh giá theo ngữ cảnh lần giao và quyền bổ sung | Có thể bổ sung lịch sử nếu được phép; không tự biến thành giao thành công |
| Mã đã hết hạn hoặc thuộc lần trước | Kiểm tra hiệu lực và phạm vi tại thời điểm xác thực theo chính sách | Không chấp nhận cho lần hiện tại |
| Chữ ký gắn đúng kiện nhưng thiếu nội dung xác nhận | Không đủ bằng chứng về phạm vi | Bổ sung/xác nhận lại hoặc duyệt ngoại lệ có lý do |
| COD báo đã thu khác số phải thu | Tách xác nhận hàng và tiền; ghi nhận khoản lệch | Không tự thay số phải thu hoặc coi POD là bằng chứng đã thu đúng |
| Một kiện đã giao được đưa vào yêu cầu giao mới | Kiểm tra trạng thái và nhiệm vụ hiện hành | Chặn chốt lặp; nếu là nghiệp vụ điều chỉnh thì dùng luồng riêng |

### Quét trùng không đồng nghĩa mọi sự kiện giống nhau

Một kiện có thể được quét hợp lệ nhiều lần: xuất kho, lên xe, tới điểm giao, giao lại. Chống trùng bằng cặp “mã kiện + trạng thái” sẽ làm mất sự kiện hợp lệ ở những lần khác.

Cần phân biệt:

- **Gửi lại:** cùng mã sự kiện, cùng nội dung. Chỉ xử lý một lần.
- **Quét thêm:** mã sự kiện mới trong cùng lần giao. Lưu dấu vết nếu cần nhưng không nhân đôi kết quả bàn giao hoặc COD.
- **Lần giao mới:** mã lần giao mới theo nhiệm vụ hợp lệ. Không bị loại là trùng chỉ vì cùng kiện hoặc cùng trạng thái đề nghị.

Đối với yêu cầu dùng OTP chung cho nhiều kiện, việc gửi lại phải trả được cùng kết quả xác nhận của tập kiện ban đầu. Không báo sai “mã đã dùng” nếu đây chỉ là gửi lại chính yêu cầu đã thành công; cũng không cho dùng mã đó để xác nhận một tập kiện khác.

## 8. Mất kết nối và cập nhật sai thứ tự

### 8.1. Lưu được trên thiết bị chưa phải được chấp nhận

Ngoại tuyến có thể cho phép lưu ảnh, chữ ký và khai báo kết quả cục bộ theo chính sách. Mỗi dữ liệu phải giữ nguyên mã kiện, mã lần giao, phạm vi, người thực hiện, mã sự kiện và trạng thái đồng bộ.

Khi có mạng, dữ liệu được gửi lại với cùng định danh, không tạo sự kiện mới mỗi lần thử. Hệ thống phải phản hồi rõ đã nhận nội dung gì, nội dung nào thiếu, nội dung nào bị từ chối. Thiết bị chỉ dọn dữ liệu tạm theo chính sách sau khi xác nhận tiếp nhận cần thiết, không xóa ảnh chỉ vì đã bắt đầu gửi.

Nếu xác thực mã cần dịch vụ trực tuyến, ứng dụng không được hiện “mã hợp lệ” khi chưa kiểm tra. Có thể ghi nhận “chờ xác thực” nếu quy trình cho phép, nhưng phải có giới hạn vận hành rõ ràng. Nếu không có phương thức ngoại tuyến được phê duyệt, cần phương án bàn giao khác được phép hoặc dừng bước chốt, không yêu cầu nhân viên tự bỏ qua xác nhận.

Không tự gia hạn mã hết hạn, không tạo bằng chứng thay người nhận và không coi mất mạng là lý do để dùng lại chữ ký cũ.

### 8.2. Hai mốc thời gian và thứ tự nghiệp vụ

Cần phân biệt ít nhất:

- Thời điểm thiết bị khai rằng hành động xảy ra.
- Thời điểm hệ thống tiếp nhận/chấp nhận dữ liệu.

Đồng hồ thiết bị có thể sai; thời điểm ảnh trong tệp cũng không phải nguồn tin tuyệt đối. Không chọn kết quả mới nhất chỉ theo một dấu thời gian. Hệ thống phải xét mã lần giao, quan hệ trước–sau, phiên bản đối tượng và quy tắc chốt.

Ví dụ, báo cáo thất bại của `A-02` được gửi muộn sau khi `A-03` đã giao thành công. Sự kiện muộn không được mở lại `A-02` hoặc ghi đè `A-03`. Nó có thể được ghi vào lịch sử đúng lần nếu hợp lệ; mâu thuẫn thực chất phải được đưa ra xử lý, không bỏ qua chỉ vì đã có kết quả mới.

Nếu ảnh đến trước bản ghi lần giao do thứ tự đồng bộ, có hai lựa chọn nghiệp vụ rõ ràng: từ chối có thể thử lại sau, hoặc giữ trong vùng chờ có kiểm soát để liên kết khi dữ liệu cha đến. Không tự tạo một lần giao “gần giống” để gắn ảnh. Dữ liệu mồ côi phải có thời hạn và trách nhiệm xử lý, không nằm vô hạn trong kho ảnh.

## 9. Sản phẩm mẫu: một vận đơn, hai kiện, hai lượt ghé

### 9.1. Dữ kiện và chính sách giả định

Đơn hàng `O-784` được vận chuyển theo vận đơn `W-784`, gồm hai kiện:

| Kiện | COD được phân bổ theo chính sách của ví dụ | Lượt ghé đầu |
|---|---:|---|
| K-01 | 600.000 đồng | Người nhận đồng ý nhận |
| K-02 | 400.000 đồng | Người nhận yêu cầu hẹn lại |
| Tổng | 1.000.000 đồng | Chưa nhận đủ hai kiện |

Đây là phân bổ đã được phê duyệt cho ví dụ, không phải quy tắc mặc định rằng COD luôn chia đều hay theo giá trị hàng. Dịch vụ cho phép nhận một phần số kiện. Mỗi kiện giao thành công cần một ảnh bàn giao hợp lệ và kết quả mã xác nhận đúng phạm vi. Không yêu cầu chữ ký thêm trong ví dụ này. Việc xác nhận nhận hàng không đồng nghĩa xác nhận đã nộp tiền về bưu cục.

Lượt ghé `V-01` gồm `A-01/K-01` và `A-02/K-02`. Sau khi hẹn lại, `A-02` đóng với kết quả không bàn giao. Lượt ghé `V-02` tạo `A-03/K-02`.

### 9.2. Diễn biến và liên kết đúng

| Bước | Sự kiện | Liên kết/kết quả đúng |
|---|---|---|
| 1 | Quét K-01 và K-02 tại V-01 | Mở đúng A-01 và A-02; chưa có kiện nào được chấp nhận giao thành công |
| 2 | Người nhận chỉ đồng ý nhận K-01 | Phạm vi S-01 chỉ gồm A-01/K-01; A-02 có kết quả hẹn lại |
| 3 | Chụp ảnh E-01 cho K-01 | Liên kết E-01 → A-01/K-01, mục đích ảnh bàn giao |
| 4 | Xác thực yêu cầu mã C-01 cho S-01 | Lưu kết quả hợp lệ của C-01; không lưu mã bí mật |
| 5 | Báo đã thu 600.000 đồng | Ghi giao dịch thu R-01 gắn nghĩa vụ tiền của K-01 theo quy tắc ví dụ |
| 6 | Tiếp nhận đủ POD và chấp nhận A-01 | K-01 hoàn tất giao; K-02 chưa giao; W-784 mới giao một phần |
| 7 | Thiết bị gửi lại bước 5 và 6 | Cùng mã yêu cầu nên không thêm 600.000 đồng và không thêm kết quả giao |
| 8 | V-02 giao K-02 với ảnh E-02 và yêu cầu mã C-02 mới cho S-02 chỉ gồm A-03/K-02 | Bộ bằng chứng của A-03/K-02, không kế thừa C-01 hoặc ảnh E-01 |
| 9 | Thu và ghi nhận thêm 400.000 đồng | Tổng thu được ghi nhận là 1.000.000 đồng, không phải 1.600.000 đồng |
| 10 | Báo cáo hẹn lại của A-02 được gửi muộn | Bổ sung lịch sử A-02 nếu hợp lệ; không đổi K-02 từ đã giao thành hẹn lại |

Tổng số tiền ghi nhận thu sau bước 5 là 600.000 đồng; nghĩa vụ còn lại theo ví dụ là 400.000 đồng. Sau bước 9, số thu cộng dồn là 600.000 + 400.000 = 1.000.000 đồng. Chưa thể kết luận đã đối soát hoặc đã nộp đủ nếu thiếu dữ liệu của các bước tài chính đó.

### 9.3. Ba cách liên kết sai

**Sai 1: Lưu ảnh E-01 ở cấp W-784 rồi tự áp dụng cho mọi kiện.** K-02 có thể bị đóng đã giao dù không được bàn giao. Cần giữ liên kết chính xác đến A-01/K-01; hiển thị ảnh ở trang vận đơn chỉ là cách tổng hợp, không làm rộng phạm vi bằng chứng.

**Sai 2: Dùng lại C-01 ở A-03 vì “cùng số điện thoại”.** C-01 chỉ xác nhận S-01 ở lần trước. A-03 cần yêu cầu phù hợp của chính nó. Cùng người nhận không làm hai lần giao thành một.

**Sai 3: Sửa liên kết E-01 từ A-01 sang A-03 để bù thiếu ảnh.** Việc này không phản ánh hành vi bàn giao đã xảy ra. Nếu thiếu E-02, A-03 phải chờ bổ sung hoặc xử lý ngoại lệ theo thẩm quyền; không di chuyển bằng chứng của lần trước để làm đủ hồ sơ.

### 9.4. Nhánh có chữ ký chung

Giả sử ở một tình huống khác, cả K-01 và K-02 đều được nhận tại V-01 và dịch vụ dùng chữ ký thay mã. Một chữ ký `E-SIGN-01` có thể xác nhận cả hai nếu màn hình xác nhận đã liệt kê đúng hai cặp `A-01/K-01`, `A-02/K-02` và người nhận đã đồng ý nội dung đó.

Nếu sau khi ký mới phát hiện K-02 chưa bàn giao, không giữ chữ ký cũ và đổi danh sách thành chỉ K-01 như thể đó là nội dung ban đầu. Phải mở quy trình điều chỉnh, giữ dấu vết phạm vi cũ và thu lại xác nhận phù hợp. Dữ kiện của nhánh này độc lập với diễn biến dùng mã ở trên, không cộng thêm tiền hoặc số lần giao vào ví dụ chính.

### 9.5. Hồ sơ đầu ra hoàn chỉnh và lý do thiết kế

Ở cuối nhánh chính dùng mã, bộ hồ sơ nghiệp vụ được bàn giao cho vận hành và kiểm thử như sau. Ảnh đã được tiếp nhận, đọc được; C-01 và C-02 là tham chiếu kết quả xác thực hợp lệ, không phải giá trị mã bí mật.

| Cặp lần giao–kiện | Phạm vi được xác nhận | Ảnh và kết quả mã được tính | Kết quả cuối của lần giao | COD ghi nhận thu |
|---|---|---|---|---:|
| A-01/K-01 tại V-01 | S-01, chỉ A-01/K-01 | E-01 và C-01 | Chấp nhận giao thành công | 600.000 đồng, một giao dịch R-01 |
| A-02/K-02 tại V-01 | Không có xác nhận nhận hàng | Không có POD giao thành công; giữ báo cáo hẹn lại ở lịch sử A-02 | Không bàn giao, hẹn lại | 0 đồng |
| A-03/K-02 tại V-02 | S-02, chỉ A-03/K-02 | E-02 và C-02 | Chấp nhận giao thành công | 400.000 đồng, một giao dịch riêng của A-03 |

Vận đơn W-784 kết thúc với hai kiện được chấp nhận giao; tổng thu ghi nhận trên bảng kê là 1.000.000 đồng. Trạng thái nộp tiền/đối soát vẫn chưa được kết luận. Báo cáo muộn của A-02 được tra cứu ở đúng lịch sử, không trở thành kết quả hiện hành của K-02. Các tiêu chí AC-01 đến AC-10 bên dưới là bộ kiểm thử cho quy tắc liên kết và các nhánh ngoại lệ của thiết kế này.

Ba quyết định thiết kế cần giải thích được:

1. **Định danh lần giao riêng cho từng kiện:** A-02 và A-03 không dùng chung kết quả, vì cùng một kiện có thể hẹn lại ở lượt đầu rồi giao thành công ở lượt sau. Đây là cơ sở xử lý báo cáo muộn mà không chỉ so dấu thời gian.
2. **Cố định tập kiện của từng phạm vi:** S-01 và S-02 được xác nhận riêng, vì nhận K-01 không tạo sự đồng ý nhận K-02. Ảnh chung hoặc chữ ký chung chỉ dùng cho đúng tập đã trình bày, như nhánh độc lập ở mục 9.4.
3. **Tách liên kết bằng chứng, sự kiện chốt và giao dịch thu:** tải lại E-01 hay gửi lại R-01 không tạo lần giao hoặc khoản thu mới. Nhờ đó có thể xác minh POD và đối chiếu tiền độc lập, truy nguyên từng quyết định mà không sao chép dữ liệu cá nhân không cần thiết.

## 10. Khi bằng chứng hoặc liên kết bị gắn sai

Nguyên tắc là sửa quan hệ sai, không sửa lịch sử để tạo cảm giác chưa từng có sai sót.

Một quy trình điều chỉnh cần phân biệt:

1. **Yêu cầu điều chỉnh:** ai phát hiện, liên kết nào bị nghi sai, lý do và ảnh hưởng dự kiến.
2. **Kiểm tra:** xác minh kiện, lần giao, nội dung tệp và phạm vi ban đầu bằng dữ liệu được phép truy cập.
3. **Quyết định:** thu hồi hiệu lực liên kết cũ, bổ sung liên kết đúng nếu có cơ sở và quyền hạn, hoặc yêu cầu bằng chứng mới.
4. **Đánh giá lại:** tính lại độ đầy đủ POD và các kết quả phụ thuộc. Nếu việc sửa ảnh hưởng trạng thái đã công bố hoặc hồ sơ khiếu nại, xử lý tác động theo quy trình được duyệt.
5. **Lưu dấu vết:** ghi trước–sau, lý do, người duyệt, thời điểm và các quyết định liên quan theo chính sách lưu giữ.

Không cho phép đổi `parcel_id` hoặc `attempt_id` của một bằng chứng đã được chấp nhận mà không có kiểm soát. “Gắn lại” một ảnh đã chụp đúng kiện nhưng chọn nhầm hồ sơ là trường hợp khác với “tạo ảnh mới cho lần không có bằng chứng”. Trường hợp thứ hai không được giải quyết bằng tái sử dụng ảnh cũ.

Vai trò đề xuất điều chỉnh, người duyệt và người quyết định tác động tài chính nên được phân quyền theo mức rủi ro. Một nhân viên không nên tự hoàn tất mọi bước đối với điều chỉnh làm thay đổi kết quả giao đã chốt hoặc nghĩa vụ COD nếu chính sách yêu cầu kiểm soát độc lập.

Giữ dấu vết không đồng nghĩa lưu mọi ảnh và dữ liệu cá nhân vô thời hạn. Quy tắc lưu giữ, hạn chế truy cập và xóa dữ liệu phải áp dụng cả bản chính, bản tạm và dấu vết điều chỉnh; chỉ giữ phần cần thiết theo chính sách và nghĩa vụ đã được xác định.

## 11. Quyền riêng tư và khả năng truy xuất trong vận hành

Bằng chứng phải đủ dùng cho giao nhận và khiếu nại, không trở thành bộ sưu tập thông tin ngoài mục đích.

- Chỉ thu những góc ảnh cần thiết cho kiện và hành vi bàn giao. Tránh mặt người, nội thất, giấy tờ tùy thân hoặc dữ liệu người xung quanh nếu không có yêu cầu hợp lệ.
- Chỉ lấy tên/vai trò người nhận ở mức cần thiết. “Nhận thay” phải theo chính sách dịch vụ, không tự yêu cầu chụp thêm giấy tờ khi quy trình không cần.
- Tách quyền xem tình trạng giao với quyền mở ảnh/chữ ký. Người theo dõi vận đơn không nhất thiết được xem toàn bộ bằng chứng.
- Liên kết tệp không được công khai chỉ vì khó đoán. Việc mở tệp cần kiểm tra quyền; đường dẫn dùng tạm nên có giới hạn theo cơ chế được triển khai.
- Ghi nhận lượt xem, tải xuống hoặc sửa liên kết khi cần kiểm soát, nhưng không đưa ảnh, chữ ký hay mã bí mật vào nhật ký chung.
- Bảo vệ dữ liệu cục bộ trên thiết bị và dọn bản tạm theo chính sách sau khi đồng bộ được xác nhận. Khi mất thiết bị, quy trình cần biết dữ liệu nào còn chưa gửi.
- Nếu dùng vị trí địa lý, xác định mục đích, mức chính xác và cách xử lý trường hợp không có vị trí. Vị trí gần địa chỉ không tự chứng minh đã giao đúng người.
- Báo cáo và môi trường huấn luyện/kiểm thử dùng dữ liệu giả lập hoặc đã xử lý phù hợp, không sao chép bằng chứng thật chỉ vì thuận tiện.

Màn hình phục vụ khiếu nại nên cho người có quyền đi từ kiện → các lần giao → phạm vi xác nhận → bằng chứng đang có hiệu lực và lịch sử điều chỉnh. Không bắt họ suy đoán thứ tự từ tên ảnh hoặc thư mục tải xuống.

## 12. Tiêu chí nghiệm thu theo kết quả nghiệp vụ

Các tiêu chí dưới đây minh họa cho chính sách của ví dụ. Khi đưa vào dự án, cần thay bằng tổ hợp bằng chứng và phân quyền đã được phê duyệt.

### AC-01: Không chấp nhận cặp kiện–lần giao không khớp

- **Cho trước:** A-01 thuộc K-01.
- **Khi:** yêu cầu gắn ảnh khai K-02 và A-01.
- **Thì:** hệ thống từ chối liên kết với lý do rõ ràng; không cập nhật POD hoặc kết quả giao của cả hai kiện.

### AC-02: Không mở rộng xác nhận sang kiện chưa nhận

- **Cho trước:** vận đơn có K-01 và K-02; S-01 chỉ xác nhận A-01/K-01.
- **Khi:** ảnh E-01 và kết quả C-01 được chấp nhận đầy đủ.
- **Thì:** chỉ K-01 được ghi nhận kết quả giao theo S-01; K-02 giữ kết quả riêng; vận đơn chưa giao đủ.

### AC-03: Chống ghi nhận lặp cả hàng và tiền

- **Cho trước:** yêu cầu chốt giao Q-01 và giao dịch thu R-01 là 600.000 đồng đã được chấp nhận.
- **Khi:** thiết bị gửi lại cùng mã và cùng nội dung sau khi mất phản hồi.
- **Thì:** trả kết quả đã có, không tạo lần giao mới, không cộng thêm tiền. Nếu cùng mã nhưng đổi nội dung, báo xung đột thay vì ghi đè.

### AC-04: Thay phạm vi làm mất hiệu lực yêu cầu mã cũ

- **Cho trước:** C-10 được tạo cho phạm vi gồm hai kiện.
- **Khi:** người nhận chỉ nhận một kiện trước khi xác nhận.
- **Thì:** C-10 không được dùng để hoàn tất phạm vi đã thay đổi; cần yêu cầu mới đúng nội dung thực tế. Không tự coi việc xác thực C-10 là nhận đủ hai kiện.

### AC-05: Ngoại tuyến không giả báo xác thực thành công

- **Cho trước:** chính sách yêu cầu kiểm tra mã trực tuyến; thiết bị mất mạng.
- **Khi:** nhân viên lưu ảnh và khai báo kết quả cục bộ.
- **Thì:** giao diện phân biệt đã lưu cục bộ với đã chấp nhận; chưa đánh dấu mã hợp lệ; chỉ được chốt sau khi kiểm tra thành công hoặc theo luồng ngoại lệ được phép.

### AC-06: Sự kiện cũ không ghi đè lần giao mới

- **Cho trước:** A-03/K-02 đã được chấp nhận giao thành công.
- **Khi:** báo cáo hẹn lại hợp lệ của A-02/K-02 đến muộn.
- **Thì:** lưu đúng lịch sử A-02 nếu được phép; không đổi kết quả A-03 hoặc trạng thái hiện hành thành hẹn lại. Mâu thuẫn cần điều tra được hiển thị riêng.

### AC-07: Tệp chưa sẵn sàng không làm đủ hồ sơ

- **Cho trước:** chính sách yêu cầu ảnh đọc được; bản ghi E-02 đã tạo nhưng tải tệp chưa hoàn tất hoặc tệp không đọc được.
- **Khi:** gửi yêu cầu chốt POD của A-03.
- **Thì:** POD chưa đủ, hệ thống chỉ rõ ảnh còn thiếu/lỗi và cho thử lại trong đúng ngữ cảnh; không yêu cầu tạo lần giao mới để bù lỗi tải ảnh.

### AC-08: Sửa liên kết có thể làm mất điều kiện chốt

- **Cho trước:** E-01 đang được dùng để chấp nhận A-01.
- **Khi:** người có quyền thu hồi liên kết vì gắn sai.
- **Thì:** lưu dấu vết và đánh giá lại hồ sơ A-01; không tiếp tục hiển thị “đủ bằng chứng” dựa trên liên kết đã thu hồi. Tác động đến trạng thái và tiền đi theo quy trình điều chỉnh, không tự đổi số thu.

### AC-09: Ảnh chung không lan ngoài phạm vi

- **Cho trước:** ảnh E-GROUP được phép chứng minh hai kiện trong S-GROUP.
- **Khi:** tiếp nhận đủ hai liên kết hợp lệ.
- **Thì:** cả hai hồ sơ có thể dùng chung một tệp; một kiện thứ ba cùng vận đơn không được hưởng bằng chứng đó nếu không thuộc phạm vi.

### AC-10: Sai lệch COD không bị che bởi POD hợp lệ

- **Cho trước:** K-02 có số phải thu 400.000 đồng, báo thu 350.000 đồng và bộ POD hàng hóa hợp lệ.
- **Khi:** xử lý kết quả giao.
- **Thì:** ghi nhận sai lệch 50.000 đồng theo quy trình; không sửa số phải thu thành 350.000 đồng và không tự công bố đã thu đủ. Việc giữ chờ hay chấp nhận riêng phần hàng phụ thuộc chính sách được chốt.

## 13. Các câu hỏi BA cần chốt với vận hành

Đây là các quyết định cần thống nhất theo dịch vụ, không phải câu hỏi có một đáp án dùng chung cho mọi doanh nghiệp.

1. Định nghĩa lần giao bắt đầu và kết thúc ở đâu? Quét lặp khi nào chỉ là thao tác lặp, khi nào là nhiệm vụ giao lại?
2. Một vận đơn nhiều kiện cho phép nhận riêng từng kiện không? Có cho nhận một phần nội dung bên trong kiện không?
3. Với mỗi kết quả giao, cần tổ hợp ảnh, chữ ký, mã nào? Có ngoại lệ nào được duyệt, bởi ai và bằng thông tin gì?
4. Người nhận được nhìn thấy danh sách kiện, số lượng và nội dung tiền nào trước khi xác nhận? Thay đổi nội dung sau xác nhận xử lý ra sao?
5. Ảnh/chữ ký chung được dùng trong phạm vi nào? Có chứng minh rõ từng kiện thuộc phạm vi đó không?
6. Khi mất mạng, được tiếp tục thao tác đến bước nào? Ai theo dõi các báo cáo đã bàn giao nhưng chưa đủ POD?
7. Khi hai thiết bị cập nhật cùng kiện hoặc sự kiện đến sai thứ tự, ai có quyền quyết định kết quả và dựa vào dấu vết nào?
8. COD phân bổ, ghi nhận, đối soát và điều chỉnh độc lập với POD như thế nào? Ai xử lý khoản thiếu/thừa?
9. Ai được xem hoặc tải ảnh/chữ ký? Dữ liệu được lưu bao lâu, xử lý bản tạm và yêu cầu xóa thế nào theo chính sách được duyệt?

## Lỗi thường gặp và cách sửa

| # | Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Tải ảnh xong mới lấy mã kiện đang mở để gắn ảnh | Nhầm ngữ cảnh giao diện với ngữ cảnh chụp; đổi màn hình làm ảnh K-01 sang K-02 | Giữ cặp kiện–lần giao từ lúc thu nhận đến lúc tiếp nhận. Sai: E-01 → màn hình hiện tại; đúng: E-01 → A-01/K-01, phía nhận kiểm tra cặp này |
| 2 | Cho thêm kiện vào phạm vi chữ ký sau khi người nhận ký | Chỉ lưu nét ký, không cố định nội dung; kiện chưa nhận bị coi đã nhận | Lưu phiên bản nội dung xác nhận. Sai: sửa S-01 đã ký; đúng: điều chỉnh có dấu vết và thu xác nhận mới cho phần thay đổi theo chính sách |
| 3 | Có mã tệp là đánh dấu POD đã đủ | Bản ghi tệp bị nhầm với tệp đã tiếp nhận; nhân viên rời điểm giao trong khi ảnh lỗi | Chỉ tính ảnh đã tải xong, đọc được và đúng mục đích. Ví dụ E-02 còn lỗi tải phải hiện thiếu ảnh, cho gửi lại đúng lần giao |
| 4 | Dùng mã của lần trước vì cùng người nhận | Chỉ kiểm tra số điện thoại, bỏ qua phạm vi và hiệu lực; xác nhận không chứng minh lần giao hiện tại | Kiểm tra yêu cầu mã, phạm vi, phiên bản và kết quả xác thực. C-01 của A-01 không dùng cho A-03; thiếu mã mới thì chờ hoặc đi luồng ngoại lệ được duyệt |
| 5 | Chống trùng theo mã kiện và trạng thái, hoặc cộng tiền mỗi lần gửi | Không phân biệt gửi lại, quét thêm và giao lại; mất sự kiện hợp lệ hoặc thu bị ghi hai lần | Dùng mã sự kiện/yêu cầu ổn định trong phạm vi tổ chức và thao tác. Cùng mã cùng nội dung trả kết quả cũ; cùng mã đổi nội dung báo xung đột; lần giao lại có mã riêng |
| 6 | Bản tin đến sau ghi đè toàn bộ trạng thái hiện hành | Chỉ dựa vào thời điểm tiếp nhận; báo cáo hẹn lại cũ làm kiện đã giao quay về chưa giao | Kiểm tra lần giao, phiên bản và quan hệ trước–sau. Báo cáo A-02 đến muộn chỉ vào lịch sử A-02 khi hợp lệ, không sửa A-03 |
| 7 | POD hợp lệ thì đặt COD thành đã thu đủ hoặc đã đối soát | Trộn xác nhận hàng với nghĩa vụ tiền; khoản thiếu bị che và bưu cục không truy được người xử lý | Đối chiếu số phải thu với từng giao dịch thu và bảng kê. Phải thu 400.000, báo thu 350.000 thì ghi lệch thiếu 50.000 đồng; không đổi số phải thu hay suy ra đã nộp tiền |

## Bài thực hành

Bốn bài độc lập, tăng từ kiểm tra liên kết cơ bản đến thiết kế xử lý tổng hợp. Không cộng tiền hoặc ghép phạm vi xác nhận giữa các bài; mọi mã đều giả lập và chỉ dùng hàng hóa thông thường.

### Bài 1. Kiểm tra cặp kiện–lần giao

Vận đơn `W-B1` gồm `K-B11` và `K-B12`; hai lần giao đang mở là `A-B11/K-B11` và `A-B12/K-B12`. Cả hai kiện được báo đã bàn giao. Riêng dịch vụ của bài này chỉ yêu cầu ảnh bàn giao đúng kiện, đọc được và được tiếp nhận; không yêu cầu chữ ký, mã hay COD. Mọi điều kiện quyền và nhiệm vụ đều hợp lệ.

Ảnh `E-B11` chụp K-B11, được tiếp nhận với khai báo A-B11/K-B11. Ảnh `E-B12` chụp K-B12 nhưng yêu cầu liên kết lại khai A-B11/K-B12. Chưa có bằng chứng khác.

1. Lập bảng chấp nhận/từ chối cho hai liên kết, nêu lý do và cặp đúng nếu có cơ sở đề nghị điều chỉnh.
2. Nêu kết quả được chấp nhận cho từng kiện và vận đơn ở thời điểm này; chỉ ra bước còn thiếu để chốt kiện thứ hai.

### Bài 2. Chữ ký chung và thay đổi phạm vi

Vận đơn `W-B2` gồm K-B21, K-B22, K-B23, với lần giao lần lượt là A-B21, A-B22, A-B23. Tại cùng lượt ghé, người nhận nhận K-B21, K-B22 và từ chối K-B23. Dịch vụ của bài này yêu cầu ảnh bàn giao và chữ ký. Ảnh chung E-B2 đã được tiếp nhận, thấy rõ hai kiện được nhận và được phép liên kết đến A-B21/K-B21, A-B22/K-B22.

Người nhận ký E-S2 trên phạm vi `S-B2-v1` chỉ gồm hai cặp trên, không có COD. Sau khi ký, nhân viên đề nghị thêm A-B23/K-B23 vào S-B2-v1 vì cùng vận đơn; chưa có bàn giao, ảnh hay xác nhận nào cho K-B23.

1. Lập tập liên kết hợp lệ của E-B2 và E-S2, rồi xác định kết quả từng kiện và toàn vận đơn.
2. Viết một tiêu chí Cho trước–Khi–Thì cho đề nghị thêm K-B23 sau khi ký; nêu hồ sơ phải có nếu một nhiệm vụ sau thực sự giao được K-B23.

### Bài 3. Sự kiện muộn, gửi lại và lệch COD

Kiện `K-B3` có A-B30 đã đóng hẹn lại và A-B31 giao lại hợp lệ. POD của A-B31 gồm ảnh và kết quả mã đúng phạm vi đã được chấp nhận qua yêu cầu `Q-B31`. COD phải thu là 450.000 đồng. Chính sách bài này cho chấp nhận riêng phần giao hàng, còn lệch thu phải chuyển bộ phận COD xử lý, không tự sửa nghĩa vụ tiền.

Bảng kê đã tiếp nhận một giao dịch `R-B31` báo thu 420.000 đồng. Sau đó có ba bản tin: gửi lại R-B31 cùng 420.000 đồng; gửi lại R-B31 nhưng đổi thành 450.000 đồng; báo cáo hẹn lại của A-B30 đến muộn và hợp lệ cho lịch sử cũ. Không có giao dịch điều chỉnh nào được duyệt, không có dữ liệu nộp tiền hoặc đối soát.

1. Lập bảng xử lý ba bản tin, nêu rõ bản tin nào trả kết quả cũ, báo xung đột hay chỉ bổ sung lịch sử.
2. Tính tổng thu ghi nhận, chênh lệch còn thiếu và nêu trạng thái hàng, POD, COD cuối cùng.
3. Viết một tiêu chí Cho trước–Khi–Thì chứng minh rằng sửa số tiền bằng cách tái sử dụng mã giao dịch không làm mất khoản lệch.

### Bài 4. Tổng hợp ngoại tuyến, giao một phần và giao lại

Vận đơn `W-T01` gồm hai kiện `K-T1` và `K-T2`. Lượt ghé `V-T1` có lần giao `A-T1/K-T1` và `A-T2/K-T2`. Dịch vụ cho phép nhận một phần số kiện; mỗi kiện nhận cần ảnh bàn giao và mã xác nhận đúng phạm vi. Xác thực mã cần trực tuyến.

Người nhận chỉ nhận K-T1. Ảnh `E-T1` chụp K-T1 được lưu ngoại tuyến với liên kết A-T1/K-T1. Yêu cầu mã `C-T0` đã được tạo trước đó cho phạm vi cả hai kiện nhưng chưa được xác thực. Ứng dụng đang mất mạng. Nhân viên chuyển sang màn hình K-T2 trong khi ảnh E-T1 chờ tải.

Khi có mạng, ứng dụng gửi E-T1 hai lần với cùng mã sự kiện. Một yêu cầu chốt khai rằng C-T0 đã xác thực hợp lệ cho cả hai kiện, nhưng không có kết quả xác thực từ dịch vụ. Sau đó bộ phận điều phối tạo lần giao lại `A-T3/K-T2` theo nhiệm vụ mới. Không có COD trong bài tập này.

1. E-T1 được phép liên kết với kiện/lần giao nào? Màn hình đang mở khi tải xong có làm thay đổi liên kết không?
2. Có được dùng C-T0 để chốt nhận riêng K-T1 hoặc cả hai kiện không?
3. Cần xử lý hai lần gửi E-T1 như thế nào?
4. Có đủ điều kiện hoàn tất K-T1, K-T2 và toàn bộ W-T01 chưa?
5. Khi giao lại K-T2, được kế thừa ảnh hoặc yêu cầu mã nào? Nếu không, cần thu gì?
6. Cần ghi nhận những trạng thái nào để điều phối biết hàng đã được báo bàn giao nhưng POD chưa hoàn tất?

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

### Đáp án Bài 1

1. E-B11 → A-B11/K-B11 được chấp nhận vì tệp, mục đích và cặp định danh khớp. Liên kết E-B12 → A-B11/K-B12 bị từ chối vì A-B11 thuộc K-B11, không thuộc K-B12. Có cơ sở đề nghị liên kết E-B12 → A-B12/K-B12 do ảnh thật sự chụp K-B12, nhưng phải kiểm tra và điều chỉnh theo quyền, không âm thầm sửa hoặc tự đoán bên tiếp nhận.
2. K-B11 đủ điều kiện chấp nhận giao; K-B12 vẫn báo đã bàn giao nhưng chưa có liên kết ảnh hợp lệ, nên vận đơn chưa được chấp nhận giao đủ. Cần hoàn tất liên kết đúng của E-B12, kiểm tra lại bộ POD rồi chốt A-B12 theo thẩm quyền; không bắt tạo lần giao mới chỉ để sửa lỗi liên kết.

### Đáp án Bài 2

1. E-B2 có hai liên kết ảnh đến A-B21/K-B21 và A-B22/K-B22; E-S2 xác nhận S-B2-v1 đúng hai cặp ấy. K-B21 và K-B22 được chấp nhận giao, K-B23 giữ từ chối ở A-B23, vận đơn mới giao một phần. Một tệp ảnh và một chữ ký có thể dùng chung, nhưng chỉ trong phạm vi thực sự nhận và được chính sách cho phép.
2. **Cho trước** S-B2-v1 đã được ký, chỉ gồm K-B21 và K-B22; **Khi** yêu cầu thêm K-B23 chưa bàn giao; **Thì** từ chối mở rộng phạm vi, giữ nguyên nội dung và dấu vết đã ký, không hoàn tất K-B23. Nếu sau này giao lại thành công, phải có nhiệm vụ/lần giao mới của K-B23, ảnh và chữ ký xác nhận đúng phạm vi mới; không chuyển E-S2 sang hồ sơ đó vì người nhận chưa từng xác nhận nội dung mới.

### Đáp án Bài 3

1. R-B31 gửi lại cùng 420.000 đồng: trả kết quả trước, không cộng thêm tiền. R-B31 đổi 450.000 đồng: báo xung đột, giữ giao dịch 420.000 đồng, không ghi đè. Báo cáo A-B30 hợp lệ: bổ sung đúng lịch sử lần giao cũ; không thay kết quả hiện hành A-B31 vì thứ tự tiếp nhận không phải thứ tự nghiệp vụ.
2. Tổng thu ghi nhận là 420.000 đồng; lệch thiếu = 450.000 − 420.000 = 30.000 đồng. Hàng ở A-B31 được chấp nhận đã giao, POD đủ và đã chấp nhận; COD có lệch thiếu chờ xử lý. Chưa kết luận đã nộp/đối soát. Việc gửi lại hoặc thay nội dung cùng mã không tạo một giao dịch thu mới.
3. **Cho trước** R-B31 đã ghi 420.000 đồng trên nghĩa vụ 450.000 đồng; **Khi** cùng mã R-B31 được gửi với số tiền 450.000 đồng; **Thì** trả lỗi xung đột, giữ số thu 420.000 đồng và khoản lệch 30.000 đồng, ghi dấu vết yêu cầu xử lý. Nếu thực sự có thu bổ sung/điều chỉnh, phải có giao dịch riêng với căn cứ và phê duyệt phù hợp, vì ghi đè làm mất lịch sử thu thực tế.

### Đáp án Bài 4

1. E-T1 giữ liên kết A-T1/K-T1. Không dùng mã kiện đang mở trên giao diện tại thời điểm tải xong. K-T2 không có ảnh bàn giao trong dữ kiện, nên chuyển màn hình không làm rộng phạm vi ảnh.
2. Không được. Phạm vi thực tế đã thay đổi và chưa có xác thực trực tuyến. Cần yêu cầu mã mới đúng phạm vi chỉ nhận K-T1 rồi kiểm tra theo chính sách; không chấp nhận lời khai “đã xác thực” thay kết quả kiểm tra của dịch vụ.
3. Cùng mã sự kiện và cùng nội dung là gửi lại: tiếp nhận/ghi nhận hiệu lực một lần, trả lại cùng kết quả. Không nhân đôi ảnh về mặt nghiệp vụ hay tạo lần giao mới vì bản tin lặp không phải hành vi bàn giao mới.
4. Chưa đủ. K-T1 được báo đã bàn giao và có ảnh chờ/đã tải tùy thời điểm, nhưng thiếu xác nhận hợp lệ; K-T2 chưa được nhận. Không hoàn tất toàn vận đơn. Thiếu bằng chứng không làm sự thật báo bàn giao K-T1 biến mất.
5. A-T3 cần bộ bằng chứng của chính lần giao lại: ảnh bàn giao phù hợp và yêu cầu mã đúng phạm vi mới khi K-T2 thực sự được nhận. Ảnh E-T1 thuộc kiện khác; C-T0 không phải xác nhận hợp lệ của A-T3, nên không kế thừa bằng chứng nào trong hai mục này.
6. Ít nhất phải phân biệt kết quả thực tế được báo, tình trạng đồng bộ tệp, độ đầy đủ POD và kết quả kiểm tra. Đồng thời giữ K-T2 ở kết quả chưa bàn giao/lần giao lại tương ứng, không gộp vào K-T1. COD là không áp dụng trong bài này, tránh tạo nghĩa vụ tiền từ trạng thái POD.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao biết vận đơn và số điện thoại người nhận vẫn chưa đủ để gắn một kết quả mã xác nhận vào hồ sơ giao?
2. Một ảnh chứa hai kiện có bắt buộc phải sao chép thành hai tệp không? Điều kiện nào cho phép cả hai hồ sơ sử dụng ảnh đó?
3. Dấu vân tay tệp giống nhau có chứng minh hai ảnh thuộc cùng một lần giao, hoặc chắc chắn có gian lận không?
4. Vì sao mã sự kiện mới khi quét lại một kiện không nhất thiết tạo ra một lần giao mới?
5. Khi liên kết ảnh đã được dùng để chốt giao bị thu hồi do gắn sai, vì sao không chỉ xóa liên kết rồi giữ nguyên nhãn “đủ POD”?
6. Người được xem trạng thái vận đơn có nên mặc nhiên được tải ảnh và chữ ký không? Cần giới hạn dữ liệu nào trong nhật ký dùng chung?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. Một vận đơn có nhiều kiện và nhiều lần giao; cùng kênh nhận mã không chỉ ra người nhận đã đồng ý phạm vi nào. Cần tham chiếu yêu cầu mã, tập cặp kiện–lần giao, phiên bản nội dung, hiệu lực và kết quả xác thực để không dùng xác nhận của lần trước cho lần hiện tại.
2. Không bắt buộc sao chép. Có thể giữ một evidence_id với các liên kết tường minh đến từng cặp kiện–lần giao được ảnh bao phủ, nếu chính sách cho phép, ảnh đủ nhận diện và mỗi liên kết hợp lệ. Giảm bản sao không có nghĩa được mở rộng phạm vi sang mọi kiện cùng vận đơn.
3. Không. Giá trị băm giống nhau chỉ hỗ trợ nhận biết cùng nội dung tệp; nó không chứng minh nơi chụp, người nhận hay hành vi bàn giao. Ảnh chung được dùng hợp lệ cũng có cùng giá trị băm, nên phải xét ngữ cảnh trước khi kết luận.
4. Quét là sự kiện thao tác; lần giao là đơn vị nghiệp vụ theo nhiệm vụ và vòng đời. Một lần giao có thể có nhiều lần quét, trong khi giao lại phải có căn cứ và mã lần giao mới; nếu đồng nhất hai khái niệm sẽ nhân đôi kết quả và trách nhiệm.
5. Quyết định chốt dựa trên bộ bằng chứng có hiệu lực ở một phiên bản. Khi thu hồi liên kết, bộ đó có thể không còn đủ; cần giữ dấu vết, đánh giá lại và xử lý tác động trạng thái/tiền theo quyền. Xóa lặng lẽ làm quyết định cũ không còn giải thích được và che mất điều kiện thiếu.
6. Không. Theo dõi trạng thái và mở dữ liệu bằng chứng là hai quyền khác nhau; ảnh và chữ ký chỉ dành cho vai trò có mục đích phù hợp. Nhật ký dùng chung chỉ giữ tham chiếu, sự kiện và kết quả cần thiết, không chứa ảnh, nét ký, mã bí mật hoặc dữ liệu cá nhân không cần thiết, vì người xem log có thể rộng hơn người được xem POD.

</details>

## Checklist nghiệm thu

- [ ] Mỗi liên kết khai báo cặp kiện–lần giao; kiểm thử cặp không khớp bị từ chối và không làm đổi kết quả kiện nào.
- [ ] Danh sách kiện, số lượng và nội dung tiền người nhận thấy khớp đúng phiên bản phạm vi được ký/xác nhận; thay đổi không sửa lặng lẽ nội dung đã xác nhận.
- [ ] Tổ hợp ảnh, chữ ký và mã bắt buộc được chốt cho từng dịch vụ/kết quả; tệp chưa tải xong hoặc không đọc được không được tính đủ.
- [ ] Ảnh/chữ ký chung chỉ tác động đến các cặp kiện–lần giao được liệt kê hợp lệ; kiểm thử kiện thứ ba cùng vận đơn không được hoàn tất theo.
- [ ] Nhận một phần số kiện được phân biệt với nhận một phần nội dung kiện; vận đơn chỉ giao đủ khi tất cả kiện thuộc phạm vi hiện hành đạt quy tắc tổng hợp.
- [ ] Mất mạng hiển thị rõ lưu cục bộ, đã gửi và đã chấp nhận; yêu cầu xác thực trực tuyến chưa có kết quả không được báo mã hợp lệ.
- [ ] Gửi lại cùng mã/cùng nội dung trả kết quả cũ; cùng mã/khác nội dung báo xung đột; quét thêm không nhân đôi lần giao hoặc tiền.
- [ ] Sự kiện lần giao cũ đến muộn được gắn đúng lịch sử; kiểm thử không kéo trạng thái của lần giao mới về kết quả cũ.
- [ ] Thu hồi hoặc sửa liên kết có người thực hiện, lý do, quyền duyệt, trước–sau và đánh giá lại bộ POD; không tái sử dụng ảnh cũ để bù hành vi không có bằng chứng.
- [ ] Bảng kê COD đối chiếu được số phải thu, giao dịch thu được chấp nhận, khoản lệch và tình trạng nộp/đối soát riêng; POD đủ không tự xóa khoản thiếu.
- [ ] Quyền xem/tải ảnh và chữ ký được kiểm tra riêng với quyền theo dõi vận đơn; log và dữ liệu kiểm thử không chứa mã bí mật hay bằng chứng thật không được phép dùng.
- [ ] Bản tạm ngoại tuyến, hồ sơ có hiệu lực và lịch sử điều chỉnh có thời hạn lưu giữ, người xử lý dữ liệu mồ côi và cơ chế dọn/xóa theo chính sách đã được duyệt.

## Kết luận

Bằng chứng chỉ có ý nghĩa khi gắn đúng **kiện, lần giao và phạm vi xác nhận**. Ảnh rõ, chữ ký đẹp hay mã hợp lệ đều không sửa được một liên kết sai. Thiết kế nghiệp vụ tốt giữ tách biệt sự thật bàn giao, độ đầy đủ bằng chứng, kết quả kiểm tra và tình trạng COD; nhờ đó giao một phần, gửi lại khi mất mạng hoặc điều chỉnh sai sót không biến thành hoàn tất nhầm hàng và tiền.

## Tài liệu tham khảo

1. [GS1 — EPCIS](https://www.gs1.org/standards/epcis)
   Tra cứu mô hình sự kiện truy xuất, đối tượng và bối cảnh nghiệp vụ để mô tả nhật ký quét/bàn giao; không coi sự tồn tại của sự kiện là bằng chứng người nhận đã đồng ý mọi kiện.
2. [W3C — PROV Data Model (PROV-DM)](https://www.w3.org/TR/prov-dm/)
   Tra cứu quan hệ thực thể, hoạt động và chủ thể để diễn đạt nguồn gốc tệp, liên kết bằng chứng và dấu vết điều chỉnh; chuẩn này không tự quyết định tính đủ của POD.
3. [NIST — Digital Identity Guidelines, SP 800-63-4](https://pages.nist.gov/800-63-4/)
   Tra cứu phần Authentication and Authenticator Management về cơ chế xác thực và bảo vệ dữ liệu xác thực. Dùng để phân tích giới hạn của kết quả kiểm tra mã, không suy ra mã tự chứng minh đã nhận hàng, được nhận thay hoặc đã thu đủ COD.
