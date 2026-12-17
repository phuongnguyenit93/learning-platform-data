# Ngừng hoạt động một phòng khi vẫn còn lịch và chỉ định chưa hoàn tất

> **Trọng tâm bài học:** Thiết kế việc ngừng hoạt động một phòng mà lịch hẹn, lượt khám, chỉ định và kết quả còn tồn vẫn có đường xử lý rõ ràng. **Nguyên tắc cốt lõi:** Chặn công việc mới và xác minh điều kiện đóng thực tế, nhưng giữ đúng lịch sử thực hiện, trách nhiệm sau đóng, tiền và quyền lợi của từng bên.

## Mục tiêu học tập

- Phân biệt trạng thái phòng, trạng thái kế hoạch đóng và trạng thái của từng lịch hẹn, lượt khám, chỉ định, kết quả liên quan.
- Lập danh sách ảnh hưởng có quyết định, người chịu trách nhiệm và bằng chứng hoàn tất cho từng đối tượng.
- Kiểm chứng ba mốc thời gian đóng phòng và xung đột toàn khoảng khi chuyển lịch sang phòng đủ năng lực.
- Đối chiếu hồ sơ trùng mà vẫn giữ các lịch độc lập, không dùng gộp định danh để xóa công việc tồn.
- Tính khoản hoàn và phần quyền lợi bảo hiểm cần giải phóng khi hủy dịch vụ đã thu tiền theo dữ kiện giả lập.
- Thiết kế điều kiện đóng, phân quyền và dấu vết điều chỉnh kết quả sau khi phòng đã ngừng sử dụng.

## Bài toán vận hành: đóng phòng, không làm đứt hành trình người bệnh

Trong cơ sở y tế, một phòng không chỉ là tên trên sơ đồ tầng. Phòng có thể xuất hiện trong lịch hẹn, hàng đợi tiếp nhận, lượt khám đang mở, chỉ định dịch vụ, nơi thực hiện thực tế, phiếu kết quả và báo cáo viện phí. Vì vậy, thao tác “ngừng hoạt động” không được hiểu là xóa phòng hoặc đổi tất cả dữ liệu mang mã phòng sang một mã khác.

Mục tiêu của phân tích nghiệp vụ là ngăn phát sinh công việc không thể phục vụ tại phòng cũ, xử lý phần việc còn lại, bảo toàn lịch sử và xác định rõ người chịu trách nhiệm. Một phòng có thể đã ngừng sử dụng về mặt vật lý nhưng vẫn còn kết quả cần phát hành hoặc khoản hoàn tiền cần theo dõi. Ngược lại, không thể coi phòng đã đóng chỉ vì đã dời hết lịch tương lai nếu vẫn còn một dịch vụ đang sử dụng phòng.

Bài học tập trung vào phân tích vận hành y tế: đặt lịch, tiếp nhận, quản lý lượt khám, chỉ định, kết quả, viện phí và quyền lợi bảo hiểm. Các quy tắc, mã và số tiền bên dưới đều là giả lập để phân tích và kiểm thử, không phải quy định pháp luật hoặc điều khoản của một hợp đồng bảo hiểm cụ thể. Điều kiện chuyên môn để chuyển nơi thực hiện phải do người có thẩm quyền tại cơ sở xác nhận; bài học không hướng dẫn chẩn đoán hay điều trị.

## 1. Xác định chính xác thứ gì đang ngừng hoạt động

### 1.1. Phòng vật lý khác đơn vị tổ chức và dịch vụ

| Đối tượng | Ví dụ giả lập | Điều không được tự suy diễn khi đóng phòng |
|---|---|---|
| Cơ sở | CS-01 | Không ngừng toàn bộ cơ sở |
| Khoa/đơn vị | K-02 | Không giải thể khoa chỉ vì một phòng thuộc khoa đóng |
| Phòng vật lý | P-204 | Đây là tài nguyên đang bị ngừng sử dụng |
| Nhóm dịch vụ | DV-A | Không ngừng cung cấp dịch vụ tại mọi nơi |
| Nhân sự, thiết bị | NS-01, TB-01 | Không tự chuyển lịch hoặc vị trí của các tài nguyên này |
| Điểm thu tiền, đơn vị hạch toán | TN-01, HT-02 | Không mặc nhiên đổi nơi thu hoặc bên ghi nhận doanh thu |

Cần phân biệt ba tình huống:

- **Tạm dừng:** phòng không sử dụng trong một khoảng; mở lại sau khi được duyệt.
- **Ngừng vĩnh viễn:** chặn sử dụng mới từ mốc xác định, giữ mã để tra cứu lịch sử.
- **Đổi tên, vị trí hoặc chức năng:** không nhất thiết là đóng phòng. Việc giữ hay tạo mã mới phải dựa trên tính liên tục của tài nguyên và chính sách danh mục, không chỉ dựa vào tên hiển thị.

Bài này tập trung vào ngừng vĩnh viễn một phòng ngoại trú. Chuyển giường nội trú hoặc chuyển toàn bộ khoa cần bộ quy tắc riêng; không áp dụng nguyên xi quy trình này.

### 1.2. Ba mốc thời gian không nên gộp thành một

Kế hoạch đóng phòng cần thể hiện:

1. **Thời điểm ngừng nhận phân công mới:** nhân viên và các kênh đặt lịch không được gán thêm công việc cho phòng.
2. **Thời điểm dự kiến đóng vật lý:** mục tiêu phòng không còn phục vụ công việc tại chỗ.
3. **Thời điểm đóng thực tế:** chỉ ghi sau khi điều kiện đóng được xác nhận.

Ví dụ: kế hoạch được duyệt lúc 11:00, ngừng nhận phân công mới lúc 12:00, dự kiến đóng lúc 13:00. Nếu đến 13:00 còn dịch vụ đang thực hiện tại phòng, hệ thống phải hiển thị “chưa đủ điều kiện đóng”, không tự ghi hoàn tất theo đồng hồ. Người có thẩm quyền xử lý ngoại lệ và xác nhận mốc thực tế.

Ngay từ khi duyệt kế hoạch, lịch tài nguyên phải chặn các khoảng sử dụng giao với thời gian từ 13:00 trở đi. Không chỉ kiểm tra giờ bắt đầu: một lịch 12:45–13:15 cũng giao với khoảng phòng dự kiến không hoạt động. Quy tắc này tồn tại song song với việc từ 12:00 không nhận thêm phân công, kể cả cho những khoảng còn trống trước 13:00.

## 2. Theo dõi đúng đối tượng nghiệp vụ

### 2.1. Không dùng “hồ sơ khám” để gọi mọi thứ

| Đối tượng | Ý nghĩa trong bài toán | Ảnh hưởng khi đóng P-204 |
|---|---|---|
| Hồ sơ người bệnh | Danh tính và mã nhận diện xuyên suốt nhiều lần đến | Không bị xóa hoặc tạo lại vì đổi phòng |
| Lịch hẹn | Cam kết hoặc yêu cầu phục vụ ở thời gian, nguồn lực cụ thể | Có thể đổi phòng, đổi giờ hoặc hủy theo quy trình |
| Lượt khám | Một lần tiếp nhận, xử lý và kết thúc hành trình tại cơ sở theo quy ước của hệ thống | Không tự kết thúc chỉ vì một phòng đóng |
| Chỉ định dịch vụ | Yêu cầu thực hiện dịch vụ gắn với lượt khám | Có thể chưa phân công, đã xếp lịch, đang thực hiện, hoàn tất hoặc bị hủy |
| Kết quả | Sản phẩm nghiệp vụ có trạng thái soạn, duyệt, phát hành, điều chỉnh | Có thể còn chờ phát hành sau khi phòng đã đóng |
| Giao dịch viện phí | Khoản phải thu, tiền thực nhận, hoàn tiền và đối chiếu từng bên | Không tự hoàn hoặc thu lại khi chuyển phòng |

Một lịch hẹn chưa tiếp nhận có thể chưa có lượt khám. Một lượt khám có thể chứa nhiều chỉ định thực hiện tại nhiều phòng. Một chỉ định có thể có nhiều thành phần, mẫu hoặc phiên bản kết quả. Vì vậy, không lấy số lịch làm số lượt khám, cũng không coi “đã đổi phòng lịch hẹn” là “đã chuyển xong mọi chỉ định”.

### 2.2. Phòng dự kiến khác phòng thực hiện thực tế

Cần phân biệt các thuộc tính theo vai trò:

- Phòng dự kiến phục vụ của lịch hẹn.
- Phòng tiếp nhận hoặc hàng đợi hiện tại của lượt khám.
- Phòng được phân công thực hiện của từng chỉ định.
- Phòng thực hiện thực tế, ghi nhận cùng thời gian thực hiện.
- Đơn vị/người chịu trách nhiệm xử lý kết quả còn lại.
- Đơn vị lập giao dịch, nơi thu tiền và bên thanh toán.

Nếu chỉ định đã được thực hiện tại P-204, phòng thực hiện thực tế vẫn là P-204 sau khi đóng. Người xử lý kết quả có thể làm việc ở địa điểm khác; điều đó không biến địa điểm thực hiện trong quá khứ thành phòng mới.

