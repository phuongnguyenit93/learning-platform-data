# Quét cùng kiện nhiều lần trong một phiên kiểm đếm

> **Trọng tâm bài học:** Phân tích quy tắc để một kiện chỉ đóng góp một đơn vị vào số kiện hợp lệ trong cùng phiên kiểm đếm, dù nhiều người hoặc nhiều máy quét lại. **Nguyên tắc cốt lõi:** Tách định danh kiện, định danh thao tác và xác nhận đang hiệu lực; giữ nhật ký để giải thích kết quả thay vì lấy số dòng quét làm số hàng đã bàn giao.

## Mục tiêu học tập

- Phân biệt kiện hàng, đơn hàng, vận đơn, lần giao và thao tác quét để chọn đúng đơn vị kiểm đếm.
- Thiết lập quy tắc cho quét mới, quét lặp và gửi lại cùng thao tác trong một phiên dùng chung nhiều thiết bị.
- Tính số kiện hợp lệ, số kiện thiếu và số thao tác từ nhật ký có quét trùng hoặc gửi lại do mất kết nối.
- Thiết kế phản hồi và luồng đối soát khi có mã ngoài danh sách, xung đột nhãn, sự kiện đến muộn hoặc xác nhận bị vô hiệu hóa.
- Kiểm chứng bộ đếm, trạng thái bàn giao và báo cáo bằng tiêu chí nghiệm thu có kết quả quan sát được, không suy diễn thành giao hàng hoặc thu COD.

Một nhân viên đưa máy qua nhãn kiện hai lần vì chưa nghe tiếng báo. Một đồng nghiệp quét lại kiện đó ở đầu còn lại của bàn. Máy vừa mất mạng gửi lại các lần quét đã lưu. Cả ba tình huống đều có thể xảy ra trong một ca kiểm đếm bình thường. Nếu lấy số dòng quét làm số kiện, kho sẽ báo đủ hàng trong khi vẫn còn kiện chưa được xác nhận.

Bài học này tập trung vào cách phân tích nghiệp vụ để **một kiện chỉ đóng góp một đơn vị vào số kiện được xác nhận trong cùng phiên kiểm đếm**, dù có nhiều lần quét. Mục tiêu không phải ngăn nhân viên quét lại bằng mọi giá, mà là phản hồi đúng, giữ bằng chứng và không làm sai số bàn giao.

## 1. Xác định đúng thứ đang được đếm

### Kiện không đồng nghĩa với đơn hàng hay vận đơn

Trong phạm vi bài này:

- **Đơn hàng** biểu thị yêu cầu mua, bán hoặc cung ứng của khách. Một đơn có thể được đóng thành nhiều kiện.
- **Kiện hàng** là đơn vị đóng gói vật lý được nhận diện riêng để kiểm đếm và bàn giao.
- **Vận đơn** là hồ sơ vận chuyển. Theo cách tổ chức của doanh nghiệp, một vận đơn có thể gắn với một hoặc nhiều kiện. Không được mặc định quét một mã vận đơn là đã thấy đủ tất cả kiện của vận đơn đó.
- **Lần giao** là một lần thực hiện giao nhận tại điểm đến. Kiểm đếm tại kho không tự chứng minh một lần giao thành công.
- **Lần quét** là một thao tác hoặc sự kiện đọc mã. Một kiện có thể có nhiều lần quét nhưng vẫn chỉ là một kiện.

Nếu màn hình đang đếm kiện mà nhãn chỉ có mã vận đơn chung cho ba kiện, BA phải làm rõ cách nhận diện từng kiện trước. Không thể phân biệt “quét lại kiện thứ nhất” với “quét kiện thứ hai có cùng mã” chỉ từ mã dùng chung. Đây là thiếu khả năng nhận diện, không phải vấn đề có thể giải quyết bằng cách cộng mọi lượt quét.

### Phiên kiểm đếm là ranh giới nghiệp vụ

Một phiên cần có tối thiểu: mã phiên, mục đích kiểm đếm, địa điểm hoặc khu vực, phạm vi hàng cần kiểm, người hoặc nhóm thực hiện, thời điểm mở, trạng thái và quy tắc kết thúc. Ví dụ: phiên nhận bàn giao tại khu nhận hàng của kho B, kiểm 5 kiện theo bảng kê BK-25.

**Quy tắc nền:** với cùng phiên đang có hiệu lực và cùng định danh kiện, chỉ có tối đa một xác nhận đang hiệu lực cho chỉ tiêu “số kiện hợp lệ đã kiểm”. Nhiều máy tham gia một phiên không tạo ra nhiều quyền cộng cho cùng kiện.

Cùng kiện được quét ở một phiên khác không đương nhiên là quét trùng. Chẳng hạn, kiện được kiểm khi kho A xuất hàng và được kiểm lại khi kho B nhận hàng. Đó là hai điểm kiểm soát, hai trách nhiệm khác nhau. Ngược lại, đổi máy hay đổi người giữa chừng không làm kiện trở thành kiện mới trong phiên hiện tại.

## 2. Chốt các chỉ tiêu trước khi chốt quy tắc trùng

Một màn hình chỉ hiện “Đã quét: 5” dễ gây hiểu nhầm. Con số 5 là lượt thao tác, số kiện nhận diện được hay số kiện đủ điều kiện bàn giao? Các chỉ tiêu nên được đặt tên riêng.

| Chỉ tiêu | Ý nghĩa trong một phiên | Ảnh hưởng của quét lặp bình thường |
|---|---|---|
| Tổng lượt quét đã ghi nhận | Các thao tác quét riêng biệt mà hệ thống đã tiếp nhận | Tăng khi có thao tác mới thực sự |
| Số kiện dự kiến | Số định danh kiện trong phạm vi bảng kê hoặc danh sách kiểm đã chốt | Không thay đổi vì quét |
| Số kiện hợp lệ đã kiểm | Số kiện thuộc phạm vi, đủ điều kiện và có xác nhận đang hiệu lực | Không tăng khi kiện đã được tính |
| Số kiện còn thiếu | Các kiện dự kiến chưa có xác nhận đang hiệu lực | Không giảm do quét lại kiện đã tính |
| Số kiện ngoài danh sách | Các định danh kiện nhận diện được nhưng không thuộc phạm vi | Chỉ tăng theo kiện mới, không theo số lần quét lại |
| Số lượt quét lặp | Các thao tác quét mới vào kiện đã được xác nhận trong cùng phiên | Tăng, nhưng không làm tăng số kiện |
| Số thao tác chờ đồng bộ | Các thao tác chưa được hệ thống chung xác nhận kết quả | Không được trình bày như số đã xác nhận chính thức |

