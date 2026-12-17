# Thay hàng hoặc giảm số lượng theo quyền quyết định của chủ hàng

> **Trọng tâm bài học:** Kiểm soát việc thay mã hoặc giảm số lượng khi đơn đang được lấy, từ xác minh quyền chủ hàng đến đối chiếu hàng, kiện và COD. **Nguyên tắc cốt lõi:** Quyết định đúng quyền chỉ làm thay đổi nghĩa vụ được phép; chỉ dẫn đúng phiên bản và bằng chứng vật lý mới chứng minh kho đã thực hiện đúng thay đổi đó.

## Mục tiêu học tập

- Phân biệt phát hiện thiếu, thay mã được duyệt, giảm nghĩa vụ và giao một phần để xác định phần đơn còn phải thực hiện.
- Lập phương án thay hàng nêu đủ mã gốc, mã thay, tỷ lệ, đơn vị tính, quyền quyết định và điều kiện hiệu lực.
- Tính nhu cầu hiện hành, lượng cần lấy bổ sung, lượng chờ thu hồi và COD mà không cộng gộp sai đơn vị hoặc xóa lịch sử.
- Thiết kế điểm chặn nhiệm vụ cũ và cách đối chiếu quét trùng, quét đến muộn, thiết bị mất kết nối hoặc hai quyết định chung phiên bản nền.
- Viết tiêu chí nghiệm thu nối quyết định, nhật ký quét, nội dung kiện, bằng chứng giao hàng và bảng kê COD.

Trong lúc lấy hàng, nhân viên kho phát hiện thiếu một mã hàng nhưng còn một mã gần giống. Cách xử lý nhanh nhất có vẻ là lấy mã gần giống đó, sửa số lượng trên màn hình rồi tiếp tục đóng gói. Cách xử lý này chỉ đúng nếu quyết định thay hàng đã được người có quyền chấp thuận, phương án được thể hiện rõ và hàng thực tế được đối chiếu lại. Nếu không, kho vừa thay đổi cam kết thương mại vừa làm mất dấu trách nhiệm.

Bài học này phân tích điểm giao giữa quyết định của chủ hàng và thực thi tại kho. Trọng tâm không phải cách thiết kế một màn hình phê duyệt chung, mà là xác định ai được quyết định thay gì, giảm bao nhiêu, quyết định áp dụng cho phần hàng nào và bằng chứng nào cho phép tiếp tục lấy hàng. Các quy tắc minh họa dưới đây là phương án nghiệp vụ cần thống nhất với chủ hàng và đơn vị vận hành, không phải mặc định áp dụng cho mọi hợp đồng logistics.

## 1. Quyền quyết định không thay thế sự thật vật lý

Cần tách ba câu hỏi thường bị gộp vào một nút “Xác nhận thay hàng”:

1. **Có được thay đổi nghĩa vụ của đơn hàng không?** Người có thẩm quyền quyết định mã hàng, số lượng, giá trị và điều kiện chấp thuận.
2. **Có thể thực hiện phương án đó bằng tồn kho hợp lệ không?** Kho kiểm tra hàng khả dụng theo vị trí, tình trạng, lô hoặc thuộc tính bắt buộc, cùng các cam kết đã có.
3. **Hàng thực tế đang ở đâu và đã được xử lý đến đâu?** Hàng có thể còn trên kệ, đã nằm trong xe lấy hàng, đã đóng kiện hoặc đã bàn giao cho vận chuyển.

Một phê duyệt chỉ trả lời câu hỏi thứ nhất. Nó không chứng minh rằng kho có hàng thay thế, hàng cũ đã quay lại kệ hay kiện hàng đã được mở và kiểm lại.

Ví dụ, chủ hàng đồng ý giảm một bộ bút khỏi đơn. Nếu bộ bút đó đã được lấy vào giỏ, kho phải nhận diện và lấy nó ra khỏi luồng đóng gói. Không được chỉ giảm số lượng trên đơn rồi để hàng thừa đi theo kiện. Ngược lại, cũng không được tăng ngay tồn khả dụng khi chưa biết bộ bút nằm trong giỏ nào và có đủ điều kiện nhập lại vị trí lấy hàng hay không.

### 1.1. Phân biệt các đối tượng chịu tác động

| Đối tượng | Ý nghĩa trong thay đổi | Không được suy diễn |
|---|---|---|
| Đơn hàng | Nhu cầu và cam kết đã được chấp thuận của chủ hàng với bên nhận hàng | Sửa đơn là mọi hàng thực tế đã được sửa theo |
| Dòng đơn hàng | Mã hàng, đơn vị tính, số lượng, điều kiện và giá trị liên quan | Hai mã gần giống là cùng một dòng có thể thay tên |
| Phân bổ hoặc giữ hàng | Phần tồn được dành cho việc thực hiện nhu cầu | Hàng đã giữ chắc chắn đã được lấy hoặc đã có trong kiện |
| Nhiệm vụ lấy hàng | Chỉ dẫn lấy mã nào, ở đâu, bao nhiêu, theo phiên bản nào | Nhiệm vụ cũ vẫn dùng được sau khi nhu cầu đã đổi |
| Kiện hàng | Nhóm hàng vật lý đã được xác minh, đóng gói và gắn định danh | Một đơn luôn tương ứng đúng một kiện |
| Vận đơn | Hồ sơ giao nhận của phần hàng được giao cho đơn vị vận chuyển | Đổi đơn được phép âm thầm đổi nội dung một vận đơn đã bàn giao |
| Lần giao | Một lần thực hiện giao nhận, có kết quả và bằng chứng riêng | Giao không thành công đồng nghĩa chủ hàng đã hủy phần hàng đó |

Thay hàng có thể không làm đổi số đơn, nhưng phải để lại quan hệ giữa dòng hàng gốc và dòng hàng thay thế. Giảm số lượng có thể làm giảm phần phải thực hiện, nhưng không được xóa lịch sử số lượng đã lấy, đã bàn giao hoặc đã giao thành công.

### 1.2. Bốn ý nghĩa khác nhau của “thiếu”

- **Chênh lệch tại vị trí lấy:** hệ thống chỉ dẫn có hàng nhưng nhân viên không tìm thấy đủ tại vị trí đó. Chưa đủ căn cứ kết luận toàn kho hết hàng.
- **Không đủ hàng khả dụng:** có thể còn hàng nhưng hàng đang bị giữ cho đơn khác, cách ly hoặc không đáp ứng điều kiện của đơn này.
- **Giảm nghĩa vụ được chấp thuận:** chủ hàng có quyền đã đồng ý không tiếp tục thực hiện một phần số lượng. Đây là một quyết định, không phải kết quả kiểm đếm.
- **Giao một phần:** một phần đã giao thành công, phần còn lại có thể vẫn phải giao tiếp. Đây là kết quả thực hiện, không tự động là giảm nghĩa vụ.

Nhật ký cần lưu đúng nguyên nhân. Dùng chung trạng thái “thiếu hàng” cho cả bốn trường hợp sẽ khiến kho không biết cần kiểm kê, chờ phê duyệt hay tổ chức giao lại.

## 2. Xác định quyền của chủ hàng đến mức từng quyết định

“Chủ hàng đã đồng ý” là mô tả chưa đủ để nghiệm thu. Cần biết người đồng ý đại diện cho bên nào, được ủy quyền việc gì và quyết định có còn hiệu lực tại thời điểm áp dụng không.

Trong bài này, **chủ hàng** là bên được thỏa thuận là có quyền chỉ dẫn xử lý hàng trong phạm vi dịch vụ. Người gửi yêu cầu trên kênh trao đổi có thể là nhân viên được ủy quyền của bên đó. Người mua, người trả tiền, người nhận hàng, nhân viên kho và điều phối vận chuyển có thể là những người khác nhau. Không mặc nhiên coi một trong số họ có quyền thay đổi đơn.

### 2.1. Ma trận quyền cần được chốt trước khi phát sinh ngoại lệ