Nếu cập nhật nơi hiển thị cho người bệnh, phải xác định đó là **nơi đến tiếp theo** hay **nơi đã thực hiện**. Hai trường này phục vụ hai mục đích khác nhau.

### 2.3. Không thay thế mã hàng loạt để di chuyển công việc

Một lệnh thay tất cả P-204 thành P-206 có thể làm mất nơi dịch vụ thực sự diễn ra, chuyển cả lịch đã hủy, đẩy việc sang phòng không đáp ứng hoặc làm sai báo cáo công suất quá khứ. Nó còn có thể đổi nơi ghi nhận viện phí dù không có quyết định tương ứng.

Quy trình đúng là phân loại bản ghi theo trạng thái, xác định hành động hợp lệ cho từng loại rồi mới cập nhật các trường được phép. Không dùng trạng thái “hoàn tất” để dọn các bản ghi chưa xử lý.

## 3. Lập danh sách ảnh hưởng đủ để ra quyết định

### 3.1. Không chỉ lấy lịch hẹn còn hiệu lực

Danh sách rà soát bao gồm:

- Lịch tương lai ở mọi kênh: trực tiếp, tổng đài, cổng tự đặt, đối tác và các lịch lặp đã sinh.
- Lịch có khoảng sử dụng giao với mốc đóng, không chỉ lịch bắt đầu sau mốc.
- Người đã tiếp nhận, người đang chờ và các lượt khám còn mở tại phòng.
- Chỉ định đã phân phòng, kể cả chỉ định không có lịch hẹn riêng.
- Chỉ định có thành phần chưa hoàn thành hoặc đang chờ xử lý liên phòng.
- Kết quả còn soạn, chờ duyệt, chưa phát hành hoặc đang có yêu cầu điều chỉnh.
- Mẫu/tài liệu đang lưu chuyển nếu quy trình có sử dụng; giữ định danh và trạng thái bàn giao của chúng.
- Giao dịch đã thu, công nợ, yêu cầu bảo hiểm và hoàn tiền liên quan đến dịch vụ bị hủy hoặc đổi.
- Mẫu lịch, cấu hình phân luồng, hàng đợi, bảng hiển thị và danh sách phòng trên các kênh sử dụng.

Thông tin định danh và nội dung kết quả có thể tách theo quyền truy cập. Nhân viên điều phối không cần xem giá trị kết quả để biết một chỉ định đang chờ phát hành.

### 3.2. Mỗi dòng ảnh hưởng có quyết định và người chịu trách nhiệm

| Trường | Nội dung cần ghi |
|---|---|
| Loại đối tượng, mã đối tượng | Lịch, lượt khám, chỉ định, kết quả hoặc giao dịch; không chỉ ghi tên người bệnh |
| Mã hồ sơ người bệnh chuẩn | Mã sau kiểm tra định danh, có liên kết mã cũ để truy vết khi cần |
| Trạng thái, thời điểm cập nhật | Căn cứ phát hiện dữ liệu thay đổi trong lúc điều phối |
| Vai trò của P-204 | Nơi hẹn, nơi đang thực hiện, nơi thực hiện trong lịch sử hay nơi xử lý kết quả |
| Phương án | Giữ lịch sử, chuyển, đổi giờ, hủy, hoàn thành tại chỗ hoặc chờ quyết định |
| Đích và điều kiện | Phòng/đơn vị mới, khung giờ, nguồn lực và căn cứ đáp ứng |
| Tài chính | Phải thu, đã thu thực tế, dự kiến bảo hiểm chịu, đã quyết toán, đã hoàn |
| Người xử lý, người duyệt, hạn xử lý | Không để một công việc “đang chờ” nhưng không thuộc ai |
| Trạng thái liên hệ | Chưa liên hệ, đã thông báo, chờ xác nhận, không liên hệ được |
| Bằng chứng hoàn tất | Mã cập nhật, xác nhận bàn giao, giao dịch hoàn hoặc lý do ngoại lệ |

Một chỉ định có thể xuất hiện trong danh sách kết quả và tài chính. Không cộng các dòng này thành số người bệnh bị ảnh hưởng. Cần tổng riêng theo loại đối tượng và liên kết bằng mã để không xử lý lặp.

## 4. Quy tắc xử lý theo trạng thái

| Tình trạng tại phòng cũ | Hướng xử lý nghiệp vụ | Điều phải bảo toàn hoặc kiểm tra |
|---|---|---|
| Lịch còn hiệu lực, chưa tiếp nhận | Chuyển phòng cùng giờ nếu đủ điều kiện; nếu không, đề xuất đổi giờ hoặc phương án khác | Nguồn lực, chính sách xác nhận của người bệnh, lịch cũ và lý do đổi |
| Đã tiếp nhận, chưa thực hiện dịch vụ | Điều phối điểm chờ và từng chỉ định còn lại | Giữ liên tục lượt khám, tránh bắt đăng ký/thu lại chỉ vì đổi phòng |
| Chỉ định đã phân công, chưa bắt đầu | Chuyển nơi thực hiện hoặc hủy theo thẩm quyền | Năng lực đích, điều kiện tài chính, hàng đợi và thông tin đã gửi |
| Đang thực hiện, còn phụ thuộc phòng | Chưa cho đóng vật lý; trình phương án xử lý ngoại lệ | Không tự đánh dấu hoàn tất hoặc tự chuyển trạng thái để dọn danh sách |
| Phần việc tại chỗ hoàn tất, chờ kết quả | Giữ phòng thực hiện cũ, bàn giao trách nhiệm kết quả | Người nhận, hạn xử lý và quyền truy cập phù hợp |
| Chỉ định hoàn tất, kết quả đã phát hành | Không di chuyển dữ liệu thực hiện; hỗ trợ tra cứu/điều chỉnh có lưu vết | Mã phòng cũ, phiên bản và lịch sử phát hành |
| Chưa thực hiện, đã thu tiền, được duyệt hủy | Hủy dịch vụ, xử lý tiền và quyền lợi bằng các luồng liên kết | Chống hoàn lặp, giao dịch gốc; hủy chỉ định không có nghĩa đã hoàn tiền |
| Lịch/chỉ định đã hủy trước đó | Không đưa trở lại hàng đợi chuyển phòng | Giữ lý do và lịch sử; rà nghĩa vụ tài chính còn tồn nếu có |

### 4.1. Chuyển phòng không luôn là chuyển cả lượt khám

Nếu LK-403 có một chỉ định đã hoàn tất tại P-204 và một chỉ định chưa làm, chỉ định chưa làm có thể chuyển sang phòng đủ điều kiện; chỉ định hoàn tất giữ địa điểm cũ. Nếu hệ thống có “phòng phụ trách lượt khám”, việc đổi trường này cần quy tắc riêng về trách nhiệm điều phối, không được dùng để viết lại mọi chỉ định con.

Nếu một chỉ định gồm nhiều phần việc, phải nhận diện phần đã làm và chưa làm. Không hủy toàn bộ chỉ định hoặc hoàn toàn bộ giá trị chỉ để xử lý một phần chưa hoàn tất. Trường hợp không tách được phải đi theo luồng ngoại lệ có người phê duyệt.

### 4.2. Phòng thay thế phải thực sự phục vụ được công việc

Không chỉ lọc phòng đích theo “đang hoạt động”. Cần kiểm tra:

- Thuộc cơ sở và phạm vi phục vụ được phép.
- Đáp ứng loại dịch vụ theo cấu hình được bộ phận có thẩm quyền xác nhận.
- Có nhân sự, thiết bị và điều kiện vận hành cần thiết tại thời gian chuyển.
- Đủ thời lượng, sức chứa và các khoảng chuẩn bị theo quy ước của dịch vụ.
- Không trùng tài nguyên dùng chung, dù bản thân phòng còn trống.
- Có đầu mối tiếp nhận bàn giao và khả năng truy cập công việc liên quan.

“Cùng khoa”, “cạnh phòng cũ” hoặc “còn trống” chưa đủ để kết luận có thể chuyển. Nếu đổi địa điểm kéo theo đổi giá, bên cung cấp hoặc quyền lợi, không được coi là đổi phòng thuần túy; phải trình phương án và làm rõ phần người bệnh chịu trước khi xác nhận.

## 5. Vòng đời đóng phòng và điều kiện chuyển trạng thái

Có thể dùng mô hình nghiệp vụ sau; tên trạng thái cụ thể tùy hệ thống:

```mermaid
flowchart TD
    A["Đang hoạt động"] --> B["Duyệt kế hoạch và chặn khoảng lịch bị ảnh hưởng"]
    B --> C["Đến mốc ngừng nhận phân công mới"]
    C --> D["Phân loại và xử lý công việc tồn"]
    D --> E{"Còn việc cần phòng hoặc lịch tương lai chưa có phương án?"}
    E -->|Có| F["Chưa đóng: xử lý ngoại lệ và rà soát lại"]
    F --> D
    E -->|Không| G["Xác nhận bàn giao kết quả và kiểm tra thực tế"]
    G --> H{"Đủ mọi điều kiện và người có quyền xác nhận?"}
    H -->|Chưa| D
    H -->|Đủ| I["Đã ngừng sử dụng: ghi mốc đóng thực tế"]
    I --> J["Theo dõi kết quả, hoàn tiền và nghĩa vụ sau đóng"]
    J --> K["Kết thúc kế hoạch khi nghĩa vụ được đối chiếu"]
```