Không cộng “số kiện hợp lệ” với “số lượt quét lặp” để suy ra số kiện đã có mặt. Các chỉ tiêu này có đơn vị khác nhau. Cũng không cộng mọi số cảnh báo để suy ra tổng lượt, trừ khi đã quy định chúng là các nhóm loại trừ nhau. Một lượt quét vừa ngoài danh sách vừa có vấn đề về nhãn có thể xuất hiện ở nhiều góc nhìn xử lý.

Có thể diễn đạt chỉ tiêu chính như sau:

> Số kiện hợp lệ đã kiểm = số định danh kiện khác nhau thuộc phạm vi phiên, đã có xác nhận kiểm đếm hợp lệ và xác nhận đó chưa bị vô hiệu hóa.

Công thức này không chứng minh kiện còn nằm trên bàn kiểm. Sau khi quét, kiện bị chuyển nhầm sang làn khác vẫn là một sự cố vận hành cần xử lý. Vì vậy phải thống nhất khu vực tập kết, luồng di chuyển sau quét và trách nhiệm trông giữ, không chỉ thống nhất bộ đếm trên phần mềm.

## 3. Phân biệt bốn hiện tượng dễ bị gọi chung là “trùng”

| Hiện tượng | Ví dụ | Kết quả nghiệp vụ cần có |
|---|---|---|
| Quét lại cùng kiện trong cùng phiên | Nhân viên không nghe tiếng báo nên quét thêm lần nữa | Báo đã ghi nhận; giữ số kiện; lưu thao tác mới là quét lặp |
| Gửi lại cùng một thao tác | Máy gửi lại đúng bản ghi đã gửi do chưa nhận phản hồi | Trả lại kết quả của thao tác cũ; không tạo thêm thao tác nghiệp vụ hoặc tăng số kiện |
| Cùng kiện xuất hiện trong phiên khác | Xuất tại kho A rồi nhận tại kho B | Đánh giá theo mục đích và phạm vi phiên mới; không bỏ qua chỉ vì mã từng xuất hiện trong toàn mạng lưới |
| Hai kiện vật lý khác nhau mang cùng mã | Nhân viên nhìn thấy hai thùng riêng nhưng nhãn giống nhau | Đánh dấu xung đột nhận diện, tách kiểm tra; không suy ra có hai kiện hợp lệ từ hai lượt quét |

Phân biệt thao tác mới với gửi lại bản ghi cũ rất quan trọng khi phân tích năng suất. Nếu máy tự gửi lại ba lần, không nên kết luận nhân viên đã quét thừa ba lần. Nếu nhân viên thực sự quét mới lần thứ hai, đó lại là một thao tác cần lưu để phân tích trải nghiệm máy quét, bố trí bàn hoặc chất lượng nhãn.

Để phân biệt, một thao tác cần có định danh riêng được giữ nguyên khi gửi lại. Một thao tác quét mới có định danh mới. Định danh thao tác không thay thế mã kiện: hai thao tác khác nhau vẫn có thể cùng nói về một kiện.

Một mã đọc lỗi, không ánh xạ được tới kiện nào không nên bị gán thành “kiện trùng”. Một mã vận đơn chung, mã bao hoặc mã vị trí cũng không mặc nhiên là mã kiện. Loại mã phải phù hợp với đối tượng mà phiên đang kiểm.

## 4. Quy tắc xử lý trong phiên kiểm đếm

### 4.1. Kiểm điều kiện trước khi cộng

Đối với mỗi thao tác, cần xác định được: đang ở phiên nào, phiên còn cho phép nhận quét không, mã đọc được nhận diện đối tượng gì, kiện có thuộc phạm vi không và kiện đã có xác nhận đang hiệu lực chưa.

| Điều kiện quan sát | Quyết định | Thay đổi số kiện hợp lệ | Phản hồi cho nhân viên |
|---|---|---:|---|
| Phiên mở, kiện thuộc phạm vi, chưa được tính và không có chặn nghiệp vụ | Ghi nhận xác nhận kiểm đếm | +1 | “Đã nhận kiện K-01. Đã kiểm 1/5.” |
| Phiên mở, kiện thuộc phạm vi, đã có xác nhận hiệu lực | Ghi nhận thao tác quét lặp | 0 | “K-01 đã được ghi nhận trong phiên này. Tổng không đổi.” |
| Nhận lại đúng thao tác đã xử lý | Trả kết quả đã có của thao tác đó | 0 | Hiển thị kết quả nhất quán, không báo thêm một kiện mới |
| Kiện không thuộc danh sách kiểm | Ghi nhận ngoại lệ ngoài danh sách | 0 | “Kiện ngoài bảng kê. Chuyển khu chờ đối soát.” |
| Không nhận diện được mã kiện | Ghi nhận lỗi nhận diện | 0 | Yêu cầu kiểm tra nhãn hoặc tra cứu theo quy trình |
| Phiên đã đóng | Không âm thầm ghi thêm vào kết quả chốt | 0 | Nêu phiên đã đóng và hướng xử lý được phép |
| Có dấu hiệu hai kiện dùng chung mã | Tạm dừng kết luận cho các kiện bị ảnh hưởng | Không tự cộng thêm | Yêu cầu người có trách nhiệm xác minh nhãn và hàng vật lý |

“Đã từng quét” chưa đủ để kết luận trùng. Nếu lần đầu đọc lỗi hoặc bị từ chối vì không đúng loại mã, một lần quét sau hợp lệ vẫn có thể là lần đầu đóng góp vào số kiện. Ngược lại, kiện ngoài danh sách được quét nhiều lần không trở thành kiện trong danh sách.

Không tự bổ sung kiện ngoài bảng kê chỉ để làm bộ đếm đủ số. Nếu vận hành cho phép bổ sung phạm vi, đó phải là một thay đổi có lý do, người chịu trách nhiệm và phiên bản danh sách rõ ràng. Sau thay đổi phải đánh giá lại điều kiện ghi nhận, không chỉ đổi nhãn cảnh báo cũ.

### Luồng quyết định dùng chung cho các thiết bị

Sơ đồ dưới đây áp dụng cho thao tác quét kiểm đếm, không thay cho quy trình phê duyệt điều chỉnh. Kiểm tra cùng mã thao tác trước giúp việc gửi lại không bị nhầm thành một lần quét mới; các điều kiện còn lại quyết định một thao tác mới có được tính kiện hay không.

```mermaid
flowchart TD
    A["Tiếp nhận bản ghi quét"] --> B{"Mã thao tác đã được xử lý?"}
    B -->|Có| C["Trả kết quả lịch sử và hiệu lực hiện tại; không cộng"]
    B -->|Chưa| D{"Phiên còn mở?"}
    D -->|Không| E["Đưa vào đối soát; giữ nguyên số chốt"]
    D -->|Có| F{"Nhận diện được kiện và đúng phạm vi?"}
    F -->|Không| G["Lưu ngoại lệ; không cộng kiện hợp lệ"]
    F -->|Có| H{"Có xung đột nhãn hoặc chặn nghiệp vụ?"}
    H -->|Có| I["Chờ người có trách nhiệm xác minh"]
    H -->|Không| J{"Đã có xác nhận đang hiệu lực?"}
    J -->|Có| K["Lưu quét lặp và liên kết xác nhận; tổng không đổi"]
    J -->|Chưa| L["Ghi một xác nhận hiệu lực; cộng một kiện"]
    K --> M["Phản hồi kết quả chung và lưu dấu vết"]
    L --> M
```

