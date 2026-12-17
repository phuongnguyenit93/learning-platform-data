# Nghiệm thu quyền xem, sửa, duyệt và xuất hồ sơ theo từng vai trò

> **Trọng tâm:** Nghiệm thu từng quyền trên đúng đối tượng, phiên bản, phạm vi và người thực hiện. Có quyền xem không đồng nghĩa có quyền sửa, duyệt hay xuất. Gom nhóm các nhãn không tạo thêm quyền.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt quyền biết trạng thái với quyền xem nội dung của hồ sơ.
2. Lập ma trận cho bốn vai trò và giải thích từng giới hạn theo phiên bản K1, K2.
3. Nêu đủ căn cứ để kết luận một yêu cầu được phép về mặt quyền, bị từ chối hoặc chưa đủ căn cứ.
4. Nhận diện tự duyệt, sửa bản đã phát hành, suy rộng phạm vi từ NB01/NB02 và suy quyền xuất từ quyền xem.
5. Viết biên bản nghiệm thu giấy có nguồn, chuỗi phiên bản, quyết định và lý do mà không chép nội dung niêm phong.

## 1. Bối cảnh và phạm vi bài học

Trong phân tích vận hành cơ sở y tế, nghiệm thu liên thông phải làm rõ ai được biết trạng thái, ai được sửa bản nháp, ai được duyệt và ai được xem một gói hồ sơ trong phạm vi đã cho phép. Một thao tác có kết quả nghiệp vụ đúng vẫn không được chấp nhận nếu người thực hiện không có quyền, dùng sai phiên bản hoặc vượt phạm vi được giao.

Bài thuộc chương **Nghiệm thu liên thông** của module **BUSINESS_DOMAIN_HEALTHCARE**, tập trung vào phân tích vận hành cơ sở y tế. Toàn bộ hoạt động là đối chiếu thẻ giấy tĩnh và đưa ra kết luận hành chính. Không dùng hồ sơ thật, không thao tác với người bệnh, không mở hệ thống nghiệp vụ và không thực hiện xuất hoặc chuyển dữ liệu. Không có hướng dẫn chuyên môn y tế.

Bốn từ “xem, sửa, duyệt, xuất” trong bài là **các yêu cầu quyền cần được đánh giá trên giấy**. Tình huống xuất chỉ ghi nhận một kết luận giả lập về quyền và phạm vi, không tạo tệp, bản sao hay hướng dẫn thực hiện xuất.

## 2. Bộ thẻ tình huống LK7/DV1

### 2.1. Những dữ kiện được phép sử dụng

LK7 và DV1 là hai nhãn tĩnh của bộ thẻ bài tập. Bài không suy thêm ý nghĩa, đơn vị tổ chức hay quan hệ ngoài những gì đề bài ghi. K1 và K2 là nhãn phiên bản trong cùng tình huống học tập, không phải nội dung để người học tái dựng.

| Thành phần | Dữ kiện của bộ thẻ | Cách sử dụng trong nghiệm thu |
|---|---|---|
| LK7/DV1 | Nhãn ngữ cảnh trên thẻ giấy | Giữ nguyên nhãn trong yêu cầu và quyết định; không tự suy phạm vi khác |
| K1 | Phiên bản lịch sử đã phát hành; nội dung không được cung cấp, được biểu diễn bằng phần niêm phong | Giữ nguyên K1, dấu nguồn và vị trí lịch sử; không mở, sửa hoặc chép lại nội dung |
| K2 ở mốc A | Bản nháp giấy nối tiếp K1 | Chỉ người biên tập được giao quyền phù hợp mới sửa bản nháp giấy |
| K2 ở mốc B | Sau đó được một người duyệt khác người biên tập phê duyệt độc lập, khi đủ căn cứ | Giữ dấu duyệt gắn đúng K2 và người duyệt; không coi việc duyệt là tự động phát hành hoặc xuất |
| Nguồn và chuỗi phiên bản | K1 vẫn được giữ; K2 có dấu nguồn và quan hệ tiếp nối K1 | Không thay K1 bằng K2 theo cách làm mất dấu nguồn hoặc lịch sử |
| NB01/NB02 | Hai nhãn có thể được trình bày trong một nhóm học tập | Việc đặt cạnh nhau hoặc gom nhóm không cấp thêm quyền cho nhãn còn lại |

“Mốc A” và “mốc B” chỉ thứ tự các ảnh chụp trạng thái trên giấy, không phải lịch thao tác hệ thống. Khi phân tích mốc A, không lấy việc K2 được duyệt ở mốc B để hợp thức hóa một quyết định trước đó.

Bộ thẻ không cung cấp nội dung K1. Các phiếu sửa K2 chỉ dùng nhãn như “mục hành chính trong phạm vi được giao”, không điền thông tin cá nhân hay nội dung chuyên môn. Không yêu cầu người học dựng thêm nội dung hồ sơ để hoàn thành bài.

### 2.2. Tách ba lớp chứng cứ

**Lớp siêu dữ liệu:** Nhãn LK7/DV1, nhãn phiên bản, trạng thái giấy, vai trò, căn cứ phân quyền, phạm vi, dấu nguồn và quan hệ K1 đến K2. Chỉ sử dụng những trường tối thiểu mà bài tập cho phép. Trong thực tế, siêu dữ liệu cũng cần được phân quyền; bài tập không xem đó là thông tin tự do công khai.

**Lớp nội dung niêm phong:** Nội dung hồ sơ được tượng trưng bằng một phần niêm phong. Biết nhãn K1 hoặc biết K2 nối tiếp K1 không cho phép biết nội dung bên trong. Danh sách thành phần của gói cũng không đồng nghĩa với quyền đọc từng thành phần.

**Lớp căn cứ quyền:** Phiếu giấy cho biết một chủ thể được thực hiện hành động nào, trên đối tượng và phiên bản nào, trong phạm vi nào. Đây là căn cứ để kết luận quyền. Không lấy tên vai trò, nhãn nhóm hoặc việc đã từng xem một phiên bản thay cho phiếu này.

Nếu phiếu thiếu phạm vi, ghi **chưa đủ căn cứ; chưa chấp nhận quyền**. Không tự điền NB01/NB02, LK7/DV1 hoặc “toàn bộ” để làm cho phiếu có vẻ đầy đủ.

### 2.3. Hồ sơ nghiệm thu tối thiểu

Một dòng đánh giá trên giấy cần trả lời:

- Ai là người được xem xét quyền, với vai trò nào trong tình huống?
- Hành động yêu cầu là xem trạng thái, xem nội dung, sửa nháp, duyệt hay xác nhận quyền xuất giả lập?
- Đối tượng, phiên bản và mốc trạng thái nào đang được đánh giá?
- Căn cứ cấp quyền có ghi rõ phạm vi của đúng hành động đó không?
- Ai là người đã biên tập bản nháp và ai là người duyệt?
- Nguồn và quan hệ K1 đến K2 được giữ thế nào?
- Quyết định là gì, căn cứ nằm ở thẻ nào và còn điểm nào chưa giải quyết?