| Quyết định | Nội dung quyền cần xác minh | Giới hạn cần hỏi rõ |
|---|---|---|
| Đề xuất mã thay thế | Ai được đưa phương án để chủ hàng xem xét? | Đề xuất không phải chấp thuận |
| Chấp thuận thay mã | Người nào được duyệt cặp mã gốc – mã thay? | Theo chủ hàng, nhóm sản phẩm, đơn hoặc giá trị tối đa nào? |
| Chấp thuận tỷ lệ thay | Có được dùng một gói thay cho hai đơn vị lẻ không? | Đơn vị quy đổi và điều kiện chất lượng cụ thể |
| Giảm số lượng | Có được bỏ phần chưa lấy, hay cả phần đã lấy nhưng chưa xuất? | Phần nào vẫn để mở, phần nào thực sự bị giảm? |
| Thay giá trị/COD | Có được sửa giá, phí, giảm giá hoặc số tiền phải thu không? | Quyền thay hàng chưa chắc bao gồm quyền thay tiền |
| Dừng đóng gói, giữ kiện | Ai được tạm dừng luồng kho để xử lý yêu cầu? | Thời hạn giữ, cơ chế nhắc và điều kiện tiếp tục |
| Thực hiện điều chỉnh vật lý | Nhân viên nào được thu hồi hàng đã lấy và kiểm nhận lại? | Phân tách thao tác thực hiện với quyền duyệt nếu cần |

Kho có thể được ủy quyền trước cho một danh sách thay thế cụ thể. Khi đó, cần nhận diện **quy tắc ủy quyền** được sử dụng và kiểm tra đủ điều kiện, thay vì tạo ra cảm giác nhân viên kho được tùy ý lựa chọn. Ví dụ: chỉ thay A bằng C, tối đa hai đơn vị A trong một đơn, đúng quy cách và không làm tăng số tiền phải thu. Nếu thiếu một điều kiện thì chuyển sang xin quyết định, không tự mở rộng phạm vi ủy quyền.

Việc có cần sự đồng ý bổ sung của người mua hay không phụ thuộc thỏa thuận kinh doanh đã thống nhất. Nếu có, sự đồng ý của chủ hàng chưa phải điều kiện cuối cùng để thực thi. Hồ sơ phải thể hiện cả điều kiện còn thiếu và bên chịu trách nhiệm thu thập, không để nhân viên lấy hàng tự suy đoán.

### 2.2. Bằng chứng chấp thuận phải liên kết được với đúng nội dung

Một ảnh chụp tin nhắn “OK” không đủ nếu không xác định được người đó đang đồng ý phương án nào. Hồ sơ nên liên kết được:

- Người quyết định và căn cứ ủy quyền còn hiệu lực.
- Đơn hàng, dòng hàng và phiên bản nhu cầu làm nền cho quyết định.
- Mã gốc, mã thay thế, số lượng, đơn vị tính và giới hạn áp dụng.
- Giá trị, tiền phải thu và các điều kiện cần người mua chấp thuận nếu có.
- Thời điểm quyết định, thời hạn hiệu lực và phần thực hiện đã được biết lúc duyệt.
- Kênh hoặc bản ghi nguồn để đối chiếu khi phát sinh tranh chấp.

Không bắt buộc mọi doanh nghiệp dùng cùng một kênh phê duyệt. Điều bắt buộc về mặt phân tích là xác định kênh nào được công nhận và làm sao liên kết quyết định với nội dung không bị đổi sau khi duyệt. Nếu chỉ được duyệt “thay hai A bằng một C”, không thể sửa âm thầm thành “thay bốn A bằng hai C” rồi giữ nguyên dấu duyệt.

## 3. Mô tả phương án thay đổi mà kho có thể thực hiện

Một yêu cầu tốt phải phân biệt **phát hiện**, **đề xuất**, **quyết định** và **kết quả thực tế**. Phát hiện thiếu hai sản phẩm không có nghĩa quyết định cuối cùng là giảm hai sản phẩm; chủ hàng có thể yêu cầu bổ sung tồn, thay mã hoặc chờ hàng.

### 3.1. Nội dung tối thiểu của một phương án

| Nhóm thông tin | Ví dụ hoặc câu hỏi cần trả lời |
|---|---|
| Định danh | Mã yêu cầu đổi, đơn hàng, dòng đơn và chủ hàng |
| Nền quyết định | Phiên bản đơn hiện hành; lượng đã lấy, đã đóng kiện, đã bàn giao đã biết |
| Nguyên nhân | Thiếu vị trí, không đạt chất lượng, không đáp ứng lô được yêu cầu hoặc yêu cầu riêng của chủ hàng |
| Phạm vi mã | Thay A bằng C; không ghi chung “mã tương đương” |
| Số lượng và đơn vị | Hai quyển A đổi thành một gói C gồm hai quyển; không ghi “2 đổi 1” thiếu đơn vị |
| Phần giảm | Giảm một bộ B; nêu rõ không để chờ thực hiện trong đơn này |
| Điều kiện hàng | Quy cách, lô, hạn dùng, số sê-ri hoặc tình trạng nào phải giữ nguyên nếu liên quan |
| Tác động tiền | Giá trị mới, phí hoặc ưu đãi có đổi không, COD mới được duyệt là bao nhiêu |
| Tác động thực thi | Dừng nhiệm vụ nào; cần mở kiện, kiểm lại hay xử lý bàn giao nào |
| Hiệu lực | Hạn phản hồi; trường hợp điều kiện tồn hoặc tiến độ đổi thì phải xin lại |
| Kết quả quyết định | Duyệt toàn bộ, duyệt một phần xác định, từ chối hoặc hết hiệu lực |

Nếu người có quyền chỉ duyệt phần thay mã nhưng chưa duyệt giảm số lượng B, hệ thống không được áp dụng cả hai phần như một gói đã được đồng ý. Có thể thiết kế yêu cầu “tất cả hoặc không” hoặc cho phép duyệt từng phần, nhưng phải chốt rõ quy tắc và tính lại tác động theo đúng phần được duyệt.

### 3.2. Thay mã không phải sửa nhãn của mã cũ

Dòng gốc A vẫn cần tồn tại trong lịch sử. Dòng thay thế C có mã và số lượng thực của C, được nối với phần nhu cầu A mà nó đáp ứng. Nếu nhân viên quét C, không được ghi nhận rằng đã quét A chỉ để thỏa đủ số lượng trên đơn cũ.

Với tỷ lệ thay khác một-một, cần theo dõi hai lớp:

- **Đơn vị thực tế cần lấy:** một gói C là một đơn vị lấy theo mã C.
- **Phần nhu cầu gốc được đáp ứng:** một gói C có thể được duyệt thay hai quyển A.

Hai lớp này phục vụ hai câu hỏi khác nhau. Đóng gói phải biết đang có một gói C. Đối chiếu quyết định phải biết nó đang đáp ứng phần hai quyển A được duyệt thay. Không cộng gộp đơn vị khác nhau thành một con số “đã lấy đủ” mà không giải thích ý nghĩa.

### 3.3. Giảm số lượng không phải chuyển thiếu sang một chỗ vô hình

Khi giảm từ hai bộ B xuống một bộ, phải xác định bộ bị giảm thuộc một trong các cách xử lý đã được duyệt:

- Không còn phải thực hiện trong đơn này.
- Chuyển thành nhu cầu chờ riêng, có hồ sơ và trách nhiệm tiếp tục xử lý.
- Chuyển sang đơn hoặc đợt bổ sung đã được liên kết rõ.

Ba cách này khác nhau về nghĩa vụ còn mở. Không dùng cùng một nhãn “giảm” nếu sau đó vẫn kỳ vọng kho tự nhớ để giao bù. Nếu phần thiếu chỉ đang chờ hàng mà chưa được chủ hàng cho giảm, đơn vẫn còn phần chưa thực hiện.

## 4. Các mốc kiểm soát từ yêu cầu đến lấy hàng lại

Quy trình nên có những mốc thể hiện được cả quyền quyết định lẫn khả năng thực thi, thay vì chỉ có hai trạng thái “chưa duyệt/đã duyệt”.

```mermaid
flowchart TD
    A[Phát hiện ngoại lệ khi lấy hàng] --> B[Ghi bằng chứng và giữ phần bị ảnh hưởng]
    B --> C[Đề xuất phương án trên phiên bản hiện hành]
    C --> D{Đủ quyền và điều kiện chấp thuận?}
    D -->|Chưa đủ| E[Chờ quyết định hoặc bổ sung điều kiện]
    E --> F{Kết quả xử lý}
    F -->|Từ chối hoặc hết hạn| G[Chốt cách xử lý phần còn mở]
    F -->|Duyệt đúng phạm vi| H[Kiểm tra lại tiến độ và tồn]
    D -->|Đủ theo ủy quyền hợp lệ| H
    H --> I{Còn khả thi và không xung đột?}
    I -->|Không| J[Giữ ngoại lệ và xin phương án mới]
    I -->|Có| K[Dừng nhiệm vụ cũ và đối chiếu hàng thực tế]
    K --> L[Điều chỉnh phân bổ và tạo chỉ dẫn mới]
    L --> M[Lấy bổ sung hoặc thu hồi phần thừa]
    M --> N[Kiểm lại nội dung và giá trị trước đóng gói]
```

