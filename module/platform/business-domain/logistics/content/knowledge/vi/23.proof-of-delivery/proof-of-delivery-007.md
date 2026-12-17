# Bổ sung bằng chứng muộn và tách thời gian xảy ra khỏi thời gian tải lên

> **Trọng tâm bài học:** phân tích bằng chứng giao nhận đến muộn mà vẫn xác định đúng kiện, lần giao và thời gian bàn giao có căn cứ. **Nguyên tắc cốt lõi:** lưu riêng thời gian xảy ra, thời gian tiếp nhận và thời gian áp dụng kết luận; một tệp đến sau không được tự viết lại lịch sử giao hàng hay xóa chênh lệch COD.

## Mục tiêu học tập

- Phân biệt thời gian bàn giao, tạo bằng chứng, tiếp nhận, kiểm tra và áp dụng kết luận trong một hồ sơ giao nhận.
- Thiết kế liên kết bằng chứng với đúng lần giao và tập kiện, kể cả giao một phần hoặc đồng bộ sai thứ tự.
- Tính riêng độ trễ đồng bộ, hạn giao và hạn bổ sung bằng chứng từ các mốc đã được xác minh.
- Xác định quy tắc xử lý gửi trùng, lệch giờ, bằng chứng của lần giao cũ và bổ sung sau khóa kỳ.
- Viết tiêu chí nghiệm thu để kiểm chứng kết quả hàng hóa, mức hoàn thiện hồ sơ và đối soát COD độc lập.

## 1. Vấn đề nghiệp vụ: giao rồi nhưng hệ thống chưa biết đủ

Tài xế có thể bàn giao hàng trong khu vực mất kết nối, lưu xác nhận trên thiết bị rồi mới tải lên khi có mạng. Cũng có trường hợp sự kiện giao nhận đã lên hệ thống nhưng ảnh hoặc chứng từ kèm theo còn trong hàng đợi. Nếu lấy thời điểm tải ảnh làm thời điểm giao, hệ thống có thể kết luận giao trễ dù việc bàn giao đã diễn ra đúng hạn. Ngược lại, nếu tin mọi thời gian do thiết bị gửi và tự động ghi lùi trạng thái, hệ thống có thể công nhận một lần giao chưa đủ căn cứ hoặc làm sai số liệu đã chốt.

Bài toán không chỉ là cho phép đính kèm tệp sau. Cần trả lời riêng bốn câu hỏi:

1. Hàng nào đã được bàn giao, trong lần giao nào, cho người nhận nào theo phạm vi được phép?
2. Sự kiện được khai báo là xảy ra khi nào và thời gian đó đáng tin đến đâu?
3. Hệ thống nhận và chấp nhận bằng chứng vào lúc nào?
4. Bằng chứng bổ sung làm thay đổi kết luận nào về giao hàng, đối soát hoặc trách nhiệm?

**Nguyên tắc cốt lõi:** bổ sung bằng chứng muộn là bổ sung thông tin về một sự kiện đã được khai báo, không phải quyền tự do viết lại quá khứ. Thời gian xảy ra và thời gian hệ thống biết phải cùng tồn tại, kể cả khi kết quả nghiệp vụ được điều chỉnh.

Các tình huống và con số trong bài là dữ liệu học tập giả định cho hàng hóa thông thường. Quy định về thời hạn, phương thức xác nhận và quyền truy cập phải được chốt theo từng dịch vụ, hợp đồng và chính sách bảo vệ dữ liệu thực tế.

## 2. Gắn bằng chứng vào đúng đối tượng trước khi xử lý thời gian

| Đối tượng | Ý nghĩa trong bài toán | Lỗi nếu gắn nhầm |
|---|---|---|
| Đơn hàng | Yêu cầu mua bán hoặc thực hiện đơn, có thể gồm nhiều mặt hàng và nhiều kiện | Một ảnh của một kiện bị dùng để hoàn thành cả đơn |
| Kiện hàng | Đơn vị vật lý được quét, bàn giao hoặc từ chối | Không xác định được kiện nào thực sự đã giao |
| Vận đơn | Hồ sơ vận chuyển và mã theo dõi theo cấu trúc dịch vụ đã chọn | Bằng chứng bị đưa sang lô vận chuyển khác |
| Lần giao | Một lần tiếp cận người nhận để giao một hoặc nhiều kiện | Bằng chứng lần giao trước làm thay đổi sai kết quả lần giao sau |
| Bằng chứng | Xác nhận, ảnh hoặc chứng từ có phạm vi chứng minh cụ thể | Tệp đã nhận bị hiểu nhầm thành kết luận giao thành công |

Một vận đơn có thể được xử lý qua nhiều lần giao. Một lần giao có thể giao thành công một số kiện và không giao được các kiện còn lại. Quan hệ giữa đơn hàng và vận đơn phụ thuộc mô hình dịch vụ; không được mặc định chúng luôn là một-một.

Bằng chứng cần liên kết đến **lần giao và tập kiện được chứng minh**. Mã đơn hàng hoặc mã vận đơn đơn lẻ thường chưa đủ để xác định phạm vi. Nếu một ảnh thể hiện nhiều kiện, quan hệ một bằng chứng với nhiều kiện phải được khai báo và kiểm tra rõ ràng. Không nhân bản ảnh thành nhiều lần bàn giao độc lập.

Ví dụ: đơn `DH-4801` có ba kiện `K01`, `K02`, `K03` đi theo vận đơn `VD-4801`. Trong lần giao `LG-01`, người nhận chỉ nhận `K01`, `K02`; `K03` bị từ chối. Bằng chứng cho hai kiện đầu chỉ có thể hỗ trợ kết luận **giao một phần**, không thể tự hoàn thành `K03` hay toàn bộ đơn.

## 3. Các mốc thời gian không được nhập làm một

### 3.1. Từ điển thời gian nghiệp vụ

| Mốc | Câu hỏi được trả lời | Nguồn và lưu ý |
|---|---|---|
| `occurred_at` | Việc bàn giao được khai báo xảy ra khi nào? | Từ sự kiện nghiệp vụ; phải lưu nguồn và mức xác thực, không mặc nhiên là sự thật đã được duyệt |
| `captured_at` | Bằng chứng được tạo hoặc ghi nhận khi nào? | Có thể do thiết bị hoặc hệ thống xác nhận ghi nhận; có thể khác thời điểm bàn giao |
| `received_at` | Hệ thống trung tâm nhận thành công sự kiện hoặc bằng chứng khi nào? | Do máy chủ ghi; mỗi loại bản ghi có thời điểm nhận riêng |
| `verified_at` | Kết quả kiểm tra bằng chứng được ghi nhận khi nào? | Do quy trình kiểm tra tự động hoặc người có thẩm quyền ghi |
| `applied_at` | Kết luận mới được áp dụng vào trạng thái hoặc báo cáo khi nào? | Giúp giải thích khi nào hệ thống bắt đầu sử dụng kết luận đó |

Trong bài này, `received_at` của bằng chứng là lúc hệ thống đã nhận đủ nội dung và ghi nhận bền vững, không phải lúc người dùng bấm tải lên hay lúc mới nhận một phần tệp. Nếu hệ thống có thêm `upload_started_at` hoặc `upload_completed_at`, phải định nghĩa rõ, không dùng chúng thay cho thời điểm tiếp nhận được dùng để tính hạn nghiệp vụ.

Một sự kiện giao nhận và tệp bằng chứng của nó có thể đến ở hai thời điểm khác nhau:

```mermaid
flowchart TD
    A["Bàn giao hàng trong lần giao"] --> B["Lưu sự kiện và bằng chứng trên thiết bị"]
    B --> C["Máy chủ nhận sự kiện giao nhận"]
    B --> D["Máy chủ nhận đủ tệp bằng chứng"]
    C --> E["Đối chiếu lần giao và tập kiện"]
    D --> E
    E --> F{"Đủ căn cứ và không có mâu thuẫn?"}
    F -->|Có| G["Ghi kết quả kiểm tra và áp dụng đúng phạm vi"]
    F -->|Không| H["Chờ xác minh hoặc xử lý ngoại lệ"]
```

Máy chủ có thể biết có khai báo giao hàng nhưng chưa đủ căn cứ xác nhận. “Đã có sự kiện” không đồng nghĩa “đã có đủ bằng chứng”.