Không mặc định tự chuyển sang “đã ngừng sử dụng” đúng giờ dự kiến. Nếu phát sinh, kế hoạch ghi lý do, người quyết định và mốc dự kiến mới, đồng thời giữ chặn phân công mới.

### 5.1. Điều kiện đóng vật lý

Trước khi ghi “đã ngừng sử dụng”, cần kiểm chứng:

- Không còn người bệnh hoặc công việc đang cần sử dụng thực tế P-204.
- Không còn lịch và phân công tương lai yêu cầu phục vụ tại P-204 chưa có phương án hợp lệ.
- Không còn hàng đợi tại phòng bị bỏ quên; đối tượng cần chuyển đã có nơi nhận.
- Phần việc kết quả không cần phòng vật lý đã có người/đơn vị nhận trách nhiệm.
- Mọi kênh đặt lịch, mẫu lịch và phân luồng đã áp dụng chặn phòng; lịch sử vẫn đọc được.
- Ngoại lệ đã được xử lý hoặc chuyển thành nghĩa vụ theo dõi có chủ sở hữu; không dùng “ngoại lệ” để bỏ qua người vẫn đang ở phòng.
- Người có quyền đã ghi xác nhận, thời gian thực tế và căn cứ kiểm tra.

### 5.2. Đóng phòng khác kết thúc hồ sơ đóng phòng

Khoản hoàn tiền đang xử lý có thể không cần giữ phòng vật lý mở. Tuy nhiên, kế hoạch vẫn còn mục theo dõi đến khi khoản đó được đối chiếu hoặc có kết luận được duyệt. Tương tự, kết quả đang chờ không nhất thiết cản phòng đóng nếu phần việc tại chỗ đã kết thúc và trách nhiệm đã được bàn giao.

Cần tách **trạng thái sử dụng của phòng** khỏi **trạng thái xử lý kế hoạch**. Phòng có thể đã ngừng sử dụng, còn kế hoạch ở trạng thái “còn nghĩa vụ sau đóng”. Không báo toàn bộ việc đã hoàn tất khi mới đóng tài nguyên nhưng còn nghĩa vụ chưa giải quyết.

### 5.3. Hủy kế hoạch và mở lại không xóa lịch sử

Nếu hủy kế hoạch trước khi đóng, phải xem lại các lịch đã chuyển; không tự kéo người bệnh và chỉ định về phòng cũ. Nếu cho phép mở lại phòng đã đóng, cần quyết định mở lại, mốc hiệu lực và kiểm tra cấu hình. Lịch sử đóng vẫn được giữ; không tái cấp mã phòng cũ cho một tài nguyên hoàn toàn khác chỉ để dùng lại tên.

## 6. Viện phí và quyền lợi: tách nghĩa vụ của từng bên

### 6.1. Đổi phòng không mặc nhiên phát sinh dịch vụ mới

Nếu chỉ đổi phòng thực hiện của cùng một chỉ định và điều kiện giá không đổi, phải giữ liên kết chỉ định và giao dịch gốc. Không tạo chỉ định mới rồi thu lại chỉ để thay phòng. Nếu quy trình đích bắt buộc tạo bản ghi thay thế, cần liên kết thay thế, trạng thái bản cũ và quy tắc chống thu trùng.

Đối với dịch vụ bị hủy, phân biệt:

- Giá trị dịch vụ và phần chưa thực hiện được phép hủy.
- Người bệnh đã thực trả bao nhiêu, bằng giao dịch nào.
- Phần bảo hiểm hoặc bên bảo lãnh dự kiến chịu.
- Phần đã gửi yêu cầu thanh toán, đã được chấp nhận hoặc đã nhận tiền.
- Tiền hoàn đã được duyệt, đã chi hay đang thất bại.

“Đã thanh toán” là nhãn quá rộng nếu không biết thanh toán bởi ai và đến bước nào.

### 6.2. Ví dụ hủy dịch vụ đã thu một phần từ người bệnh

SD-503 chưa thực hiện, giá giả lập **600.000 đồng**. Phân bổ trước hủy:

| Bên | Nghĩa vụ theo phương án đang áp dụng | Tiền thực nhận | Tình trạng |
|---|---:|---:|---|
| Người bệnh | 180.000 | 180.000 | Đã thu, có giao dịch PT-503 |
| Bên bảo hiểm | 420.000 | 0 | Quyền lợi dự kiến, chưa gửi yêu cầu quyết toán |
| Cơ sở chịu | 0 | Không áp dụng | Không có khoản hỗ trợ trong ví dụ |
| **Tổng** | **600.000** | **180.000** | Không được gọi 420.000 là tiền đã thu |

Theo chính sách giả lập, SD-503 được duyệt hủy toàn bộ, không có phí hủy. Kết quả mong đợi:

1. SD-503 chuyển sang trạng thái hủy có lý do và người duyệt; không tạo kết quả giả để đóng chỉ định.
2. Nghĩa vụ thanh toán cho dịch vụ này của người bệnh và bên bảo hiểm đều về 0.
3. Tạo yêu cầu hoàn 180.000 đồng gắn với PT-503; chỉ ghi “đã hoàn” khi giao dịch hoàn được xác nhận hoàn thành.
4. Hủy phân bổ quyền lợi dự kiến 420.000 đồng và theo dõi việc giải phóng quyền lợi nếu có hệ thống bên ngoài. Không hoàn 420.000 đồng cho người bệnh vì cơ sở chưa nhận khoản này.
5. Đối chiếu số đã thu trừ số đã hoàn: sau hoàn thành là 180.000 − 180.000 = 0 đồng cho dịch vụ bị hủy.

Nếu yêu cầu bảo hiểm đã gửi hoặc tiền đã quyết toán thì cần điều chỉnh/hủy yêu cầu hoặc đối soát với đúng bên thanh toán theo thỏa thuận áp dụng. Không lấy quy tắc “chưa gửi quyết toán” để dùng cho mọi trường hợp.

Nếu chỉ chuyển phòng và người bệnh vẫn dùng cùng dịch vụ, không thực hiện hủy và hoàn như ví dụ. Mọi thay đổi quyền lợi hoặc giá cần xử lý riêng, không âm thầm chuyển phần thiếu sang người bệnh.

### 6.3. Hủy nghiệp vụ và hoàn tiền là hai tiến trình liên kết

“Chỉ định đã hủy, hoàn tiền đang chờ” là trạng thái hợp lệ nếu hiển thị rõ và có người theo dõi. Không khôi phục chỉ định chỉ vì hoàn tiền thất bại. Khi thử hoàn lại, dùng cùng yêu cầu nghiệp vụ hoặc khóa chống lặp để không chi hai lần. Thu ngân cần biết đối tượng hoàn, số tiền, căn cứ và giao dịch gốc, không cần đọc nội dung kết quả chuyên môn để xử lý khoản này.

## 7. Quyền truy cập, phê duyệt và lưu vết

### 7.1. Tách quyền theo nhiệm vụ

| Vai trò | Quyền phục vụ tình huống | Không mặc nhiên được làm |
|---|---|---|
| Quản trị danh mục cơ sở | Lập cấu hình chặn, cập nhật trạng thái phòng sau duyệt | Sửa kết quả, duyệt hoàn tiền, tự kết thúc lượt khám |
| Điều phối lịch/tiếp nhận | Xem lịch và nhận diện cần thiết, đề xuất/chuyển lịch theo quyền | Xem toàn bộ kết quả hoặc thay đổi khoản bảo hiểm chịu |
| Phụ trách đơn vị dịch vụ | Xác nhận điều kiện phòng đích, nhận bàn giao, xử lý ngoại lệ theo quyền | Xóa giao dịch thu hoặc tự gộp hồ sơ người bệnh |
| Người có quyền duyệt/phát hành kết quả | Nhận việc, duyệt, phát hành, điều chỉnh theo phạm vi được cấp | Thay giá hoặc xóa phiên bản đã phát hành |
| Thu ngân/tài chính | Kiểm tra thu, lập/duyệt/đối chiếu hoàn theo phân quyền | Sửa trạng thái thực hiện để tạo căn cứ hoàn không đúng thực tế |
| Quản trị định danh | Xác minh và gộp hồ sơ trùng theo quy trình | Dùng tên giống nhau làm bằng chứng duy nhất hoặc xóa lịch sử tham chiếu |
| Người duyệt đóng phòng | Xác nhận điều kiện đóng, xử lý ngoại lệ trong thẩm quyền | Bỏ qua công việc tại chỗ chỉ để đạt mốc dự kiến |
| Kiểm soát/kiểm toán | Xem dữ liệu và lịch sử theo phạm vi được giao | Thay đổi dữ liệu bằng quyền tra cứu |

Một người có thể giữ nhiều vai trò tại cơ sở nhỏ, nhưng quyền vẫn cần định nghĩa riêng và ghi họ dùng quyền nào. Bàn giao công việc không tự cấp quyền đọc toàn bộ hồ sơ ngoài phạm vi cần thiết. Quyền chỉ áp dụng trong cơ sở/đơn vị và đối tượng được giao; phòng mới nhận việc không mặc nhiên nhìn thấy hồ sơ của toàn khoa.