Sơ đồ không yêu cầu mọi hệ thống phải dùng đúng tên trạng thái này. Điểm cần bảo toàn là không bỏ qua các điều kiện giữa các mốc.

### 4.1. Mốc một: ngoại lệ được ghi nhận

Nhân viên ghi số lượng tìm thấy, mã đã quét, vị trí, nhiệm vụ và dấu hiệu bất thường. Bằng chứng này phục vụ quyết định, chưa làm thay đổi đơn. Phần bị ảnh hưởng được giữ theo quy tắc vận hành; phần không bị ảnh hưởng có được tiếp tục lấy hay không cần quy định rõ để tránh vừa chờ quyết định vừa vô tình đóng kín cả đơn.

### 4.2. Mốc hai: quyết định hợp lệ nhưng chưa áp dụng

Đã xác minh quyền, nội dung và hiệu lực. Tuy vậy, từ lúc xin duyệt đến lúc nhận phản hồi, hàng có thể đã được người khác lấy hoặc kiện đã được bàn giao. Phải kiểm tra lại khả năng thực thi trên phiên bản hiện hành trước khi áp dụng.

Nếu phương án hết hiệu lực, không chuyển đơn thành đã hủy. Cần đưa phần còn mở về đúng luồng chờ xử lý, bổ sung hàng hoặc chờ quyết định tiếp theo. Im lặng không tự động là đồng ý thay mã hoặc giảm số lượng, trừ khi đã có thỏa thuận rõ về quy tắc đó.

### 4.3. Mốc ba: thay đổi được áp dụng và nhiệm vụ cũ bị chặn

Khi chấp nhận áp dụng phiên bản mới, phải ngăn phát sinh việc lấy tiếp theo chỉ dẫn cũ cho phần bị ảnh hưởng. Đối với xe lấy hàng đang hoạt động, cần xác định người đang giữ nhiệm vụ, thiết bị có nhận được lệnh dừng không và phải kiểm đếm ở đâu.

Không được hiểu “đóng nhiệm vụ cũ” là hàng đã được trả. Hàng cũ đã lấy cần được phân loại:

- Được tiếp tục dùng cho phiên bản mới sau kiểm lại.
- Không còn cần trong đơn, chờ kiểm nhận để hoàn về vị trí hợp lệ.
- Không đáp ứng tình trạng hoặc điều kiện, chuyển sang khu xử lý riêng.
- Không xác định được vị trí hoặc người giữ, tiếp tục là ngoại lệ cần đối chiếu.

### 4.4. Mốc bốn: thực thi đã được kiểm chứng

Chỉ khi xác minh mã, lượng và điều kiện thực tế phù hợp với phiên bản mới mới cho hoàn thành phần lấy hàng. Tùy luồng, đóng gói còn phải kiểm lại nội dung kiện và dữ liệu tiền phải thu.

Nếu phiên bản đơn đã đổi nhưng hàng chưa được kiểm lại, cần hiển thị một trạng thái như “đã duyệt, chờ đối chiếu thực tế”. Không hiển thị “sẵn sàng giao” chỉ vì đã có phê duyệt.

## 5. Đối chiếu số lượng khi sửa nhu cầu đang thực hiện

Cách phân tích an toàn là theo dõi riêng từng mã hàng, đơn vị, tình trạng và vị trí liên quan. Không bù thiếu của một mã bằng thừa của mã khác nếu chưa có quan hệ thay thế được duyệt.

### 5.1. Những số lượng phải phân biệt

| Số lượng | Câu hỏi trả lời |
|---|---|
| Nhu cầu gốc | Ban đầu đơn yêu cầu gì? |
| Nhu cầu hiện hành đã duyệt | Sau các thay đổi hợp lệ, đơn cần thực hiện gì? |
| Phần giữ chưa lấy | Hàng nào đang dành cho đơn nhưng chưa rời vị trí lấy? |
| Phần đã lấy được giữ lại | Hàng thực tế đã được đối chiếu và còn phù hợp phiên bản mới |
| Phần đã lấy chờ thu hồi | Hàng không còn cần nhưng chưa được kiểm nhận về tồn hợp lệ |
| Phần cần lấy bổ sung | Nhu cầu hiện hành chưa được phần đã lấy hợp lệ đáp ứng |
| Phần đã bàn giao hoặc giao thành công | Phần thực hiện không thể đảo ngược chỉ bằng cách sửa chỉ dẫn lấy |

Trong một ca đơn giản chưa đóng gói và chưa bàn giao, với cùng một mã và đơn vị tính:

> Lượng cần lấy bổ sung = nhu cầu hiện hành − lượng đã lấy được xác nhận giữ lại.

Công thức này chỉ dùng sau khi phần giữ lại đã được kiểm chứng và không vượt nhu cầu. Nếu hàng đã lấy vượt nhu cầu, phần vượt đi vào luồng thu hồi; không biểu diễn bằng một nhiệm vụ “lấy âm”. Với mã thay thế, tính trên mã thay thế thực tế, không lấy số lượng A trừ trực tiếp cho số lượng C.

Điều chỉnh phân bổ phải tôn trọng hai giới hạn: không tiếp tục giữ phần không còn cần, và không cấp cùng một phần tồn cho hai nhu cầu. Tuy nhiên, giải phóng một lượng **giữ chưa lấy** khác với nhận lại một lượng **đã lấy**. Thao tác thứ hai cần bằng chứng vật lý trước khi lượng đó trở lại khả dụng.

### 5.2. Không ghi đè quá khứ bằng giá trị mới

Sau giảm lượng, hệ thống vẫn phải trả lời được:

- Trước đó đã yêu cầu và đã giữ bao nhiêu?
- Ai duyệt thay đổi nào, dựa trên tình trạng được biết nào?
- Bao nhiêu đã lấy theo chỉ dẫn cũ?
- Bao nhiêu được giữ lại, bao nhiêu bị loại khỏi đơn, đang do ai giữ?
- Phiên bản nào đã được dùng để kiểm kiện và bàn giao?

Giữ lịch sử không có nghĩa mọi màn hình phải hiển thị mọi chi tiết. Nhân viên lấy hàng cần chỉ dẫn hiện hành rõ ràng; người đối chiếu cần truy lại được biến động mà không phải đoán từ số cuối cùng.

## 6. Sản phẩm mẫu: thay hai quyển bằng một gói, giảm một bộ bút

Tất cả giá trị sau là dữ liệu giả định cho bài học. Đơn `DH-280` chưa đóng kiện và chưa bàn giao. Các mức giá đã bao gồm toàn bộ khoản phải thu trong ví dụ; không có phí giao hàng, thuế hoặc ưu đãi cần tính thêm. Quyền duyệt của đại diện chủ hàng bao gồm mã hàng, số lượng và COD trong đơn này. Không có điều kiện chấp thuận bổ sung của người mua trong tình huống giả định.

### 6.1. Nhu cầu và tình trạng trước quyết định

| Mã | Đơn vị lấy hàng | Nhu cầu phiên bản 1 | Giá mỗi đơn vị | Thành tiền | Đã lấy vào xe | Giữ chưa lấy |
|---|---|---:|---:|---:|---:|---:|
| A | Quyển sổ loại A | 6 quyển | 50.000 đ | 300.000 đ | 5 quyển | 1 quyển |
| B | Bộ bút loại B | 2 bộ | 100.000 đ | 200.000 đ | 1 bộ | 1 bộ |

Tổng phải thu theo phiên bản 1 là **500.000 đ**. Nhân viên báo vị trí chỉ định không có đủ hàng phù hợp để hoàn thành phần còn lại. Phát hiện này chưa làm giảm đơn và cũng chưa cho phép quét một mã khác để hoàn thành A.

Chủ hàng duyệt phương án `YC-17` trên nền phiên bản 1:

- Giữ **4 quyển A** trong nhu cầu hiện hành.
- Thay phần **2 quyển A** còn lại bằng **1 gói C**, mỗi gói gồm hai quyển sổ theo quy cách đã được chấp thuận; giá một gói C là **100.000 đ**.
- Giảm B từ **2 bộ xuống 1 bộ**. Một bộ bị giảm không còn là nghĩa vụ mở trong đơn này, không phải hàng chờ giao bù.
- Tổng phải thu mới là **400.000 đ**.
- Phương án chỉ được áp dụng nếu kiện chưa được bàn giao và còn đủ một gói C hợp lệ.