### 3.2. Lưu thời gian cùng ngữ cảnh

Một giá trị như `09:58` không đủ để đối chiếu qua ngày, múi giờ hoặc nhiều trung tâm vận hành. Cần lưu đầy đủ ngày giờ và độ lệch múi giờ, ví dụ `2026-08-14T09:58:00+07:00`. Khi chuẩn hóa để tính toán, vẫn phải giữ giá trị gốc cần cho truy vết và hiển thị theo múi giờ nghiệp vụ đã thỏa thuận.

Với thời gian do thiết bị khai báo, cần biết thêm:

- Nguồn ghi nhận: đồng hồ thiết bị, hệ thống xác nhận hay nhập thủ công.
- Trạng thái kết nối lúc ghi nhận và thời điểm đồng bộ gần nhất nếu có.
- Có phát hiện lệch đồng hồ hoặc thiếu thông tin múi giờ không.
- Độ chính xác và căn cứ xác minh; nếu chỉ biết một khoảng thời gian thì lưu khoảng đó.
- Ai đã sửa hoặc chấp nhận thời gian, lý do và bản ghi được thay thế.

Dấu thời gian trên ảnh, dữ liệu ảnh hoặc một chữ ký không tự chứng minh thời điểm bàn giao. Những dữ liệu đó là thành phần cần đối chiếu với nhật ký quét mã, lịch sử phân công và nội dung xác nhận được phép sử dụng.

### 3.3. Không ép quan hệ thời gian giả tạo

Trong một luồng ổn định, thường quan sát thấy sự kiện xảy ra trước khi hệ thống nhận bằng chứng, rồi mới có kết quả kiểm tra. Tuy nhiên, không nên viết quy tắc cứng rằng mọi `captured_at` luôn bằng hoặc lớn hơn `occurred_at`: ảnh kiện trước khi trao hàng có thể được chụp trước, trong khi xác nhận nhận hàng được ghi sau.

Cần đánh giá **phương thức bằng chứng có phù hợp với nội dung cần chứng minh không**. Ảnh chụp kiện trên xe trước khi giao không đủ để xác nhận người nhận đã nhận kiện, dù thời gian trông hợp lý. Ngược lại, ảnh được chụp muộn không được sửa thành ảnh chụp tại lúc bàn giao.

Nếu thời gian thiết bị nằm trong tương lai so với thời điểm máy chủ nhận, đưa vào kiểm tra lệch giờ. Không tự sửa về “giờ hiện tại” rồi xóa dấu vết. Nếu chưa xác minh được, giữ thời gian khai báo ở trạng thái chưa xác thực và không dùng nó để kết luận chắc chắn việc đạt hạn giao.

## 4. Tách ba luồng kết luận: hàng hóa, bằng chứng và COD

Một màn hình chỉ có một nhãn “Hoàn tất” sẽ che mất nhiều tình huống quan trọng. Nên mô hình hóa các chiều độc lập rồi tổng hợp để hiển thị:

| Chiều theo dõi | Ví dụ giá trị | Bằng chứng tải muộn có thể làm gì? |
|---|---|---|
| Kết quả giao theo kiện, lần giao | Chưa xác định, đã khai báo giao, giao được, từ chối, giao thất bại | Củng cố hoặc điều chỉnh kết luận trong đúng phạm vi được xác minh |
| Mức hoàn thiện bằng chứng | Chờ tải, đã nhận, chờ kiểm tra, đủ điều kiện, bị từ chối, có tranh chấp | Chuyển trạng thái sau tiếp nhận và kiểm tra hợp lệ |
| Đối soát COD | Chưa thu, đã khai báo thu, chờ đối soát, khớp, lệch | Bổ sung căn cứ về việc thu; không tự biến khoản lệch thành khớp |

Tên trạng thái cụ thể có thể khác giữa các doanh nghiệp. Điều quan trọng là không dùng việc “đã tải tệp” để thay cho việc “đã giao đúng kiện”, và không dùng “đã giao” để kết luận “tiền đã nộp đủ”.

Nếu doanh nghiệp yêu cầu đủ bằng chứng mới công nhận giao thành công, trạng thái trước đó phải phản ánh rõ là khai báo chờ xác minh. Nếu doanh nghiệp cho phép ghi nhận giao hàng dựa trên một phương thức xác nhận đã hợp lệ rồi bổ sung ảnh sau, phải chỉ ra ảnh là yêu cầu bổ sung nào, hạn nào, có ảnh hưởng đến công nhận giao hàng hay chỉ đến hoàn thiện hồ sơ. Không áp dụng lẫn hai chính sách.

Một luồng bằng chứng có thể là:

```mermaid
flowchart LR
    A["Chờ tải"] -->|Nhận đủ và ghi bền vững| B["Đã nhận"]
    B --> C{"Đã ghép đúng sự kiện?"}
    C -->|Chưa| D["Chờ liên kết"]
    D -->|Sự kiện gốc đến| C
    C -->|Rồi| E["Chờ kiểm tra"]
    E -->|Đạt quy tắc dịch vụ| F["Đủ điều kiện"]
    E -->|Không đạt| G["Bị từ chối hoặc có tranh chấp"]
```

Bằng chứng bị từ chối vẫn phải có dấu vết nghiệp vụ theo chính sách lưu giữ. Bản bổ sung hợp lệ là bản ghi mới có liên kết tới bản trước, không phải ghi đè để làm như sai sót chưa từng xảy ra.

## 5. Tiếp nhận bằng chứng muộn theo từng bước

### Bước 1: Xác định đây là bổ sung, sửa sai hay khai báo sự kiện mới

- **Bổ sung:** sự kiện và phạm vi giao đã tồn tại; nay có thêm bằng chứng.
- **Sửa sai:** bản trước ghi nhầm kiện, sai kết quả hoặc sai thời gian; cần yêu cầu điều chỉnh có lý do và thẩm quyền.
- **Khai báo muộn cả sự kiện:** hệ thống chưa nhận được sự kiện giao; tệp đến trước hoặc đến cùng sự kiện mới.

Ba trường hợp phải được nhận diện riêng. Không mở chức năng bổ sung ảnh rồi ngầm cho phép sửa cả người nhận, số tiền và thời gian xảy ra.

### Bước 2: Kiểm tra quyền và liên kết nghiệp vụ

Người bổ sung phải có quyền đối với chuyến, phân công hoặc hồ sơ liên quan. Trường hợp điều phối hỗ trợ tài xế cần lưu cả người gửi thực tế và người thực hiện giao hàng, không giả mạo danh tính người tạo bằng chứng.

Kiểm tra mã vận đơn, lần giao, danh sách kiện, loại bằng chứng và kết quả mà bằng chứng muốn hỗ trợ. Nếu thiếu sự kiện gốc do đồng bộ sai thứ tự, có thể giữ bản nhận ở trạng thái chờ liên kết với giới hạn thời gian xử lý rõ ràng. Chưa liên kết đúng thì chưa được chuyển trạng thái giao hàng.

### Bước 3: Ghi nhận tiếp nhận, phát hiện trùng và giữ nguồn gốc

Ghi `received_at` từ máy chủ cùng mã bằng chứng và mã yêu cầu gửi. Nếu mạng chập chờn làm thiết bị gửi lại, hệ thống trả về kết quả tiếp nhận trước đó thay vì sinh nhiều kết luận giao hàng.

Cần phân biệt:

| Tình huống | Cách xử lý nghiệp vụ |
|---|---|
| Cùng mã bằng chứng, cùng nội dung, gửi lại | Không tạo bản nghiệp vụ mới; giữ thời điểm nhận thành công đầu tiên |
| Cùng mã bằng chứng nhưng nội dung khác | Không ghi đè; báo xung đột và yêu cầu quy trình sửa hoặc thay thế |
| Khác mã, cùng nội dung, cùng lần giao và phạm vi | Đánh dấu nghi trùng, đối chiếu trước khi chấp nhận; không tăng số kiện giao |
| Cùng tệp nhưng khai cho lần giao hoặc người nhận khác | Không tự chấp nhận chỉ vì tệp đã từng hợp lệ; kiểm tra phạm vi và dấu hiệu tái sử dụng sai |
| Một tệp hợp lệ chứng minh nhiều kiện trong cùng lần giao | Lưu liên kết nhiều kiện rõ ràng; không coi mặc định là hành vi trùng sai |