### 7.2. Nhật ký phải trả lời được câu hỏi nào?

Với thay đổi quan trọng, lưu mã kế hoạch, đối tượng, giá trị trước/sau, thời gian có múi giờ, người thao tác, vai trò, người duyệt nếu cần, lý do và mã giao dịch liên quan. Phân biệt người đề xuất, người duyệt và tiến trình tự động thực thi.

Ví dụ: ai chuyển LH-101 từ P-204 sang P-206, có đổi giờ không; ai xác nhận năng lực phòng đích; vì sao SD-503 hủy; ai duyệt hoàn và tiền đã về người nhận chưa; ai nhận KQ-504; phiên bản nào được phát hành trước/sau điều chỉnh.

Lịch sử phải tra cứu được dù phòng không còn trong danh sách chọn để đặt mới. Báo cáo quá khứ dùng phòng thực hiện theo thời điểm nghiệp vụ, không suy từ cấu hình phòng đang hoạt động hôm nay.

## 8. Tổ chức chuyển đổi và xử lý cạnh tranh dữ liệu

### 8.1. Luồng vận hành từ lúc duyệt đến sau đóng

1. **Lập kế hoạch:** xác định phạm vi, ba mốc thời gian, lý do, người chịu trách nhiệm và người duyệt.
2. **Chặn phát sinh:** công bố khoảng phòng không nhận lịch, cập nhật nguồn đặt lịch và cấu hình định tuyến.
3. **Lập danh sách ảnh hưởng ban đầu:** lấy đối tượng theo trạng thái, ghi thời điểm và phiên bản dữ liệu.
4. **Phân loại và quyết định:** đề xuất phòng/giờ mới, bàn giao, hủy hoặc xử lý ngoại lệ; kiểm tra điều kiện đích.
5. **Xác nhận và thực hiện:** giữ chỗ đích theo quy trình, cập nhật trường được phép, cập nhật thông tin người bệnh cần nhận. Không coi “đã gửi thông báo” là “đã được người bệnh xác nhận”.
6. **Rà soát chênh lệch:** đối chiếu thay đổi từ danh sách ban đầu, xử lý bản ghi chưa thành công.
7. **Kiểm tra điều kiện đóng:** kiểm tra hệ thống và xác nhận thực tế tại phòng, ghi thời điểm đóng thực tế.
8. **Theo dõi sau đóng:** kết quả, tài chính, quyền lợi và liên hệ chưa xong tiếp tục có chủ sở hữu.

Nếu không liên hệ được người bệnh, không đánh dấu họ đã đồng ý đổi giờ. Có thể giữ phương án dự kiến theo chính sách, đánh dấu chờ xác nhận và chuẩn bị hướng dẫn khi họ đến. Thông báo đổi phòng chỉ cần địa điểm, giờ, hành động cần làm và đầu mối hỗ trợ; không đưa kết quả hoặc chi tiết quyền lợi không cần thiết vào đó.

### 8.2. Những tranh chấp trạng thái phải dự liệu

- Trong lúc chọn phòng mới, người bệnh vừa được tiếp nhận hoặc dịch vụ vừa bắt đầu tại phòng cũ.
- Hai nhân viên cùng chuyển hai lịch vào khoảng trống cuối cùng của P-206.
- Kênh tự đặt dùng danh mục cũ vẫn gửi yêu cầu P-204 sau khi đã chặn.
- Yêu cầu chuyển thành công nhưng ứng dụng không nhận phản hồi, nhân viên bấm lại.
- Lịch đã chuyển nhưng hàng đợi thực hiện hoặc bảng hướng dẫn chưa cập nhật.

Yêu cầu tương ứng:

- Kiểm tra lại trạng thái và phiên bản khi xác nhận chuyển, không chỉ lúc mở màn hình.
- Kiểm tra xung đột toàn bộ khoảng sử dụng và các tài nguyên cần thiết tại thời điểm ghi nhận.
- Không chỉ ẩn phòng trên giao diện; mọi kênh tạo/cập nhật kiểm tra cùng quy tắc hiệu lực.
- Yêu cầu gửi lại không tạo hai lịch, hai chỉ định thay thế hoặc hai khoản hoàn.
- Mỗi đối tượng chuyển phải nhất quán giữa nguồn và đích: không vừa mất chỗ cũ vừa không có chỗ mới, cũng không chiếm hai chỗ đã xác nhận.
- Nếu hệ thống không cập nhật đồng thời, có trạng thái chờ đồng bộ, thử lại và danh sách lỗi có người xử lý. Không báo hoàn tất chỉ vì một hệ thống trả thành công.

Chuyển hàng loạt có thể có dòng thành công và dòng thất bại nếu nghiệp vụ chấp nhận. Phải báo từng dòng và lý do. Không ghi tất cả thành công, không tự chuyển dòng lỗi sang phương án khác, không hoàn tác mù các dòng đã được người bệnh xác nhận.

## 9. Sản phẩm mẫu: kế hoạch đóng P-204 từ đầu đến cuối

### 9.1. Dữ kiện chung

Mọi mã và dữ liệu sau là giả lập. Thời gian theo **UTC+07:00**, ngày **20/08/2026**, tiền tệ là đồng Việt Nam. Khoảng lịch theo quy ước **[bắt đầu, kết thúc)**; hai khoảng chỉ chạm nhau ở giờ kết thúc không trùng phòng trong bộ dữ liệu này. Không có thời gian chuẩn bị bổ sung.

- CS-01, khoa K-02 có P-204 dự kiến ngừng vĩnh viễn.
- KH-DP-01 duyệt lúc 11:00; ngừng nhận phân công mới từ 12:00; dự kiến đóng vật lý lúc 13:00.
- Từ lúc duyệt, chặn mọi khoảng sử dụng P-204 giao với thời gian từ 13:00 trở đi. Lịch đã có phải được xử lý, không tự xóa.
- P-206 đáp ứng DV-A, có nguồn lực đã xác nhận, hoạt động 13:00–17:00, sức chứa một lịch tại mỗi thời điểm.
- P-207 hoạt động nhưng chỉ được cấu hình cho DV-B, không phải phòng đích DV-A trong tình huống.
- Ngoài các lịch được nêu, P-206 trống 13:00–15:00. Nguồn lực chung trong các khung giờ đề xuất đều sẵn sàng.

| Mã | Hồ sơ người bệnh | Lịch hoặc trạng thái | Liên kết và phần việc còn lại |
|---|---|---|---|
| LH-101 | NB-100 | P-204, 13:30–14:00, chưa tiếp nhận | Chưa có lượt khám và chỉ định |
| LH-102 | NB-102 | P-204, 14:00–14:30, chưa tiếp nhận | Chưa có lượt khám và chỉ định |
| LH-201 | NB-201 | P-206, 14:00–14:30, đã xác nhận | Lịch hợp lệ, không thuộc kế hoạch đóng P-204 |
| LH-103 | NB-103 | P-204, đã tiếp nhận lúc 12:30 | LK-403 đang mở; SD-503 là DV-A chưa thực hiện, được duyệt hủy thay vì chuyển |
| LH-104 | NB-104 | P-204, đã tiếp nhận lúc 12:40 | LK-404 đang mở; SD-504 bắt đầu tại P-204 lúc 12:50 |
| LH-105 | NB-105 | P-204, đã tiếp nhận buổi sáng | LK-405; SD-505 hoàn tất tại chỗ lúc 11:00, KQ-505 chờ duyệt |
| LH-106 | NB-100D | P-204, ngày 21/08/2026, 09:00–09:30 | Nghi trùng NB-100; chưa có lượt khám, chỉ định hoặc giao dịch thu |

Giờ tiếp nhận LH-103/LH-104 không phải lúc tạo phân công mới: đây là lịch có trước khi duyệt KH-DP-01. Mốc 12:00 chặn phân công mới, không có nghĩa phòng đã đóng vật lý.

**Dữ kiện tài chính và định danh:**

- SD-503 có giá 600.000; người bệnh đã trả 180.000 theo PT-503; bảo hiểm dự kiến chịu 420.000, chưa gửi quyết toán và chưa nhận tiền. Không có phí hủy.
- Người quản trị định danh đã có bằng chứng theo quy trình giả lập và kết luận NB-100/NB-100D là cùng người; NB-100 là hồ sơ chuẩn. NB-999 chỉ có tên hiển thị giống, không đủ căn cứ gộp.

**Diễn biến được cung cấp cho nhánh kiểm tra đóng phòng:**

- LH-101 được chuyển cùng giờ sang P-206; LH-102 được chuyển sang P-206 lúc 14:30–15:00 sau khi người bệnh đồng ý. Hai tác vụ hoàn tất trước 13:00.
- LH-106 được người bệnh xác nhận hủy; nhân viên hoàn tất tác vụ hủy riêng lúc 12:45. Không có khoản phải hoàn cho LH-106. Đây không phải hệ quả tự động của gộp hồ sơ.
- SD-503 đã được hủy, yêu cầu hoàn tiền có người phụ trách; nếu chưa chi xong thì còn ở danh sách sau đóng.
- Tại 13:00, SD-504 chưa hoàn tất tại chỗ. Đơn vị phụ trách phê duyệt lùi mốc đóng; phần việc tại chỗ kết thúc thực tế lúc 13:10.
- Nhóm XLKQ-02 nhận trách nhiệm KQ-504 và KQ-505. Kiểm tra xác nhận hết công việc tại chỗ và đủ các điều kiện khác lúc 13:15. Đây là mốc đóng thực tế trong nhánh này, không phải mốc áp dụng khi bỏ sót một tác vụ nêu trên.