Không suy ra C được chấp nhận chỉ vì cùng có hai quyển sổ. Tỷ lệ, quy cách và giá của C là nội dung được duyệt riêng trong tình huống.

### 6.2. Nhu cầu hiện hành sau khi áp dụng

| Mã | Phiên bản 2 cần lấy | Giá mỗi đơn vị | Thành tiền | Quan hệ với quyết định |
|---|---:|---:|---:|---|
| A | 4 quyển | 50.000 đ | 200.000 đ | Phần A giữ nguyên |
| C | 1 gói | 100.000 đ | 100.000 đ | Thay cho 2 quyển A |
| B | 1 bộ | 100.000 đ | 100.000 đ | Giảm 1 bộ so với gốc |
| **Tổng** | Không cộng các đơn vị khác loại | | **400.000 đ** | Giảm 100.000 đ so với phiên bản 1 |

Bảng không gọi tổng là “6 sản phẩm” vì bốn quyển, một gói và một bộ là các đơn vị khác nhau. Khi cần thiết kế thao tác quét hoặc sức chứa kiện, phải xác định thêm đơn vị xử lý phù hợp thay vì dùng tổng thương mại mơ hồ.

### 6.3. Xử lý hàng đã lấy và hàng còn giữ

| Mã và trạng thái trước đổi | Hành động đúng | Bằng chứng cần có |
|---|---|---|
| 5 quyển A trên xe lấy hàng | Kiểm lại, giữ 4 quyển cho đơn; tách 1 quyển chờ trả | Kiểm đếm gắn với xe hoặc khay và người xử lý |
| 1 quyển A giữ chưa lấy | Giải phóng phần giữ cũ sau khi chặn chỉ dẫn liên quan | Quan hệ với nhiệm vụ cũ và phiên bản được thay |
| 1 bộ B trên xe | Kiểm lại và giữ cho phiên bản 2 | Mã B, số lượng 1, tình trạng phù hợp |
| 1 bộ B giữ chưa lấy | Giải phóng phần giữ không còn cần | Xác nhận không phải phần đã bị lấy ngoài hệ thống |
| 1 gói C cần bổ sung | Giữ hàng hợp lệ, tạo chỉ dẫn mới và lấy đúng C | Bản ghi quét C theo phiên bản 2 |
| 1 quyển A tách khỏi xe | Kiểm nhận rồi đưa về vị trí phù hợp hoặc khu xử lý | Vị trí nhận, số lượng, tình trạng và người nhận |

Sau đối chiếu và lấy C, hàng dùng cho đơn là **4 A + 1 C + 1 B**. Quyển A thừa không được đi cùng kiện. Việc quyển A đó có trở lại tồn khả dụng ngay hay phải chờ kiểm tra phụ thuộc kết quả kiểm nhận, không phụ thuộc việc chủ hàng đã duyệt giảm phần A cần lấy.

### 6.4. Dấu vết đủ để giải thích kết quả

Một chuỗi hồ sơ có thể là:

1. Báo ngoại lệ ghi nhận trên nhiệm vụ lấy của phiên bản 1.
2. Yêu cầu `YC-17` chứa phương án và tình trạng đã biết.
3. Quyết định đúng thẩm quyền liên kết với `YC-17` và nội dung được duyệt.
4. Kiểm tra lại xác nhận chưa bàn giao và còn C hợp lệ.
5. Phiên bản 2 có hiệu lực; phần chỉ dẫn cũ bị dừng.
6. Kiểm đếm xe lấy hàng và xác nhận phần được giữ lại.
7. Điều chỉnh phần giữ, nhận lại A thừa và quét lấy C.
8. Kiểm nội dung đóng gói theo phiên bản 2.

Không cần biến tám bước thành tám lần nhập tay nếu bằng chứng đã có từ thao tác vận hành. Nhưng không được bỏ một sự kiện quan trọng rồi lấy bản ghi phê duyệt để thay thế cho mọi bằng chứng còn lại.

### 6.5. Tách kiện và COD sau thay đổi

Giả định quy tắc đã thống nhất cho phép phân bổ COD theo giá trị hàng trong từng kiện:

| Kiện | Nội dung đã kiểm theo phiên bản 2 | COD dự kiến của kiện |
|---|---|---:|
| K1 | 4 quyển A | 200.000 đ |
| K2 | 1 gói C và 1 bộ B | 200.000 đ |
| **Tổng** | Nội dung hiện hành của đơn | **400.000 đ** |

Đây là quy tắc giả định của ca, không phải khẳng định mọi đơn nhiều kiện đều thu tiền theo từng kiện. Nếu dịch vụ chỉ thu ở một kiện hoặc theo một vận đơn gộp, phải thể hiện quy tắc đó và kiểm tra tổng tiền không bị nhân đôi khi tách kiện.

**Nhánh giao một phần:** K1 giao thành công, có bằng chứng giao và thu 200.000 đ. K2 giao không thành công, chưa thu tiền. Đơn có phần đã thực hiện và phần còn phải xử lý; không được kết luận đơn giảm còn 200.000 đ chỉ vì K2 chưa giao được. Nếu chủ hàng sau đó quyết định hủy phần K2, đó là quyết định mới, phải xử lý tình trạng kiện và nghĩa vụ còn mở. Khoản 200.000 đ đã thực thu ở K1 vẫn là sự thật phải đối soát.

**Nhánh lệch tiền, độc lập với nhánh trên:** cả K1 và K2 giao thành công, nhưng chứng từ ghi thực thu tổng cộng 390.000 đ trong khi phải thu 400.000 đ. Bảng kê bàn giao tiền chỉ xác nhận nộp 385.000 đ. Có hai khoản lệch cần điều tra riêng: thiếu thu 10.000 đ so với nghĩa vụ và thiếu nộp 5.000 đ so với số đã ghi nhận thu. Không sửa phiên bản đơn thành 390.000 đ để che lệch thu, cũng không sửa thực thu thành 385.000 đ để khớp bảng kê. Nếu cần miễn giảm hoặc hoàn tiền, phải có quyết định và bút toán/hồ sơ xử lý riêng theo quy trình được phép.

Hai nhánh là hai tình huống thay thế để học phân tích, không cộng số tiền của chúng với nhau.

### 6.6. Lý do thiết kế và điều kiện đóng hồ sơ

1. **Giữ dòng A gốc và liên kết C với phần nhu cầu được thay:** người kiểm kiện đọc được đúng một gói C, còn chủ hàng truy lại được hai quyển A đã được đáp ứng bằng cách nào. Đổi tên A thành C sẽ mất cả tỷ lệ thay và căn cứ quyết định.
2. **Tách giữ chưa lấy khỏi đã lấy chờ trả:** giải phóng một quyển A chưa lấy không cần giả vờ có một lượt nhập lại, trong khi quyển A trên xe phải có nơi và người nhận. Nhờ vậy tồn khả dụng không tăng trước sự thật vật lý.
3. **Ràng buộc quyết định với phiên bản và điều kiện trước bàn giao:** phê duyệt không thể bị tái dùng sau khi tình trạng đơn thay đổi. Kho tránh tạo chỉ dẫn mới song song với chỉ dẫn cũ chưa được kiểm soát.
4. **Giữ riêng phải thu, thực thu và tiền nộp:** quyết định giảm nhu cầu giải thích vì sao phải thu đổi từ 500.000 đ sang 400.000 đ, nhưng không giải thích hoặc hợp thức hóa các khoản thiếu thu, thiếu nộp phát sinh sau đó.

**Nhánh ngoại lệ trước áp dụng:** Nếu gói C đã được cấp cho đơn khác lúc nhận duyệt, điều kiện còn hàng không đạt. Giữ `YC-17` ở trạng thái đã có quyết định nhưng chưa thể áp dụng, không đổi nhu cầu sang phiên bản 2 hoặc giải phóng phần giữ cũ như thể phương án đã hoàn tất; chủ sở hữu ngoại lệ xin phương án mới. Chỉ dẫn phần bị ảnh hưởng vẫn bị giữ để tránh lấy tiếp ngoài kiểm soát. Nhánh này thay thế nhánh áp dụng thành công, không gộp với kết quả 4 A + 1 C + 1 B.