Dấu vân tay nội dung tệp có thể hỗ trợ phát hiện trùng, nhưng không thay thế việc kiểm tra ngữ cảnh giao nhận. Nhật ký gửi lại có thể có thời gian riêng; không được làm mới hạn tải bằng cách coi lần gửi lại là bản đầu tiên.

### Bước 4: Kiểm tra nội dung, thời gian và các mâu thuẫn

Các căn cứ thường cần đối chiếu gồm nhật ký quét xuất xe, quét giao, phân công tài xế, tập kiện được người nhận xác nhận, chứng từ thu và trạng thái hoàn nếu có. Quét “giao” chỉ là một bản ghi vận hành, không tự có giá trị thay mọi loại bằng chứng bắt buộc.

Các câu hỏi kiểm tra trọng yếu:

- Bằng chứng có thể hiện đúng kiện và đúng kết quả được khai báo không?
- Có đủ thành phần theo phương thức đã thỏa thuận, chẳng hạn xác nhận người nhận hoặc mã xác nhận hợp lệ không?
- Thời gian khai báo có nằm trong hành trình có thể giải thích được không?
- Có bản ghi đáng tin cậy khác mâu thuẫn, ví dụ kiện đã được nhập kho hoàn không?
- Người nhận xác nhận hai kiện hay toàn bộ vận đơn?
- Nếu có COD, bằng chứng hỗ trợ nhận hàng, thu tiền hay cả hai theo mẫu đã quy định?

Không giải quyết mâu thuẫn bằng quy tắc “bản đến sau thắng”. Có thể phân loại chờ kiểm tra, yêu cầu bổ sung hoặc chuyển bộ phận xử lý tranh chấp mà chưa áp dụng kết luận mới.

### Bước 5: Áp dụng kết luận có giới hạn

Khi đủ điều kiện, cập nhật mức hoàn thiện bằng chứng và kết luận giao trong đúng tập kiện, lần giao. Nếu điều chỉnh thời gian nghiệp vụ, ghi rõ giá trị trước, giá trị sau, căn cứ, người hoặc quy tắc phê duyệt, thời điểm áp dụng và báo cáo chịu ảnh hưởng.

Không mở lại toàn bộ hành trình của vận đơn chỉ vì một tệp đến muộn. Không tự sửa số tiền thu, tự xóa chênh lệch COD hoặc tự đảo một sự kiện hoàn đã được xác nhận. Các thay đổi đó cần quy trình điều chỉnh tương ứng.

### Bước 6: Đóng vòng xử lý

Thiết bị phải biết bản nào đã được nhận, bản nào còn phải gửi lại và bản nào bị từ chối vì lý do nghiệp vụ. Vận hành phải thấy hồ sơ còn thiếu, hồ sơ xung đột và người chịu trách nhiệm xử lý. Khách hàng chỉ nhận nội dung kết luận phù hợp, không nhận nhiều thông báo “đã giao” do mỗi lần thử tải lại.

## 6. Sản phẩm mẫu: giao một phần, bằng chứng lên muộn

### 6.1. Dữ kiện

Ngày 14/08/2026, đơn `DH-4801`, vận đơn `VD-4801` có ba kiện thuộc lần giao `LG-01`:

| Kiện | COD phân bổ trong tình huống | Kết quả thực tế được xác minh |
|---|---:|---|
| `K01` | 120.000 đồng | Người nhận nhận hàng |
| `K02` | 180.000 đồng | Người nhận nhận hàng |
| `K03` | 200.000 đồng | Người nhận từ chối, kiện còn do tài xế quản lý |
| **Tổng** | **500.000 đồng** | **Giao hai trong ba kiện** |

Chính sách giả định của tình huống cho phép giao và thu COD theo từng kiện với số tiền đã phân bổ. Trường hợp dịch vụ thực tế không cho giao một phần hoặc không cho phân bổ COD như trên thì phải dùng quy tắc dịch vụ đó, không suy ra từ ví dụ.

Hồ sơ giao hàng chỉ được xác nhận khi có xác nhận người nhận hợp lệ theo phương thức của dịch vụ. Tài xế lưu xác nhận cho `K01`, `K02` khi mất mạng; bằng chứng chỉ chứa dữ liệu cần thiết, không chụp thêm giấy tờ tùy thân hoặc người xung quanh.

### 6.2. Nhật ký xảy ra và nhật ký tiếp nhận

Tất cả mốc dưới đây cùng múi giờ `+07:00`.

| Diễn biến | Thời gian xảy ra hoặc tạo chứng cứ | Thời gian hệ thống nhận | Diễn giải đúng |
|---|---|---|---|
| Bàn giao `K01`, `K02`; `K03` bị từ chối | 09:58 | 10:02 đối với bản ghi sự kiện | Có khai báo giao một phần; chờ bằng chứng đủ điều kiện |
| Lưu xác nhận người nhận cho `K01`, `K02` | 09:59 | 10:42 đối với bằng chứng | Tạo chứng cứ một phút sau bàn giao, tải lên muộn hơn |
| Tài xế khai báo đã thu 300.000 đồng | 10:00 | 10:03 đối với sự kiện thu | Tách riêng khoản thu, chưa đồng nghĩa đã nộp quỹ |
| Kiểm tra bằng chứng và chấp nhận | Không phải một lần bàn giao mới | 10:46 là lúc ghi kết quả kiểm tra | Xác nhận phạm vi hai kiện; không ghi thời gian giao là 10:46 |
| Thiết bị gửi lại cùng bằng chứng | Không có sự kiện giao mới | 10:47 là lúc nhận yêu cầu lặp | Trả kết quả bản cũ, giữ `received_at` của bằng chứng là 10:42 |
| Đối soát nộp COD | 17:00 | 17:01 | Thực nộp 290.000 đồng, thiếu 10.000 đồng so với khoản thu đã khai |

### 6.3. Kết luận tại từng thời điểm

**Lúc 10:10:** hệ thống đã nhận sự kiện và khoản thu khai báo, nhưng chưa có bằng chứng được yêu cầu. Có thể hiển thị “Đã khai báo giao 2/3 kiện, chờ xác minh bằng chứng”. Không được hiển thị cả ba kiện đã giao hoặc tiền đã đối soát khớp.

**Lúc 10:42:** hệ thống đã nhận tệp. Kết quả vẫn là chờ kiểm tra, không tự chuyển thẳng sang hoàn thành chỉ vì tải lên thành công.

**Lúc 10:46:** kết quả kiểm tra chấp nhận bằng chứng, xác nhận `K01`, `K02` được bàn giao lúc 09:58 theo căn cứ đã đối chiếu. `K03` vẫn là từ chối giao và cần bước xử lý tiếp theo. Vận đơn chưa phải giao đủ ba kiện. `captured_at` của bằng chứng giữ 09:59; `received_at` giữ 10:42; `verified_at` giữ 10:46.

**Sau đối soát:** COD cần thu cho phần đã giao là `120.000 + 180.000 = 300.000 đồng`. Khoản đã khai thu là 300.000 đồng, thực nộp là 290.000 đồng, chênh lệch thực nộp trừ đã thu là `-10.000 đồng`. Bằng chứng hợp lệ không làm mất khoản thiếu này. Khoản 200.000 đồng gắn với `K03` chưa phải khoản thu cho lần bàn giao thành công trong tình huống.

Hai kết luận có thể đồng thời đúng: “đủ bằng chứng cho hai kiện đã giao” và “đối soát COD còn thiếu 10.000 đồng”.

### 6.4. Phiếu kết luận đầu ra và quyết định thiết kế

Đầu ra dưới đây là mẫu bàn giao cho vận hành và đội kiểm thử sau khi đã nhận bảng kê COD. Riêng để hoàn chỉnh mẫu, giả định kết luận giao được áp dụng ngay lúc kiểm tra đạt 10:46; trong hệ thống thật phải ghi `applied_at` thực tế, không tự suy từ `verified_at`.