**Nhánh điều chỉnh kết quả:** KQ-504 được phát hành phiên bản 1 lúc 14:00. Tên phòng trên phiếu ghi nhầm P-206 dù dữ liệu thực hiện gốc là P-204. Người có thẩm quyền yêu cầu sửa thông tin hành chính này; không thay đổi giá trị chuyên môn nào.

Các nhánh kiểm thử độc lập được khôi phục về dữ liệu trước hành động cần thử. Không cộng dồn khoản hoàn hoặc lần chuyển giữa các lần chạy. Nhánh gộp hồ sơ được kiểm tra trước tác vụ hủy LH-106; nhánh đóng phòng sử dụng toàn bộ diễn biến đã nêu.

### 9.2. Đầu ra hoàn chỉnh: sổ quyết định và điều kiện nghiệm thu KH-DP-01

Bảng sau là **sản phẩm đặc tả nghiệp vụ mẫu**, dùng các dữ kiện ở mục 9.1 để liên kết hành động, trạng thái đích và bằng chứng. Đây không phải nhật ký thao tác thật; không suy diễn khoản hoàn hay việc phát hành phiên bản 2 đã hoàn thành nếu tình huống chưa cung cấp xác nhận.

| Bước và điều kiện | Quyết định/hành động được phép | Trạng thái hoặc đầu ra phải kiểm chứng | Vai trò và bằng chứng |
|---|---|---|---|
| 1. Kế hoạch duyệt lúc 11:00 | Chặn khoảng sử dụng P-204 giao với từ 13:00; đến 12:00 chặn mọi phân công mới | Không nhận thêm lịch bất khả thi; lịch cũ vẫn tồn tại để xử lý | Quản trị danh mục thực thi sau duyệt; nhật ký mốc hiệu lực, phạm vi các kênh |
| 2. LH-101 chưa tiếp nhận, P-206 đủ điều kiện | Chuyển sang P-206 cùng giờ 13:30–14:00 | Vẫn một LH-101; không tạo lượt khám/chỉ định chỉ vì đổi phòng | Điều phối; lịch trước/sau và kiểm tra nguồn lực khi xác nhận |
| 3. LH-102 gặp LH-201 lúc 14:00–14:30 | Từ chối khung bị chiếm; chỉ xác nhận P-206 lúc 14:30–15:00 sau đồng ý | LH-201 không đổi; LH-102 giữ mã, đổi giờ có căn cứ; P-207 không phải đích DV-A | Điều phối; lý do xung đột, xác nhận đổi giờ, cập nhật hàng đợi liên quan |
| 4. NB-100D đã được xác minh là trùng NB-100 | Gộp định danh có truy vết; xử lý LH-106 bằng tác vụ hủy riêng đã xác nhận lúc 12:45 | Hai bản ghi lịch vẫn còn: LH-101 hiệu lực, LH-106 đã hủy; NB-999 không bị gộp | Quản trị định danh ghi liên kết mã cũ; điều phối ghi căn cứ hủy LH-106 |
| 5. SD-503 chưa thực hiện, được duyệt hủy | Hủy chỉ định; lập hoàn PT-503 là 180.000; hủy phân bổ dự kiến bảo hiểm 420.000 | Chỉ định hủy không đồng nghĩa đã hoàn; sau hoàn thành cơ sở giữ 0; không phát sinh chi 420.000 cho người bệnh | Đơn vị dịch vụ và tài chính theo quyền; liên kết chỉ định, phiếu thu, yêu cầu hoàn và trạng thái quyền lợi |
| 6. SD-504 còn cần phòng lúc 13:00 | Từ chối đóng, ghi ngoại lệ được duyệt; không tạo thêm phân công | Phòng chưa ngừng sử dụng; phần việc tại chỗ kết thúc thực tế 13:10, không sửa lùi giờ | Phụ trách đơn vị và người duyệt đóng; trạng thái thực hiện, quyết định lùi mốc |
| 7. Kiểm tra lúc 13:15 với đủ diễn biến đã cho | Xác nhận không còn việc cần phòng/lịch chưa xử lý; ghi P-204 ngừng sử dụng | KQ-504/KQ-505 thuộc XLKQ-02; kế hoạch còn nghĩa vụ sau đóng nếu tiền/kết quả chưa xong | Người duyệt đóng; xác nhận thực tế, bàn giao kết quả và danh sách tồn có chủ sở hữu |
| 8. KQ-504 phiên bản 1 phát hành lúc 14:00 ghi nhầm P-206 | Lập điều chỉnh hành chính về P-204; chỉ phát hành phiên bản 2 sau duyệt | Bản 1 giữ nguyên có dấu đã thay thế khi bản 2 hiệu lực; phòng thực hiện lịch sử vẫn P-204 | Người có quyền kết quả; giá trị trước/sau, căn cứ gốc, lý do, người sửa/duyệt, thời gian và nơi nhận cần cập nhật |
| 9. Sau đóng, tiền/kết quả còn theo dõi | Đối chiếu hoàn với PT-503, theo dõi phát hành/điều chỉnh và trạng thái nhận ở kênh liên quan | Chỉ kết thúc kế hoạch khi nghĩa vụ được xử lý hoặc có kết luận phê duyệt; không mở phòng vật lý chỉ để chờ chi tiền | Tài chính, XLKQ-02 và người phụ trách kế hoạch; bằng chứng từng nghĩa vụ, không chỉ tổng số dòng |

**Ba điểm phân tích thiết kế:**

1. **Tách trạng thái phòng khỏi kế hoạch và đối tượng con.** Nhờ vậy P-204 đóng thực tế lúc 13:15 mà kết quả, hoàn tiền vẫn được giao xử lý; không phải kết thúc giả LK-403/LK-404 để “dọn phòng”.
2. **Chuyển theo đối tượng và kiểm tra ở thời điểm xác nhận.** Giữ mã lịch và tham chiếu gốc giúp chống tạo bản sao, không chiếm chỗ LH-201 và không thay lịch sử thực hiện P-204 bằng P-206.
3. **Tách tiền thực nhận, nghĩa vụ và quyền lợi dự kiến.** Chỉ 180.000 đã thu mới là căn cứ hoàn cho người bệnh; 420.000 được giải phóng ở nhánh quyền lợi, tránh trả sai bên hoặc trả hai lần.

**Nhánh ngoại lệ có đầu ra xác định:** Khôi phục dữ liệu nhánh đóng nhưng bỏ hủy LH-106: dù P-204 không còn công việc tại chỗ sau 13:10, yêu cầu đóng 13:15 phải bị từ chối và nêu LH-106 ngày 21/08 còn chưa có phương án. Không tự chuyển sang P-206 vì tình huống chưa cho năng lực và chỗ trống ngày đó. Tương tự, gửi lại yêu cầu chuyển/hoàn sau mất phản hồi phải tham chiếu cùng nghiệp vụ, không tạo thêm bản ghi hay chi tiền lần hai.

## Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Thay mọi P-204 thành P-206 trong dữ liệu | Nhầm nơi dự kiến với nơi thực hiện; làm sai phiếu kết quả và công suất quá khứ | Chỉ đổi trường được phép của đối tượng chưa thực hiện; SD-504 đã thực hiện ở P-204 phải giữ P-204 |
| Tự đóng lúc 13:00 vì đã đến giờ cấu hình | Nhầm mốc dự kiến với xác nhận thực tế; bỏ rơi công việc SD-504 đang cần phòng | Kiểm tra điều kiện đóng và quyền duyệt; ghi ngoại lệ, giữ chặn mới, xác nhận mốc thực tế sau kiểm tra |
| Chỉ tìm lịch trong ngày hoặc chỉ nhìn phòng đang trống | Bỏ lịch tương lai và chỉ định không có lịch riêng; LH-106 bị lọt khỏi danh sách | Quét đối tượng theo loại/trạng thái và toàn khoảng ảnh hưởng, kể cả ngày 21/08; chặn đóng nếu chưa có phương án |
| Chọn P-207 chỉ vì đang hoạt động, hoặc chọn khung trống từ màn hình cũ | Chưa kiểm tra dịch vụ, tài nguyên và phiên bản; có thể chuyển DV-A vào phòng không phù hợp hoặc đặt trùng | Kiểm tra năng lực và toàn khoảng khi xác nhận; từ chối P-207 cho DV-A, trả xung đột LH-201 nhưng không lộ danh tính |
| Gộp NB-100D rồi xóa LH-106 như lịch thừa | Nhầm gộp người bệnh với gộp giao dịch; mất cam kết phục vụ và dấu vết hủy | Giữ hai mã lịch; liên kết mã hồ sơ cũ với NB-100; xử lý hủy/chuyển LH-106 bằng tác vụ riêng có căn cứ |
| Hủy SD-503 rồi hoàn 600.000 hoặc ghi đã hoàn ngay khi duyệt | Nhầm tổng giá với tiền thực thu và nhầm yêu cầu với tiền đã chi; sai số dư và sai bên chịu | Lập hoàn 180.000 từ PT-503, giải phóng 420.000 dự kiến bảo hiểm; chỉ ghi thành công khi có xác nhận giao dịch |
| Quản trị phòng sửa trực tiếp KQ-504 đã phát hành | Quyền cấu hình bị dùng sang quyền kết quả; mất bản phát hành và trách nhiệm sửa | Từ chối quyền vượt phạm vi; người có quyền lập bản 2, duyệt theo quy trình, giữ bản 1 và nhật ký giá trị trước/sau |
| Đánh dấu đã đồng ý đổi giờ chỉ vì đã gửi thông báo | Không phân biệt thông báo với xác nhận; người bệnh vẫn có thể đến giờ cũ | Ghi riêng trạng thái liên hệ, đồng ý và phương án dự kiến; chỉ xác nhận giờ mới theo chính sách đã công bố |