Đầu ra nghiệm thu của ca thành công gồm phiên bản 2, liên kết thay 2 A bằng 1 C, bằng chứng dừng nhiệm vụ cũ, kiểm xe, biên nhận A trả, quét C và bảng nội dung K1/K2. Hồ sơ thay đổi chỉ được đánh dấu hoàn tất thực thi khi phần thực thi và đối chiếu thuộc phạm vi thay đổi đã xong. Nếu còn hàng chờ trả hoặc ngoại lệ, giữ rõ phần việc còn mở cùng người phụ trách; kết quả giao và COD tiếp tục được theo dõi riêng, không suy từ trạng thái đóng yêu cầu kho.

## 7. Nhật ký quét mã, cập nhật trùng và thiết bị mất kết nối

Một quyết định hợp lệ vẫn có thể bị thực thi sai nếu dữ liệu về kho không phản ánh thứ tự thực tế. Cần phân biệt thời điểm thao tác tại thiết bị, thời điểm hệ thống nhận bản ghi và phiên bản chỉ dẫn mà thao tác sử dụng.

### 7.1. Dữ liệu đủ để đối chiếu một lần quét

Bản ghi nên xác định được mã sự kiện, thiết bị hoặc người thao tác, đơn, nhiệm vụ, phiên bản chỉ dẫn, mã hàng, số lượng, đơn vị, vị trí hoặc xe giữ hàng và hai thời điểm nói trên khi có. Nếu tình trạng hàng là điều kiện bắt buộc thì cũng phải đối chiếu thuộc tính đó.

Không suy ra hai lần quét cùng mã hàng là trùng nhau. Một lần quét có thể đại diện cho từng đơn vị, cho một lượng nhập tay hoặc cho một vật chứa, tùy quy tắc đã cấu hình. Muốn phát hiện gửi lại cần có định danh hoặc căn cứ nhận diện cùng một sự kiện, không chỉ so mã sản phẩm và thời gian gần nhau.

| Tình huống | Nguyên tắc xử lý cần thống nhất |
|---|---|
| Cùng sự kiện gửi lại do thiết bị thử lại | Không tăng số lượng lần thứ hai; vẫn truy được việc nhận lại |
| Hai sự kiện khác nhau nhưng giống mã và lượng | Không tự bỏ một bản chỉ vì giống nội dung; kiểm tra đó là hai thao tác hay quét nhầm |
| Sự kiện dùng nhiệm vụ phiên bản 1 đến sau khi áp dụng phiên bản 2 | Đưa vào đối chiếu lịch sử và thực tế; không tự làm hoàn thành nhu cầu hiện hành |
| Sự kiện đến sai thứ tự | Không dùng thứ tự nhận làm bằng chứng duy nhất về thứ tự vật lý |
| Cùng mã yêu cầu đổi nhưng nội dung gửi lại khác | Báo xung đột, không coi là cùng một yêu cầu lặp hợp lệ |
| Hai quyết định cùng dựa trên phiên bản 1 | Chỉ áp dụng theo quy tắc kiểm soát phiên bản; quyết định còn lại phải được rà lại trên nền mới |

### 7.2. Khi máy lấy hàng chưa nhận được lệnh dừng

Trong ca `DH-280`, thiết bị mất kết nối có thể vẫn hiển thị chỉ dẫn cũ lấy đủ 6 A và 2 B. Chỉ việc đổi phiên bản ở văn phòng không đảm bảo người cầm thiết bị đã dừng tay.

Cần chốt cơ chế vận hành: nhiệm vụ bị ảnh hưởng có được giữ tạm, phải đưa xe về điểm kiểm nào, ai xác nhận dừng và điều kiện nào cho phép lấy tiếp. Nếu không xác nhận được thiết bị đã nhận chỉ dẫn mới, không nên coi phần việc đó đã được kiểm soát chỉ vì hệ thống trung tâm hiển thị “đã cập nhật”.

Ví dụ độc lập về bản ghi đến muộn:

- Một bản gửi lại của **chính sự kiện quét quyển A thứ năm** đã có trong số kiểm đếm không làm tăng lượng lên sáu.
- Một sự kiện mới chứng minh nhân viên đã thực sự lấy thêm một quyển A theo chỉ dẫn cũ phải được ghi nhận là chênh lệch vật lý cần xử lý. Không được xóa bản ghi chỉ vì nó không phù hợp phiên bản 2.

Trong trường hợp thứ hai, kiểm lại xe và phần hàng đang giữ. Quyển lấy thêm không được trở thành A hợp lệ thứ năm của phiên bản 2, cũng không được giả định tự quay lại kệ. Cần tìm, tách và kiểm nhận phần vượt theo đúng thực tế.

### 7.3. Phiên bản ngăn hai quyết định cùng sửa một nền cũ

Giả sử `YC-17` thay hai A bằng một C và `YC-18` giảm một A đều được lập khi đơn còn phiên bản 1. Nếu áp dụng cả hai một cách độc lập, kết quả có thể không đúng ý người duyệt: phần A bị giảm có thể trùng với phần A đã được thay.

Phương án cần nêu rõ quyết định nào được áp dụng trước. Quyết định còn lại phải được đối chiếu trên nhu cầu mới, xin xác nhận lại nếu nội dung thực chất thay đổi. Không chỉ cộng trừ số lượng cuối cùng rồi giữ cả hai dấu duyệt như thể hai quyết định không liên quan.

## 8. Ranh giới khi hàng đã đóng kiện hoặc đã bàn giao

| Tiến độ thực tế | Hướng xử lý cần phân tích | Điều không được làm |
|---|---|---|
| Chưa lấy | Dừng chỉ dẫn cũ, đổi nhu cầu và phần giữ hợp lệ | Tạo thêm nhiệm vụ mới nhưng để nhiệm vụ cũ vẫn lấy được |
| Đã lấy, chưa đóng | Kiểm đếm xe hoặc khay, giữ lại/thu hồi theo mã thực | Chỉ sửa số lượng trong hệ thống |
| Đã đóng, chưa bàn giao | Giữ đúng kiện, mở theo quy trình, kiểm lại và lập lại nội dung/nhãn cần thiết | Xác nhận thay mã mà không kiểm kiện |
| Đã bàn giao cho vận chuyển | Xác định khả năng giữ, chặn hoặc thu hồi theo dịch vụ; theo dõi bàn giao lại nếu có | Đưa hàng trở về tồn kho chỉ bằng thao tác hủy lấy |
| Đã giao thành công | Xử lý yêu cầu đổi/trả hoặc điều chỉnh thương mại theo luồng riêng | Sửa ngược lịch sử lấy hàng để nói rằng chưa từng giao |

Một thay đổi sau bàn giao không còn chỉ là ngoại lệ lấy hàng. Nó có thể cần phối hợp giao nhận, xử lý vận đơn và hàng hoàn. Bài toán của người phân tích là chỉ ra đúng ranh giới và trạng thái chờ phối hợp, không kéo mọi tình huống về một nút “Sửa đơn”.

Nếu quyết định chỉ áp dụng phần chưa bàn giao, cần xác định bằng đúng kiện, vận đơn và lượng hàng. Không dùng câu “áp dụng cho phần còn lại” khi không biết phần còn lại nằm ở kho hay đang trên xe giao hàng.

## 9. Quy tắc nghiệp vụ và tiêu chí nghiệm thu có thể quan sát

Tiêu chí nghiệm thu nên kiểm được cả hồ sơ lẫn thực tế vận hành. Việc có dấu “đã duyệt” trên màn hình không đủ chứng minh ca thay hàng hoàn tất.