| Hạng mục trong phiếu | Giá trị kết luận |
|---|---|
| Phạm vi hồ sơ | `DH-4801` / `VD-4801` / `LG-01`; bằng chứng xác nhận chỉ gắn `K01`, `K02` |
| Kết quả hàng hóa | `K01`, `K02`: xác nhận đã giao; `K03`: từ chối, chưa giao thành công, vẫn do tài xế quản lý |
| Thời gian được lưu | Ngày 14/08/2026, múi giờ `+07:00`: bàn giao 09:58; tạo xác nhận 09:59; nhận sự kiện 10:02; nhận bằng chứng 10:42; kiểm tra và áp dụng kết luận giao 10:46 |
| Kết quả hồ sơ | Bằng chứng đủ điều kiện cho hai kiện, không xác nhận nhận `K03`; yêu cầu lặp 10:47 tham chiếu bản đã nhận 10:42 |
| Chỉ tiêu giao và hồ sơ | Theo cam kết ở mục 7: hai kiện đã giao đạt hạn 10:15; độ trễ bằng chứng 44 phút, vượt hạn 30 phút là 14 phút |
| Đối soát COD | Phải thu phần giao 300.000 đồng; khai thu 300.000 đồng; bảng kê thực nộp 290.000 đồng; thiếu 10.000 đồng, chuyển bộ phận đối soát làm rõ |
| Việc còn mở | Điều phối xử lý tiếp `K03` theo chính sách từ chối; đối soát theo dõi khoản thiếu; không tự tạo khoản bù hay đánh dấu giao đủ |
| Lịch sử và quyền xem | Giữ bản khai ban đầu, kết quả duyệt và thời điểm áp dụng; chỉ nhóm có thẩm quyền xem nội dung bằng chứng, không gắn tệp công khai vào phiếu |

Ba quyết định thiết kế làm mẫu này kiểm thử được:

1. **Khóa phạm vi theo lần giao và kiện:** cùng một vận đơn nhưng `K03` không nằm trong xác nhận nhận hàng. Cách này ngăn một tệp hợp lệ hoàn tất nhầm cả đơn hoặc phủ lên lần giao tiếp theo.
2. **Tách thời gian và ba chiều kết luận:** công nhận bàn giao 09:58 sau khi có căn cứ, nhưng vẫn nhìn thấy hồ sơ đến 10:42 và tiền nộp thiếu. Nhờ vậy bộ phận vận hành không đánh đồng đạt hạn giao với đạt hạn hồ sơ hoặc khớp tiền.
3. **Gửi lại không tạo kết quả mới, điều chỉnh có phiên bản:** yêu cầu 10:47 chỉ trả kết quả cũ; báo cáo chốt trước 10:46 vẫn giữ thông tin biết tại thời điểm chốt. Cách này tránh thông báo giao trùng, tăng sai số kiện và sửa ngầm báo cáo.

**Nhánh ngoại lệ của mẫu:** nếu bản tải muộn lại khai nhận cả `K03` trong khi sự kiện gốc ghi từ chối, không mở rộng phiếu thành giao 3/3. Giữ kết luận hai kiện đã được xác minh, đánh dấu phần mâu thuẫn của `K03` chờ kiểm tra mã kiện, nhật ký bàn giao và thẩm quyền điều chỉnh; không tự sửa tồn hoặc COD để làm khớp tệp mới.

## 7. Tính đúng hạn giao và đúng hạn bổ sung bằng chứng riêng biệt

Giả sử riêng tình huống trên có hai cam kết nội bộ dùng cho học tập:

- Bàn giao hai kiện được nhận trước hoặc bằng 10:15 cùng ngày.
- Bằng chứng phải được hệ thống nhận đủ trong vòng 30 phút từ thời điểm bàn giao đã được xác minh. Mốc đúng 30 phút được tính là đạt.

Khi thời gian sự kiện đủ tin cậy:

```text
Độ trễ đồng bộ sự kiện = received_at của sự kiện - occurred_at
Độ trễ bằng chứng     = received_at của bằng chứng - occurred_at
Thời gian chờ kiểm tra = verified_at - received_at của bằng chứng
```

Áp dụng ví dụ:

- Đồng bộ sự kiện: `10:02 - 09:58 = 4 phút`.
- Bằng chứng tới hệ thống: `10:42 - 09:58 = 44 phút`, vượt hạn bằng chứng 14 phút.
- Chờ kiểm tra: `10:46 - 10:42 = 4 phút`.
- Bàn giao: 09:58 trước 10:15, đạt hạn giao cho hai kiện đã được xác minh.

Đây là **giao đúng hạn nhưng bổ sung bằng chứng trễ hạn**, không phải một kết quả “trễ” chung cho mọi mục tiêu. `K03` không được gộp vào số kiện giao đúng hạn chỉ vì cùng vận đơn.

Hợp đồng có thể tính hạn bằng chứng theo một mốc khác, chẳng hạn từ kết thúc lần giao. Khi đó phải đổi công thức và tên chỉ tiêu tương ứng, không dùng công thức trên một cách máy móc. Mất kết nối là lý do cần lưu và phân loại, không tự là ngoại lệ miễn trừ cam kết. Nếu có ngoại lệ thì phải có điều kiện, căn cứ và thẩm quyền chấp nhận.

Khi chưa xác minh được giờ bàn giao, hệ thống chưa đủ cơ sở để kết luận chắc chắn đúng hạn. Có thể ghi “chờ xác minh thời gian”, hiển thị thời gian khai báo và thời gian hệ thống nhận, nhưng không thay thời gian bàn giao bằng giờ tải lên chỉ để có số liệu. Nếu chỉ xác minh được khoảng 09:50–10:20, mà hạn là 10:15, khoảng đó chưa cho phép kết luận đạt hạn.

## 8. Xử lý đến sai thứ tự và các ngoại lệ quan trọng

### 8.1. Bằng chứng đến trước sự kiện gốc

Một tệp có thể được tải thành công trước khi bản ghi lần giao được đồng bộ. Giữ bản nhận với mã liên kết, nguồn gửi và thời gian tiếp nhận; đánh dấu chờ ghép. Chỉ khi xác định đúng sự kiện, đúng tập kiện và kiểm tra đạt mới áp dụng kết luận. Sau thời hạn chờ theo chính sách, chuyển ngoại lệ cho người xử lý thay vì tự dựng một lần giao thành công từ tên tệp.

### 8.2. Bằng chứng của lần giao cũ đến sau lần giao mới

Giả sử `K03` thất bại tại `LG-01`, rồi giao thành công ở `LG-02` vào ngày sau. Bản xác nhận thất bại của `LG-01` tải muộn phải hoàn thiện lịch sử `LG-01`, không kéo trạng thái hiện tại của `K03` từ đã giao về thất bại.

Muốn tổng hợp trạng thái hiện tại, phải xét quan hệ và kết quả hợp lệ của các sự kiện, không chỉ sắp theo thời gian máy chủ nhận. Đồng thời không được tin mù quáng thứ tự theo đồng hồ thiết bị, vì giờ thiết bị cũng có thể sai.

### 8.3. Có sự kiện hoàn hoặc bàn giao trách nhiệm mâu thuẫn

Nếu bằng chứng mới khai đã giao `K03` nhưng nhật ký nhập kho hoàn đã xác nhận chính kiện đó trong khoảng thời gian liên quan, cần kiểm tra định danh kiện, thời gian và lịch sử bàn giao. Không tự đảo sự kiện nhập kho hoặc tạo thêm hàng tồn để làm khớp. Trong thời gian xử lý, giữ cờ mâu thuẫn và chỉ rõ bộ phận đang chịu trách nhiệm làm rõ.

### 8.4. Mất kết nối, tải một phần và gửi lại nhiều lần

Tệp chưa nhận đủ chưa được tính là bằng chứng đã tiếp nhận. Thiết bị cần giữ bản gốc trong phạm vi chính sách bảo mật cho đến khi có xác nhận tiếp nhận thành công; việc dọn bản lưu trên thiết bị tuân theo chính sách lưu giữ riêng. Lỗi truyền tải có thể thử lại. Lỗi như sai vận đơn hoặc nội dung không hợp lệ cần người xử lý, không thử lại vô hạn với cùng nội dung.

Khi gửi lại sau lỗi phản hồi, có thể máy chủ đã nhận thành công từ lần trước. Cần tra theo mã yêu cầu hoặc mã bằng chứng để trả lại kết quả đã có. Không vì tài xế không nhìn thấy thông báo thành công mà tạo thêm một lần giao.

### 8.5. Bằng chứng được tạo sau khi tài xế rời điểm giao