## Bài thực hành

Mỗi bài dùng **nhánh giả lập độc lập** của ngày 20/08/2026, UTC+07:00; khôi phục trạng thái trước hành động cần thử, không cộng dồn lần chuyển hay khoản hoàn giữa các bài. Quy ước lịch là [bắt đầu, kết thúc), không có thời gian chuẩn bị thêm. Các đề dưới đây nêu dữ kiện cần dùng và sản phẩm phải nộp.

### Bài 1. Phân biệt hai căn cứ chặn phân công

**Đầu vào:** KH-DP-01 được duyệt 11:00, chặn mọi khoảng P-204 giao từ 13:00 và ngừng nhận phân công mới từ 12:00. Ngay sau duyệt có yêu cầu đặt mới 12:50–13:20; lúc 12:05 có yêu cầu tạo phân công cho 12:20–12:40.

**Đầu ra:** Lập bảng hai yêu cầu, quyết định và căn cứ thời gian; nêu vì sao “phòng còn trống” không đủ để được nhận thêm việc. Không dùng cùng một căn cứ cho cả hai dòng.

### Bài 2. Chuyển lịch, chống trùng và gửi lại yêu cầu

**Đầu vào:** LH-101 ở P-204 13:30–14:00 và LH-102 14:00–14:30 đều chưa tiếp nhận. P-206 đủ năng lực DV-A, hoạt động 13:00–17:00, sức chứa một; LH-201 đã xác nhận tại đó 14:00–14:30, còn các khoảng 13:00–15:00 khác trống; nguồn lực chung sẵn sàng. P-207 chỉ làm DV-B. Người bệnh LH-102 chưa xác nhận đổi giờ.

**Đầu ra:** Ghi quyết định cho LH-101 cùng giờ và LH-102 tại 14:00–14:30; nêu điều kiện xác nhận phương án 14:30–15:00 và giới hạn thông tin trong thông báo xung đột. Bổ sung kết quả khi gửi lại cùng yêu cầu chuyển LH-101 sau mất phản hồi và những mã đối tượng không được tạo thêm.

### Bài 3. Gộp hồ sơ nhưng bảo toàn công việc

**Đầu vào:** Quản trị định danh có bằng chứng được duyệt rằng NB-100D/NB-100 là cùng người; NB-100 là chuẩn. LH-101 thuộc NB-100, LH-106 thuộc NB-100D đặt P-204 ngày 21/08 09:00–09:30. Chưa chạy hủy LH-106, không có lượt khám/chỉ định/thu tiền cho lịch đó. NB-999 chỉ trùng tên; chưa có dữ liệu phòng đích ngày 21/08.

**Đầu ra:** Mô tả số hồ sơ chuẩn và số bản ghi lịch sau gộp, liên kết mã cũ, trạng thái nghĩa vụ của LH-106 và cách xử lý NB-999. Nêu có hay không phát sinh thu/hoàn chỉ từ gộp định danh.

### Bài 4. Hủy dịch vụ có tiền thu và quyền lợi dự kiến

**Đầu vào:** SD-503 chưa thực hiện, giá 600.000; PT-503 thu người bệnh 180.000, bảo hiểm dự kiến 420.000 chưa gửi quyết toán/chưa nhận tiền. Đã duyệt hủy toàn bộ, không có phí hủy. Lần yêu cầu hoàn đầu mất phản hồi, nhân viên gửi lại cùng yêu cầu.

**Đầu ra:** Lập bảng phần người bệnh, bảo hiểm, cơ sở chịu trước/sau hủy; tính số hoàn, quyền lợi giải phóng và tiền cơ sở giữ sau hoàn thành. Mô tả trạng thái khi hoàn đang chờ/thất bại và điều kiện ngăn chi lần hai.

### Bài 5. Nghiệm thu đóng phòng với nhánh thiếu tác vụ

**Đầu vào:** Các tác vụ chuyển LH-101, LH-102 và hủy LH-106 12:45 trong nhánh đóng ở mục 9.1 đã xong; SD-503 đã hủy, hoàn có người phụ trách nhưng chưa xác nhận chi xong. SD-504 còn cần P-204 lúc 13:00, kết thúc tại chỗ 13:10; XLKQ-02 nhận KQ-504/KQ-505. Kiểm tra thực tế và các điều kiện khác đạt lúc 13:15. Lượt khám vẫn theo điều kiện kết thúc riêng.

**Đầu ra:** Viết kết luận tại 13:00 và 13:15, tách trạng thái phòng với kế hoạch và nghĩa vụ sau đóng. Sau đó khôi phục nhánh nhưng bỏ riêng tác vụ hủy LH-106, giữ các điều kiện khác: viết kết luận yêu cầu đóng 13:15 và lý do. Không mặc định mốc 13:15 luôn hợp lệ.

### Bài 6. Điều chỉnh kết quả sau đóng có phân quyền

**Đầu vào:** KQ-504 phiên bản 1 phát hành 14:00 ghi phòng P-206, nhưng dữ liệu thực hiện gốc là P-204. Người có thẩm quyền yêu cầu sửa thông tin hành chính, không đổi giá trị chuyên môn. Quản trị danh mục phòng thử sửa trực tiếp; người có quyền kết quả tiếp nhận yêu cầu. Bản 1 đã có thể được chuyển sang kênh nhận khác.

**Đầu ra:** Viết tiêu chí chấp nhận cho thao tác bị từ chối, dữ liệu phiên bản 2, bước duyệt/phát hành, hiển thị bản 1 và theo dõi cập nhật nơi nhận. Giải thích tại sao phòng ngừng hoạt động không biến nơi thực hiện thành P-206 và không ngăn người đủ quyền xử lý kết quả.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

### Đáp án bài 1. Hai quy tắc thời gian độc lập

Lịch 12:50–13:20 bị chặn vì giao với khoảng từ 13:00 phòng dự kiến không hoạt động. Phân công tạo lúc 12:05 cho 12:20–12:40 bị chặn vì đã qua mốc ngừng nhận phân công mới, dù kết thúc trước 13:00. “Phòng còn trống” không đồng nghĩa được nhận thêm việc.

| Yêu cầu | Kết quả | Căn cứ |
|---|---|---|
| Đặt ngay sau duyệt cho 12:50–13:20 | Từ chối | Khoảng sử dụng giao từ 13:00, dù thời điểm đặt trước 12:00 |
| Tạo phân công lúc 12:05 cho 12:20–12:40 | Từ chối | Thời điểm tạo đã qua mốc ngừng nhận mới 12:00, dù khoảng sử dụng kết thúc trước 13:00 |

Hai quy tắc bảo vệ hai rủi ro khác nhau: nhận lịch vượt khả năng phục vụ dự kiến và làm phát sinh thêm công việc trong giai đoạn xử lý tồn.

### Đáp án bài 2. Chuyển lịch không làm mất hoặc nhân đôi cam kết

LH-101 chuyển được sang P-206 lúc 13:30–14:00 nếu vẫn chưa tiếp nhận và kiểm tra cuối không có phát sinh. Không tạo lượt khám/chỉ định chỉ để chuyển phòng.

LH-102 không được chuyển vào 14:00–14:30 vì LH-201 chiếm đúng khoảng đó. Phản hồi cho biết xung đột phòng/nguồn lực và khoảng giờ, không tiết lộ thông tin người bệnh LH-201 cho người không có quyền.

14:30–15:00 không trùng LH-201 theo quy ước bài tập. Đây chỉ là đề xuất đến khi kiểm tra lại điều kiện nguồn lực, trạng thái lịch và ghi nhận đồng ý đổi giờ. Không hủy LH-201 để lấy chỗ cho LH-102; LH-201 nằm ngoài phạm vi chuyển. P-207 không hợp lệ cho DV-A dù còn trống.

Yêu cầu chuyển LH-101 gửi lại trả kết quả của cùng lần chuyển hoặc trạng thái hiện tại có liên kết; không tạo lịch sao chép hay chiếm thêm chỗ.