| Mã | Điều kiện kiểm thử | Kết quả cần quan sát |
|---|---|---|
| R01 | Người nhận hàng yêu cầu thay C nhưng không có quyền theo thỏa thuận | Ghi yêu cầu hoặc chuyển xác minh; chưa đổi nhu cầu, phân bổ hay COD |
| R02 | Đại diện có quyền duyệt mã nhưng không có quyền duyệt tiền | Chỉ phần được phép có thể đi tiếp theo quy tắc đã chốt; không tự duyệt thay đổi COD |
| R03 | Quyết định ghi rõ 2 quyển A đổi 1 gói C | Chỉ dẫn lấy ghi C và đơn vị gói; lịch sử giữ quan hệ với 2 quyển A |
| R04 | Mã C gần giống nhưng khác quy cách đã duyệt | Không xác nhận thay thế hợp lệ; giữ ngoại lệ để xử lý |
| R05 | Áp dụng phiên bản 2 khi nhiệm vụ cũ đang hoạt động | Phần chỉ dẫn cũ không được tiếp tục hoàn thành đơn hiện hành; có đối chiếu người/xe đang giữ |
| R06 | Đã lấy 5 A nhưng phiên bản mới chỉ cần 4 A | 4 A được giữ sau kiểm; 1 A có luồng thu hồi, chưa tăng tồn khả dụng khi chưa kiểm nhận |
| R07 | Quyết định được gửi lại nguyên vẹn | Không áp dụng giảm hoặc thay thêm một lần |
| R08 | Một lần quét C được truyền lại nhiều lần với cùng định danh sự kiện | Chỉ ghi nhận một lần lấy C cho số lượng thực hiện |
| R09 | Quét cũ đến muộn sau khi đổi phiên bản | Giữ dấu vết và xử lý ngoại lệ; không âm thầm cộng vào nhu cầu mới hoặc xóa sự kiện |
| R10 | Hai yêu cầu cùng được duyệt trên một phiên bản cũ | Không tự gộp khi có tác động chồng nhau; yêu cầu còn lại được rà lại trên nền hiện hành |
| R11 | Phê duyệt nhận được sau khi kiện đã bàn giao, trong khi điều kiện là chưa bàn giao | Không áp dụng như ca lấy hàng bình thường; ghi rõ điều kiện không còn đúng |
| R12 | Tách K1, K2 với COD 200.000 đ mỗi kiện trong ca minh họa | Tổng phải thu đúng 400.000 đ; không sao chép 400.000 đ lên từng kiện |
| R13 | K1 giao thành công, K2 chưa giao được | Theo dõi phần đã giao và còn mở; không tự giảm nghĩa vụ của K2 |
| R14 | Thực thu khác phải thu, số nộp lại khác thực thu | Ba giá trị và hai khoản lệch được giữ riêng, có bằng chứng và bên xử lý |

Với các điều kiện phải kiểm tra lại sau duyệt, tiêu chí cần chỉ rõ **thời điểm kiểm tra**. “C có tồn” tại lúc đề xuất không thay thế “C còn khả dụng đúng điều kiện” tại lúc áp dụng. Tương tự, “chưa bàn giao” lúc gửi yêu cầu không chứng minh tình trạng đó vẫn đúng khi nhận phản hồi.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Coi phát hiện thiếu tại vị trí là quyết định giảm | Đơn bị đóng đủ theo số đã giảm dù chủ hàng vẫn chờ kho tìm hàng | Giữ riêng ngoại lệ tồn và nghĩa vụ mở; chỉ giảm theo quyết định đúng quyền, đúng phạm vi |
| Cho rằng nhân viên cầm hàng hoặc người nhận mặc nhiên được đổi hàng | Kho chọn mã dễ lấy nhưng người có quyền không chấp nhận | Tách quyền đề xuất, quyền duyệt và quyền thực thi; đối chiếu ủy quyền của đúng chủ hàng trước khi đổi |
| Gọi mã gần giống là tương đương | Đủ lượng nhưng sai kích thước, quy cách hoặc điều kiện hàng | Ghi cặp mã, tỷ lệ, đơn vị và thuộc tính được duyệt; A–C không tự mở rộng thành A–D |
| Trừ nhu cầu rồi tự tăng tồn khả dụng | Hàng hiển thị trên kệ nhưng còn trên xe hoặc trong kiện chưa mở | Giải phóng riêng phần giữ chưa lấy; hàng đã lấy chỉ khả dụng sau kiểm nhận vật lý theo quy định |
| Tạo nhiệm vụ mới mà quên chặn nhiệm vụ cũ | Một người lấy A, người khác lấy C, cả hai cùng nghĩ mình làm đúng | Ràng buộc phiên bản, xác nhận dừng công việc đang làm và kiểm lại xe trước khi tiếp tục |
| Bỏ mọi quét đến muộn | Mất bằng chứng giải thích hàng thừa hoặc thiếu dù màn hình trông sạch | Nhận diện sự kiện gửi lại và sự kiện mới; lưu quét cũ để đối chiếu, không tự cộng vào nhu cầu mới |
| Cho giảm lượng đồng nghĩa xóa tiền đã thu | Thiếu thu và thiếu nộp bị che bởi số tiền cuối đã sửa | Giữ riêng phải thu, thực thu, nộp lại; miễn giảm hoặc hoàn tiền cần hồ sơ có quyền tương ứng |
| Đóng yêu cầu ngay sau phê duyệt | Không ai thu hồi hàng thừa hoặc cập nhật kiện | Phân biệt quyết định xong với thực thi xong; yêu cầu còn ngoại lệ phải chỉ rõ phần đang giữ và người xử lý |

## Bài thực hành

Các bài độc lập, dữ liệu đều giả định; không cộng số lượng hoặc tiền giữa các bài. Trong từng bài, giữ riêng kết quả được duyệt với kết quả vật lý đã xác minh.

### Bài 1: Đọc lại quyền và số lượng

**Đầu vào:** Đơn `DH-311` yêu cầu 8 quyển A, giá 40.000 đ/quyển. Chưa lấy hàng. Phương án đề xuất là thay 4 quyển A bằng 2 gói D; mỗi gói D gồm hai quyển theo quy cách được đề xuất, giá 80.000 đ/gói. Tổng tiền dự kiến không đổi. Người nhận hàng nhắn “đồng ý”. Danh sách ủy quyền hiện hành chỉ cho người nhận xác nhận địa chỉ và khung nhận, không cho đổi mã. Chủ hàng chưa trả lời.

**Đầu ra cần nộp:**

1. Kết luận có được tạo nhiệm vụ lấy D hay chưa; giải thích vì sao tổng tiền không đổi vẫn chưa đủ.
2. Danh sách nội dung phải được người có quyền chấp thuận rõ.
3. Bảng nhu cầu từng mã và quan hệ đáp ứng nhu cầu gốc nếu chủ hàng duyệt nguyên phương án và hàng thay đáp ứng đầy đủ điều kiện.

### Bài 2: Hàng đã lấy không tự trở về kệ

**Đầu vào:** Đơn `DH-312` có nhu cầu gốc 7 bộ B. Nhân viên đã lấy 5 bộ vào xe X; còn 2 bộ đang giữ nhưng chưa lấy. Chủ hàng có quyền duyệt giảm nhu cầu còn 4 bộ, không để mở phần bị giảm. Chưa đóng kiện. Kiểm đếm xác nhận đúng 5 bộ B trên xe X, tất cả còn nguyên tình trạng. Quy định kho yêu cầu người nhận kiểm xác nhận tại vị trí trả trước khi hàng trở lại khả dụng. Một bản gửi lại của chính sự kiện quét bộ B thứ năm đến sau phê duyệt.

**Đầu ra cần nộp:** Bảng xử lý lượng giữ lại, chờ trả và giữ chưa lấy; điều kiện hoàn tất phần lấy; thời điểm hàng thừa trở lại khả dụng và bằng chứng cần giữ. Kết luận bản gửi lại có tạo thêm hàng thừa hay không, kèm căn cứ nhận diện.

### Bài 3: Quyết định đúng nhưng áp dụng sai thời điểm

**Đầu vào:** Đơn `DH-313` có hai kiện K7 và K8, mỗi kiện COD 150.000 đ theo quy tắc của ca. Chủ hàng duyệt giảm toàn bộ nội dung K8 với điều kiện kiện đó chưa bàn giao. Phản hồi về đến kho khi nhật ký bàn giao xác nhận K8 đã được đơn vị vận chuyển nhận. K7 đã giao thành công và có bằng chứng thực thu 150.000 đ; K8 chưa có kết quả giao. Thiết bị đóng gói còn gửi một bản quét thuộc chỉ dẫn cũ.

**Đầu ra cần nộp:**

1. Kết luận quyết định có áp dụng ngay theo luồng giảm tại kho không.
2. Trạng thái cần chờ xác minh/phối hợp và danh sách hồ sơ phải liên kết.
3. Lý do không được đưa tồn K8 về kho hoặc đặt tổng thực thu của đơn bằng 0.
4. Các câu hỏi phải giải quyết với bản quét cũ trước khi kết luận.

### Bài 4: Tổng hợp phiên bản, quét muộn và đối soát COD