Nếu xác nhận cũ đã bị vô hiệu hóa, gửi lại thao tác cũ chỉ cho biết kết quả lịch sử kèm tình trạng đã điều chỉnh, không khôi phục xác nhận. Muốn kiểm lại phải có thao tác mới hợp lệ theo quy trình. Đây là yêu cầu nghiệp vụ quan sát được, không phải chỉ định công nghệ chống trùng.

### 4.2. Quét lặp không tạo chuyển trạng thái mới

Giả sử quy trình quy định một xác nhận hợp lệ tại khu nhận kho B cho phép kiện chuyển từ “đang chờ nhận tại kho B” sang “đã xác nhận nhận tại kho B”. Quét lại cùng kiện trong cùng phiên không được tạo thêm một lần nhận hàng, một lần bàn giao hoặc một bước chuyển tiếp sang trạng thái khác.

Một thao tác quét kiểm đếm không đồng thời là bằng chứng giao thành công cho khách và không phải chứng từ thu tiền. Nếu một vận đơn gồm ba kiện mà phiên mới xác nhận hai kiện, kết quả cần thể hiện **2/3 kiện đã xác nhận**. Không tự nâng cả vận đơn thành hoàn tất nhận đủ, hoàn tất giao hàng hoặc đã thu đủ COD.

Điều kiện chuyển trạng thái cấp vận đơn phải dựa vào toàn bộ các kiện cần thiết và những điều kiện nghiệp vụ khác của chặng đó. Nếu có giao một phần, bằng chứng giao hàng phải chỉ rõ phần nào đã giao; bảng kê COD phải đối chiếu khoản thực thu theo quy tắc thu đã thống nhất. Quét lại một kiện không bổ sung bằng chứng cho phần thiếu và không làm tăng số tiền phải thu hay số tiền đã thu.

### 4.3. Điều chỉnh sai phải để lại dấu vết

Nếu nhân viên xác nhận nhầm một kiện trong phiên, không xóa dòng cũ để tạo cảm giác chưa từng xảy ra. Quy trình điều chỉnh nên nêu:

1. Ai được yêu cầu và ai được duyệt vô hiệu hóa xác nhận, tùy mức ảnh hưởng tới bàn giao.
2. Lý do, kiện bị ảnh hưởng, bằng chứng kiểm tra và thời điểm điều chỉnh.
3. Ảnh hưởng tới số đã kiểm, số còn thiếu và trạng thái bàn giao liên quan.
4. Cách ghi nhận lại nếu kiện sau đó thực sự được đưa vào kiểm đúng.

Ví dụ K-02 đã được tính, sau đó xác nhận bị vô hiệu hóa vì nhân viên đang kiểm nhầm bảng kê. Số kiện hợp lệ của phiên giảm một. Lượt quét cũ và các lượt lặp trước đó vẫn còn trong nhật ký nhưng không tự động được dùng làm xác nhận thay thế. Khi K-02 được kiểm lại hợp lệ, số kiện tăng một theo xác nhận mới có liên kết với việc điều chỉnh.

Nếu biên bản bàn giao đã chốt, việc điều chỉnh còn có thể ảnh hưởng trách nhiệm giữa hai bên. Không cho phép sửa âm thầm kết quả đã ký chỉ vì màn hình kiểm đếm có chức năng bỏ xác nhận.

## 5. Nhật ký đủ để giải thích được bộ đếm

BA cần xác định dữ liệu chứng minh quyết định, không chỉ yêu cầu lưu một chuỗi mã đã quét.

| Nhóm thông tin | Dữ liệu nên làm rõ | Câu hỏi có thể trả lời |
|---|---|---|
| Ngữ cảnh | Mã phiên, loại phiên, kho/khu vực, bảng kê và phiên bản phạm vi | Lượt quét đang phục vụ cuộc kiểm đếm nào? |
| Đối tượng | Mã đọc được, loại mã, định danh kiện đã nhận diện, vận đơn liên quan nếu cần | Có thực sự đang đếm cùng một kiện không? |
| Thao tác | Mã thao tác, nhân viên, thiết bị | Đây là thao tác mới hay gửi lại thao tác cũ? |
| Thời gian | Thời điểm quét trên thiết bị, thời điểm hệ thống nhận, thời điểm quyết định | Sự kiện đến muộn hay nhân viên thực sự quét muộn? |
| Kết quả | Được tính, quét lặp, ngoài danh sách, lỗi nhận diện, chờ xác minh hoặc bị từ chối | Vì sao bộ đếm tăng hoặc không tăng? |
| Dấu vết quyết định | Xác nhận hiệu lực liên quan, chênh lệch bộ đếm, lý do điều chỉnh, người thực hiện | Có thể tái lập kết quả và truy trách nhiệm không? |

Một xác nhận cần có định danh để các thao tác lặp tham chiếu tới. Nhân viên xem thông báo “đã ghi nhận lúc 09:05 bởi máy M1” sẽ dễ phân biệt quét lại bình thường với một tình huống cần kiểm tra hơn thông báo chung “mã không hợp lệ”. Chỉ hiển thị thông tin nhân sự cần thiết cho công việc và theo quyền của nhóm sử dụng.

Thời điểm trên máy có thể lệch. Do đó phải lưu và phân biệt thời điểm phát sinh với thời điểm tiếp nhận, không dùng đồng hồ thiết bị làm bằng chứng duy nhất để xác định ai chịu trách nhiệm. Nhật ký phục vụ giải thích sự kiện; trách nhiệm bàn giao còn phụ thuộc quy trình xác nhận và chứng từ của chặng.

### Khi nhiều thiết bị cùng làm việc

Hai máy có thể gần như đồng thời quét K-03. Yêu cầu nghiệp vụ cần là: kết quả chung cuối cùng chỉ có một xác nhận hiệu lực cho K-03 trong phiên; máy còn lại nhận thông báo đã được tính. Không yêu cầu kho tự tránh tuyệt đối việc hai người quét trùng bằng thao tác thủ công.

BA không cần áp đặt công nghệ xử lý đồng thời, nhưng phải chỉ rõ đầu ra cần được bảo đảm. Nếu hai máy tạm thời đều hiển thị “vừa quét”, màn hình phải phân biệt đó là thao tác cục bộ với kết quả đã xác nhận chung. Không được chốt bàn giao dựa trên tổng cộng các bộ đếm riêng của từng máy.

### Khi mất kết nối hoặc cập nhật sai thứ tự