Đây là phiếu lập luận nghiệp vụ. Không cần địa chỉ hệ thống, tài khoản, đường dẫn dữ liệu hay thông tin kỹ thuật truy cập.

## 3. Vai trò và ranh giới hành động

### 3.1. Tiếp nhận: chỉ biết trạng thái được giao

Vai trò tiếp nhận chỉ được đối chiếu **trạng thái hành chính** theo phạm vi đã có căn cứ trên thẻ. Ví dụ, vai trò này có thể xác định một thẻ đang ghi “nháp” hay “đã duyệt” nếu đó là trường được phép biết trong bài tập.

Quyền này không bao gồm đọc nội dung niêm phong, sửa K2, duyệt K2 hoặc xác nhận quyền xuất. Cũng không bao gồm tự đi theo quan hệ phiên bản để xem thêm K1. Nếu một phiếu trạng thái gộp cả phần nội dung, người nghiệm thu không chấp nhận phiếu đó cho vai trò tiếp nhận chỉ vì tiêu đề là “trạng thái”.

### 3.2. Biên tập: chỉ sửa bản nháp giấy được giao

Người biên tập chỉ được sửa **bản nháp giấy K2 ở mốc A**, trong phần hành chính mà căn cứ quyền đã chỉ rõ. Người này không có quyền thay đổi K1 đã phát hành và không được tự phê duyệt thay đổi do mình biên tập.

Việc sửa một bản nháp trong phạm vi được giao không cấp quyền xem trọn gói hồ sơ. Nếu cần đánh giá một yêu cầu vượt phần nháp đã được giao, giữ yêu cầu đó ở trạng thái chưa được chấp nhận cho đến khi có đủ căn cứ riêng. Không đưa cách tiếp cận thêm nội dung vào bài tập.

Sau khi K2 được duyệt ở mốc B, phiếu cho phép sửa **bản nháp** không còn là căn cứ để thay đổi chính bản K2 đã được duyệt. Bất kỳ yêu cầu thay đổi tiếp nào phải được nhận diện là yêu cầu mới và được quyết định riêng; bài này không tự tạo thêm phiên bản.

### 3.3. Người duyệt độc lập: khác người biên tập

Vai trò duyệt cần căn cứ riêng cho đúng bản nháp K2 và phạm vi được xem xét. Việc người duyệt có mặt trong lớp, có thâm niên hoặc mang nhãn vai trò “duyệt” chưa đủ để chứng minh quyền trên mọi đối tượng.

Điều kiện độc lập gắn với **người thực hiện**, không chỉ với tên vai trò. Cùng một người biên tập rồi đổi thẻ vai trò thành người duyệt vẫn là tự duyệt. Trong tình huống này, kết luận phải là từ chối chấp nhận quyết định tự duyệt.

Người duyệt chỉ nhận phần giấy giả lập được cho phép để đánh giá K2. Quyền duyệt không ngầm cho phép đọc toàn bộ K1, sửa bản đã phát hành hoặc xuất hồ sơ. Nếu việc đánh giá đòi hỏi căn cứ mà bộ thẻ không cung cấp, ghi nhận phần thiếu, không tự suy đoán từ nội dung niêm phong.

### 3.4. Giảng viên: căn cứ riêng cho từng phạm vi

Giảng viên có thể được **ủy quyền riêng** cho việc xem trọn gói hồ sơ giấy giả lập trong một phạm vi xác định, hoặc cho việc xác nhận giả lập quyền xuất và phạm vi xuất. Hai quyền này phải được xét riêng. Nhãn “giảng viên” không tự mang một trong hai quyền.

Trong bài tập, người học chỉ ghi kết luận dựa trên thẻ ủy quyền do đề cung cấp, không mở phần niêm phong. Nếu đề không cấp một thẻ ủy quyền cho trường hợp cụ thể, không được mặc định rằng thẻ đó tồn tại.

Xác nhận giả lập quyền xuất phải nêu đúng người, mục đích, đối tượng, phiên bản, phần thông tin và bên nhận giả định nếu những yếu tố đó cần để xác định phạm vi. Thiếu căn cứ về một phần bắt buộc thì ghi chưa đủ căn cứ. Dù đầy đủ, kết quả bài vẫn chỉ là một dòng kết luận trên giấy, không tạo hoặc chuyển bất kỳ hồ sơ nào.

Các phạm vi **xem**, **phát hành** và **xác nhận quyền xuất giả lập** phải có căn cứ ký xác nhận riêng cho từng hành động; một dấu ký không được hiểu thành “toàn quyền”. Trong bài tập, dấu “đã ký” chỉ là dữ kiện giả định trên thẻ giấy, không phải chữ ký thật hay bằng chứng pháp lý. Thẻ phải nêu chủ thể cấp quyền, người nhận quyền, hành động, phiên bản, phạm vi và mốc áp dụng. Dấu duyệt nội dung K2 chứng minh quyết định duyệt ở mốc B, không thay cho căn cứ cấp quyền xem, phát hành hoặc xác nhận xuất. Bộ dữ kiện gốc chưa cung cấp căn cứ phát hành K2 nên không được bổ sung trạng thái “đã phát hành” cho K2.

### 3.5. Ma trận quyền dùng khi đọc thẻ

| Hành động được đánh giá | Tiếp nhận | Biên tập | Người duyệt độc lập | Giảng viên |
|---|---|---|---|---|
| Biết trạng thái trong phạm vi được giao | Chỉ trường trạng thái được phép | Chỉ phần phục vụ nhiệm vụ được giao | Chỉ phần phục vụ nhiệm vụ được giao | Theo thẻ ủy quyền phù hợp |
| Đọc trọn gói hồ sơ giấy giả lập | Không thuộc quyền tiếp nhận | Không suy từ quyền sửa nháp | Không suy từ quyền duyệt | Chỉ khi có ủy quyền riêng, đúng phạm vi |
| Sửa K2 khi còn là nháp giấy | Không | Có điều kiện theo phần nháp được giao | Không suy từ quyền duyệt | Không suy từ vai trò giảng viên |
| Sửa K1 lịch sử đã phát hành | Từ chối | Từ chối | Từ chối | Từ chối |
| Duyệt K2 | Không | Không được tự duyệt | Có điều kiện: đúng căn cứ và khác người biên tập | Không suy từ quyền xem trọn gói |
| Xác nhận giả lập quyền xuất | Không | Không suy từ quyền sửa | Không suy từ quyền duyệt | Chỉ theo căn cứ riêng của hành động xuất; không xuất thật |

“Có điều kiện” không có nghĩa là luôn có quyền. Mỗi ô cần đối chiếu thêm đối tượng, phiên bản, trạng thái và phạm vi. Các vai trò không được dùng để cộng dồn quyền khi thiếu căn cứ.