Phân biệt tệp được **tải muộn** với chứng cứ được **tạo muộn**. Một bản xác nhận bổ sung được người nhận cung cấp sau có thể có giá trị theo chính sách, nhưng phải ghi đúng thời điểm tạo và cách thu thập. Không đổi ngày giờ để làm nó trông như đã có tại điểm giao. Nếu cần xác nhận lại với người nhận, thực hiện qua quy trình được ủy quyền, chỉ thu thập dữ liệu cần thiết.

### 8.6. Đã chốt ca hoặc khóa kỳ đối soát

Có thể cho tiếp nhận bằng chứng sau chốt để không mất hồ sơ, nhưng điều đó không có nghĩa cho tự sửa kỳ đã khóa. Hồ sơ cần được gắn cờ bổ sung sau chốt; nếu làm thay đổi kết luận ảnh hưởng doanh thu, phạt dịch vụ hoặc COD thì chuyển quy trình điều chỉnh và giữ phiên bản trước. Đơn vị vận hành phải biết số liệu nào chỉ hoàn thiện hồ sơ, số liệu nào cần tái đối soát.

## 9. Lịch sử hai chiều thời gian và báo cáo không bị viết lại âm thầm

Một câu hỏi báo cáo có thể đang hỏi hai điều khác nhau:

- **Theo thời gian xảy ra:** những kiện nào được xác minh là đã giao trong ca sáng?
- **Theo thông tin đã biết tại thời điểm chốt:** lúc 10:15 hệ thống đã có đủ căn cứ để xác nhận những kiện nào?

Với tình huống ở trên, báo cáo chạy sau 10:46 có thể tính hai kiện vào nhóm bàn giao 09:58. Nhưng không thể tuyên bố rằng lúc 10:15 hệ thống đã có bằng chứng được duyệt. Bản báo cáo hoặc kết xuất đã chốt lúc 10:15 cần giữ nguyên ý nghĩa “theo thông tin biết khi đó”.

Do đó, hồ sơ điều chỉnh nên giữ:

- Sự kiện gốc và thời gian khai báo ban đầu.
- Những bằng chứng đã nhận, thời điểm nhận và kết quả kiểm tra tương ứng.
- Phiên bản kết luận trước và sau khi bổ sung.
- Mốc kết luận bắt đầu có hiệu lực trong hệ thống.
- Căn cứ và phạm vi báo cáo phải tính lại hoặc công bố điều chỉnh.

Không cần lưu nhiều bản sao dữ liệu cá nhân để có lịch sử. Có thể giữ mã tham chiếu, phiên bản kết luận và dấu vết truy cập trong khi nội dung bằng chứng tuân theo thời hạn lưu giữ được duyệt. Khi bằng chứng hết hạn lưu hoặc phải hạn chế xử lý, lịch sử phải thể hiện tình trạng đó, không hiển thị một liên kết như thể nội dung vẫn còn xem được.

Đối với thông báo và tích hợp, tách sự kiện “nhận thêm bằng chứng”, “xác nhận kết quả giao” và “điều chỉnh kết quả”. Gửi lại cùng tệp không phát lại thông báo giao thành công hoặc hạch toán thu tiền. Nếu phải đính chính một kết quả đã công bố, thông điệp mới cần chỉ rõ là điều chỉnh, không giả vờ thông tin đã có từ trước.

## 10. Dữ liệu tối thiểu và quyền xử lý

Một bản ghi bổ sung có thể cần các nhóm thông tin sau, tùy phương thức bằng chứng:

| Nhóm | Dữ liệu nghiệp vụ điển hình |
|---|---|
| Định danh | Mã bằng chứng, mã yêu cầu gửi, vận đơn, lần giao, tập kiện, sự kiện liên quan |
| Nguồn và chủ thể | Người thực hiện giao, người tải lên, nguồn tạo, phân công liên quan |
| Thời gian | Thời gian sự kiện khai báo, thời gian tạo chứng cứ, thời gian máy chủ nhận, kiểm tra và áp dụng; múi giờ và mức tin cậy |
| Nội dung chứng minh | Loại xác nhận, phạm vi kiện được xác nhận, tham chiếu tệp hoặc chứng từ trong kho được bảo vệ |
| Kết quả kiểm tra | Đủ điều kiện hay không, lý do, xung đột, người hoặc quy tắc xét duyệt |
| Liên kết thay đổi | Bản được bổ sung hoặc thay thế, giá trị trước và sau nếu có điều chỉnh |
| Kiểm soát truy cập | Nhóm được xem, thời hạn lưu, phạm vi chia sẻ và nhật ký truy cập cần thiết |

Không bắt người tải ảnh nhập lại mọi thông tin đã có trong lần giao. Dùng mã liên kết để tránh sai lệch, đồng thời cho người thao tác nhìn được kiện nào đang được bổ sung bằng chứng.

Phân quyền nên phản ánh trách nhiệm vận hành:

- Tài xế gửi và theo dõi hồ sơ thuộc phạm vi được giao, không tự duyệt xung đột của chính mình khi chính sách yêu cầu kiểm tra độc lập.
- Điều phối xử lý thiếu liên kết hoặc nhắc bổ sung, không tự đổi thời điểm bàn giao để cải thiện chỉ tiêu.
- Bộ phận được giao thẩm quyền xác minh chấp nhận hoặc từ chối, ghi đủ lý do điều chỉnh.
- Đối soát tiền xem phần dữ liệu cần cho COD, không mặc nhiên được tải mọi ảnh và thông tin người nhận.
- Khách hàng chỉ xem phần bằng chứng phù hợp với quyền và mục đích đã được cho phép.

Chỉ thu thập bằng chứng được ủy quyền, đúng mục đích. Hạn chế người ngoài khung hình, địa chỉ không cần thiết, khuôn mặt hoặc giấy tờ nhận dạng không bắt buộc. Nếu cần bản đã che thông tin để chia sẻ, tạo bản dẫn xuất có liên kết nguồn và quy trình kiểm soát; không âm thầm thay nội dung gốc rồi dùng như bằng chứng nguyên bản. Không yêu cầu người giao tái tạo cảnh giao hoặc tạo xác nhận giả để lấp hồ sơ còn thiếu.

## 11. Quy tắc nghiệp vụ cần được chốt trước khi phát triển

| Mã | Quy tắc cần thể hiện rõ | Kết quả mong đợi |
|---|---|---|
| BR-01 | Bổ sung luôn gắn đúng lần giao và tập kiện | Không hoàn tất nhầm cả vận đơn |
| BR-02 | Thời gian xảy ra, tạo chứng cứ, tiếp nhận và kiểm tra là các mốc riêng | Có thể giải thích giao đúng hạn nhưng hồ sơ lên muộn |
| BR-03 | Chỉ bằng chứng đủ điều kiện mới hỗ trợ chuyển trạng thái theo chính sách dịch vụ | Tải thành công không đồng nghĩa giao thành công |
| BR-04 | Bản gửi lại không sinh kết quả nghiệp vụ hoặc khoản thu mới | Không tăng số kiện, số lần giao hay COD do quét và gửi trùng |
| BR-05 | Nội dung cùng mã bị thay đổi phải qua quy trình sửa hoặc thay thế | Không ghi đè bằng chứng đã nhận |
| BR-06 | Giờ thiết bị chưa xác minh không dùng để tự kết luận đạt hạn | Không làm đẹp chỉ tiêu bằng giờ khai báo thiếu căn cứ |
| BR-07 | Bản đến sau không tự thắng bản đã có | Lịch sử xử lý chịu được cập nhật sai thứ tự |
| BR-08 | Bổ sung sau khóa kỳ giữ dấu vết và đi theo quy trình điều chỉnh nếu cần | Báo cáo đã chốt không bị sửa âm thầm |
| BR-09 | Giao hàng, hoàn thiện hồ sơ và đối soát COD là các chiều riêng | Hồ sơ đủ không xóa lệch tiền |
| BR-10 | Mọi xử lý tuân theo quyền, mục đích thu thập và thời hạn lưu | Bằng chứng không trở thành nguồn lộ thông tin người nhận |

Ngoài quy tắc chung, cần quyết định rõ thời hạn nào cho phép tự xử lý, thời hạn nào chuyển ngoại lệ, thế nào là bằng chứng đủ theo từng phương thức và ai được chấp nhận ngoại lệ. Không dùng một mốc “quá hạn” duy nhất cho cả thời gian tải, thời gian kiểm tra, hạn giao và kỳ đối soát.