Giả sử M1 quét K-03 lúc 09:07 khi mất mạng. M2 quét K-03 lúc 09:08 và nhận xác nhận chung. Đến 09:10, thao tác của M1 mới đến hệ thống.

- K-03 vẫn chỉ đóng góp một kiện.
- Cả hai thao tác thực sự đều được giữ; thời điểm quét và thời điểm tiếp nhận không bị ghi đè cho giống nhau.
- Thao tác đến muộn không làm số kiện giảm rồi tăng lại, không kích hoạt thêm chuyển trạng thái hoặc thông báo bàn giao mới.
- Trong ví dụ này, quy tắc phiên chọn xác nhận hợp lệ được hệ thống chung chấp nhận trước làm xác nhận hiệu lực. Sự kiện phát sinh sớm hơn nhưng đến muộn được liên kết như lượt lặp đến muộn. Quy tắc này không đồng nghĩa người có đồng hồ báo sớm hơn chắc chắn là người bàn giao trước.
- Nếu sự kiện đến sau lúc đóng phiên, chuyển vào đối soát theo chính sách sự kiện đến muộn; không âm thầm sửa số chốt. Cách mở lại hoặc điều chỉnh phải có người chịu trách nhiệm và lịch sử phiên bản.

Một chặng sau cập nhật trước cũng không phải lý do lấy mọi lượt quét để “bù” trạng thái còn thiếu. Khi cần, giữ ngoại lệ chờ đối soát và làm rõ chuỗi bàn giao. Việc bỏ tính trùng trong phiên không thay thế kiểm tra thứ tự hợp lệ giữa các chặng vận chuyển.

## 6. Sản phẩm mẫu: nhiều lượt quét nhưng chưa đủ hàng

### Dữ kiện và câu hỏi

Phiên KD-B-025 kiểm nhận tại kho B theo bảng kê BK-25, gồm đúng 5 kiện: K-01, K-02, K-03, K-04, K-05. K-01 và K-02 thuộc vận đơn V-10; mỗi kiện còn lại thuộc một vận đơn khác. Đây là các kiện hàng thông thường, mỗi kiện có mã riêng. Phiên đang mở, phạm vi không thay đổi, không có điều chỉnh vô hiệu hóa.

Các thời điểm sau cùng một ngày, cùng múi giờ. Mỗi dòng Q là một thao tác quét mới, riêng dòng gửi lại được ghi rõ. Khi mất mạng, máy chỉ hiển thị chờ xác nhận. Quy tắc chọn xác nhận hiệu lực là lần chấp nhận hợp lệ đầu tiên tại hệ thống chung.

| Thao tác | Thời điểm quét | Thời điểm nhận | Máy | Mã kiện | Kết quả/ngữ cảnh |
|---|---|---|---|---|---|
| Q01 | 09:00 | 09:00 | M1 | K-01 | Kiện thuộc bảng kê |
| Q02 | 09:01 | 09:01 | M1 | K-01 | Nhân viên quét lại vì chưa nghe âm báo |
| Q03 | 09:02 | 09:02 | M2 | K-02 | Kiện thuộc bảng kê |
| Gửi lại Q03 | Không phát sinh thao tác mới | 09:03 | M2 | K-02 | Cùng định danh Q03, máy chưa nhận được phản hồi trước đó |
| Q04 | 09:04 | 09:04 | M1 | X-99 | Nhận diện được kiện nhưng không có trong BK-25 |
| Q05 | 09:05 | 09:08 | M1 | K-03 | Quét khi mất mạng, gửi đến sau |
| Q06 | 09:06 | 09:06 | M2 | K-03 | Được hệ thống chung chấp nhận trước Q05 |
| Q07 | 09:07 | 09:07 | M2 | K-04 | Kiện thuộc bảng kê |

Hãy xác định kết quả sau khi hệ thống nhận đủ các dòng đến 09:08:

1. Có bao nhiêu thao tác quét thực sự, bao nhiêu kiện hợp lệ đã kiểm và còn thiếu kiện nào?
2. Những dòng nào không làm tăng số kiện hợp lệ, vì sao?
3. Có thể kết luận nhận đủ BK-25, hoàn tất giao hàng hoặc đã thu COD từ dữ liệu này không?

### Tự đối chiếu

Có **7 thao tác quét thực sự**, Q01 đến Q07. Lần gửi lại Q03 không phải thao tác mới. Trong bảy thao tác có:

- Bốn thao tác tạo xác nhận hợp lệ: Q01 cho K-01, Q03 cho K-02, Q06 cho K-03 và Q07 cho K-04.
- Hai thao tác quét lặp: Q02 cho K-01 và Q05 đến muộn cho K-03.
- Một thao tác ngoài danh sách: Q04 cho X-99.

Số kiện hợp lệ đã kiểm là **4/5**. Kiện còn thiếu là **K-05**. Số kiện ngoài danh sách là **1**, cần đối soát X-99 riêng. Tám lượt tiếp nhận nếu tính cả lần gửi lại không có nghĩa là tám thao tác quét, càng không có nghĩa là tám kiện đã kiểm.

Số kiện hợp lệ tăng theo thứ tự tiếp nhận như sau:

| Lượt hệ thống tiếp nhận | Số kiện hợp lệ sau xử lý | Giải thích |
|---|---:|---|
| Q01 | 1 | K-01 được tính lần đầu |
| Q02 | 1 | K-01 đã có xác nhận |
| Q03 | 2 | K-02 được tính lần đầu |
| Gửi lại Q03 | 2 | Trả kết quả Q03, không tạo thêm thao tác |
| Q04 | 2 | X-99 không thuộc phạm vi |
| Q06 | 3 | K-03 được xác nhận chung |
| Q07 | 4 | K-04 được tính lần đầu |
| Q05 đến muộn | 4 | K-03 đã có xác nhận từ Q06 |

V-10 đã được xác nhận đủ hai kiện **tại điểm kiểm nhận này**, nhưng BK-25 chưa đủ. Dữ liệu không chứng minh giao thành công cho khách hoặc thu COD. Không có bằng chứng giao hàng hay bảng kê thực thu trong đề, nên không được suy ra các kết quả đó.

Một số kho cho phép chốt nhận thiếu. Khi đó không ghi “nhận đủ” mà ghi kết quả nhận 4/5, định danh K-05 chưa nhận, X-99 chờ đối soát và trách nhiệm xử lý. Quyền chốt nhận thiếu cùng các điều kiện chứng từ phải được thống nhất trước, không do bộ đếm tự quyết định.

### Sản phẩm đầu ra hoàn chỉnh của BA

Bộ quy tắc ở mục 4, nhật ký phân loại ở trên và các tiêu chí AC ở mục 7 hợp thành đặc tả nghiệp vụ cho tình huống này. Phiếu kết quả sau khi nhận đủ dữ liệu đến 09:08 phải thể hiện thống nhất như sau:

| Trường trên phiếu kết quả KD-B-025 | Giá trị phải ghi |
|---|---|
| Phạm vi | BK-25, phiên bản danh sách gồm đúng K-01 đến K-05; không tự thêm X-99 |
| Kiện hợp lệ đã kiểm | 4/5; tập kiện K-01, K-02, K-03, K-04 |
| Xác nhận hiệu lực | Q01, Q03, Q06, Q07, mỗi xác nhận gắn đúng một kiện |
| Kiện còn thiếu | K-05 |
| Thao tác quét thực sự / quét lặp | 7 / 2; quét lặp là Q02 và Q05 |
| Ngoài danh sách | 1 kiện X-99, gắn Q04; chờ đối soát riêng |
| Gửi lại bản ghi | Q03 được gửi lại một lần; không tăng thao tác và không tăng kiện |
| Kết quả bàn giao | Chưa đủ điều kiện ghi nhận đủ BK-25; chỉ chốt nhận thiếu nếu có người có quyền duyệt, ghi rõ thiếu K-05 |
| Trách nhiệm tiếp theo | Nhóm kiểm nhận tìm và đối soát K-05; người phụ trách bảng kê xác minh X-99 trước khi quyết định thay đổi phạm vi |
| Giao hàng và COD | Không kết luận từ phiếu này; phải kiểm bằng chứng giao hàng và bảng kê thực thu của nghiệp vụ tương ứng |

Bốn lựa chọn thiết kế cần được BA giải thích với vận hành:

1. **Đếm theo cặp phiên–kiện, không theo máy hoặc vận đơn:** Hai kiện K-01 và K-02 cùng V-10 vẫn phải được kiểm riêng; nhiều máy không được cộng lại số của cùng K-03. Nhờ vậy số 4/5 có thể truy ra danh sách kiện cụ thể.
2. **Tách thao tác khỏi lần truyền:** Q02 là hành vi quét mới nên lưu như một thao tác lặp; gửi lại Q03 chỉ là truyền lại. Sự phân biệt giữ đúng cả bộ đếm hàng lẫn chỉ tiêu thao tác của nhân viên.
3. **Chọn một xác nhận chung đang hiệu lực:** Q06 được chấp nhận trước nên làm căn cứ tính K-03 trong phiên này. Q05 đến muộn vẫn được lưu mà không đảo số chốt hoặc tạo thêm lần nhận; thứ tự tiếp nhận không được dùng riêng để quy trách nhiệm vật lý.
4. **Tách kết quả kiểm đếm khỏi quyết định bàn giao:** K-05 còn thiếu và X-99 ngoài danh sách là hai việc cần xử lý độc lập, không lấy X-99 bù cho K-05. Nhánh nhận thiếu phải có quyền duyệt và chứng từ; nhánh chưa duyệt giữ kết quả đang đối soát, không ghi nhận đủ.

Ngoại lệ mất mạng của Q05 đã được xử lý mà không làm mất dấu vết. Nếu Q05 chỉ đến sau khi phiên đóng, áp dụng AC-10: giữ số đã chốt và đưa sự kiện vào đối soát, không dùng thời điểm quét trên máy để tự mở lại phiên.

## 7. Tiêu chí nghiệm thu gắn với vận hành

Các tiêu chí dưới đây mô tả kết quả quan sát được, không áp đặt cách xây dựng hệ thống.

| Mã | Điều kiện và hành động | Kết quả cần nghiệm thu |
|---|---|---|
| AC-01 | Phiên mở có 5 kiện dự kiến; quét K-01 hợp lệ lần đầu | Số hợp lệ từ 0 lên 1; còn thiếu 4; có một xác nhận hiệu lực cho K-01 |
| AC-02 | Quét mới K-01 ba lần nữa trong cùng phiên | Số hợp lệ vẫn 1; ba thao tác được phân loại quét lặp, liên kết đúng xác nhận; thông báo nêu tổng không đổi |
| AC-03 | Gửi lại đúng thao tác đầu đã xử lý thành công | Kết quả như lần đầu; không tăng số kiện, không tăng số thao tác quét thực sự; vẫn có thể theo dõi việc gửi lại ở lớp nhật ký truyền nhận |
| AC-04 | Hai thiết bị cùng phiên quét K-02 gần đồng thời | Kết quả chung chỉ tăng một kiện; chỉ một xác nhận hiệu lực; hai máy hiển thị kết quả chung sau đồng bộ |
| AC-05 | Thao tác K-03 ngoại tuyến đến sau khi K-03 đã được máy khác xác nhận | Số hợp lệ không tăng thêm; giữ cả hai mốc thời gian; đánh dấu thao tác đến muộn và liên kết xác nhận đang có |
| AC-06 | Quét X-99 ngoài bảng kê hai lần | Số hợp lệ không tăng; có một kiện ngoài danh sách với hai thao tác liên quan; phạm vi dự kiến không bị tự đổi |
| AC-07 | Cùng kiện được quét hợp lệ ở phiên nhận của kho tiếp theo | Được đánh giá theo phiên và trách nhiệm mới; không bị loại chỉ vì đã xuất hiện ở phiên xuất kho trước |
| AC-08 | Lượt đầu không đọc được định danh; lượt sau đọc đúng kiện chưa được tính | Lượt lỗi không tăng; lượt hợp lệ sau tăng một; không bị chặn bằng thông báo “đã quét” chỉ vì có lịch sử thử đọc |
| AC-09 | Người có quyền vô hiệu hóa xác nhận nhầm theo quy trình | Số hợp lệ giảm đúng một; số thiếu tăng tương ứng; còn lịch sử và lý do; các lượt lặp cũ không tự trở thành xác nhận |
| AC-10 | Quét hoặc đồng bộ sự kiện vào phiên đã chốt | Không âm thầm thay số chốt; có phản hồi và luồng đối soát/điều chỉnh theo chính sách phiên |
| AC-11 | Phát hiện hai thùng khác nhau mang cùng mã | Không tự kết luận đủ hai kiện; phát sinh ngoại lệ nhận diện và người chịu trách nhiệm; điều kiện chốt phải xét ngoại lệ chưa giải quyết |
| AC-12 | Chỉ quét được 2/3 kiện của một vận đơn rồi quét lặp hai kiện đó | Vẫn là 2/3 kiện; không tự hoàn tất vận đơn, lần giao, bằng chứng giao hàng hay số tiền COD |

Ngoài bộ đếm trực tiếp, cần kiểm tra bảng kê bàn giao, xuất báo cáo và màn hình giám sát cùng sử dụng số kiện đã xác nhận theo cùng phạm vi và thời điểm chốt. Trường hợp màn hình 4 kiện nhưng báo cáo lấy 7 dòng quét vẫn là không đạt yêu cầu, dù xử lý quét trực tiếp có vẻ đúng.