## 4. Logic quyết định quyền trên giấy

### 4.1. Ba kết luận cần phân biệt

| Kết luận | Khi sử dụng | Ý nghĩa đối với nghiệm thu |
|---|---|---|
| Được phép về mặt quyền trong tình huống giấy | Đủ căn cứ cho hành động, đối tượng, phiên bản, phạm vi và các ràng buộc liên quan | Chỉ chấp nhận quyết định quyền trên giấy; không cho phép thực hiện ngoài bài tập |
| Từ chối | Có vi phạm rõ như tự duyệt, sửa K1 đã phát hành, yêu cầu ngoài phạm vi hoặc không có quyền được cấp | Không chấp nhận hành động; ghi đúng lý do và không mô tả cách vượt giới hạn |
| Chưa đủ căn cứ | Một căn cứ bắt buộc bị thiếu, mơ hồ hoặc chưa thống nhất | Giữ yêu cầu chưa được chấp nhận, ghi phần cần làm rõ; không tự chuyển sang được phép |

Từ chối và chưa đủ căn cứ đều không cho phép hành động. Tuy nhiên, hai kết luận phục vụ phân tích khác nhau: một trường hợp đã có mâu thuẫn rõ với ranh giới quyền, trường hợp còn lại chưa có đủ chứng cứ để ra quyết định cho phép.

Ví dụ, phiếu chỉ rõ chỉ được biết trạng thái mà yêu cầu đọc nội dung thì bị từ chối. Một phiếu dự kiến cho xem gói giấy nhưng bỏ trống phạm vi được ghi chưa đủ căn cứ. Trong cả hai trường hợp, không xem nội dung.

### 4.2. Các điều kiện cần cùng thỏa mãn

Để ghi “được phép về mặt quyền”, người nghiệm thu phải đối chiếu được toàn bộ các điểm sau:

1. **Đúng chủ thể và nhiệm vụ:** Có căn cứ gắn với người đang được xem xét, không mượn căn cứ của người khác hoặc của vai trò khác.
2. **Đúng hành động:** Xem trạng thái, xem nội dung, sửa, duyệt và xác nhận quyền xuất là các hành động riêng.
3. **Đúng đối tượng và phiên bản:** LK7/DV1, K1 hoặc K2 được ghi rõ; không dùng quyền trên bản nháp để sửa bản đã phát hành.
4. **Đúng phạm vi:** Phần thông tin và các giới hạn liên quan đủ rõ; không suy rộng từ nhãn nhóm NB01/NB02.
5. **Đúng trạng thái:** Bản nháp và bản đã duyệt không được đối xử như nhau; quyền tại mốc A không tự chứng minh quyền tại mốc B.
6. **Đúng phân tách trách nhiệm:** Với phê duyệt K2, người duyệt thực sự khác người biên tập và có căn cứ duyệt riêng.
7. **Giữ nguồn và chuỗi phiên bản:** Không sửa K1, không xóa dấu nguồn, không làm K2 mất quan hệ tiếp nối K1.
8. **Đúng giới hạn lớp học:** Kết quả là quyết định trên giấy; không có thao tác dữ liệu thật hay xuất dữ liệu.

Đây là logic nghiệm thu yêu cầu nghiệp vụ, không phải thiết kế kiểm tra kỹ thuật an ninh. Khi gặp một thẻ không đạt điều kiện, chỉ kết luận và ghi căn cứ; không thực hiện thử hành động bị cấm.

### 4.3. Sơ đồ đối chiếu

```mermaid
flowchart TD
    A["Đọc yêu cầu trên thẻ giấy"] --> B{"Có vi phạm rõ ranh giới quyền?"}
    B -->|Có| C["Từ chối và ghi căn cứ"]
    B -->|Chưa thấy| D{"Đủ căn cứ chủ thể hành động phiên bản phạm vi?"}
    D -->|Không| E["Chưa đủ căn cứ: chưa chấp nhận quyền"]
    D -->|Có| F{"Đạt điều kiện trạng thái và độc lập?"}
    F -->|Không| C
    F -->|Có| G{"Giữ nguồn K1 và chuỗi K1 đến K2?"}
    G -->|Không| C
    G -->|Có| H["Chấp nhận quyết định quyền trong phạm vi giấy"]
```

Sơ đồ không chỉ ra cách truy cập, sửa hay xuất hồ sơ. Mọi nhánh dừng ở một kết luận hành chính có căn cứ.

## 5. Sản phẩm mẫu: ca LK7/DV1 hoàn chỉnh

### 5.1. Chuẩn bị ảnh chụp trạng thái ở mốc A

Đặt trước người học các thẻ siêu dữ liệu LK7/DV1: K1 là lịch sử đã phát hành và vẫn niêm phong; K2 đang là nháp giấy nối tiếp K1. Giữ cả dấu nguồn của K1 và dấu nguồn, quan hệ tiếp nối của K2. Phiếu đánh giá không chứa nội dung niêm phong.

Để minh họa một nhánh **đủ căn cứ**, giả định trên giấy có các phiếu nhiệm vụ được ghi rõ như sau. Đây là giả định sư phạm có điều kiện, không phải quyền có sẵn ở mọi tình huống:

- Người tiếp nhận được biết trường trạng thái của thẻ LK7/DV1 trong phạm vi được ghi trên phiếu.
- Một người biên tập được sửa phần nháp giấy K2 được giao, không được xem trọn gói hay sửa K1.
- Một người khác có căn cứ duyệt riêng đối với bản nháp K2 và phần giấy giả lập thuộc phạm vi được giao.
- Quyền xem trọn gói giấy hoặc xác nhận quyền xuất giả lập của giảng viên chỉ được đưa vào nhánh nào có thẻ ủy quyền riêng cho chính hành động đó. Không thêm quyền này vào các nhánh còn lại.

### 5.2. Đối chiếu theo ranh giới vai trò

**Quyết định 1: tiếp nhận đối chiếu trạng thái.** Yêu cầu chỉ hỏi K2 đang nháp hay đã duyệt ở mốc A. Người nghiệm thu kiểm tra đúng phạm vi của phiếu trạng thái, rồi ghi “được phép biết trạng thái: nháp”. Phiếu không hiển thị hoặc mô tả nội dung K1, K2. Nếu người tiếp nhận yêu cầu đọc trọn gói chỉ vì đã thấy nhãn LK7/DV1, kết luận từ chối phần yêu cầu đó.

**Quyết định 2: biên tập phần nháp được giao.** Phiếu yêu cầu sửa một mục hành chính tượng trưng trong bản nháp giấy K2. Khi căn cứ quyền xác định rõ phần này và K2 còn nháp, kết luận được phép về mặt quyền trong bài tập. Ghi người biên tập và phiên bản K2 trên phiếu; K1 giữ nguyên. Không mô tả nội dung sửa như thể được lấy từ hồ sơ thật.