## 12. Tiêu chí nghiệm thu bằng tình huống cụ thể

### 12.1. Tải muộn hợp lệ cho giao một phần

**Cho trước:** `LG-01` khai báo nhận `K01`, `K02`, từ chối `K03`; bằng chứng bắt buộc chưa có. Thời gian bàn giao khai báo 09:58.

**Khi:** bằng chứng tạo 09:59 được nhận đủ lúc 10:42, kiểm tra đạt lúc 10:46 và xác minh được giờ bàn giao.

**Thì:** chỉ `K01`, `K02` được xác nhận giao theo chính sách; `K03` không thành công; lưu riêng các mốc 09:58, 09:59, 10:42, 10:46; kết quả đạt hạn giao và trễ hạn bằng chứng được tính riêng theo dữ kiện ở mục 7.

### 12.2. Gửi lại vì mất phản hồi

**Cho trước:** máy chủ đã nhận và duyệt bằng chứng, thiết bị chưa nhận được phản hồi.

**Khi:** thiết bị gửi lại cùng mã và cùng nội dung.

**Thì:** trả lại kết quả đã có; không thêm bản giao, không tăng hai kiện thành bốn, không phát thông báo giao lại và không thay thời gian nhận đầu tiên bằng thời gian gửi lại.

### 12.3. Giờ thiết bị bất thường

**Cho trước:** hệ thống nhận bằng chứng lúc 10:42 nhưng thiết bị khai bàn giao lúc 11:20 cùng ngày, không có căn cứ giải thích lệch giờ.

**Khi:** tiếp nhận và kiểm tra.

**Thì:** ghi nhận bất thường, giữ dữ liệu gốc; chuyển chờ xác minh thời gian; không tự xác nhận đạt hạn hoặc tự sửa 11:20 thành 10:42. Kết quả kiểm tra nội dung bằng chứng và kết luận độ tin cậy của thời gian được thể hiện riêng nếu quy trình cho phép.

### 12.4. Tệp đến trước sự kiện

**Cho trước:** mã lần giao trong bản tải chưa có trên hệ thống do sự kiện đồng bộ chậm.

**Khi:** máy chủ nhận đủ tệp rồi mới nhận được sự kiện gốc.

**Thì:** ban đầu lưu chờ liên kết, chưa chuyển giao thành công; sau khi ghép đúng mới kiểm tra phạm vi và áp dụng; giữ thời điểm tiếp nhận tệp ban đầu, không gán giờ ghép thành giờ tải.

### 12.5. Xung đột lần giao cũ và mới

**Cho trước:** `K03` đã giao hợp lệ ở `LG-02`; kết quả thất bại của `LG-01` chưa hoàn thiện bằng chứng.

**Khi:** bằng chứng thất bại của `LG-01` đến muộn.

**Thì:** hoàn thiện hồ sơ của `LG-01`; trạng thái hiện tại của `K03` vẫn phản ánh kết quả hợp lệ ở `LG-02`. Nếu bằng chứng lại khai giao thành công mâu thuẫn với lịch sử, chuyển kiểm tra thay vì tự ghi đè.

### 12.6. Bằng chứng đủ nhưng COD lệch

**Cho trước:** hai kiện có COD phải thu 300.000 đồng; khoản thu khai báo 300.000 đồng; nộp 290.000 đồng.

**Khi:** bằng chứng giao đủ điều kiện.

**Thì:** hồ sơ giao hai kiện được xác nhận, đối soát vẫn lệch thiếu 10.000 đồng; không tạo khoản bù hoặc sửa số tiền thu để làm khớp.

### 12.7. Bổ sung sau chốt

**Cho trước:** báo cáo đã chốt theo thông tin biết lúc 10:15, bằng chứng chỉ được duyệt lúc 10:46.

**Khi:** tạo báo cáo cập nhật và xem lại bản đã chốt.

**Thì:** báo cáo cập nhật thể hiện kết luận mới và phạm vi ảnh hưởng; bản chốt vẫn phản ánh thông tin biết tại 10:15 hoặc có phiên bản điều chỉnh được đánh dấu rõ. Không làm người xem hiểu rằng bằng chứng đã được duyệt từ trước giờ chốt.

### 12.8. Sai phạm vi và dữ liệu không được phép

**Cho trước:** người gửi đính kèm bằng chứng cho vận đơn ngoài phạm vi được giao, hoặc tệp chứa thông tin không được phép thu thập.

**Khi:** xử lý yêu cầu.

**Thì:** không công nhận bằng chứng cho lần giao; giới hạn truy cập theo quy trình, ghi lý do và chuyển xử lý thích hợp. Không phát tán tệp qua thông báo hoặc dùng nó để hoàn tất hồ sơ chỉ vì nhìn thấy đủ mã kiện.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Lấy giờ ảnh lên làm giờ giao: `occurred_at = 10:42` | Gộp thời gian nhận tệp với sự kiện, làm hai kiện bàn giao 09:58 bị tính trễ sai | Giữ 09:58 có căn cứ và 10:42 là mốc riêng; tính hạn giao và hạn hồ sơ riêng như mục 7 |
| Tệp đã tải xong thì tự chuyển cả vận đơn sang đã giao | Không kiểm tra nội dung và phạm vi; một xác nhận hai kiện che mất kiện từ chối | Sai: đủ tệp → giao 3/3. Đúng: nhận đủ → kiểm tra → chỉ xác nhận `K01`, `K02` |
| Gửi lại cùng bằng chứng tạo thêm sự kiện giao và tiền thu | Không nhận diện yêu cầu lặp; tăng số kiện, gửi nhiều thông báo và lệch COD | Trả kết quả bản đã nhận theo mã và nội dung, giữ giờ nhận thành công đầu tiên; nhật ký lần thử tách riêng |
| Bằng chứng thất bại của lần giao cũ đến sau thì kéo kiện về thất bại | Dùng thứ tự nhận bản tin thay thứ tự nghiệp vụ hợp lệ | Gắn bản vào đúng lần giao cũ; bảo toàn kết quả lần giao mới hợp lệ, đưa mâu thuẫn sang kiểm tra |
| Sửa giờ thiết bị bất thường thành một giờ thuận lợi rồi xóa bản gốc | Muốn có số liệu ngay nhưng mất căn cứ trách nhiệm và làm đẹp chỉ tiêu | Giữ giờ khai báo, ghi cờ lệch giờ và nguồn xác minh; nếu chỉ có khoảng cắt qua hạn thì để chờ xác minh |
| Đủ bằng chứng nên tự đánh COD khớp dù nộp thiếu | Gộp kết quả hàng hóa với đối soát tiền, bỏ lọt khoản thiếu | Giữ trạng thái giao và COD độc lập; 300.000 đồng đã thu so với 290.000 đồng thực nộp vẫn thiếu 10.000 đồng |
| Thay tệp sau chốt hoặc chia sẻ ảnh gốc để tiện xử lý | Bỏ qua lịch sử và quyền xem, khiến báo cáo cũ sai nghĩa hoặc lộ thông tin | Lưu bản bổ sung có liên kết và người duyệt, giữ phiên bản báo cáo; chỉ chia sẻ tham chiếu hoặc bản che dữ liệu đúng quyền |

## Bài thực hành

Các bài dưới đây độc lập, dùng hàng hóa thông thường và bằng chứng được phép thu thập. Trong mỗi bài, mọi mốc giờ cùng ngày đã nêu và múi giờ `+07:00`, trừ khi ghi rõ ngày khác; đủ bằng chứng hợp lệ mới công nhận kết quả giao. Mốc đúng 30 phút được tính là đạt hạn bằng chứng.

1. **Phân tách mốc thời gian và tính độ trễ.** Ngày 15/08/2026, kiện `K10` có hạn giao 16:00. Lần giao `LG-10` khai báo bàn giao 15:45, tạo xác nhận người nhận 15:46. Máy chủ nhận sự kiện 15:48, nhận đủ bằng chứng 16:25, kiểm tra đạt 16:30 và xác minh đúng thời điểm bàn giao 15:45. Hạn bằng chứng là không quá 30 phút từ bàn giao đến khi nhận đủ. Thiết bị gửi lại cùng mã, cùng nội dung 16:32. Lập phiếu trả lời năm ý: (a) tách các mốc giao, tạo, nhận sự kiện, nhận bằng chứng và kiểm tra; (b) kết luận hai loại hạn; (c) tính ba độ trễ; (d) nêu tác động của yêu cầu lặp; (e) xét một nhánh thay thế độc lập: nếu chỉ xác minh được bàn giao trong khoảng 15:40–16:10 thì thay đổi kết luận nào?