## 8. Những quyết định phải rõ trước khi đưa vào vận hành

Trước khi chốt đặc tả, BA cần có câu trả lời cụ thể cho các điểm ảnh hưởng vận hành:

- **Một phiên bao trùm tới đâu?** Nhiều người cùng kiểm một bảng kê dùng chung phiên hay nhiều phiên con? Nếu có phiên con, tổng bàn giao phải loại trùng theo phạm vi tổng như thế nào? Không cộng số riêng từng máy để thay cho số chung.
- **Mã nào nhận diện một kiện vật lý?** Mã có được dùng lại hoặc in lại không? In lại nhãn cho cùng kiện không tạo kiện mới. Hai kiện khác nhau dùng chung mã phải có cách tách và xác minh.
- **Khi nào được chốt?** Có cần tất cả máy đồng bộ không? Ngoại lệ và nhận thiếu do ai duyệt? Phiên không thể được coi là đầy đủ chỉ vì số lượt quét bằng số dự kiến.
- **Sự kiện đến muộn được xử lý thế nào?** Ai xem hàng chờ đối soát, có được mở lại phiên không và tài liệu nào bị ảnh hưởng? Cần phân biệt kết quả đang làm việc với bản chốt đã bàn giao.
- **Nhân viên nhìn và nghe gì khi quét lại?** Quét lặp bình thường nên có phản hồi khác lỗi mã hoặc kiện ngoài danh sách. Không nên buộc người dùng đoán từ một tiếng báo chung, nhưng cũng không cần tạo cảnh báo mức sự cố cho mọi thao tác lặp vô hại.
- **Ai chịu trách nhiệm khi lệch?** Có người xử lý kiện thiếu, kiện ngoài danh sách và nhãn xung đột. Dấu quét giúp truy vết nhưng không tự chuyển toàn bộ trách nhiệm hàng hóa giữa các bên.

Kết quả cần đạt là một câu chuyện nhất quán: biết phải kiểm những kiện nào, biết đã xác nhận những kiện nào, giải thích được vì sao một lượt quét có hoặc không làm tăng số, và giữ nguyên dấu vết khi có điều chỉnh. **Nhiều lượt quét không tạo thêm hàng; chỉ một xác nhận đúng phạm vi, còn hiệu lực mới làm tăng số kiện được kiểm.**


## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Đặt nhãn “đã kiểm” bằng số dòng nhật ký | Nhầm thao tác với kiện; quét lại đủ số dòng trong khi vẫn thiếu hàng vật lý | Sai: 7 dòng là 7 kiện. Đúng: liệt kê tập kiện thuộc phiên có xác nhận hiệu lực, rồi đếm tập đó; hiển thị lượt quét riêng |
| Bỏ qua một mã vì từng xuất hiện ở bất kỳ kho nào | Ranh giới trùng bị mở rộng ra toàn mạng lưới; kho nhận không xác nhận được hàng đã quét ở kho xuất | Kiểm theo phiên và mục đích; cùng kiện ở phiên nhận mới phải được đánh giá lại điều kiện của phiên nhận |
| Coi máy gửi lại bản ghi là nhân viên quét thêm | Không giữ định danh thao tác khi truyền lại; báo cáo năng suất và số quét lặp bị thổi phồng | Giữ cùng mã thao tác khi gửi lại; trả lại quyết định đã có. Chỉ thao tác quét mới có mã mới |
| Cộng số trên từng máy khi chốt bàn giao | Nhầm trạng thái cục bộ với xác nhận chung; hai máy cùng tính một kiện hoặc còn dữ liệu chờ gửi | Chốt từ tập xác nhận hiệu lực dùng chung, kiểm tra hàng chờ đồng bộ; nếu chốt nhận thiếu thì ghi rõ theo quyền và chính sách |
| Dùng kiện ngoài danh sách bù kiện còn thiếu | Chỉ so tổng số mà bỏ danh tính và phạm vi; chứng từ nhận sai hàng | Giữ hai danh sách thiếu/ngoài riêng; thay đổi phạm vi chỉ khi có lý do, người chịu trách nhiệm và phiên bản mới |
| Xóa xác nhận sai rồi để lần gửi lại cũ tự tính lại kiện | Mất dấu vết điều chỉnh; bộ đếm có thể tăng lại ngoài ý muốn sau khi đồng bộ | Vô hiệu hóa có lý do và người duyệt; giữ hiệu lực hiện tại khi trả kết quả cũ; chỉ thao tác kiểm lại mới, đủ điều kiện, được tạo xác nhận thay thế |

## Bài thực hành

Các bài dưới đây là **bốn tình huống độc lập**, không cộng dồn dữ liệu với nhau hoặc với KD-B-025. Mọi kiện là hàng hóa thông thường; mã kiện là mã riêng cho từng kiện trừ chỗ đề nêu rõ xung đột. Chỉ xét sai sót quét lặp vô ý và việc gửi lại do mất kết nối.

### Bài 1. Tách lượt quét khỏi số kiện

Phiên P1 đang mở, dự kiến A1, A2, A3. Theo thứ tự hệ thống tiếp nhận: T1 quét A1; T2 quét A1 lần nữa; T3 quét A2; gửi lại đúng T3; T4 quét A2 lần nữa; T5 quét A3. T1 đến T5 là năm thao tác khác nhau, đều hợp lệ về nhãn và không có điều chỉnh.

**Đầu ra:** Lập bảng kết quả của từng lượt tiếp nhận gồm “loại kết quả”, “mức tăng số kiện”, “số kiện sau xử lý”. Chốt số thao tác thực sự, số quét lặp, số kiện hợp lệ và kiện còn thiếu.

### Bài 2. Hai thùng cùng mã không phải hai xác nhận

Phiên P2 dự kiến B1, B2, B3; ban đầu chưa có xác nhận. U1 quét B1 và được tính. U2 quét X8, nhận diện được nhưng ngoài danh sách. U3 đọc mã rách, không nhận diện được kiện. U4 quét B2 hợp lệ. Sau đó nhân viên thấy **hai thùng riêng cùng mang B2**, một thùng chính là thùng vừa quét U4. U5 quét thùng B2 thứ hai. Chính sách P2 quy định: khi xác minh có hai thùng dùng chung mã thì người giám sát lập ngoại lệ và tạm giữ xác nhận B2 khỏi số hợp lệ cho đến khi phân định được nhãn; không tự cấp mã hay tự thay phạm vi.

**Đầu ra:** Tính số hợp lệ ngay trước và sau khi áp dụng chính sách xung đột. Liệt kê kiện chưa được xác nhận hợp lệ, ngoại lệ và việc giám sát phải làm; viết hai phản hồi khác nhau cho U2 và U5. Không gán mã mới cho hai thùng trong lời giải.

### Bài 3. Đồng bộ sau khi đã chốt nhận thiếu