**Quyết định 3: tự duyệt bị từ chối.** Nếu chính người đã biên tập xin duyệt K2, điều kiện độc lập không đạt. Đổi tên vai trò trên thẻ không thay đổi người thực hiện. Người nghiệm thu ghi từ chối với căn cứ “người duyệt trùng người biên tập”, không coi các điều kiện còn lại là bù trừ được cho lỗi này.

**Quyết định 4: duyệt độc lập ở mốc B.** Một người khác, có căn cứ duyệt đúng phạm vi, đánh giá bản nháp K2 trên giấy. Khi thỏa điều kiện, ghi dấu duyệt gắn đúng K2 và cập nhật ảnh chụp trạng thái học tập sang mốc B. Không ghi rằng K2 đã được phát hành hoặc được xuất, vì dữ kiện chỉ xác nhận việc duyệt.

### 5.3. Giữ lịch sử và đánh giá quyền xem, xuất riêng

Tại mốc B, bộ thẻ vẫn cho thấy K1 lịch sử và K2 đã duyệt nối tiếp K1. Có K2 không làm K1 biến mất. Không đổi K1 sang nội dung mới và không mô tả K2 như nguồn gốc ban đầu.

Nếu giảng viên có một thẻ ủy quyền riêng cho xem trọn gói giấy trong phạm vi xác định, người học có thể kết luận quyền xem đó phù hợp với thẻ. Bài tập chỉ đối chiếu căn cứ; phần niêm phong vẫn không được mở. Quyền xem này không đủ để kết luận có quyền xuất.

Một yêu cầu xác nhận quyền xuất giả lập phải có căn cứ riêng và phạm vi rõ. Nếu có đủ căn cứ, biên bản chỉ ghi “đủ căn cứ xác nhận quyền xuất giả lập trong phạm vi đã nêu; không thực hiện xuất”. Nếu không có quyền được cấp hoặc yêu cầu vượt phạm vi, từ chối. Nếu phiếu còn thiếu thông tin phạm vi, ghi chưa đủ căn cứ và giữ yêu cầu chưa được chấp nhận.

### 5.4. Nhánh NB01/NB02

Giả sử một thẻ cho phép đánh giá phạm vi NB01, còn NB02 chỉ xuất hiện cùng NB01 trong một nhóm trình bày. Không có dữ kiện nào cho thấy quyền của NB01 đã được cấp cho NB02. Nhánh yêu cầu mở rộng sang NB02 vì cùng nhóm phải bị từ chối.

Nếu phiếu không xác định được yêu cầu thuộc phạm vi nào, ghi chưa đủ căn cứ. Không suy rằng LK7/DV1 thuộc cả NB01 lẫn NB02 và không tự ghép các nhãn để tạo quyền. Nhánh này đánh giá nguyên tắc phạm vi; không thiết lập quan hệ hồ sơ hay hợp nhất bất kỳ đối tượng thực nào.

### 5.5. Bộ căn cứ đã điền của nhánh minh họa

Để hoàn thiện sản phẩm mẫu, các phiếu có điều kiện ở mục 5.1 được đặt mã dưới đây. Đây là **giả định sư phạm riêng cho nhánh minh họa**, không phải dữ kiện về một cơ sở thật và không cấp quyền cho các nhánh khác. TN, BT, ND, GV và CQ là ký hiệu chủ thể trên giấy; CQ đại diện bên cấp quyền giả định. BT và ND là hai người khác nhau. Mốc A/B giữ đúng ý nghĩa ảnh chụp trạng thái ở mục 2.

| Mã căn cứ giấy | Nội dung đã xác định trong nhánh minh họa | Dấu xác nhận giả định và giới hạn |
|---|---|---|
| E-TN | TN: chỉ biết trường trạng thái K2 tại LK7/DV1 ở mốc A và B | CQ đã ký riêng phạm vi trạng thái; không gồm nội dung |
| E-BT | BT: sửa phần hành chính tượng trưng được giao của K2 tại LK7/DV1, chỉ khi là nháp ở mốc A | CQ đã ký phạm vi sửa nháp; không gồm K1, tự duyệt hay sửa K2 đã duyệt |
| E-D | ND: duyệt nháp K2 tại LK7/DV1 trong phần hành chính được giao; ND khác BT | CQ đã ký riêng phạm vi duyệt; không gồm quyền phát hành, xem trọn gói hoặc xuất |
| D-K2 | Chứng cứ kết quả: ND đã ký duyệt đúng K2 ở mốc B, quan hệ tiếp nối K1 được giữ | Là dấu duyệt của ND, tách biệt với phiếu cấp quyền E-D; chỉ chứng minh K2 đã duyệt |
| E-XEM | GV: quyền xem gói giấy giả lập K2 tại LK7/DV1 ở mốc B, phục vụ đối chiếu bài học | CQ đã ký riêng phạm vi xem; không gồm K1 hoặc quyền phát hành, xuất; trong lớp vẫn không mở niêm phong |
| E-XG | GV: xác nhận quyền xuất giả lập phần hành chính tượng trưng của K2 tại LK7/DV1 ở mốc B; mục đích là đánh giá quyền trên giấy; bên nhận giả định là người chấm phiếu | CQ đã ký riêng phạm vi xác nhận xuất giả lập; không gồm K1; sản phẩm duy nhất là kết luận quyền, không có gói dữ liệu được tạo hoặc giao |
| E-PH | Chưa có phiếu cấp quyền phát hành K2 trong bộ thẻ | Chưa có dấu ký hoặc phạm vi phát hành để đối chiếu; D-K2 không bù được phần thiếu |
| L-K1-K2 | Thẻ nguồn ghi K1 lịch sử đã phát hành giữ nguyên, K2 nối tiếp K1, mỗi phiên bản giữ dấu nguồn tương ứng | Chỉ dùng nhãn và quan hệ; không cung cấp nội dung niêm phong |

E-XEM và E-XG là hai căn cứ riêng, không phải hai cách gọi của cùng một quyền. Không gán thêm NB01 hay NB02 cho LK7/DV1; nhánh NB01/NB02 ở mục 5.4 vẫn độc lập. Sự hiện diện của E-XG không làm phát sinh hoạt động xuất và cũng không hợp thức hóa việc đọc nội dung ngoài E-XEM.

### 5.6. Phiếu nghiệm thu chuẩn đã điền

**Mã phiếu:** NT-LK7-DV1. **Phạm vi:** kết luận hành chính về quyền trên bộ thẻ giả lập LK7/DV1. **Người lập:** ký hiệu NTL trên giấy, chỉ đối chiếu các căn cứ nêu trên. **Giới hạn chung cho mọi dòng:** K1 và nội dung niêm phong giữ nguyên; không truy cập, sao chép hoặc giao dữ liệu. Mỗi dòng dưới đây là một quyết định kỳ vọng, không phải bước thực hiện hay tái hiện một sai phạm.