2. **Biên 30 phút, tải một phần và gửi lại.** Ngày 16/08/2026, kiện `K20` thuộc `LG-20` được bàn giao 14:00, hạn giao 14:15. Sự kiện được nhận 14:04. Bằng chứng `BC-20` bắt đầu tải 14:28, mới nhận một phần lúc 14:29, nhận đủ và ghi bền vững 14:30. Thiết bị mất phản hồi nên gửi lại cùng mã, cùng nội dung 14:31. Kiểm tra đạt và áp dụng 14:40, xác minh được mốc 14:00. Hạn bằng chứng không quá 30 phút từ bàn giao, không có miễn trừ mất mạng. Viết bảng kết quả tại 14:29, 14:30 và 14:40; tính độ trễ bằng chứng, thời gian chờ kiểm tra và kết luận đúng hạn. Nêu phản hồi cho lần gửi lại 14:31, bao gồm mốc tiếp nhận phải giữ.

3. **Bằng chứng cũ đến sau kết quả mới.** Kiện `K30` giao thất bại ở `LG-30A` lúc 09:00 ngày 18/08/2026; sự kiện thất bại được nhận 09:02 cùng ngày nhưng thiếu bằng chứng. Ngày 19/08/2026, `LG-30B` giao thành công kiện đó lúc 10:00; sự kiện nhận 10:03, bằng chứng nhận 10:05, kiểm tra đạt 10:08, áp dụng 10:09. Bằng chứng thất bại của `LG-30A` đến lúc 11:20 ngày 19/08 và kiểm tra đạt 11:25. Sau đó 11:30 có yêu cầu dùng lại chính mã bằng chứng cũ nhưng thay nội dung thành giao thành công. Không có COD. Xuất bảng lịch sử hai lần giao và trạng thái hiện tại sau 11:25; viết quy tắc xử lý yêu cầu 11:30 và liệt kê ít nhất ba dữ liệu truy vết cần giữ.

4. **Thiết kế kết luận sau khóa kỳ với giao một phần và lệch COD.** Ngày 20/08/2026, đơn `DH-41`, vận đơn `VD-41`, lần giao `LG-41` có `K41` COD 80.000 đồng được nhận và `K42` COD 120.000 đồng bị từ chối, vẫn do tài xế quản lý. Dịch vụ cho phép giao và thu từng kiện. Bàn giao 17:50, tạo xác nhận hợp lệ chỉ cho `K41` lúc 17:51, sự kiện nhận 17:55; bằng chứng nhận đủ 18:25, kiểm tra đạt 18:30, áp dụng 18:31 và xác minh giờ 17:50. Hạn giao 18:00, hạn bằng chứng 30 phút từ bàn giao. Báo cáo đã chốt theo thông tin biết lúc 18:00; kỳ khóa không cho tự ghi đè, điều chỉnh phải được duyệt. Bảng kê sau ca ghi khai thu 80.000 đồng, thực nộp 75.000 đồng. Thiết kế bảng quyết định ít nhất bốn dòng, phủ phạm vi kiện, hai loại hạn, COD và báo cáo đã chốt; viết ba tiêu chí Cho trước–Khi–Thì cho xác nhận muộn, đối soát lệch và xem lại bản chốt. Không giả định có bằng chứng nhận `K42` hoặc quyền mở khóa kỳ.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** (a) Bàn giao 15:45; tạo xác nhận 15:46; nhận sự kiện 15:48; nhận bằng chứng 16:25; kiểm tra 16:30. Các mốc trả lời các câu hỏi khác nhau nên không thay thế nhau. (b) Giao đạt hạn vì 15:45 trước 16:00; bằng chứng trễ vì nhận sau bàn giao 40 phút, vượt hạn 10 phút. (c) Đồng bộ sự kiện 3 phút; độ trễ bằng chứng 40 phút; chờ kiểm tra 5 phút. (d) Yêu cầu 16:32 trả bản cũ, giữ giờ nhận 16:25, không tạo giao hoặc thông báo mới vì cùng mã và nội dung. (e) Với nhánh chỉ xác minh được 15:40–16:10, khoảng cắt qua hạn 16:00 nên chưa đủ cơ sở khẳng định giao đúng hạn. Độ trễ bằng chứng khi đó nằm trong khoảng 15–45 phút, cắt qua ngưỡng 30 phút, nên cũng chưa kết luận được đạt hạn bằng chứng; không chọn một mốc thuận lợi hoặc ghi mức trễ chính xác khi thiếu căn cứ.

2. **Bài 2:**

   | Thời điểm xem | Kết quả cần thể hiện |
   |---|---|
   | 14:29 | Sự kiện đã nhận, tệp còn dở; chưa có `received_at` của bản nhận đủ, kết quả giao chờ bằng chứng |
   | 14:30 | Bằng chứng đã nhận đủ, ghi `received_at = 14:30`; chờ kiểm tra, chưa công nhận giao |
   | 14:40 | Bằng chứng đạt và kết luận được áp dụng: giao `K20` lúc 14:00 đã xác minh, đạt hạn giao 14:15 |

   Độ trễ bằng chứng là 30 phút, đạt đúng biên; thời gian chờ kiểm tra là 10 phút, không cộng vào độ trễ tiếp nhận. Lần 14:31 trả cùng mã và trạng thái bản đã nhận (khi đó đang chờ kiểm tra), giữ `received_at = 14:30`; không tạo hồ sơ giao hay khoản thu mới. Lý do: tải một phần chưa phải tiếp nhận, còn gửi lại bản đã nhận không phải một lần giao khác.

3. **Bài 3:**

   | Lần giao | Lịch sử sau 11:25 ngày 19/08/2026 | Tác động đến hiện tại |
   |---|---|---|
   | `LG-30A` | Giao thất bại 09:00 ngày 18/08; bằng chứng nhận 11:20, kiểm tra đạt 11:25 ngày 19/08 | Hoàn thiện lịch sử thất bại cũ, không lùi trạng thái hiện tại |
   | `LG-30B` | Đã giao 10:00 ngày 19/08; kiểm tra 10:08, áp dụng 10:09 | `K30` hiện vẫn đã giao theo kết quả hợp lệ này |

   Yêu cầu 11:30 là cùng mã nhưng khác nội dung, không phải bản lặp hợp lệ: không ghi đè; lưu xung đột, yêu cầu quy trình sửa hoặc thay thế có thẩm quyền. Cần giữ mã bằng chứng và yêu cầu gửi, lần giao/tập kiện, thời gian xảy ra và nhận/duyệt, nguồn gửi, tham chiếu nội dung gốc và lịch sử quyết định. Những dữ liệu này giải thích được bản nào đến muộn và ai đã quyết định mà không biến giờ nhận thành thứ tự bàn giao.