**Đầu vào:** Đơn `DH-314` phiên bản 1 cần 4 quyển E giá 60.000 đ/quyển và 2 bộ F giá 30.000 đ/bộ, tổng phải thu 300.000 đ; không có phí, thuế hoặc ưu đãi khác. Trước khi xin duyệt, xe Y đã ghi nhận lấy 3 E và 1 F; còn giữ chưa lấy 1 E và 1 F. Chủ hàng có đủ quyền duyệt mã, lượng và COD, chấp thuận thay 2 E bằng 1 gói G giá 120.000 đ/gói, đúng quy cách hai quyển, đồng thời giảm F còn 1 bộ, không giao bù. G còn 1 gói hợp lệ, chưa lấy; đơn chưa đóng hoặc bàn giao.

Thiết bị mất kết nối đã lấy nốt quyển E được giữ cho đơn theo chỉ dẫn phiên bản 1 nhưng chưa gửi về. Khi dừng và kiểm xe Y, xác nhận thực tế 4 E + 1 F. Nhật ký nhận sau đó có: một bản gửi lại của sự kiện E thứ ba đã ghi nhận; một sự kiện mới của quyển E thứ tư; và một bản gửi lại của chính sự kiện E thứ tư. Quy định chỉ cho hàng trả khả dụng sau biên nhận tại vị trí trả.

Sau khi kho xử lý đúng thay đổi, kiểm đủ hàng và đóng kiện, K9 chứa 2 E với COD 120.000 đ; K10 chứa 1 G + 1 F với COD 150.000 đ. Hai kiện giao thành công, bằng chứng ghi thực thu K9 là 120.000 đ, K10 là 145.000 đ; bảng kê xác nhận nộp 260.000 đ cho toàn đơn. Chưa có quyết định miễn giảm hoặc hoàn tiền. Đây là bước sau của cùng ca, không phải bằng chứng để sửa ngược hàng đã lấy.

**Đầu ra cần nộp:**

1. Tính nhu cầu mới, COD và bảng xử lý từng phần hàng trên xe, phần giữ chưa lấy, phần bổ sung.
2. Phân loại ba bản ghi nhận muộn; nêu lượng E thực tế và lượng E được dùng cho nhu cầu mới.
3. Viết ít nhất 6 tiêu chí Given–When–Then bao phủ quyền, phiên bản, gửi lại, quét cũ mới phát sinh, trả hàng và hoàn tất lấy.
4. Tính riêng lệch thu và lệch nộp; chỉ ra bằng chứng, bên cần đối chiếu và điều không được sửa để làm khớp tiền.

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4</summary>

### Đáp án Bài 1

Chưa đủ quyền để đổi mã, dù số tiền giữ nguyên. Người nhận chỉ được quyết định địa chỉ và khung nhận, nên chưa được tạo chỉ dẫn lấy D như phương án đã duyệt. Cần người có quyền chấp thuận cặp A–D, phạm vi 4 quyển A được thay bằng 2 gói D, quy cách, giá, phiên bản nền và điều kiện hiệu lực. Sau phê duyệt hợp lệ và kiểm tra khả dụng, nhu cầu hiện hành là:

| Mã | Lượng thực cần lấy | Thành tiền | Quan hệ |
|---|---:|---:|---|
| A | 4 quyển | 160.000 đ | Phần A giữ nguyên |
| D | 2 gói | 160.000 đ | Đáp ứng phần 4 quyển A được thay |
| Tổng tiền | Không cộng đơn vị khác loại | 320.000 đ | Bằng số phải thu ban đầu |

Không ghi rằng đã quét đủ 8 mã A, vì hai gói D là hàng thực khác mã và khác đơn vị lấy.

### Đáp án Bài 2

| Phần hàng | Cách xử lý | Điều kiện / bằng chứng |
|---|---|---|
| 4 trong 5 bộ trên xe X | Kiểm đúng phiên bản rồi giữ cho đơn | Kiểm đếm, mã B, tình trạng, xe X và người xử lý |
| 1 bộ thừa trên xe X | Tách khỏi luồng đóng gói, chờ trả | Biên nhận tại vị trí trả mới cho phép tăng khả dụng |
| 2 bộ giữ chưa lấy | Giải phóng sau chặn chỉ dẫn cũ và xác minh chưa bị lấy ngoài ghi nhận | Dấu vết nhiệm vụ cũ, lượng giải phóng, phiên bản mới |

Phần lấy hàng chỉ đủ khi 4 bộ đúng phiên bản đã được kiểm và hàng thừa không còn lẫn trong luồng đóng gói. Một bộ chờ trả có thể vẫn là ngoại lệ riêng còn mở, không được ghi là đã nhập lại chỉ vì phần lấy đã đủ. Bản gửi lại của cùng sự kiện thứ năm không tăng số thực tế hoặc tạo bộ thứ sáu; định danh sự kiện và nội dung gốc là căn cứ nhận diện gửi lại. Lưu quyết định giảm, phiên bản chỉ dẫn, kiểm đếm xe X, phần giữ được giải phóng và biên nhận bộ trả để giải thích cả nhu cầu lẫn tồn.

### Đáp án Bài 3

Điều kiện chưa bàn giao không còn đúng nên không áp dụng như luồng giảm tại kho. Giữ rõ yêu cầu đã có quyết định có điều kiện nhưng chưa được áp dụng; chuyển phối hợp đánh giá khả năng giữ/chặn/thu hồi với bên có trách nhiệm theo dịch vụ. Liên kết quyết định, đơn, kiện K8, vận đơn, bằng chứng bàn giao và kết quả phối hợp.

K8 ngoài quyền giữ vật lý của kho, chưa có kiểm nhận hàng hoàn nên không thể tăng tồn. Khoản 150.000 đ đã thu ở K7 phải giữ nguyên và đối soát; quyết định về K8 không xóa được sự kiện thu. Với bản quét cũ, cần xác định cùng hay khác sự kiện đã có, thao tác xảy ra khi nào, theo phiên bản nào, phản ánh hàng nào và đã nằm trong lần kiểm kiện/bàn giao nào. Bản quét đến muộn không tự đảo ngược bàn giao hoặc chứng minh hàng đang ở kho.

### Đáp án Bài 4

**1. Nhu cầu và thực thi:** Phiên bản mới cần 2 E + 1 G + 1 F. Phải thu là 2 × 60.000 + 120.000 + 30.000 = **270.000 đ**, giảm 30.000 đ do bỏ 1 F; thay 2 E bằng G không đổi giá trị phần đó.

| Phần hàng | Xử lý sau kiểm xe |
|---|---|
| 4 E thực tế trên xe Y | Giữ 2 E cho đơn, tách 2 E chờ trả; chỉ khả dụng sau biên nhận |
| 1 E ban đầu ghi giữ chưa lấy | Đã chính là quyển E thứ tư trên xe, không còn là phần chưa lấy để giải phóng lần nữa; đối chiếu bản ghi và thực tế |
| 1 F trên xe | Giữ cho nhu cầu mới sau kiểm đúng tình trạng |
| 1 F giữ chưa lấy | Giải phóng sau xác minh chưa lấy và chặn chỉ dẫn cũ |
| 1 G hợp lệ | Giữ và lấy bổ sung theo nhiệm vụ phiên bản mới; quét đúng mã G, đơn vị gói |

**2. Sự kiện:** Bản gửi lại E thứ ba không tăng lượng. Sự kiện mới E thứ tư phản ánh một hành động vật lý đã xảy ra theo phiên bản cũ: đưa vào đối chiếu, không tự hoàn thành thêm E trong nhu cầu mới. Bản gửi lại E thứ tư không tăng lần nữa. Tổng vật lý trước thu hồi là **4 E**, không phải 3, 5 hoặc 6 E; chỉ **2 E** được dùng cho phiên bản mới. Hàng thừa phải thực sự được tách và kiểm nhận, không mất đi khi bỏ qua quét.

**3. Sáu tiêu chí nghiệm thu mẫu:**