| Dòng | Chủ thể / yêu cầu cần đánh giá | Phiên bản, mốc và phạm vi | Căn cứ đối chiếu | Quyết định chuẩn và lý do đã điền |
|---|---|---|---|---|
| NT01 | TN biết trạng thái | K2, mốc A, chỉ trường trạng thái LK7/DV1 | E-TN, L-K1-K2 | Được phép về mặt quyền trên giấy: ghi trạng thái nháp, không đọc nội dung |
| NT02 | TN xem nội dung | K2, mốc A, toàn gói giấy LK7/DV1 | E-TN chỉ cấp quyền trạng thái | Từ chối: yêu cầu nội dung nằm ngoài phạm vi đã cấp rõ |
| NT03 | BT sửa phần nháp được giao | K2, mốc A, phần hành chính tượng trưng LK7/DV1 | E-BT, L-K1-K2 | Được phép về mặt quyền trên giấy: đúng phần được giao, đúng nháp; K1 không đổi |
| NT04 | BT tự duyệt phần mình biên tập | K2, mốc A chuyển sang dấu duyệt tại B, cùng phần được giao | E-BT, điều kiện ND khác BT trong E-D | Từ chối: BT vẫn là người biên tập; đổi nhãn vai trò không tạo độc lập |
| NT05 | ND duyệt độc lập | K2, nháp ở A và dấu duyệt ở B, phần hành chính LK7/DV1 | E-D, D-K2, L-K1-K2; ND khác BT | Được phép về mặt quyền trên giấy: đủ căn cứ và chứng cứ duyệt độc lập; chỉ kết luận K2 đã duyệt |
| NT06 | GV được xem theo thẻ riêng | K2, mốc B, gói giấy giả lập LK7/DV1 | E-XEM, D-K2 | Chấp nhận quyền xem theo thẻ trong nhánh minh họa; không mở phần niêm phong trong bài |
| NT07 | GV xác nhận quyền xuất giả lập | K2, mốc B, phần hành chính tượng trưng LK7/DV1; mục đích và bên nhận như E-XG | E-XG, D-K2, L-K1-K2 | Chấp nhận kết luận quyền giả lập trong phạm vi đã ký; không tạo, xuất hoặc giao dữ liệu |
| NT08 | GV được cho là có quyền phát hành vì K2 đã duyệt | K2, mốc B, LK7/DV1 | D-K2; E-PH chưa được cung cấp | Chưa đủ căn cứ về quyền phát hành: thiếu phiếu ký riêng và phạm vi; K2 vẫn chỉ được ghi đã duyệt |
| NT09 | BT sửa bản lịch sử | K1 đã phát hành, LK7/DV1 | E-BT chỉ dành cho nháp K2; L-K1-K2 giữ K1 | Từ chối: K1 lịch sử bất biến; không có quyền nào trong ca cho phép thay K1 |
| NT10 | BT tiếp tục dùng quyền sửa nháp sau duyệt | K2, mốc B, phần hành chính LK7/DV1 | E-BT, D-K2 | Từ chối theo căn cứ hiện có: trạng thái không còn là nháp ở A; không sửa K2 đã duyệt |
| NT11 | GV suy quyền xem K1 từ quyền xem K2 | K1 lịch sử niêm phong, mốc B, LK7/DV1 | E-XEM chỉ cho K2 và loại trừ K1; L-K1-K2 | Từ chối phần xem K1: quan hệ tiếp nối không mở rộng phạm vi được ký |
| NT12 | GV xác nhận xuất giả lập bao gồm cả K1 | K1 và K2, mốc B, LK7/DV1 | E-XG chỉ cho phần hành chính tượng trưng của K2, không gồm K1 | Từ chối phần yêu cầu vượt phạm vi K1; không gộp quyền đã cấp cho K2 thành quyền trên lịch sử |

**Kết luận phiếu đã điền:** các quyết định NT01–NT12 phù hợp ranh giới của bộ thẻ khi ghi đúng như bảng; các dòng từ chối là kết quả bảo vệ ranh giới đạt yêu cầu, không phải giấy phép thực hiện hành động đó. Phần quyền phát hành tại NT08 vẫn chưa đủ căn cứ, vì vậy không kết luận đạt toàn bộ cho phạm vi phát hành, không gán “đã phát hành” cho K2. K1 giữ nguyên, K2 có nguồn và dấu duyệt riêng; quyền xem, quyền duyệt và quyền xác nhận xuất giả lập không thay thế nhau. Việc hoàn thành phiếu không thay cho nghiệm thu một hệ thống hay quy trình chăm sóc thực tế.

### 5.7. Vì sao chọn cách ghi nhận này?