4. **Bài 4:** Bảng quyết định mẫu:

   | Điều kiện hoặc chiều kết luận | Đầu ra đúng |
   |---|---|
   | Trước 18:30 chưa có bằng chứng đạt | Khai báo nhận `K41`, chờ xác minh; không tuyên bố đã đủ căn cứ tại giờ chốt 18:00 |
   | Bằng chứng đạt 18:30, áp dụng 18:31 | Chỉ xác nhận đã giao `K41` lúc 17:50; `K42` vẫn từ chối, còn do tài xế quản lý; vận đơn giao một phần |
   | Tính hai loại hạn sau xác minh | `K41` giao đúng hạn 18:00; bằng chứng đến sau 35 phút, vượt hạn 5 phút; không tính `K42` là giao đạt |
   | Đối soát bảng kê | Phải thu cho phần giao 80.000 đồng, khai thu 80.000 đồng, nộp 75.000 đồng: thiếu 5.000 đồng; không đưa 120.000 đồng của `K42` vào tiền đã thu |
   | Có kỳ chốt 18:00 | Giữ bản theo thông tin biết lúc chốt; bản cập nhật ghi giờ áp dụng 18:31, liên kết yêu cầu điều chỉnh nếu ảnh hưởng kỳ khóa; không tự mở khóa |

   Ba tiêu chí nghiệm thu:

   - **Cho trước** bản khai `LG-41` nhận `K41` và từ chối `K42`, **khi** xác nhận chỉ `K41` được duyệt 18:30 và áp dụng 18:31, **thì** chỉ `K41` được xác nhận giao lúc 17:50; lưu riêng các mốc tạo 17:51, nhận 18:25, kiểm tra 18:30 và áp dụng 18:31. Vì phạm vi bằng chứng không bao gồm nhận `K42`.
   - **Cho trước** khoản khai thu 80.000 đồng và bảng kê nộp 75.000 đồng, **khi** đối soát, **thì** ghi thiếu 5.000 đồng và đầu mối xử lý, giữ kết quả giao độc lập. Vì bằng chứng nhận hàng không thay thế khoản tiền còn thiếu.
   - **Cho trước** bản báo cáo chốt lúc 18:00, **khi** mở bản chốt sau 18:31, **thì** vẫn thấy thông tin biết tại 18:00; kết luận mới chỉ có trong bản cập nhật hoặc phiên bản điều chỉnh được duyệt, có dấu vết. Vì thời gian bàn giao 17:50 không có nghĩa hệ thống đã biết đủ tại 18:00.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao bằng chứng gắn đúng vận đơn nhưng thiếu lần giao và tập kiện vẫn chưa đủ an toàn để chuyển trạng thái?
2. Khác biệt nghiệp vụ giữa tệp được tải muộn và chứng cứ được tạo muộn là gì?
3. Vì sao dấu thời gian trên ảnh không tự đủ để xác nhận bàn giao đúng hạn?
4. Khi tệp đến trước sự kiện gốc, cần giữ mốc tiếp nhận nào và có được tự dựng một lần giao thành công không?
5. Một bằng chứng hợp lệ có liên kết tới hai kiện trong cùng lần giao có nhất thiết là dữ liệu trùng sai không?
6. Vì sao “báo cáo theo thời gian xảy ra” và “báo cáo theo thông tin biết lúc chốt” có thể khác nhau mà không mâu thuẫn?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Một vận đơn có thể có nhiều lần giao và kết quả khác nhau theo kiện. Thiếu hai liên kết đó có thể dùng xác nhận của lần trước hoặc một kiện để hoàn tất nhầm toàn bộ vận đơn; phải xác định đúng phạm vi trước khi áp dụng.
2. Tải muộn nghĩa là chứng cứ đã có nhưng hệ thống nhận sau; tạo muộn nghĩa là nội dung được ghi nhận sau sự kiện và phải đánh giá giá trị theo phương thức dịch vụ. Không đổi `captured_at` để làm như chứng cứ bổ sung đã tồn tại tại điểm giao.
3. Đồng hồ thiết bị có thể lệch và ảnh có thể không chứng minh hành vi bàn giao. Cần đối chiếu nhật ký quét, phân công, xác nhận người nhận cùng độ tin cậy của thời gian; khi thiếu căn cứ phải để chờ xác minh thay vì tự kết luận đạt hạn.
4. Giữ giờ máy chủ nhận đủ và ghi bền vững tệp, không thay bằng giờ ghép sự kiện sau đó. Lưu chờ liên kết và xử lý quá hạn chờ theo chính sách; không tự dựng giao thành công vì tệp riêng lẻ chưa xác lập được phạm vi và kết quả.
5. Không nhất thiết. Một tệp có thể chứng minh hai kiện nếu phạm vi được khai báo và kiểm tra hợp lệ; chỉ tính mỗi kiện một lần. Phát hiện trùng phải xét nội dung, lần giao và tập kiện, không chỉ thấy cùng tệp là từ chối mọi liên kết.
6. Báo cáo thứ nhất phân loại theo sự kiện đã được xác minh sau này; báo cáo thứ hai giữ những căn cứ hệ thống có tại mốc chốt. Bằng chứng đến sau làm tăng thông tin hiện có, không làm thay đổi việc hệ thống từng chưa biết đủ lúc chốt; cần phiên bản và giờ áp dụng để giải thích khác biệt.

</details>

## Checklist nghiệm thu

- [ ] Bằng chứng có mã, nguồn gửi và liên kết kiểm tra được tới đúng vận đơn, lần giao, tập kiện; trường hợp chỉ biết mã đơn không được tự hoàn tất.
- [ ] Lưu tách các mốc xảy ra, tạo chứng cứ, nhận đủ, kiểm tra và áp dụng với ngày giờ, múi giờ và nguồn thời gian rõ ràng.
- [ ] Thử hồ sơ giao một phần: xác nhận hai kiện không chuyển kiện từ chối hoặc toàn bộ vận đơn sang giao đủ.
- [ ] Thử tải một phần, mất mạng và gửi lại: chỉ bản nhận đủ được tính hạn; cùng mã và nội dung trả kết quả cũ, không sinh giao hoặc thu tiền trùng.
- [ ] Thử cùng mã nhưng thay nội dung: không ghi đè bằng chứng; lưu xung đột và chuyển đúng thẩm quyền sửa hoặc thay thế.
- [ ] Thử tệp đến trước sự kiện và bằng chứng lần cũ đến sau lần mới: giữ giờ tiếp nhận, chờ ghép đúng, không tự lùi trạng thái hiện tại hợp lệ.
- [ ] Thử giờ thiết bị tương lai hoặc khoảng xác minh cắt qua hạn: giữ dữ liệu gốc, gắn cờ và không tự kết luận chắc chắn đạt hạn.
- [ ] Kiểm tra công thức hai loại hạn, bao gồm biên đúng 30 phút; thời gian chờ kiểm tra không bị cộng nhầm vào độ trễ tiếp nhận bằng chứng.
- [ ] Đối chiếu bảng kê COD độc lập: đủ bằng chứng giao không xóa chênh lệch thực nộp, không tự thu khoản của kiện từ chối.
- [ ] Kiểm tra bổ sung sau chốt: bản chốt giữ ý nghĩa thông tin biết khi đó, mọi điều chỉnh có phiên bản, lý do, người duyệt và thời điểm áp dụng.
- [ ] Kiểm tra quyền gửi, duyệt, xem và chia sẻ; chỉ thu dữ liệu được phép, có thời hạn lưu và không dùng chứng cứ giả hoặc tái tạo cảnh giao để lấp thiếu.

## 13. Điểm cần nhớ

Bằng chứng muộn chỉ hữu ích khi vẫn chỉ ra được nó chứng minh **kiện nào, lần giao nào, kết quả nào và thời gian có căn cứ nào**. Giữ cả thời gian xảy ra lẫn thời gian hệ thống tiếp nhận giúp công nhận đúng việc đã làm mà không che đi sự chậm trễ của hồ sơ. Bản gửi lại không phải giao lại; ảnh hợp lệ không phải tiền đã khớp; bổ sung lịch sử không phải quyền xóa lịch sử đã biết.

## Tài liệu tham khảo

- [GS1 – EPCIS và Core Business Vocabulary](https://www.gs1.org/standards/epcis): tra mô hình sự kiện truy xuất hàng hóa, thời gian sự kiện và thời gian ghi nhận trong kho sự kiện. Khi ánh xạ vào bài, không mặc định `recordTime` của EPCIS chính là lúc nhận đủ một tệp POD; cần định nghĩa theo hệ thống nghiệp vụ.
- [IETF – RFC 3339: Date and Time on the Internet, Timestamps](https://www.rfc-editor.org/rfc/rfc3339): tra cách biểu diễn dấu thời gian có ngày và độ lệch múi giờ để đối chiếu giữa thiết bị, trung tâm vận hành và báo cáo.
- [W3C – PROV-DM: The PROV Data Model](https://www.w3.org/TR/prov-dm/): tra khái niệm nguồn gốc dữ liệu, thực thể, hoạt động và chủ thể để mô tả bằng chứng gốc, bản bổ sung và trách nhiệm xác minh.

Các nguồn trên hỗ trợ mô hình hóa và truy vết; không tự quy định hạn tải POD, quyền giao một phần hoặc cách thu COD của doanh nghiệp. Những quy tắc đó phải được xác nhận theo dịch vụ và thẩm quyền vận hành như trong bài.