Phiên P3 dự kiến C1, C2, C3. V1 quét C1 lúc 12:51 và được hệ thống chung chấp nhận ngay. V2 quét C2 lúc 12:52 và được chấp nhận ngay. V3 quét C1 lúc 12:53 khi mất mạng. V4 quét C3 lúc 12:54 khi mất mạng. Người giám sát biết còn hai thao tác chờ gửi, được quyền chốt nhận thiếu và chốt biên bản lúc 13:00 với 2/3 kiện; biên bản ghi C3 chưa xác nhận. V3 và V4 đến hệ thống lúc 13:02. Chính sách P3 không tự mở lại phiên; dữ liệu đến sau chốt phải vào hàng đối soát, mọi thay đổi biên bản cần bản điều chỉnh có người duyệt.

**Đầu ra:** Viết kết quả xử lý V3/V4 sau 13:02, số kiện trên biên bản gốc và trên báo cáo chính thức chưa điều chỉnh; nêu đủ dữ liệu cần giữ và điều kiện để C3 có thể xuất hiện trong một kết quả điều chỉnh. Không dùng đồng hồ thiết bị làm căn cứ duy nhất để sửa chốt.

### Bài 4. Thiết kế kiểm đếm có điều chỉnh và ngăn suy diễn trạng thái

Phiên P4 dự kiến D1 và D2, cùng vận đơn VD4 và cùng đơn hàng DH4. W1 đã xác nhận D1 làm số hợp lệ bằng 1; W2 là quét lặp D1; không có thao tác cho D2. Sau đó người có quyền vô hiệu hóa W1 vì đối chiếu cho thấy kiện lúc W1 thuộc nhầm bàn kiểm, không có mặt trong khu P4. Máy gửi lại đúng W1. Cuối cùng D1 thực sự được đưa vào khu P4 và W3 là thao tác kiểm lại mới, đủ điều kiện để xác nhận. Phiên vẫn mở; không có bằng chứng giao cho người nhận và không có bảng kê thực thu COD.

**Đầu ra:** Lập chuỗi số hợp lệ sau W1, W2, vô hiệu hóa, gửi lại W1, W3. Viết bốn tiêu chí Given–When–Then cho: vô hiệu hóa; gửi lại thao tác đã vô hiệu; kiểm lại hợp lệ; giới hạn chuyển trạng thái VD4/lần giao/COD. Nêu dữ liệu chứng minh liên kết giữa W1 và W3 để giải thích bộ đếm.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.**

| Lượt tiếp nhận | Loại kết quả | Tăng số kiện | Số kiện sau xử lý |
|---|---|---:|---:|
| T1 | Xác nhận A1 | +1 | 1 |
| T2 | Quét lặp A1 | 0 | 1 |
| T3 | Xác nhận A2 | +1 | 2 |
| Gửi lại T3 | Trả kết quả T3, không thêm thao tác | 0 | 2 |
| T4 | Quét lặp A2 | 0 | 2 |
| T5 | Xác nhận A3 | +1 | 3 |

Có 5 thao tác thực sự, 2 thao tác quét lặp, 3/3 kiện hợp lệ và không còn kiện thiếu. Sáu lượt tiếp nhận chỉ gồm năm thao tác vì gửi lại T3 không phải hành vi quét mới. Đủ kiểm đếm P1 không tự chứng minh đã giao cho khách.

**Bài 2.** Ngay trước khi phát hiện xung đột có 2/3 kiện hợp lệ, B1 và B2. Sau khi giám sát áp dụng chính sách tạm giữ B2, chỉ còn 1/3 kiện hợp lệ là B1; B2 chờ xác minh và B3 chưa có xác nhận. X8 vẫn là kiện ngoài danh sách, không bù B3; U3 là lỗi nhận diện, không được gán vào một kiện suy đoán. U5 không làm tăng số hợp lệ vì hai thùng cùng mã chưa chứng minh được hai danh tính kiện.

Giám sát giữ riêng hai thùng, lập ngoại lệ liên kết U4/U5 và ghi lý do tạm giữ xác nhận, kiểm chứng từ/nhãn với người phụ trách trước khi quyết định điều chỉnh đúng quyền. Phản hồi U2: “X8 ngoài danh sách P2, chưa cộng; chuyển chờ đối soát.” Phản hồi U5: “Phát hiện hai thùng cùng B2; B2 đang chờ xác minh, không cộng thêm; liên hệ giám sát.” Không thể chỉ báo U5 là quét lặp vô hại khi đã có bằng chứng xung đột vật lý.

**Bài 3.** V3 và V4 đều vào hàng đối soát sau chốt, không tự thay biên bản. V3 liên quan C1 đã có xác nhận nên không tạo thêm kiện. V4 là bằng chứng cần xem xét cho C3, chưa phải xác nhận chính thức của phiên đóng. Biên bản gốc và báo cáo chính thức chưa điều chỉnh đều giữ 2/3, thiếu C3; màn hình đối soát phải nêu thêm hai thao tác đến muộn để không che mất dữ liệu chờ xử lý.

Giữ mã thao tác, kiện, phiên, thiết bị/người thực hiện, thời điểm phát sinh, tiếp nhận, kết quả xử lý, bản chốt 13:00 và quyết định đối soát. Để ghi nhận C3 trong kết quả điều chỉnh, người có quyền phải kiểm tra bằng chứng hiện diện và trách nhiệm bàn giao, duyệt điều chỉnh theo chính sách, tạo bản có liên kết biên bản gốc cùng lý do và chênh lệch số lượng. Không sửa đè bản gốc; thời điểm 12:54 trên máy riêng chưa đủ chứng minh được bàn giao đúng.

**Bài 4.** Chuỗi số là **1 → 1 → 0 → 0 → 1**. Sau W3 vẫn thiếu D2, VD4 mới được kiểm 1/2 kiện tại điểm này. W2 không được tự nâng thành xác nhận thay W1 vì đó là thao tác lặp lịch sử; gửi lại W1 cũng không khôi phục hiệu lực.

- **Given** P4 có một xác nhận D1 hiệu lực từ W1 và W2 chỉ là quét lặp, **When** người có quyền duyệt vô hiệu W1 với lý do và bằng chứng, **Then** số hợp lệ giảm từ 1 xuống 0, D1 trở lại chưa xác nhận và cả W1/W2 vẫn truy được trong lịch sử.
- **Given** W1 đã bị vô hiệu, **When** máy gửi lại cùng mã W1, **Then** không tạo thao tác hoặc xác nhận mới, số vẫn 0; phản hồi cho thấy W1 từng được chấp nhận nhưng nay không còn hiệu lực.
- **Given** D1 đã hiện diện đúng khu P4, W1 không còn hiệu lực và phiên mở, **When** W3 là thao tác mới vượt đủ điều kiện, **Then** tạo một xác nhận hiệu lực mới, tăng lên 1 và liên kết lần kiểm lại với điều chỉnh W1.
- **Given** chỉ D1 có xác nhận hiệu lực và không có bằng chứng giao/thu tiền, **When** lập kết quả VD4, **Then** hiển thị 1/2 kiện tại P4, không hoàn tất nhận đủ VD4, không đánh dấu lần giao thành công và không tạo hoặc tăng khoản COD đã thu.