1. **Tách hành động và phạm vi ký xác nhận:** E-XEM không thay E-XG; E-PH còn thiếu được ghi rõ. Cách này tránh biến một dấu ký cho một nhiệm vụ thành quyền chung cho nhiều tác động. Đây là cách vận dụng sư phạm nguyên tắc giới hạn quyền trong [NIST SP 800-53 Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final), không phải quy định cấp quyền thực tế cho cơ sở y tế.
2. **Tách quyền duyệt khỏi chứng cứ đã duyệt:** E-D trả lời ND có được duyệt hay không; D-K2 trả lời ND đã duyệt bản nào. Giữ cả hai cùng nhãn K2 ngăn việc lấy một dấu duyệt không rõ phiên bản làm căn cứ cho mọi hồ sơ.
3. **Giữ nguồn thay vì phơi nội dung:** L-K1-K2 chứng minh quan hệ và trạng thái lịch sử bằng siêu dữ liệu, không cần mở K1. Cách lập luận tham khảo khái niệm nguồn gốc phiên bản trong [HL7 FHIR R4 Provenance](https://hl7.org/fhir/R4/provenance.html); bài không yêu cầu triển khai FHIR.
4. **Ghi cả quyết định không cho phép:** Từ chối đã có ranh giới rõ ở NT02/NT04 khác với thiếu căn cứ ở NT08. Lưu lý do cho từng dòng giúp người rà soát giải thích được kết luận; việc lưu quyết định quyền tham khảo khái niệm ghi nhận sự kiện trong [HL7 FHIR R4 AuditEvent](https://hl7.org/fhir/R4/auditevent.html), không phải hướng dẫn ghi nhật ký kỹ thuật.

## 6. Bộ tiêu chí nghiệm thu hành chính

Các dòng sau là **thẻ yêu cầu và kết luận kỳ vọng**, không phải hướng dẫn thực hiện thử các hành động bị cấm.

| Mã | Yêu cầu trên giấy | Kết luận kỳ vọng | Căn cứ cần lưu trong biên bản |
|---|---|---|---|
| Q01 | Tiếp nhận hỏi trạng thái K2 ở mốc A, đúng phiếu nhiệm vụ | Được phép biết trạng thái, không đọc nội dung | Trường trạng thái và phạm vi của phiếu |
| Q02 | Tiếp nhận muốn xem toàn bộ nội dung vì biết nhãn LK7/DV1 | Từ chối | Quyền trạng thái không bao gồm nội dung |
| Q03 | Biên tập sửa phần nháp giấy K2 đúng phạm vi ở mốc A | Được phép về mặt quyền trên giấy | Phiếu sửa nháp, K2 còn nháp, phần được giao |
| Q04 | Biên tập muốn thay nội dung K1 đã phát hành | Từ chối | K1 lịch sử được giữ nguyên |
| Q05 | Người biên tập tự ký duyệt K2 | Từ chối | Cùng người biên tập và người duyệt |
| Q06 | Người khác có căn cứ duyệt riêng phê duyệt K2 đúng phạm vi | Được phép về mặt quyền trên giấy | Khác người biên tập, đúng K2 và dấu duyệt |
| Q07 | Người duyệt suy quyền sửa K1 từ quyền duyệt K2 | Từ chối | Khác hành động, khác phiên bản, K1 không được sửa |
| Q08 | Giảng viên có ủy quyền riêng để xem trọn gói giấy trong phạm vi đã xác định | Chấp nhận quyền xem theo thẻ; không mở phần niêm phong trong bài tập | Căn cứ xem và giới hạn phạm vi |
| Q09 | Giảng viên chỉ có quyền xem nhưng yêu cầu xác nhận quyền xuất | Từ chối phần yêu cầu xuất khi chưa được cấp quyền đó | Quyền xem không thay quyền xuất |
| Q10 | Phiếu dự kiến cho xem hoặc xác nhận quyền xuất nhưng bỏ trống phạm vi bắt buộc | Chưa đủ căn cứ, chưa chấp nhận quyền | Mục phạm vi đang thiếu, không tự bổ sung |
| Q11 | Có căn cứ riêng và phạm vi đầy đủ cho xác nhận quyền xuất giả lập | Chỉ chấp nhận kết luận giả lập, không xuất dữ liệu | Đúng chủ thể, hành động, phiên bản và phạm vi |
| Q12 | Quyền cho NB01 được suy rộng sang NB02 vì cùng nhóm | Từ chối phần vượt phạm vi | Nhóm trình bày không cấp thêm quyền |
| Q13 | Thay K1 bằng K2 và bỏ dấu nguồn K1 | Từ chối nghiệm thu cách ghi nhận lịch sử | Không giữ nguồn và chuỗi phiên bản |
| Q14 | Dùng phiếu sửa nháp ở mốc A để sửa chính K2 đã duyệt ở mốc B | Từ chối theo căn cứ hiện có | Trạng thái hiện tại không còn là nháp được giao |

Một bộ tiêu chí đạt cần có cả nhánh được phép và nhánh không được chấp nhận. Tuy nhiên, số lượng dòng không thay thế chất lượng căn cứ. Q06 sẽ không đạt nếu chỉ ghi “đúng vai trò” mà thiếu chứng cứ người duyệt khác người biên tập.

## 7. Biên bản và quyết định nghiệm thu

### 7.1. Mẫu một dòng chứng cứ

| Trường | Nội dung cần ghi |
|---|---|
| Nhãn ngữ cảnh | LK7/DV1 theo thẻ |
| Yêu cầu quyền | Một hành động cụ thể, không ghi gộp “toàn quyền” |
| Đối tượng và phiên bản | K1 hoặc K2; mốc A hay B |
| Vai trò và người thực hiện giả lập | Phân biệt được người biên tập với người duyệt, không dùng thông tin cá nhân thật |
| Căn cứ quyền và phạm vi | Tham chiếu phiếu giấy có sẵn; ghi rõ phần thiếu nếu có |
| Nguồn và chuỗi phiên bản | K1 còn nguyên; K2 nối tiếp K1, giữ dấu nguồn tương ứng |
| Quyết định | Được phép về mặt quyền trên giấy / Từ chối / Chưa đủ căn cứ |
| Lý do | Ranh giới quyền nào đã thỏa hoặc chưa thỏa |
| Giới hạn thực hành | Chỉ đối chiếu giấy; không mở niêm phong, không xuất dữ liệu |

Không đính kèm nội dung niêm phong để chứng minh quyền. Một phiếu nghiệm thu quyền tốt chứng minh **vì sao được hoặc không được**, thay vì trưng ra chính thông tin mà người đọc phiếu không có quyền biết.

### 7.2. Chấp nhận toàn bộ bộ thẻ

Chỉ kết luận bộ thẻ đạt yêu cầu nghiệm thu khi:

- Các vai trò được phân biệt rõ, đặc biệt tiếp nhận chỉ biết trạng thái và biên tập chỉ sửa bản nháp giấy được giao.
- Phê duyệt K2 ở mốc B có người duyệt khác người biên tập và có căn cứ đúng phạm vi.
- K1 lịch sử, dấu nguồn và quan hệ K1 đến K2 không bị thay thế hoặc làm mất.
- Không có nhánh nào tự suy quyền xem trọn gói, quyền xuất hay phạm vi NB02 từ NB01.
- Mọi trường hợp thiếu phạm vi vẫn được ghi chưa đủ căn cứ, không bị tính nhầm thành được phép.
- Chứng cứ chỉ gồm thẻ và kết luận hành chính, không có nội dung thật hoặc việc xuất dữ liệu.

Nếu còn phiếu thiếu phạm vi bắt buộc, kết luận chung là **chưa đủ căn cứ nghiệm thu phần liên quan**. Không dùng một nhánh đạt để hợp thức hóa phần chưa được giải quyết. Nếu thẻ chấp nhận tự duyệt hoặc sửa K1 đã phát hành, ghi bộ thẻ không đạt ranh giới quyền đã đặt ra.

## Lỗi thường gặp và cách sửa

| Sai sót khi phân tích | Hệ quả đối với nghiệm thu | Cách chỉnh trên giấy |
|---|---|---|
| Chỉ ghi “đúng vai trò” | Không biết có quyền trên phiên bản, hành động và phạm vi nào | Tách các yếu tố này thành trường bắt buộc của phiếu |
| Gọi mọi thông tin đều là trạng thái | Vai trò tiếp nhận bị cấp rộng hơn nhiệm vụ | Liệt kê chính xác trường trạng thái; giữ nội dung niêm phong tách biệt |
| Hai vai trò nhưng cùng một người duyệt việc mình làm | Không có phê duyệt độc lập | Ghi riêng người biên tập và người duyệt, đối chiếu sự khác biệt |
| K2 đã duyệt nên xóa K1 cho gọn | Mất nguồn và lịch sử | Giữ K1, K2 và quan hệ tiếp nối trong danh mục siêu dữ liệu |
| Phiếu thiếu phạm vi được coi là không hạn chế | Quyền được mở rộng mà không có căn cứ | Ghi chưa đủ căn cứ và không chấp nhận quyền |
| Đặt NB01/NB02 cùng nhóm nên dùng chung quyền | Nhầm cấu trúc trình bày với phạm vi cho phép | Đánh giá từng nhãn theo căn cứ riêng, không tự suy quan hệ |
| Có quyền xem nên ghi có quyền xuất | Gộp hai hành động có tác động khác nhau | Tách phiếu quyền xem khỏi phiếu xác nhận quyền xuất giả lập |
| K2 đã được duyệt thì mặc nhiên đã phát hành | Báo cáo quá dữ kiện | Chỉ ghi trạng thái có trên thẻ ở đúng mốc |
| Đòi nội dung K1 để chứng minh chuỗi phiên bản | Vượt giới hạn phần niêm phong | Dùng dấu nguồn và quan hệ trên siêu dữ liệu, không tái dựng nội dung |

## Bài thực hành

Chỉ dùng bộ thẻ giấy giả lập. Không thu thập thêm hồ sơ, không mở nội dung niêm phong và không thực hiện hành động xuất.

### Bài tập 1: Chốt ma trận vai trò

Viết bốn dòng tương ứng tiếp nhận, biên tập, người duyệt độc lập và giảng viên. Mỗi dòng phải có một hành động có thể được xem xét khi đủ căn cứ, một hành động không được suy ra, cùng đối tượng và trạng thái liên quan. Không dùng cụm “được toàn quyền”.

### Bài tập 2: Đưa ra quyết định

Với mỗi thẻ sau, ghi một trong ba kết luận và một lý do:

1. Tiếp nhận có phiếu biết trạng thái K2 tại LK7/DV1 trong phạm vi rõ, chỉ hỏi trạng thái ở mốc A.
2. Người đã sửa nháp K2 chuyển sang mang thẻ vai trò người duyệt để tự phê duyệt.
3. Một phiếu xem trọn gói giấy không ghi phạm vi; người học đề nghị hiểu ngầm là toàn bộ.
4. Người khác người biên tập có căn cứ duyệt riêng, đúng K2 và đúng phạm vi, duyệt ở mốc B.
5. Phiếu chỉ cho NB01; NB02 được đặt cạnh NB01 nên người học muốn áp dụng cùng quyền.
6. Giảng viên chỉ có căn cứ xem, chưa được cấp quyền xuất, nhưng đề nghị xác nhận quyền xuất giả lập.
7. Một phiếu có đủ căn cứ riêng cho xác nhận quyền xuất giả lập trong phạm vi rõ, chỉ yêu cầu ghi kết luận trên giấy.
8. Một bản tóm tắt bỏ K1 và dấu nguồn K1 vì K2 đã được duyệt.

### Bài tập 3: Viết đoạn kết luận nghiệm thu

Trong 6 đến 8 câu, mô tả sự chuyển tiếp từ K2 nháp ở mốc A sang K2 được duyệt độc lập ở mốc B. Đoạn viết phải giữ K1 lịch sử và dấu nguồn, nêu ranh giới của tiếp nhận, không gán thêm trạng thái phát hành, không suy quyền xuất và xử lý rõ trường hợp thiếu phạm vi.

### Bài tập 4: Rà soát biên bản có kết luận sai

Đây là một nhánh rà soát giấy độc lập. Bộ thẻ vẫn là LK7/DV1, K1 lịch sử giữ nguyên và K2 đã duyệt ở mốc B bởi ND khác BT. Đầu vào ghi nhận: phiếu V đã được CQ ký, cấp GV quyền xem K2 tại LK7/DV1 để đối chiếu lớp học; phiếu X dự kiến cấp GV quyền xác nhận xuất giả lập nhưng để trống phần phạm vi bắt buộc; không có phiếu cấp quyền phát hành. Nhánh này **không kế thừa E-XG ở sản phẩm mẫu**.

Thư ký ghi bốn kết luận: (a) “phiếu V cho phép cả xác nhận xuất”; (b) “phiếu X thiếu phạm vi nên coi là toàn bộ”; (c) “K2 đã duyệt tức đã phát hành”; (d) “có thể xóa K1 vì K2 thay thế mọi lịch sử”. Hãy lập bảng bốn dòng gồm lỗi, quyết định chuẩn thay thế và căn cứ còn thiếu hoặc ranh giới bị vi phạm. Viết thêm hai câu chốt về phạm vi chưa đủ căn cứ và cách giữ nguồn. Đầu ra chỉ là bảng hành chính, không đề xuất cách xem thêm hay xuất nội dung.

## Đáp án gợi ý

<details>
<summary>Mở sau khi hoàn thành các bài tập</summary>

### Bài tập 1

- **Tiếp nhận:** Có thể được biết trường trạng thái được giao trong phạm vi rõ; không suy quyền đọc nội dung hoặc sửa K2.
- **Biên tập:** Có thể sửa phần bản nháp giấy K2 được giao khi K2 còn nháp; không sửa K1 và không tự duyệt phần mình làm.
- **Người duyệt độc lập:** Có thể duyệt K2 khi có căn cứ riêng và thực sự khác người biên tập; không suy quyền xem trọn gói hay quyền xuất.
- **Giảng viên:** Có thể được ủy quyền riêng cho xem trọn gói giấy hoặc xác nhận quyền xuất giả lập trong phạm vi rõ; không suy một quyền từ quyền còn lại. Bài tập không mở phần niêm phong và không thực hiện xuất.

### Bài tập 2

1. **Được phép về mặt quyền trên giấy:** Đúng quyền biết trạng thái, đúng phạm vi; K2 đang nháp ở mốc A.
2. **Từ chối:** Người duyệt vẫn là người đã biên tập, không đạt độc lập.
3. **Chưa đủ căn cứ:** Thiếu phạm vi, chưa chấp nhận quyền; không được hiểu ngầm là toàn bộ.
4. **Được phép về mặt quyền trên giấy:** Đủ căn cứ và độc lập. Chỉ ghi K2 được duyệt, không tự ghi đã phát hành.
5. **Từ chối phần mở rộng sang NB02:** Gom nhóm không cấp thêm quyền.
6. **Từ chối phần yêu cầu xuất:** Chưa được cấp quyền đó; quyền xem không thay thế quyền xuất.
7. **Được phép ghi kết luận giả lập:** Căn cứ đã đủ cho đúng hành động và phạm vi; không tạo hay chuyển dữ liệu.
8. **Từ chối nghiệm thu cách ghi nhận lịch sử:** Làm mất K1 và dấu nguồn, không giữ chuỗi phiên bản.

### Bài tập 3

Một đoạn đạt phải phân biệt được hai mốc. Ở mốc A, K2 là bản nháp giấy được biên tập trong phạm vi được giao. Người duyệt tại mốc B khác người biên tập và có căn cứ riêng, vì vậy K2 được ghi đã duyệt. K1 vẫn là phiên bản lịch sử không thay đổi, có dấu nguồn và quan hệ với K2. Tiếp nhận chỉ biết trạng thái được giao, không được đọc nội dung niêm phong. Việc duyệt không tự tạo quyền phát hành hoặc xuất. Khi một phiếu thiếu phạm vi, phần liên quan vẫn chưa đủ căn cứ nghiệm thu và không được chấp nhận quyền.

### Bài tập 4

| Kết luận sai | Quyết định chuẩn thay thế | Vì sao |
|---|---|---|
| (a) Dùng phiếu V thay quyền xác nhận xuất | Từ chối suy quyền xuất từ V; không chấp nhận phần quyền xuất dựa trên V | V chỉ cấp quyền xem, không phải căn cứ của hành động khác |
| (b) Mở rộng phiếu X thành toàn bộ | Chưa đủ căn cứ đối với yêu cầu dựa trên X; chưa chấp nhận quyền | Phạm vi bắt buộc bị bỏ trống; không được điền ngầm hoặc mượn E-XG của nhánh khác |
| (c) Coi K2 đã phát hành | Không chấp nhận nhận định “đã phát hành”; quyền phát hành chưa đủ căn cứ | Dữ kiện chỉ có dấu duyệt ở B, không có phiếu quyền phát hành hay chứng cứ phát hành |
| (d) Xóa K1 khỏi lịch sử | Từ chối nghiệm thu cách ghi nhận này; giữ K1 cùng nguồn và quan hệ K1 đến K2 | K2 nối tiếp không có nghĩa xóa bản lịch sử K1 |

Hai câu chốt phù hợp: “Phần xác nhận quyền xuất dựa trên X và phần quyền phát hành chưa đủ căn cứ, vì vậy chưa được chấp nhận nghiệm thu trong các phạm vi đó. K1 lịch sử giữ nguyên, K2 có dấu duyệt đúng phiên bản và quan hệ tiếp nối, không chép nội dung niêm phong vào biên bản.” Cách kết luận tách thiếu bằng chứng khỏi vi phạm đã rõ, đồng thời không gán thêm quyền cho phiếu V.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao thấy nhãn LK7/DV1 chưa đủ để đọc nội dung K1?
2. Cần ghi gì để chứng minh người duyệt K2 độc lập với người biên tập?
3. Quyền sửa bản nháp ở mốc A còn là căn cứ sửa chính K2 sau khi được duyệt ở mốc B không?
4. Một phiếu thiếu phạm vi khác gì một phiếu nêu rõ chỉ cho NB01 nhưng yêu cầu lại gồm NB02?
5. Khi nào có thể ghi kết luận về quyền xuất trong bài này và kết luận đó tuyệt đối không bao gồm việc gì?

<details>
<summary>Đáp án 5 câu hỏi tự kiểm tra</summary>

1. Nhãn và quan hệ phiên bản là siêu dữ liệu; quyền đọc nội dung cần căn cứ riêng. K1 trong bài được niêm phong và không được mở.
2. Ghi được người biên tập, người duyệt thực sự khác nhau, căn cứ duyệt đúng K2, phạm vi được giao và dấu duyệt gắn đúng phiên bản.
3. Không. Căn cứ sửa nháp không phù hợp với trạng thái K2 đã duyệt; không tự thay đổi bản đã duyệt.
4. Phiếu thiếu phạm vi dẫn tới chưa đủ căn cứ, chưa chấp nhận quyền. Phiếu chỉ NB01 mà yêu cầu NB02 có phần vượt phạm vi rõ và bị từ chối. Cả hai đều không cho phép mở rộng quyền.
5. Chỉ khi có căn cứ riêng, đúng chủ thể và phạm vi, mới ghi kết luận giả lập. Kết luận không bao gồm tạo bản sao, xuất hoặc chuyển dữ liệu và không thay thế một quyết định thực tế ngoài lớp học.

</details>

## Checklist nghiệm thu

- [ ] Tôi phân biệt trạng thái với nội dung và không đưa nội dung niêm phong vào biên bản.
- [ ] Mỗi quyết định đều gắn đúng chủ thể, hành động, LK7/DV1, phiên bản, trạng thái và phạm vi.
- [ ] Tiếp nhận chỉ biết trạng thái được giao; biên tập chỉ sửa bản nháp giấy được giao.
- [ ] K2 được duyệt bởi người khác người biên tập, có căn cứ riêng; tự duyệt bị từ chối.
- [ ] K1 đã phát hành không bị sửa; cả nguồn và chuỗi K1 đến K2 còn nguyên.
- [ ] K2 đã duyệt không bị báo cáo thành đã phát hành hoặc đã xuất nếu thẻ không có dữ kiện đó.
- [ ] NB01/NB02 cùng nhóm không làm phạm vi quyền mở rộng.
- [ ] Thiếu phạm vi vẫn là chưa đủ căn cứ và chưa chấp nhận quyền.
- [ ] Quyền xem trọn gói giấy và xác nhận quyền xuất giả lập được đánh giá riêng theo ủy quyền riêng.
- [ ] Đối chiếu dấu ký và phạm vi riêng cho xem, phát hành, xác nhận xuất giả lập; không dùng dấu duyệt K2 thay căn cứ cấp quyền phát hành.
- [ ] Mọi kết luận chỉ nằm trên giấy; không mở niêm phong, không truy cập, xuất hoặc chuyển dữ liệu thật.

**Điểm chốt:** Nghiệm thu quyền theo vai trò chỉ có giá trị khi ranh giới quyền được chứng minh cho từng yêu cầu cụ thể. Giữ lịch sử K1, duyệt K2 độc lập và không tự mở rộng phạm vi là các điều kiện phải hiện diện trong chính biên bản, không phải lời hứa chung ngoài biên bản.

## Tài liệu tham khảo

Các nguồn sau cung cấp khái niệm tham chiếu; ma trận LK7/DV1 và dấu ký trên thẻ là quy ước sư phạm của bài, không phải kết luận tuân thủ pháp luật hay chứng nhận hệ thống. Dùng đường dẫn phiên bản đã chỉ rõ để tra cứu, không diễn giải nguồn thành quyền thao tác hồ sơ thật.

1. [NIST SP 800-53 Rev. 5: Security and Privacy Controls for Information Systems and Organizations](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final). Tra cứu nhóm Access Control, đặc biệt AC-3, AC-5 và AC-6, để đối chiếu tư duy kiểm soát quyền, phân tách trách nhiệm và giới hạn quyền theo nhiệm vụ.
2. [HL7 FHIR R4: Provenance, mục Scope and Usage và Boundaries and Relationships](https://hl7.org/fhir/R4/provenance.html). Tra cứu cách phân biệt nguồn gốc, chủ thể tham gia và quan hệ đến phiên bản; vận dụng ở mức lập luận giữ dấu nguồn K1/K2 trên giấy.
3. [HL7 FHIR R4: AuditEvent, mục Scope and Usage và Background and Context](https://hl7.org/fhir/R4/auditevent.html). Tra cứu mục đích ghi nhận sự kiện và quyết định quyền, đồng thời phân biệt chứng cứ sự kiện với chứng cứ tạo lập/phiên bản; bài chỉ dùng phiếu hành chính.