| # | Given — Điều kiện | When — Sự kiện | Then — Kết quả quan sát |
|---|---|---|---|
| 1 | Đúng đại diện có quyền mã, lượng, COD; quyết định trên nền phiên bản 1; còn G và chưa bàn giao | Áp dụng phương án | Tạo nhu cầu mới 2 E + 1 G + 1 F, COD 270.000 đ và giữ liên kết thay 2 E bằng G |
| 2 | Nhiệm vụ cũ còn trên thiết bị mất kết nối | Yêu cầu áp dụng phiên bản mới | Giữ phần bị ảnh hưởng, xác nhận dừng và kiểm xe; không coi màn hình trung tâm đã đổi là thiết bị đã dừng |
| 3 | E thứ ba đã được ghi nhận | Nhận lại cùng sự kiện | Không tăng lượng; truy được lần nhận lại |
| 4 | Có sự kiện mới lấy E thứ tư theo phiên bản 1 | Nhận sau thay đổi | Đối chiếu được 4 E vật lý, chỉ giữ 2 E theo nhu cầu mới; không xóa bằng chứng hoặc cộng thành E hợp lệ thứ ba |
| 5 | 2 E đã tách chờ trả nhưng chưa có biên nhận tại vị trí trả | Kiểm tồn khả dụng | Chưa tăng khả dụng cho 2 E; sau kiểm nhận hợp lệ mới cập nhật và lưu người/vị trí nhận |
| 6 | Đã dừng chỉ dẫn cũ, giữ đúng 2 E và 1 F, lấy đúng 1 G, hàng thừa không lẫn vào kiện | Xác nhận hoàn thành lấy | Chỉ phần đúng phiên bản được hoàn thành; nội dung kiểm kiện phù hợp K9/K10, tổng COD 270.000 đ |

**4. Tiền:** Thực thu là 120.000 + 145.000 = **265.000 đ**. Thiếu thu = 270.000 − 265.000 = **5.000 đ**; thiếu nộp = 265.000 − 260.000 = **5.000 đ**. Đối chiếu khoản đầu với nội dung phải thu K10, bằng chứng giao/thu và người giao hoặc bên thu hộ; khoản sau với biên nhận nộp, bảng kê và bên bàn giao/nhận tiền. Không sửa COD thành 265.000 đ hoặc thực thu thành 260.000 đ để làm khớp. Hai khoản lệch khác quan hệ trách nhiệm; không quy kết ai làm mất tiền trước khi kiểm chứng bằng chứng. Trạng thái giao thành công của hai kiện không đồng nghĩa COD đã đối soát xong.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một phê duyệt thay mã hợp lệ chưa đủ để khẳng định kiện đã đúng nội dung?
2. Giảm nghĩa vụ và giao một phần khác nhau ở điểm nào khi xác định phần còn phải thực hiện?
3. Vì sao không thể cộng hai quyển A với một gói C thành ba đơn vị đáp ứng mà bỏ quan hệ quy đổi?
4. Hai lần quét cùng mã, cùng lượng nhưng khác định danh sự kiện có chắc là gửi trùng không?
5. Khi hai quyết định cùng dựa trên một phiên bản cũ, vì sao không chỉ cộng trừ số lượng cuối rồi áp dụng cả hai?
6. Vì sao cần giữ ba giá trị phải thu, thực thu và nộp lại ngay cả khi đơn đã giao thành công?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra 1–6</summary>

1. Phê duyệt chứng minh quyền và phương án được phép, không chứng minh hàng đã được lấy, thu hồi hoặc kiểm lại. Phải nối được quyết định với chỉ dẫn hiện hành và bằng chứng nội dung vật lý của kiện.
2. Giảm nghĩa vụ cần quyết định có quyền xác định phần không còn phải thực hiện; giao một phần chỉ là kết quả thực hiện. Phần chưa giao vẫn mở trừ khi có quyết định riêng xử lý nó.
3. Quyển và gói là đơn vị khác nhau; lượng thực dùng cho kiểm kiện khác phần nhu cầu gốc được đáp ứng. Phải giữ mã, đơn vị thực và tỷ lệ thay đã duyệt để không nhận đủ giả hoặc lấy sai.
4. Không. Đó có thể là hai đơn vị được lấy thật hoặc hai thao tác quét nhầm. Phải kiểm tra quy tắc quét, định danh sự kiện và hàng thực; bỏ một bản chỉ vì giống mã sẽ làm mất bằng chứng.
5. Phạm vi hai quyết định có thể chồng lên cùng phần nhu cầu đã được thay hoặc giảm. Sau quyết định thứ nhất phải rà quyết định còn lại trên phiên bản hiện hành, xin xác nhận lại nếu nội dung thay đổi, thay vì tái dùng quyền duyệt trên nền cũ.
6. Ba giá trị trả lời nghĩa vụ thu, số đã thu và số đã bàn giao. Giao thành công không chứng minh thu đủ hoặc nộp đủ; giữ riêng mới xác định đúng lệch thu và lệch nộp để giao trách nhiệm đối chiếu.

</details>

## Checklist nghiệm thu

- [ ] Xác minh được người có quyền, phạm vi ủy quyền, hiệu lực và quyền sửa COD nếu có tác động tiền.
- [ ] Mỗi phương án ghi đủ mã gốc, mã thay, số lượng, đơn vị, tỷ lệ và thuộc tính hàng được chấp thuận.
- [ ] Phần giảm nêu rõ không còn nghĩa vụ, chờ riêng hay chuyển hồ sơ khác; không để giao bù ngầm.
- [ ] Quyết định nối với đúng phiên bản nền và được kiểm tra lại điều kiện tồn, tiến độ trước áp dụng.
- [ ] Nhiệm vụ cũ bị chặn cho phần bị ảnh hưởng; thiết bị mất kết nối có người xác nhận dừng và điểm kiểm xe.
- [ ] Bảng đối chiếu tách giữ chưa lấy, đã lấy giữ lại, chờ trả và cần lấy bổ sung theo từng mã/đơn vị.
- [ ] Hàng thừa đã tách khỏi luồng đóng gói; tồn khả dụng chỉ tăng theo đúng bằng chứng kiểm nhận yêu cầu.
- [ ] Kiểm được gửi lại cùng sự kiện, sự kiện mới đến muộn và hai quyết định cùng nền mà không xóa sự thật vật lý.
- [ ] Nội dung từng kiện, vận đơn và lần giao liên kết đúng phần đơn; không sửa ngược lịch sử đã bàn giao hoặc đã giao.
- [ ] Tổng COD theo quy tắc phân bổ bằng nghĩa vụ hiện hành; phải thu, thực thu, nộp lại và từng khoản lệch có bằng chứng riêng.
- [ ] Hồ sơ phân biệt quyết định xong với thực thi xong; phần ngoại lệ còn mở có người chịu trách nhiệm và điều kiện kết thúc rõ ràng.

## Ghi nhớ

Thay hàng hoặc giảm số lượng chỉ được coi là kiểm soát được khi nối liền ba lớp: **quyết định đúng quyền, chỉ dẫn đúng phiên bản và hàng thực tế đã được đối chiếu**. Dòng đơn mới cho biết phải làm gì; nhật ký quét và kiểm nhận cho biết đã làm gì; bằng chứng giao nhận cùng bảng kê COD cho biết trách nhiệm đã đi đến đâu. Giữ riêng ba lớp này giúp kho xử lý linh hoạt mà không làm mất nghĩa vụ còn mở, hàng đang giữ hoặc tiền cần đối soát.

## Tài liệu tham khảo

1. [Oracle Fusion Cloud SCM 25D — Set Up Item Substitution in Order Management](https://docs.oracle.com/en/cloud/saas/supply-chain-and-manufacturing/25d/faiom/set-up-item-substitution-in-order-management.html). Tra cứu điều kiện cho phép thay mã, quan hệ hàng thay và kiểm tra khả dụng. Tài liệu này còn nêu giới hạn đơn vị tính của cơ chế Oracle được mô tả; ca đổi quyển–gói trong bài là thiết kế nghiệp vụ phải đặc tả riêng, không khẳng định có thể cấu hình trực tiếp bằng cơ chế đó.
2. [Microsoft Dynamics 365 Supply Chain Management — View and manage the work exceptions log](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/work-exceptions-log). Tra cứu cách ghi ngoại lệ thiếu tại vị trí, lượng lấy thực và nguyên nhân để phân biệt sự kiện kho với quyết định thay đổi đơn. Cấu hình xử lý ngoại lệ trong một sản phẩm không tự xác lập quyền chủ hàng trong hợp đồng dịch vụ.
3. [GS1 — What is Electronic Product Code Information Services (EPCIS)?](https://support.gs1.org/support/solutions/articles/43000755325-what-is-electronic-product-code-information-services-epcis-). Tra cứu cách mô tả sự kiện hàng hóa theo đối tượng, thời điểm, vị trí và ngữ cảnh nghiệp vụ, làm cơ sở phân tích dấu vết qua các lần xử lý. Nguồn này mô tả dữ liệu truy xuất, không quy định phê duyệt thay hàng hoặc cách phân bổ COD của ca minh họa.