Dấu vết cần mã xác nhận cũ/mới, W1/W2/W3, D1, P4, người duyệt, lý do/bằng chứng, thời điểm vô hiệu và kiểm lại, chênh lệch -1 rồi +1. Nhờ đó cùng một kiện vẫn chỉ có một xác nhận đang hiệu lực mà không xóa lịch sử sai sót.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao khóa phân biệt “mã phiên + định danh kiện” chưa đủ để phân biệt quét lại mới với gửi lại bản ghi cũ?
2. Vì sao việc một kiện đã được kiểm ở kho xuất không ngăn kho nhận kiểm kiện đó trong phiên mới?
3. Một nhãn vận đơn dùng chung cho ba kiện gây thiếu thông tin gì đối với kiểm đếm kiện?
4. Tại sao hai dấu quét của cùng kiện không thể thay cho bằng chứng giao phần còn thiếu hoặc chứng từ COD?
5. Nếu thiết bị báo thời điểm quét sớm hơn nhưng dữ liệu đến sau máy khác, có được kết luận người dùng thiết bị đó bàn giao trước không?
6. Khi xác nhận cũ đã vô hiệu, trả kết quả cho lần gửi lại cần nói rõ điều gì để không gây hiểu nhầm trên sàn kho?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Cặp phiên–kiện chỉ cho biết cùng đối tượng trong cùng phạm vi đếm. Muốn biết nhân viên quét mới hay máy chỉ truyền lại phải có định danh thao tác: quét mới mang mã mới, truyền lại giữ mã cũ. Hai loại này ảnh hưởng thống kê thao tác khác nhau.
2. Hai phiên là hai điểm kiểm soát và trách nhiệm khác nhau. Quy tắc loại trùng trong phiên không được xóa yêu cầu xác nhận hiện diện tại điểm nhận mới.
3. Thiếu định danh riêng cho từng kiện vật lý. Cùng một mã không cho biết đã quét hai kiện khác nhau hay quét lại một kiện; cần làm rõ nhận diện trước khi đặc tả bộ đếm.
4. Dấu quét chỉ ghi nhận điều kiện kiểm đếm tại điểm và phiên tương ứng. Nó không tạo sự hiện diện cho kiện chưa giao, chữ ký/bằng chứng nhận của khách hoặc khoản thực thu; các quyết định đó cần dữ liệu nghiệp vụ riêng.
5. Không. Đồng hồ máy có thể lệch và thứ tự tiếp nhận khác thứ tự phát sinh. Quy tắc chọn xác nhận hiệu lực giúp bộ đếm nhất quán, còn trách nhiệm bàn giao phải đối chiếu chứng từ và bằng chứng vận hành.
6. Cần thể hiện kết quả xử lý lịch sử cùng trạng thái hiện tại “xác nhận đã bị vô hiệu”, số chung không đổi và hướng dẫn kiểm lại theo quy trình nếu cần. Chỉ lặp thông báo “đã nhận” cũ có thể khiến nhân viên tưởng kiện đang được tính.

</details>

## Checklist nghiệm thu

- [ ] Đơn vị đếm là kiện có định danh riêng; mã vận đơn, mã bao và mã vị trí không bị mặc định là mã kiện.
- [ ] Phạm vi phiên, bảng kê, phiên bản danh sách, điểm kiểm và người chịu trách nhiệm được xác định trước khi thử nghiệm.
- [ ] Quét cùng kiện nhiều lần trong phiên chỉ có tối đa một xác nhận hiệu lực; số thiếu không giảm thêm.
- [ ] Gửi lại cùng mã thao tác không tăng cả số kiện lẫn số thao tác quét thực sự; quét mới có cùng kiện vẫn lưu được như thao tác mới.
- [ ] Hai thiết bị cùng quét một kiện hội tụ về cùng bộ đếm chung; không chốt bằng tổng số cục bộ.
- [ ] Ngoại tuyến và sự kiện đến muộn giữ riêng thời điểm phát sinh/tiếp nhận, trạng thái chờ xác nhận và dấu vết đối soát sau chốt.
- [ ] Kiện ngoài danh sách, lỗi không nhận diện và hai thùng cùng mã có phản hồi/luồng xử lý riêng, không tự bù kiện thiếu.
- [ ] Vô hiệu hóa làm đổi đúng số hiệu lực, giữ lý do và người duyệt; thao tác lặp hoặc gửi lại cũ không tự hồi sinh xác nhận.
- [ ] Kiểm ở phiên mới của chặng sau không bị chặn chỉ vì kiện đã từng xuất hiện ở chặng trước.
- [ ] Chốt nhận thiếu hiển thị số thực nhận, danh sách thiếu/ngoài và quyết định có quyền; không sửa âm thầm biên bản đã chốt.
- [ ] Màn hình, bảng kê bàn giao và báo cáo cùng phạm vi/thời điểm cho cùng số kiện; không nguồn nào đếm số dòng quét thay số hiệu lực.
- [ ] Nhận một phần không tự hoàn tất vận đơn/lần giao hoặc ghi thu COD; thông tin nhật ký nhân viên chỉ hiển thị theo quyền cần thiết.

## Tài liệu tham khảo

- [GS1 — What is a Logistics unit and how is it identified?](https://support.gs1.org/support/solutions/articles/43000734289-what-is-a-logistics-unit-and-how-is-it-identified-)
  - Tra cứu nguyên tắc nhận diện riêng đơn vị logistics bằng SSCC, làm nền cho việc phân biệt đơn vị vật lý với số lượt đọc mã. Bài học dùng mã kiện giả định để dễ tính, không yêu cầu các mã K phải là SSCC.
- [GS1 — What is Electronic Product Code Information Services?](https://support.gs1.org/support/solutions/articles/43000755325-what-is-electronic-product-code-information-services-epcis-)
  - Tra cứu cách mô tả sự kiện quan sát theo đối tượng, thời gian, địa điểm và bối cảnh nghiệp vụ; hữu ích khi xác định trường nhật ký cần giữ để giải thích một xác nhận.
- [GS1 — What is the GS1 Traceability Standard?](https://support.gs1.org/support/solutions/articles/43000734535-what-is-the-gs1-traceability-standard-)
  - Tra cứu sự kiện theo dõi trọng yếu và dữ liệu mô tả sự kiện để rà soát bằng chứng nhận, xuất và bàn giao. Quy tắc chốt phiên, loại quét lặp và điều chỉnh trong bài là thiết kế nghiệp vụ minh họa, không phải quy định bắt buộc của GS1.