Không tạo lịch mới, lượt khám hay chỉ định chỉ vì gửi lại lệnh chuyển; mã LH-101 và lịch sử chuyển đủ để đối chiếu kết quả đã ghi. Nếu trạng thái vừa đổi trong lúc xác nhận thì từ chối bản cập nhật cũ và yêu cầu xử lý lại theo trạng thái thật.

### Đáp án bài 3. Gộp định danh, không gộp lịch

Ngay sau gộp trong bài 3, LH-106 vẫn là lịch hiệu lực tại P-204 vì chưa chạy tác vụ hủy. Gộp định danh không tự đổi trạng thái lịch.

Sau gộp có một hồ sơ chuẩn NB-100 nhưng vẫn **hai lịch riêng LH-101 và LH-106**. Mã cũ NB-100D có liên kết truy vết về hồ sơ chuẩn; các tham chiếu được giải quyết theo quy trình gộp có kiểm soát, không mất dữ liệu cũ.

LH-106 vẫn cần phương án đóng phòng riêng. Không có dữ liệu năng lực và lịch phòng đích ngày 21/08, nên không tự gán P-206 dựa trên khả năng trống ngày 20/08. Trong diễn biến đã cho, tác vụ hủy có xác nhận lúc 12:45 giải quyết nghĩa vụ này. Sau tác vụ ấy vẫn giữ hai bản ghi lịch: LH-101 còn hiệu lực ở phòng đích và LH-106 đã hủy; không xóa LH-106. NB-999 không được gộp chỉ vì trùng tên.

Gộp cần kiểm tra quyền truy cập và liên kết tài chính, chỉ định, kết quả nếu có. Không phát sinh thu/hoàn vì chỉ thay mã định danh chuẩn. Nếu hai hồ sơ có hai lịch thực sự trùng nhau, đó là xung đột cần xử lý riêng, không tự loại bỏ một lịch chỉ bằng thao tác gộp.

### Đáp án bài 4. Đối chiếu từng bên và từng trạng thái tiền

- Người bệnh được hoàn: **180.000 đồng**.
- Quyền lợi bảo hiểm dự kiến cần hủy/giải phóng: **420.000 đồng**, không phải tiền hoàn cho người bệnh.
- Tiền thực nhận từ bảo hiểm cần hoàn theo dữ kiện: **0 đồng**.
- Cơ sở còn giữ cho dịch vụ sau khi hoàn tiền thành công: **0 đồng**.

Trong lúc chờ hoàn, chỉ định đã hủy nhưng tài chính hiển thị “hoàn đang chờ”, không hiển thị đã hoàn đủ. Đối chiếu bằng mã PT-503 và yêu cầu hoàn, không chỉ bằng số tiền hoặc tên. Bấm lại không tạo thêm lần hoàn 180.000 đồng.

| Bên | Nghĩa vụ trước hủy | Nghĩa vụ sau hủy toàn bộ | Luồng cần thực hiện |
|---|---:|---:|---|
| Người bệnh | 180.000 | 0 | Hoàn 180.000 đã thu theo PT-503 |
| Bảo hiểm | 420.000 dự kiến | 0 | Hủy/giải phóng dự kiến 420.000; không có tiền đã nhận để hoàn |
| Cơ sở chịu | 0 | 0 | Không có hỗ trợ hay phí hủy trong dữ kiện |

Nếu hoàn thất bại, giữ SD-503 đã hủy và yêu cầu hoàn ở trạng thái lỗi/chờ xử lý có người phụ trách; không khôi phục dịch vụ để che chênh lệch. Gửi lại phải liên kết cùng yêu cầu hoàn, đối chiếu kết quả lần đầu trước khi chi, vì mất phản hồi không chứng minh tiền chưa được chuyển.

### Đáp án bài 5. Điều kiện đóng phải dựa trên toàn bộ nghĩa vụ

Tại 13:00, SD-504 còn phụ thuộc P-204 nên chưa đủ điều kiện đóng. Ghi ngoại lệ được duyệt, giữ chặn phân công mới và chưa xác nhận mốc đóng thực tế. Không sửa giờ kết thúc dịch vụ thành 12:59 để vượt điều kiện.

Sau 13:10, SD-504 không còn cần phòng vật lý; XLKQ-02 đã nhận KQ-504/KQ-505. Kết quả chờ không tự cản phòng đóng. Với các diễn biến còn lại đã hoàn tất và kiểm tra thực tế đạt, P-204 được ghi ngừng sử dụng lúc 13:15. Hoàn tiền chưa xong vẫn thuộc nghĩa vụ sau đóng. Vì khoản hoàn chưa xác nhận chi xong, kế hoạch còn nghĩa vụ sau đóng, không được ghi đã kết thúc toàn bộ.

Nếu bỏ tác vụ hủy LH-106 mà chưa có phương án khác, yêu cầu đóng 13:15 không đạt: vẫn có lịch tương lai ở phòng cũ. Hệ thống phải nêu rõ lịch còn tồn thay vì chỉ xác nhận phòng hiện không có người.

Lượt khám không tự kết thúc theo trạng thái phòng. Kết thúc từng lượt khám phải theo điều kiện riêng của lượt khám đó.

### Đáp án bài 6. Điều chỉnh có kiểm soát và truy vết nơi nhận

Giữ KQ-504 phiên bản 1 và dấu vết phát hành lúc 14:00. Người có quyền lập phiên bản 2, lý do “sửa thông tin hành chính về phòng thực hiện”, giá trị trước P-206, giá trị sau P-204, căn cứ dữ liệu gốc, người sửa, người duyệt và thời điểm tương ứng.

Chỉ phát hành phiên bản 2 sau duyệt theo quy trình. Phiên bản 1 được đánh dấu đã thay thế/điều chỉnh, không xóa hoặc âm thầm ghi đè. Kênh tra cứu phân biệt bản hiện hành với bản cũ, chỉ người đủ quyền được xem lịch sử. Nếu bản cũ đã được chuyển ra nơi khác, theo dõi nơi nhận để cập nhật bản thay thế theo quy trình được phép; sửa hệ thống nguồn không có nghĩa mọi nơi đã cập nhật.

Phiên bản 2 vẫn ghi P-204 là nơi thực hiện trong quá khứ. Phòng đã ngừng không cản người có thẩm quyền hoàn tất/điều chỉnh kết quả, cũng không cho phép quản trị danh mục phòng tự sửa phiếu.

Tiêu chí chấp nhận: **Given** tài khoản chỉ có quyền quản trị phòng, **When** sửa trực tiếp KQ-504, **Then** bị từ chối và không đổi bản đã phát hành. **Given** yêu cầu sửa được tiếp nhận đúng thẩm quyền, **When** phiên bản 2 được duyệt/phát hành, **Then** kênh tra cứu đánh dấu bản hiện hành, giữ bản cũ và ghi nhận tác vụ cập nhật nơi đã nhận. Phân quyền và lưu vết giúp người dùng phân biệt chỉnh sửa hành chính với việc đổi nơi thực hiện thật.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao trạng thái “phòng không hoạt động” không đủ để quyết định xóa mã phòng khỏi dữ liệu lịch sử?
2. Một lịch hẹn đã chuyển phòng có đồng nghĩa toàn bộ chỉ định của lượt khám đã chuyển không? Vì sao?
3. Kết quả còn chờ duyệt khác công việc vẫn cần phòng vật lý ở điểm nào khi xét điều kiện đóng?
4. Vì sao phần bảo hiểm dự kiến chịu không thể được gọi là tiền cơ sở đã thu?
5. Bàn giao kết quả cho đơn vị mới có tự cho điều phối viên quyền đọc mọi kết quả không?
6. Tại sao danh sách ảnh hưởng lập lúc duyệt kế hoạch vẫn phải được kiểm tra lại trước khi ghi nhận chuyển?
7. Nếu hủy kế hoạch đóng sau khi đã chuyển một số lịch, có nên tự kéo mọi lịch về phòng cũ không?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Không xóa vì mã phòng còn chỉ nơi thực hiện, lý do thay đổi và dữ liệu báo cáo quá khứ. Ngừng được chọn cho công việc mới không đồng nghĩa tham chiếu lịch sử không còn giá trị.
2. Không. Một lượt khám có thể có nhiều chỉ định ở nhiều trạng thái và địa điểm; phải quyết định riêng phần chưa làm, phần đang làm và phần đã hoàn tất.
3. Công việc cần phòng vật lý cản việc ngừng sử dụng thực tế. Kết quả chờ duyệt có thể tiếp tục sau đóng nếu phần việc tại chỗ đã xong và có người nhận trách nhiệm, quyền truy cập, theo dõi tiến độ.
4. Vì đây là phân bổ nghĩa vụ chưa chắc đã được chấp nhận hay chi trả. Tiền thực thu chỉ được ghi nhận từ giao dịch đã xác nhận, tránh hoàn sai nguồn tiền hoặc sai người nhận.
5. Không. Trách nhiệm xử lý và quyền đọc là hai việc cần cấp theo nhiệm vụ, phạm vi và đối tượng; điều phối có thể chỉ cần mã và trạng thái công việc, không cần giá trị kết quả.
6. Vì người bệnh có thể vừa được tiếp nhận, chỉ định bắt đầu hoặc chỗ đích đã bị chiếm sau khi lập danh sách. Kiểm tra trạng thái, phiên bản và tài nguyên tại lúc ghi nhận ngăn cập nhật từ dữ liệu cũ.
7. Không. Người bệnh có thể đã đồng ý giờ/phòng mới, và nơi mới đã nhận việc. Hủy kế hoạch cần quyết định riêng cho các lịch đã chuyển và giữ lịch sử, không hoàn tác hàng loạt theo trạng thái danh mục.

</details>

## 10. Tiêu chí nghiệm thu trọng yếu

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| DP-01 | Đặt mới phòng cũ qua từng kênh sau hiệu lực chặn | Bị từ chối theo quy tắc, không chỉ ẩn trên một màn hình |
| DP-02 | Lịch bắt đầu trước nhưng kết thúc sau mốc đóng | Nhận diện giao khoảng không hoạt động |
| DP-03 | Chuyển vào khung đã có lịch của phòng đích | Bị chặn; lịch nguồn không mất; lịch đích cũ không đổi |
| DP-04 | Phòng trống nhưng không đáp ứng dịch vụ | Không gợi ý/xác nhận như phòng thay thế hợp lệ |
| DP-05 | Chỉ định bắt đầu trong lúc điều phối | Từ chối cập nhật từ dữ liệu cũ; xử lý lại theo trạng thái mới |
| DP-06 | Gộp NB-100D | Giữ hai lịch, liên kết mã cũ, không tự giải quyết việc chuyển phòng |
| DP-07 | Hủy SD-503 đã thu tiền | Hoàn đúng 180.000, xử lý riêng quyền lợi 420.000, có trạng thái hoàn rõ ràng |
| DP-08 | Gửi lại cùng yêu cầu chuyển/hoàn | Không tạo trùng đối tượng hoặc giao dịch |
| DP-09 | SD-504 còn cần phòng tại 13:00 | Không ghi đã đóng; có ngoại lệ và người chịu trách nhiệm |
| DP-10 | Hoàn tất tại chỗ, kết quả có người nhận | Có thể đóng nếu mọi điều kiện khác đạt; không mất hàng đợi kết quả |
| DP-11 | Điều chỉnh KQ-504 sau đóng phòng | Phiên bản mới được duyệt, giữ bản cũ và dấu vết thay thế |
| DP-12 | Điều phối lịch thử sửa kết quả/khoản bảo hiểm | Bị từ chối; quyền chuyển lịch không mở rộng sang quyền khác |
| DP-13 | Tra cứu báo cáo quá khứ | P-204 vẫn đúng vai trò lịch sử, không đổi thành P-206 |
| DP-14 | Một dòng chuyển hàng loạt lỗi đồng bộ | Báo dòng lỗi và nghĩa vụ xử lý; không báo cả lô hoàn tất |
| DP-15 | Chưa xác nhận đổi giờ hoặc không liên hệ được | Không đánh dấu đã đồng ý; có trạng thái theo dõi và đầu mối |
| DP-16 | LH-106 chưa có phương án nhưng yêu cầu đóng | Từ chối kết luận đủ điều kiện, chỉ rõ lịch tương lai còn tồn |

Dữ liệu kiểm thử phải giả lập. Không sao chép hồ sơ thật vào môi trường thử chỉ để có danh sách phòng đông lịch. Với kiểm tra quyền, xác minh cả điều hệ thống cho phép và điều phải từ chối.

## Checklist nghiệm thu

- [ ] Định danh đúng phòng vật lý và ba mốc thời gian; không ngừng nhầm khoa, dịch vụ hoặc tài nguyên dùng chung.
- [ ] Danh sách ảnh hưởng có lịch tương lai, lượt khám, chỉ định không có lịch riêng, kết quả và tài chính; tổng theo loại đối tượng, không đếm trùng người bệnh.
- [ ] Mọi kênh nhận lịch áp dụng cả chặn giao khoảng đóng và chặn nhận phân công mới; đã thử lịch bắt đầu trước nhưng kết thúc sau mốc đóng.
- [ ] Phòng đích có năng lực, nguồn lực và đủ toàn khoảng; kiểm tra lại lúc xác nhận, không làm mất chỗ nguồn khi chuyển thất bại.
- [ ] Gộp NB-100D giữ liên kết mã cũ và hai bản ghi lịch; NB-999 không bị gộp do trùng tên; LH-106 được xử lý riêng.
- [ ] SD-503 hủy có căn cứ; 180.000 hoàn theo PT-503, 420.000 giải phóng dự kiến bảo hiểm; trạng thái chờ/thất bại/thành công phân biệt và chống chi lặp.
- [ ] Tài khoản điều phối và quản trị phòng bị từ chối sửa kết quả/quyền lợi vượt phạm vi; bàn giao không tự mở rộng quyền đọc.
- [ ] KQ-504 có giá trị trước/sau, người sửa/duyệt, lý do, phiên bản và dấu vết nơi nhận; không ghi đè bản 1 hoặc đổi nơi thực hiện lịch sử.
- [ ] Xác nhận đóng bị chặn nếu còn SD-504 cần phòng hoặc LH-106 chưa có phương án; mốc 13:15 chỉ hợp lệ với đầy đủ diễn biến được cung cấp.
- [ ] Gửi lại yêu cầu và lỗi đồng bộ có kết quả từng đối tượng; nghĩa vụ sau đóng có người nhận và được đối chiếu trước khi kết thúc kế hoạch.

## 11. Đối chiếu sau đóng và bài học cốt lõi

Đối chiếu theo từng loại đối tượng, không chỉ tổng số dòng đã chạy:

- Lịch ban đầu và phát sinh hợp lệ được giải thích bằng các nhóm không chồng lặp: chuyển cùng giờ, đổi giờ, hủy, đã phục vụ hoặc còn chờ.
- Chỉ định chưa hoàn tất có trạng thái thực tế và người phụ trách; không rơi khỏi hàng đợi vì phòng không còn hoạt động.
- Kết quả chờ và kết quả điều chỉnh tìm được từ lượt khám, mã chỉ định và hồ sơ chuẩn.
- Tiền thu, tiền hoàn, nghĩa vụ còn lại và quyền lợi từng bên khớp giao dịch gốc; không bù trừ giữa các người bệnh hoặc các ca độc lập.
- Thay đổi sau danh sách ban đầu có căn cứ; chênh lệch không được che bằng sửa số tổng.
- Việc còn tồn có chủ sở hữu và hạn xử lý; kế hoạch chỉ kết thúc khi nghĩa vụ đã được xử lý hoặc có kết luận được phê duyệt theo quy trình.

Một thiết kế tốt không tìm cách làm danh sách P-204 rỗng bằng mọi giá. Nó chứng minh công việc tương lai có đường đi hợp lệ, công việc hiện tại không bị bỏ rơi, lịch sử vẫn đúng, tiền và quyền lợi không sai bên, mọi thay đổi quan trọng đều truy vết được.

## Tài liệu tham khảo

Các nguồn dưới đây đã được đối chiếu trên trang chính thức HL7. Bài chọn **FHIR R4, phiên bản 4.0.1** làm tài liệu tra cứu khái niệm và liên kết dữ liệu, không coi đây là phiên bản mới nhất hay yêu cầu triển khai bắt buộc. Quy tắc đóng phòng, thẩm quyền phê duyệt, số tiền và phân bổ bảo hiểm trong tình huống là thiết kế giả lập; FHIR không thay thế chính sách cơ sở, quy định áp dụng hoặc thỏa thuận thanh toán.

1. [HL7 FHIR R4 — Location](https://hl7.org/fhir/R4/location.html): Tra cứu phạm vi địa điểm vật lý, quan hệ với đơn vị tổ chức, mã định danh, trạng thái và thông tin thời gian hoạt động; hữu ích khi tách phòng khỏi khoa và giữ tham chiếu phòng cũ.
2. [HL7 FHIR R4 — Appointment](https://hl7.org/fhir/R4/appointment.html): Tra cứu lịch hẹn, tài nguyên tham gia và kiểm tra khả dụng; phần quy trình đặt lịch nhấn mạnh khoảng trống hiển thị chưa bảo đảm yêu cầu đặt được chấp nhận.
3. [HL7 FHIR R4 — ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html): Tra cứu đối tượng yêu cầu dịch vụ và trạng thái, phục vụ phân biệt chỉ định với lịch hẹn, công việc thực hiện và báo cáo kết quả.
4. [HL7 FHIR R4 — DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html): Tra cứu báo cáo kết quả, liên kết yêu cầu và phần Diagnostic Report Status về xử lý báo cáo cập nhật; hỗ trợ phân tích trách nhiệm kết quả sau khi phòng đóng.
5. [HL7 FHIR R4 — Patient, Patient record linking](https://hl7.org/fhir/R4/patient.html): Tra cứu liên kết hồ sơ cùng người, đặc biệt mục Duplicate Patient records và liên kết replaced-by/replaces; không coi tên giống nhau là bằng chứng đủ để gộp.
6. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): Tra cứu tác nhân, hoạt động, đối tượng/phiên bản liên quan khi tạo hoặc sửa tài nguyên; dùng làm điểm đối chiếu yêu cầu lưu vết, không thay thế quy trình phân quyền và phê duyệt tại cơ sở.
