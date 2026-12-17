# Xác định hành vi khi xác nhận trả tiền đến sau lúc giữ chỗ hết hạn

> **Trọng tâm bài học:** Quyết định xử lý khoản tiền được xác minh sau hạn giữ bằng bằng chứng về cam kết bán, quyền hàng hiện hành và nghĩa vụ tài chính. **Nguyên tắc cốt lõi:** Tiền thật phải được xử lý đến cùng nhưng không hồi sinh quyền giữ cũ, tước quyền người khác hoặc cho phục hồi và hoàn toàn bộ cùng thắng.

## Mục tiêu học tập

- Phân biệt thời điểm thu tại nguồn, nhận thông báo, hết quyền tạm và chốt chấp nhận đơn.
- Thiết kế ma trận quyết định cho đơn đã chấp nhận, chưa chấp nhận, phục hồi có điều kiện và dừng xử lý tiền.
- Kiểm chứng quyền hàng mới, ưu đãi và xác nhận khách trước khi sử dụng khoản thu cho phương án phục hồi.
- Tính nghĩa vụ hoàn, phần đang xử lý và thu ròng theo đúng khoản thu, không cộng các nhánh độc lập.
- Viết tiêu chí nghiệm thu chống áp dụng lặp, cạnh tranh phục hồi–hoàn và tác vụ hết hạn cũ.

Khách đã thấy ngân hàng báo trừ tiền nhưng cửa hàng vừa giải phóng lượt giữ sản phẩm cuối. Vài giây sau, một khách khác giữ được sản phẩm đó. Đến lúc thông báo thanh toán đến, hệ thống phải quyết định tiếp tục đơn cũ, thử lấy lại hàng, đề nghị phương án khác hay trả lại tiền. Chỉ nhìn nhãn “thanh toán thành công” sẽ không trả lời được câu hỏi này.

Bài học tập trung vào **quyết định nghiệp vụ ở ranh giới giữa quyền giữ hàng, cam kết bán và kết quả tiền**. Thông báo muộn có thể xác nhận một khoản thu thật, nhưng không tự tạo lại quyền hàng đã hết. Ngược lại, một tác vụ hết hạn chạy muộn cũng không được phá quyền hàng đã chuyển hợp lệ sang đơn được chấp nhận.

Các mã, số tiền, thời điểm và thời hạn dưới đây là dữ kiện giả định để phân tích. Khi áp dụng thực tế, phải chốt chính sách của nhà bán và ý nghĩa từng kết quả do đối tác trả về; không dùng một khoảng thời gian mẫu làm quy tắc chung cho mọi phương thức thanh toán.

## 1. Xác định chính xác điều gì đã đến muộn

### 1.1. “Trả tiền” không phải một sự kiện duy nhất

Một hành trình thanh toán có nhiều đối tượng với ý nghĩa khác nhau:

| Thông tin vừa nhận | Điều có thể kết luận nếu nguồn hợp lệ | Điều chưa được tự kết luận |
| :--- | :--- | :--- |
| Khách quay lại trang cảm ơn | Trình duyệt đã đi qua một nhánh điều hướng | Đã có khoản thu thành công |
| Phiên thanh toán được tạo | Có một phiên hoặc yêu cầu phục vụ thanh toán | Khách đã trả, đơn đã được chấp nhận |
| Khách hoàn thành một bước xác thực | Bước đó đã hoàn thành theo nguồn xác nhận | Toàn bộ giao dịch đã thu xong |
| Có quyền thu hoặc tiền đang được giữ hạn mức | Có một quyền tài chính theo điều kiện của phương thức | Nhà bán đã thu tiền, hoặc có quyền hàng để giao |
| Khoản thu được xác minh thành công | Có tiền đã thu thuộc đúng giao dịch và số tiền | Tồn còn đủ, mã ưu đãi còn hiệu lực, đơn chắc chắn được chấp nhận |
| Khách gửi ảnh báo trừ tiền | Có thông tin khách cung cấp để hỗ trợ tra cứu | Đây là bằng chứng có thẩm quyền để thu lần nữa, giao hàng hoặc hoàn tiền |
| Thông báo đối tác đến trễ | Có một thông báo cần đối chiếu với giao dịch nguồn | Thời điểm nhận là thời điểm giao dịch thật sự xảy ra |

Phân tích phải dùng tên đúng: **khoản thu**, **quyền thu**, **lần thử**, **thông báo** và **ý định mua**. Nếu giao dịch chỉ được cấp quyền thu nhưng chưa thu, việc cần làm có thể là hủy hoặc giải phóng quyền đó, không phải lập một khoản hoàn tiền đã thu.

### 1.2. Bốn tình huống dễ bị gọi chung là “tiền muộn”

1. **Tiền đã được thu trước hạn, thông báo đến sau hạn.** Cần ghi nhận sự thật tiền, nhưng phải kiểm tra có quyết định chấp nhận đơn trước hạn hay chưa. Thời điểm của đối tác không tự sửa lại kết quả cạnh tranh hàng ở cửa hàng.
2. **Tiền thực sự được thu sau hạn.** Quyền hàng cũ có thể đã mất. Cần một quyết định phục hồi hoặc xử lý tiền, không tự hồi sinh lượt giữ cũ.
3. **Đơn đã được chấp nhận trước hạn, thông báo bổ sung đến sau.** Đây có thể chỉ là hoàn thiện bằng chứng cho quyết định đã có. Không giải phóng quyền đã chuyển sang đơn chỉ vì đồng hồ giữ tạm cũ hết.
4. **Khách thấy trừ tiền nhưng chưa xác định được kết quả tại nguồn.** Cần tra cứu và giữ một hồ sơ chưa rõ. Không biến thiếu phản hồi thành “chưa thu” hay “thu thất bại” để cho khách trả tiếp không kiểm soát.

Hai sự kiện cùng đến sau hạn có thể đòi hỏi hành vi trái ngược nhau. Vì vậy, đặc tả phải nêu **trạng thái trước sự kiện và bằng chứng đang có**, không chỉ viết một quy tắc “nếu thanh toán thành công thì xác nhận đơn”.

## 2. Chốt hợp đồng giữ hàng và ranh giới chấp nhận đơn

### 2.1. Quyền giữ tạm khác lời hứa giao hàng

Một bản giữ tạm cần trả lời được:

- Quyền thuộc lần xác nhận mua, khách hoặc phiên nào?
- Phạm vi gồm những dòng, biến thể, số lượng và nguồn hàng nào?
- Có hiệu lực từ lúc nào, hết hiệu lực theo điều kiện nào?
- Đồng hồ hoặc nguồn quyết định nào có thẩm quyền?
- Sự kiện nào chuyển nó sang quyền bảo vệ một đơn đã được chấp nhận?
- Khi hết hạn, hết **quyền tạm** hay cả **cam kết bán đã tồn tại**?

Không được dùng cùng một nhãn `EXPIRED` cho tất cả trường hợp mà không chỉ rõ đối tượng. Hết phiên thanh toán, hết báo giá và hết quyền giữ tồn có thể là ba mốc khác nhau.

### 2.2. Ba mô hình cần phân biệt

| Mô hình của cửa hàng | Quyền hàng sau khi đơn được chấp nhận | Ý nghĩa của khoản thu đến muộn |
| :--- | :--- | :--- |
| Chỉ chấp nhận sau khi đủ điều kiện tiền và hàng | Quyền tạm phải được chuyển hợp lệ tại điểm chấp nhận | Nếu chưa từng chấp nhận, tiền đến không bảo đảm còn hàng |
| Chấp nhận đơn trước, cho trả tiền sau trong hạn | Có quyền bảo vệ theo đơn và quy tắc hủy riêng | Phải xét hạn thanh toán và quyết định hủy của đơn, không chỉ hạn giữ checkout |
| Chấp nhận đơn chờ hàng hoặc đặt trước | Cam kết gắn nguồn tương lai hoặc hạn mức nhận chờ | Không có tồn vật lý ngay có thể hợp lệ, nhưng phải nằm trong chính sách đã được khách xác nhận |

Mỗi mô hình có thể dùng một mã đơn từ sớm để theo dõi. **Sự tồn tại của mã đơn không chứng minh đã hình thành cam kết bán.** Nếu mã đó mới là hồ sơ tiếp nhận hoặc chờ quyết định, màn hình và thông báo phải nói đúng ý nghĩa.

### 2.3. Quy tắc ranh giới phải kiểm thử được

Ví dụ một chính sách giả định:

- Quyền giữ tạm có hiệu lực trong khoảng từ `created_at` đến trước `expires_at`.
- Tại đúng `expires_at`, nếu chưa có quyết định chuyển quyền hợp lệ, quyền tạm không còn đủ điều kiện dùng để chấp nhận đơn.
- Tác vụ dọn dẹp có thể ghi nhận việc hết hạn sau đó; thời điểm tác vụ chạy không kéo dài hiệu lực.
- Một quyết định chấp nhận có hiệu lực đã chuyển quyền sang đơn phải được bảo vệ khỏi tác vụ dọn quyền tạm cũ.

Đó là một lựa chọn chính sách, không phải quy ước bắt buộc của mọi hệ thống. Nhà bán có thể có khoảng đệm hoặc cửa quyết định khác, nhưng phải định nghĩa rõ phạm vi, người có quyền sử dụng, giới hạn nguồn và tác động đến thông điệp gửi khách. Không thể vừa nói “giữ chắc đến 10:10” vừa cho tác vụ dọn chạy lúc nào thì khách còn quyền đến lúc ấy.

## 3. Giữ riêng các mốc thời gian và bằng chứng

### 3.1. Các mốc không thể thay thế nhau

| Mốc | Câu hỏi được trả lời | Giới hạn |
| :--- | :--- | :--- |
| Thời điểm khách xác nhận mua | Khách đồng ý với bản giỏ và điều kiện nào? | Không chứng minh điều kiện hàng đã được cấp quyền |
| Thời điểm cấp quyền giữ | Quyền hàng bắt đầu từ khi nào? | Không chứng minh đã thu tiền |
| Hạn hiệu lực quyền giữ | Đến mốc nào có thể dùng quyền theo chính sách? | Không phải thời gian đã hủy quyền thu tiền |
| Thời điểm khoản thu tại nguồn | Nguồn ghi nhận khoản thu có hiệu lực lúc nào? | Không tự tạo quyết định giữ hoặc nhận đơn ở nhà bán |
| Thời điểm cửa hàng nhận thông báo | Cửa hàng có dữ liệu để xử lý lúc nào? | Có thể trễ, lặp hoặc sai thứ tự |
| Thời điểm kiểm tra và quyết định | Khi nào điều kiện được kiểm lại và chốt kết quả? | Phải gắn bằng chứng, phiên bản và đối tượng cụ thể |
| Thời điểm khách nhận kết quả | Khách được biết điều gì khi nào? | Không dùng để sửa lịch sử quyền và tiền |

Phải thống nhất múi giờ và độ chính xác đủ cho quy tắc ranh giới. Nếu nguồn chỉ cung cấp một thời điểm làm tròn theo phút, không được dùng nó để chứng minh một cuộc cạnh tranh ở mức giây mà không có bằng chứng khác.

### 3.2. Ưu tiên sự thật có thẩm quyền, không ưu tiên thông báo đến trước

Một thông báo “thành công” chỉ được dùng sau khi xác minh nguồn, tài khoản nhận, giao dịch, số tiền, tiền tệ và quan hệ với lần mua cần xử lý. Hai thông báo khác mã có thể nói về cùng một khoản thu. Một thông báo cũ có thể đến sau kết quả cuối đã được ghi nhận.

Về hàng, cần đọc trạng thái quyền hiện hành hoặc kết quả quyết định có thẩm quyền. Bản tồn đã hiển thị cho khách trước đó không đủ để thu hồi hàng khỏi người đang giữ hợp lệ.

Đối với tranh chấp thời điểm, nên đặt câu hỏi theo bằng chứng:

- Có quyết định chấp nhận hoặc chuyển quyền nào đã có hiệu lực trước khi quyền tạm hết không?
- Có một thay đổi đã chốt nhưng phản hồi bị mất không?
- Phần hàng đang tranh chấp hiện thuộc quyền nào và quyền đó còn hiệu lực không?
- Thông tin mới là bản lặp, sự thật mới hay đính chính có thẩm quyền?

Chỉ dựa vào câu “ngân hàng ghi nhận sớm hơn” sẽ bỏ qua ranh giới cam kết của cửa hàng. Chỉ dựa vào câu “webhook đến sau” cũng có thể bỏ qua một đơn đã được chấp nhận hợp lệ từ trước.

## 4. Ma trận quyết định khi có kết quả tiền đến sau hạn

Trước khi chọn hành vi, phân loại đồng thời **đơn**, **quyền hàng** và **tiền**.

| Bằng chứng về cam kết và hàng | Bằng chứng về tiền | Hành vi nghiệp vụ phù hợp | Không được làm |
| :--- | :--- | :--- | :--- |
| Đã chấp nhận đơn; quyền theo đơn còn hợp lệ | Khoản thu đúng đã được ghi nhận trước đó | Bổ sung hoặc đối chiếu bằng chứng, trả kết quả hiện tại | Thu lại hoặc tạo đơn khác |
| Đã chấp nhận đơn; quyền theo đơn còn hợp lệ | Có kết quả thu mới cần xác minh | Cập nhật đúng giao dịch, kiểm tra nghĩa vụ còn thiếu | Cho tác vụ hết hạn tạm nhả hàng của đơn |
| Chưa chấp nhận; quyền tạm hết | Chỉ có quyền thu, chưa thu | Quyết định thử cấp quyền hàng mới hoặc hủy quyền thu theo chính sách | Ghi đã hoàn tiền khi chưa từng thu |
| Chưa chấp nhận; quyền tạm hết; chưa biết nguồn mới | Thu thành công đúng số tiền | Mở hồ sơ xử lý tiền muộn; kiểm tra khả năng phục hồi nếu chính sách cho phép | Hứa giao trước khi có quyền mới |
| Chưa chấp nhận; không còn đủ hàng hợp lệ | Thu thành công | Không chấp nhận đơn gốc; lập nghĩa vụ hoàn hoặc phương án khách đồng ý | Lấy hàng của khách khác hoặc ép giao thiếu |
| Quyết định dừng và hoàn đã có hiệu lực | Thông báo thu thành công lặp | Gắn lại đúng khoản thu, tiếp tục nghĩa vụ đang có | Tạo nghĩa vụ hoàn lần hai |
| Chưa xác định được đơn đã chấp nhận hay chưa | Thu thành công | Tra cứu, chặn tác động lặp và giữ trạng thái chưa rõ có người xử lý | Mặc định tạo đơn mới hoặc tự hoàn trong khi đơn đang được thực hiện |
| Đã hủy đơn theo quyết định hợp lệ | Thu đến sau hủy | Giữ quyết định hủy, xử lý khoản thu theo nghĩa vụ sau hủy | Tự mở lại đơn vì có tiền |
| Đơn và hàng rõ nhưng số tiền/tiền tệ không khớp | Kết quả thu có thật | Mở ngoại lệ tiền và quyết định có thẩm quyền | Ép số liệu khớp hoặc dùng tiền của lần mua khác |

“Phù hợp” không có nghĩa có thể chọn tùy người. Mỗi dòng cần được cụ thể hóa thành chính sách của nhà bán, giới hạn tự động, điều kiện chấp thuận của khách và trách nhiệm xử lý ngoại lệ.

## 5. Thiết kế luồng xử lý không tạo thêm hàng hoặc tiền

### 5.1. Bảy bước của luồng tham chiếu

1. **Nhận diện khoản tiền:** liên kết thông báo với giao dịch nguồn, lần thử và ý định mua; kiểm tra có phải thông tin đã xử lý không.
2. **Xác minh kết quả:** phân biệt đang xử lý, quyền thu, thu thành công, thất bại cuối cùng và chưa rõ; không lấy điều hướng trình duyệt làm nguồn duy nhất.
3. **Tra cứu quyết định đã chốt:** đơn đã được chấp nhận, từ chối, dừng, hủy hoặc đang phục hồi? Có quyết định nào mất phản hồi không?
4. **Đọc quyền và điều kiện hiện hành:** quyền tạm cũ có thực sự hết không; đã chuyển sang đơn chưa; nếu thử phục hồi thì nguồn hàng, ưu đãi và điều kiện giao còn đáp ứng không?
5. **Chốt đúng một hướng hiệu lực:** giữ đơn đã nhận, phục hồi có điều kiện, chờ khách quyết định hoặc dừng và xử lý tiền. Các tác động cạnh tranh phải cùng nhận biết hướng này.
6. **Thực hiện và theo dõi nghĩa vụ:** cấp quyền mới hoặc lập nghĩa vụ hoàn/hủy quyền thu; các lần thử tiếp theo gắn cùng nghĩa vụ, không nhân đôi nó.
7. **Phản hồi bằng trạng thái thật:** thông báo đã nhận tiền nhưng chưa chấp nhận đơn nếu đó là sự thật; chỉ nói hoàn thành công khi có bằng chứng kết quả.

Có thể hình dung các cửa quyết định như sau:

```mermaid
flowchart TD
    A["Xác minh và liên kết kết quả tiền"] --> B{"Tra được quyết định có hiệu lực?"}
    B -- "Đã chấp nhận" --> C["Đối chiếu khoản thu và bảo vệ quyền theo đơn"]
    B -- "Đã dừng hoặc hủy" --> D["Theo nghĩa vụ tiền của quyết định đã khóa"]
    B -- "Chưa rõ" --> E["Tra cứu và bảo vệ tác động đang chờ"]
    B -- "Chưa chấp nhận" --> F{"Quyền tạm còn hợp lệ?"}
    F -- "Có" --> G["Kiểm đủ điều kiện tại cửa chấp nhận"]
    F -- "Không" --> H{"Chính sách cho thử phục hồi?"}
    H -- "Không" --> I["Chốt dừng và xử lý nghĩa vụ tiền"]
    H -- "Có" --> J{"Cấp đủ quyền mới đúng điều kiện gốc?"}
    J -- "Có" --> K["Chốt một hướng và chuyển quyền mới sang đơn"]
    J -- "Không" --> L{"Có phương án đổi được phép?"}
    L -- "Có" --> M["Xin xác nhận khách rồi kiểm lại quyền và tiền"]
    L -- "Không" --> I
    M --> N["Chốt chấp nhận hoặc dừng có căn cứ; không chạy hai hướng"]
```

Sơ đồ không cho phép bỏ qua điểm chốt chỉ vì đường xử lý thu tiền đang chạy nhanh hơn đường hết hạn. Bằng chứng hàng, tiền và quyết định phải hội tụ về cùng một kết quả nghiệp vụ.

### 5.2. Kết quả chưa rõ cần có trạng thái riêng

Nếu yêu cầu cấp quyền mới bị mất phản hồi, không được cấp tiếp bằng một danh tính mới. Nếu yêu cầu hoàn bị mất phản hồi, không được mặc định thất bại rồi hoàn thêm.

Hồ sơ chưa rõ tối thiểu cần có:

- Đối tượng và tác động đang cần làm rõ.
- Tham chiếu yêu cầu đã gửi và bằng chứng đã nhận.
- Phần lượng hoặc tiền đang được bảo vệ trong lúc chờ.
- Cách tra cứu hoặc đối soát và người chịu trách nhiệm.
- Thông điệp cho khách không khẳng định vượt bằng chứng.
- Điều kiện chuyển sang quyết định tiếp theo, kể cả trường hợp cần can thiệp.

Không nên gộp “chưa có phản hồi” với “không có quyền”. Điều đó dễ khiến vừa có quyền giữ mới đang tồn tại, vừa tạo nghĩa vụ hoàn độc lập, rồi sau đó cả hai nhánh đều thành công.

## 6. Phục hồi đơn bằng quyền mới, không lùi đồng hồ giữ cũ

### 6.1. Điều kiện tối thiểu để được phục hồi tự động

Nhà bán có thể cho phép cố gắng hoàn tất lần mua gốc sau khi nhận tiền muộn, nhưng cần công bố rõ điều kiện. Một lựa chọn hợp lý phải kiểm tra ít nhất:

1. Chưa có quyết định dừng, hủy hoặc hoàn nào khóa hướng xử lý của lần mua.
2. Có thể cấp đủ quyền hàng mới trên các nguồn đủ điều kiện mà không xâm phạm quyền của người khác.
3. Nội dung khách đã xác nhận vẫn là căn cứ hợp lệ: đúng biến thể, số lượng, giá, phí và cam kết giao.
4. Quyền dùng ưu đãi còn hợp lệ hoặc nhà bán có chính sách tự chịu phần chênh lệch đã được phép; không tự lấy lượt mã của khách khác.
5. Khoản thu thật liên kết được với lần mua, đúng tiền tệ, đúng số tiền và còn được phép dùng cho nghĩa vụ này.
6. Hướng phục hồi có điểm chốt và cách bù nếu chỉ cấp được một phần quyền mới.
7. Khách được thông báo kết quả thực tế, không bị thu thêm ngoài cam kết.

Một cửa kiểm tra tồn dương chưa đủ. Nếu quyền ưu đãi cuối đã được người khác dùng, hệ thống không thể âm thầm tăng tổng tiền khách phải trả để ép đơn đi tiếp.

### 6.2. Quyền mới cần định danh và lịch sử riêng

Ví dụ `H-OLD` đã hết, sau đó `H-REC-01` được cấp cho cùng lần mua. Phải giữ được quan hệ:

```text
Lần xác nhận PI-10
  -> H-OLD: hết hiệu lực, không dùng để nhận đơn
  -> quyết định phục hồi REC-10
       -> H-REC-01: quyền mới đã được cấp
       -> O-10: đơn được chấp nhận theo quyết định REC-10
```

Không sửa `expires_at` của `H-OLD` để trông như nó chưa từng hết hạn. Việc đó xóa bằng chứng vì sao người khác có thể đã nhận quyền trong khoảng trống và khiến tác vụ dọn cũ dễ nhả nhầm quyền mới.

Phục hồi cũng không có nghĩa khách mua thêm một lần. Nếu vẫn dùng đúng ý định mua gốc theo chính sách, phải liên kết rõ để không tạo hai đơn hoặc khởi tạo thêm một khoản thu cho cùng nghĩa vụ.

### 6.3. Thay đổi phải có sự đồng ý phù hợp

Những thay đổi sau không nên bị giấu trong nhãn “đã phục hồi”:

- Đổi sang biến thể, sản phẩm thay thế hoặc người bán khác.
- Giảm số lượng hoặc chỉ chấp nhận một số dòng.
- Chuyển hàng sẵn thành chờ hàng, kéo dài mốc giao hoặc đổi hình thức nhận.
- Tăng phí, thu thêm tiền hoặc thay cách dùng điểm/mã.
- Dùng khoản tiền đã thu cho một giao dịch khác mà khách chưa xác nhận.

Có thể trình bày phương án mới, hạn phản hồi và cách xử lý khoản tiền đang có. Tuy nhiên, nếu không có chấp thuận trong phạm vi cần thiết, phải đi theo phương án dừng/hoàn đã xác định, không coi sự im lặng là đồng ý khi chưa có căn cứ chính sách phù hợp.

## 7. Dừng nhận đơn và xử lý nghĩa vụ tài chính

### 7.1. Không có hàng không làm khoản thu biến mất

Khi không thể nhận đơn gốc, hồ sơ phải đồng thời thể hiện:

- Đơn chưa được chấp nhận hoặc đã bị hủy theo quyết định nào.
- Số tiền thực tế đã thu, gồm giao dịch nguồn và lần mua liên quan.
- Nghĩa vụ phải trả lại bao nhiêu và vì sao.
- Các lệnh hoặc lần thử đang xử lý nghĩa vụ đó.
- Số đã hoàn thành công và phần nghĩa vụ còn lại.

Nếu chỉ xóa hồ sơ chờ đơn vì “hết giữ”, cửa hàng sẽ mất nơi nối khoản thu muộn với nghĩa vụ phải xử lý.

### 7.2. Tách nghĩa vụ hoàn khỏi các lần thử

Một mô hình bàn giao tối thiểu:

| Đối tượng | Ví dụ | Ý nghĩa |
| :--- | :--- | :--- |
| Khoản thu | `CAP-2210`, 750.000 | Tiền đã thu thành công |
| Quyết định không nhận đơn | `DEC-STOP-2210` | Lý do và phạm vi không hình thành cam kết |
| Nghĩa vụ hoàn | `OB-2210`, 750.000 | Nhà bán phải xử lý lại số tiền này cho lần mua |
| Lần thử hoàn đầu | `RF-2210-1` | Một lần gửi thực hiện nghĩa vụ |
| Kết quả của lần thử | Chờ/đã xác minh thành công/thất bại cuối/chưa rõ | Không đồng nhất với số nghĩa vụ |
| Số tiền đã hoàn | 0 hoặc 750.000 theo bằng chứng | Chỉ cộng tác động tiền thật một lần |

Trong lúc lần thử đang chờ hoặc chưa rõ, cần ngăn hai người tạo thêm lệnh độc lập dùng lại cùng dư địa. Nếu một lần thử đã thất bại cuối cùng có thẩm quyền, việc thử thay thế vẫn thuộc nghĩa vụ gốc và phải kiểm tra không còn lần khác có thể hoàn thành cùng phần tiền.

Có thể dùng các số kiểm soát theo phạm vi nghĩa vụ:

```text
Nghĩa vụ còn phải hoàn = số nghĩa vụ đã chốt - số hoàn thành công thuộc nghĩa vụ
Phần chưa dành cho lần thử khác = nghĩa vụ còn phải hoàn - phần đang xử lý/chưa rõ được bảo vệ
```

Số dư trên khoản thu là một trần khác. Cần kiểm cả trần tiền nguồn và trần nghĩa vụ; có tiền đã thu không có nghĩa được hoàn nhiều hơn quyền phải hoàn của hồ sơ.

### 7.3. Tiền còn được giữ hạn mức chưa phải tiền đã thu

Nếu chỉ có quyền thu chưa dùng:

- Không lập số “đã thu” bằng hạn mức được giữ.
- Đặc tả hành động hủy/giải phóng quyền theo phương thức và nguồn thực tế.
- Nếu kết quả hủy chưa rõ, giữ hồ sơ theo dõi; không hứa khách đã được giải phóng ngay.
- Nếu sau đó xác minh có khoản thu phát sinh, chuyển sang xử lý khoản thu thật với quan hệ nguồn đầy đủ.

Phải phân biệt “cửa hàng đã yêu cầu giải phóng” với thời điểm ngân hàng hoặc phương thức thanh toán cập nhật số dư hiển thị cho khách.

## 8. Ví dụ hoàn chỉnh: tiền có trước thông báo, bình cuối đã có người giữ

### 8.1. Dữ kiện và chính sách giả định

Lần xác nhận mua `PI-2210-A` có:

| Dòng | Số lượng | Đơn giá | Thành tiền trước giảm | Giảm đã phân bổ | Tiền hàng thực trả |
| :--- | ---: | ---: | ---: | ---: | ---: |
| L1, áo xanh cỡ M | 2 | 300.000 | 600.000 | 60.000 | 540.000 |
| L2, bình BT-01 | 1 | 200.000 | 200.000 | 20.000 | 180.000 |
| Tổng hàng | 3 | | 800.000 | 80.000 | 720.000 |

Phí giao đã xác nhận là 30.000 đồng, nên tổng phải trả là **750.000 đồng**. Mỗi áo có tiền thực trả 270.000 đồng. Tại lúc cấp quyền, chỉ còn một bình có thể bán.

Chính sách của riêng ca này:

- Chỉ chấp nhận đơn sau khi đã xác minh đủ tiền và có quyền hàng hợp lệ tại cửa chốt.
- Giữ `H-2210-A` gồm hai áo và một bình, hết hiệu lực lúc 10:10:00; tại mốc đó quyền tạm không còn hợp lệ nếu chưa chuyển sang đơn.
- Mã theo dõi `P-2210-A` được tạo sớm chỉ là hồ sơ chờ kết quả, chưa phải cam kết giao.
- Kết quả thu được xác minh tại cửa hàng sau khi quyền hết vẫn được ghi nhận đầy đủ. Hệ thống chỉ thử phục hồi đúng giỏ gốc nếu chưa có quyết định dừng và cấp đủ quyền mới.
- Không tự nhận một phần hoặc đổi sang chờ hàng. Nếu không phục hồi được, quyết định dừng lập nghĩa vụ hoàn toàn bộ 750.000 đồng.
- Một quyết định dừng đã có hiệu lực chặn việc tự động phục hồi cùng lần mua. Muốn mua mới, khách phải xác nhận một lần mua mới theo điều kiện hiện tại.

### 8.2. Nhật ký có căn cứ

| Mốc | Sự kiện hoặc quyết định | Hàng và cam kết | Tiền và hành vi đúng |
| :--- | :--- | :--- | :--- |
| 10:00:00 | Khách A xác nhận `PI-2210-A`, cấp `H-2210-A` | Hai áo và một bình được giữ tạm đến 10:10:00 | Mở phiên thanh toán cho 750.000 |
| 10:09:58 | Nguồn thanh toán thực hiện khoản thu `CAP-2210-A` | Cửa hàng chưa có quyết định chấp nhận; không suy quyền từ thời điểm tiền | Khoản thu có thật nhưng thông báo chưa đến |
| 10:10:00 | Quyền tạm hết theo chính sách | `H-2210-A` không còn là căn cứ nhận đơn | Không ghi thu thất bại chỉ vì thiếu thông báo |
| 10:10:05 | Khách B được cấp quyền giữ hợp lệ cho bình cuối | Bình thuộc quyền của B, không còn sẵn để cấp lại cho A | Tiền của A không tước quyền của B |
| 10:10:20 | Cửa hàng nhận và xác minh thông báo `CAP-2210-A` | Tra cứu xác nhận A chưa từng được chấp nhận | Ghi đúng một khoản thu 750.000 |
| 10:10:21 | Thử đánh giá phục hồi, không cấp đủ quyền mới | Không đủ bình; áo còn không làm giỏ gốc đủ | Không tạo thêm khoản thu |
| 10:10:22 | `DEC-STOP-2210-A` có hiệu lực | Không nhận đơn gốc, không lấy bình của B | Tạo `OB-2210-A` phải hoàn 750.000 |
| 10:10:23 | Gửi `RF-2210-A-1`, kết quả đang xử lý | Không có quyền giữ mới cần giao | Đã hoàn 0; đang xử lý 750.000 |
| 10:10:25 | Nhận lại thông báo thu, khách bấm tra cứu nhiều lần | Kết quả vẫn không nhận đơn gốc | Không tăng thu, không tạo nghĩa vụ/lệnh hoàn thứ hai |
| Sau đó | Nguồn xác nhận `RF-2210-A-1` thành công 750.000 | Cam kết bán không tự hình thành | Đã hoàn 750.000; nghĩa vụ còn 0; thu ròng 0 |

Thời điểm thu 10:09:58 là sự thật quan trọng để đối soát, nhưng trong chính sách ca này nó **không chứng minh đã chuyển quyền hoặc chấp nhận đơn trước 10:10:00**. Nếu bằng chứng cho thấy có quyết định nhận đơn thật từ trước, phải phân loại sang nhánh khác, không dùng bảng trên để phủ nhận quyết định đó.

### 8.3. Hồ sơ cuối để bàn giao

| Phạm vi | Kết quả phải truy được |
| :--- | :--- |
| Lần mua | `PI-2210-A` gắn đúng bản xác nhận tổng 750.000 |
| Quyền cũ | `H-2210-A` hết hiệu lực; chưa từng chuyển sang cam kết đơn |
| Đơn | `P-2210-A` là hồ sơ chờ đã kết thúc không nhận, không có đơn được chấp nhận từ lần mua này |
| Quyền của B | Giữ nguyên hiệu lực theo vòng đời riêng, không bị truy hồi vì tiền A đến |
| Khoản thu | `CAP-2210-A` thành công 750.000, chỉ ghi một lần |
| Nghĩa vụ tiền | `OB-2210-A` bằng 750.000, liên kết `DEC-STOP-2210-A` và khoản thu |
| Thực hiện hoàn | Một kết quả hoàn thật 750.000 từ `RF-2210-A-1`; thông báo lặp không cộng thêm |
| Tình trạng khách A | Không có hàng được hứa giao từ lần mua này; được xem tiến độ hoàn và kết quả đã xác minh |

Một đối chiếu tiền cuối ca:

```text
Đã thu:                         750.000
Đã hoàn thành công:             750.000
Thu ròng của lần mua:                 0
Nghĩa vụ hoàn chưa giải quyết:        0
```

Không được báo thu ròng 0 ngay lúc vừa lập lệnh hoàn. Ở mốc đang xử lý, thu thật vẫn là 750.000, hoàn thành công là 0 và nghĩa vụ vẫn còn 750.000.

### 8.4. Vì sao chọn cách này?

- **Giữ ranh giới cam kết rõ:** nhà bán không dùng tiền đã thu để ngụy tạo quyết định nhận đơn đã không tồn tại.
- **Tôn trọng quyền hàng hiện hành:** B không trở thành người chịu hậu quả của một thông báo chậm thuộc lần mua A.
- **Giữ một nghĩa vụ tài chính:** việc tra cứu, gửi lại hoặc nhân viên hỗ trợ không tạo nhiều lệnh hoàn cho cùng một khoản phải trả.
- **Không che việc nhận đơn một phần:** A đã xác nhận hai áo và một bình, không phải chỉ hai áo. Phương án khác phải có điều kiện và xác nhận riêng.

### 8.5. Nhánh biên: lệnh hoàn mất phản hồi sau quyết định dừng

Nếu `RF-2210-A-1` mất phản hồi, giữ `DEC-STOP-2210-A` và `OB-2210-A`, không chuyển ca thành nhánh có đơn. Tại mốc chưa rõ: thu được xác minh 750.000, hoàn thành công chưa có bằng chứng nên vẫn 0, nghĩa vụ còn 750.000 và cả phần này đang được bảo vệ để tra cứu lần thử. Không gửi thêm một lệnh 750.000 bằng mã mới chỉ vì hết thời gian đợi.

| Cho trước | Khi | Kết quả cần kiểm chứng |
| :--- | :--- | :--- |
| `RF-2210-A-1` chưa rõ, B vẫn giữ bình | Nhân viên khác mở hồ sơ | Cùng một nghĩa vụ 750.000, không có đơn chấp nhận và không tước quyền B; chỉ tra cứu lần thử đang có |
| Nguồn xác minh lần thử đã thành công | Thông báo hoàn cùng giao dịch đến hai lần | Chỉ ghi hoàn 750.000 một lần; nghĩa vụ về 0 và thu ròng về 0 |
| Nguồn xác minh thất bại cuối cùng, không còn lần thử khác có thể thành công | Người có thẩm quyền cho thử thay thế | Lần thử mới liên kết cùng nghĩa vụ 750.000; số đã hoàn vẫn 0 đến khi có bằng chứng thành công, không lập nghĩa vụ thứ hai |

Nếu trong lúc tra cứu bình lại có sẵn, điều đó không tự đảo `DEC-STOP-2210-A`; ưu tiên xử lý hết nghĩa vụ và kết quả lần thử. Mời mua mới phải tách khỏi ca đã dừng, có xác nhận mới và kiểm điều kiện hiện tại.

## 9. Các nhánh thay thế phải phân tích riêng, không cộng vào ca chính

### 9.1. Còn đủ hàng và phục hồi được đúng điều kiện

Đây là một nhánh độc lập với ca chính. Giả sử khi thông báo đến, bình chưa được ai giữ, ưu đãi và cam kết giao vẫn áp dụng, chưa có quyết định dừng. Nhà bán cấp `H-REC-2210-A` mới cho toàn bộ giỏ rồi chốt nhận đơn `O-2210-A` theo cùng lần mua gốc.

Kết quả đúng:

- Quyền cũ vẫn hết, quyền mới có nguồn và thời điểm riêng.
- Có một đơn được chấp nhận, một nghĩa vụ 750.000 được khoản thu gốc đáp ứng.
- Không lập nghĩa vụ hoàn toàn bộ đồng thời với việc hoàn tất đơn.
- Không yêu cầu khách trả lại 750.000 lần nữa chỉ để sửa mất phản hồi.

Nếu sau khi giao đủ, khách trả một áo theo chính sách không thu hồi ưu đãi và không hoàn phí giao, tiền hoàn là 270.000. Thu ròng sau hoàn thành công là `750.000 - 270.000 = 480.000`, gồm áo còn giữ 270.000, bình 180.000 và phí giao 30.000. Đây là hậu mãi của nhánh có đơn, không cộng khoản này vào nghĩa vụ 750.000 của ca chính không nhận đơn.

### 9.2. Khách đồng ý lấy hai áo, bỏ bình

Nếu chưa chốt hướng dừng/hoàn toàn bộ và chính sách cho phép trình phương án khác, nhà bán có thể đề nghị giỏ mới. Giả định cụ thể cho nhánh này là giữ nguyên tiền thực trả đã phân bổ của hai áo và phí giao 30.000, không xét lại mã:

```text
Nghĩa vụ mới khách chấp nhận: 540.000 + 30.000 = 570.000
Khoản tiền gốc đã thu:                            750.000
Phần phải hoàn theo quyết định điều chỉnh:         180.000
```

Phải có bằng chứng khách xác nhận đúng phạm vi hai áo, cam kết giao, giá và việc sử dụng khoản tiền gốc cho phương án đó. Nếu chính sách mã thực tế yêu cầu xét lại điều kiện khi bỏ bình, cần báo lại con số đúng trước khi khách quyết định. Không mặc định 570.000 trong mọi trường hợp.

Nếu nghĩa vụ hoàn toàn bộ 750.000 đã được chốt hoặc một lệnh hoàn toàn bộ đang có thể thành công, không được lập thêm đơn 570.000 dựa trên việc “tiền vẫn đang nằm ở cửa hàng”. Phải xử lý theo hướng đã khóa hoặc một quy trình đổi hướng có thẩm quyền, kiểm soát cả số tiền đã/đang hoàn; không chạy hai nhánh độc lập.

### 9.3. Đơn đã được chấp nhận trước khi quyền tạm hết

Ở nhánh độc lập này, khoản thu đủ đã được xác minh trước 10:09:57. Giả sử có bằng chứng `DEC-ACCEPT` có hiệu lực lúc 10:09:57 và quyền hàng đã chuyển sang bảo vệ `O-2210`. Thông báo thu bổ sung đến 10:10:20. Tác vụ hết hạn quyền tạm chạy lúc 10:10:30 phải nhận ra quyền đó đã chuyển, không nhả lượng đang bảo vệ đơn.

Nếu tác vụ vẫn giải phóng và người khác mua được, đây là sai lệch cần đối soát sau cam kết, không phải lý do tự sửa lịch sử thành “khách trả tiền muộn”. Giữ quyết định và bằng chứng thật, chặn hứa thêm trên nguồn có mâu thuẫn và đưa nghĩa vụ giao/giải pháp cho khách vào quy trình xử lý thiếu hàng có thẩm quyền.

### 9.4. Thu chưa rõ và kho cũng chưa rõ

Nếu cả việc cấp lại quyền lẫn kết quả thu đều chưa xác định, cần giữ hồ sơ phục hồi, không cho hai hành động rủi ro chạy tự do:

- Không tạo lần mua mới để thử “xem có được không”.
- Không coi mọi quyền chưa phản hồi là không tồn tại.
- Không hoàn theo ảnh của khách rồi sau đó lại để luồng thu gốc chấp nhận đơn.
- Không đóng hồ sơ chỉ vì đã gửi một thông báo xin lỗi.

Đặc tả phải có người xử lý, cách xác minh từng nguồn và nguyên tắc chốt một hướng khi đủ bằng chứng.

## 10. Dữ liệu và giao diện cần để giải thích quyết định

### 10.1. Bộ dữ liệu nghiệp vụ tối thiểu

| Nhóm dữ liệu | Những gì phải giải thích được |
| :--- | :--- |
| Lần mua và bản xác nhận | Ai xác nhận, phiên giỏ nào, dòng/số lượng/giá/phí/ưu đãi/cam kết giao nào |
| Quyền giữ | Định danh, nguồn, lượng, hiệu lực, phiên bản, chuyển quyền, hết hạn và các quyền mới liên quan |
| Tiền | Tài khoản nhận, phương thức, lần thử, quyền thu/khoản thu, số tiền, tiền tệ và trạng thái có bằng chứng |
| Thông báo | Định danh lần gửi, giao dịch nguồn, thời điểm nguồn và tiếp nhận, kết quả xác minh và áp dụng |
| Quyết định | Loại quyết định, điều kiện đã kiểm, thời điểm, người/quy tắc có quyền và kết quả có hiệu lực |
| Hướng phục hồi | Quyền mới, kết quả từng tác động, phần chưa rõ, điều kiện dừng và trách nhiệm xử lý |
| Nghĩa vụ hoàn | Căn cứ, khoản thu gốc, trần nghĩa vụ, các lần thử và số đã thành công |
| Giao tiếp với khách | Nội dung và phạm vi đã thông báo, xác nhận phương án mới nếu cần, không chứa thông tin thanh toán nhạy cảm thừa |

Không nhất thiết biến mỗi hàng thành một bảng dữ liệu riêng. Điều cần nghiệm thu là quan hệ và lịch sử có thể dựng lại được, không phải số lượng bảng hoặc tên trường.

### 10.2. Mẫu bản chiếu hỗ trợ vận hành

Ví dụ sau mô tả mốc đang xử lý hoàn của ca chính, không phải thông điệp gửi công khai cho mọi bên:

```json
{
  "purchase_intent": "PI-2210-A",
  "tracking_record": "P-2210-A",
  "accepted_order": null,
  "commercial_outcome": "NOT_ACCEPTED",
  "decision": "DEC-STOP-2210-A",
  "decision_reason": "NO_COMPLETE_REPLACEMENT_RESERVATION",
  "original_hold": {
    "id": "H-2210-A",
    "outcome": "EXPIRED_WITHOUT_CONVERSION"
  },
  "payment": {
    "capture_id": "CAP-2210-A",
    "currency": "VND",
    "captured": 750000,
    "refund_succeeded": 0
  },
  "refund_obligation": {
    "id": "OB-2210-A",
    "amount": 750000,
    "remaining": 750000,
    "protected_by_processing_attempts": 750000,
    "attempt": "RF-2210-A-1",
    "outcome": "PROCESSING"
  },
  "customer_next_action": "NO_NEW_PAYMENT_FOR_THIS_INTENT"
}
```

Mẫu cố ý tách `NOT_ACCEPTED` khỏi tiền đang xử lý. Không đặt một nhãn chung “đã hủy và hoàn xong” khi hoàn chưa có kết quả.

### 10.3. Lời nhắn cho khách phải bám trạng thái thật

| Mốc | Nội dung cần truyền đạt | Nội dung dễ gây hiểu sai |
| :--- | :--- | :--- |
| Đang xác minh khoản tiền | Đang kiểm tra kết quả của lần thanh toán hiện tại; không cần trả lại cùng lần mua | “Thanh toán thất bại, hãy trả lần nữa” khi chưa có bằng chứng |
| Đã thu, đang kiểm tra phục hồi | Đã ghi nhận khoản thu; đơn chưa được chấp nhận, đang kiểm tra khả năng đáp ứng | “Đặt hàng thành công” chỉ vì có tiền |
| Không nhận đơn, đã lập nghĩa vụ hoàn | Không thể nhận giỏ gốc; khoản tiền cần trả lại và tiến độ hiện tại | “Đã hoàn tiền” chỉ vì vừa gửi lệnh |
| Hoàn thành công tại nguồn | Kết quả đã xác minh và thông tin tra cứu; thời gian hiển thị số dư theo phương thức nếu có căn cứ | Cam kết khách đã nhìn thấy tiền trong tài khoản khi không có bằng chứng |
| Phục hồi thành công | Đơn được chấp nhận với đúng nội dung và cam kết đã xác nhận | Che việc đổi hàng, đổi phí hoặc kéo dài lịch giao |

Bộ phận kho chỉ cần biết quyền hàng và cam kết thực hiện liên quan. Không cần đưa toàn bộ số tài khoản hoặc dữ liệu giao dịch nhạy cảm vào phiếu lấy hàng để chứng minh khách đã trả.

## 11. Cạnh tranh, gửi lại và những tình huống ranh giới

### 11.1. Hai hướng xử lý cùng chạy

Một nhân viên thấy hết giữ nên bấm hoàn, trong khi thông báo mới đang kích hoạt phục hồi. Tiêu chí quan trọng không chỉ là “có khóa chống lặp” mà là **cùng nhận diện một lần mua và một quyết định có hiệu lực**.

Nếu quyết định phục hồi đã thắng, luồng dừng phải đọc kết quả đó và không lập nghĩa vụ hoàn toàn bộ. Nếu quyết định dừng đã thắng, luồng phục hồi phải dừng và bù các quyền mới chưa được dùng, không tự chấp nhận đơn.

Nếu cả hai bên đã tạo tác động thật do sai lệch hoặc hệ thống ngoài không phối hợp được, cần mở ngoại lệ có căn cứ. Không xóa lệnh hoàn thành công, không sửa đơn về chưa thanh toán để che và không đẩy trách nhiệm sang một khách khác bằng cách tước quyền hàng.

### 11.2. Cùng giao dịch, nhiều mã thông báo

Giả sử đối tác gửi `EV-1`, `EV-2` cùng mô tả `CAP-2210-A`. Việc chưa từng thấy `EV-2` không có nghĩa có thêm tiền. Cần phân biệt:

- Chống nhận lại cùng thông báo.
- Chống áp dụng lại cùng tác động thu của một giao dịch nguồn.
- Phân biệt hai giao dịch thật khác nhau có cùng số tiền.

Nếu có hai khoản thu thật cho cùng lần mua, đó là ngoại lệ tiền thừa cần xử lý rõ. Không bỏ khoản thứ hai chỉ vì “đơn chỉ cần một khoản thu”, cũng không tạo thêm đơn chỉ để làm tổng tiền trông cân.

### 11.3. Hàng vừa được giải phóng lại có sẵn

Bình của B được giải phóng sau khi A đã có quyết định dừng và đang hoàn. Việc hàng lại có sẵn không tự đảo hướng của A. Có thể mời khách xác nhận một lần mua mới nếu phù hợp và còn nhu cầu, nhưng không dùng một thông báo thu lặp để mở lại đơn cũ.

Nếu A chưa có quyết định cuối và chính sách cho thử phục hồi, vẫn phải xin quyền mới tại thời điểm đó. Không “ưu tiên lịch sử” bằng cách bỏ qua những quyền đang có hiệu lực của người khác.

### 11.4. Giữ được hàng nhưng mất quyền ưu đãi

Quyền tồn và quyền mã có vòng đời riêng. Nếu chỉ giữ lại được hàng mà không giữ được mức giá khách đã đồng ý:

- Không tự tăng số phải trả.
- Nếu nhà bán có thẩm quyền bù giá, ghi chính sách và nguồn chịu phần chênh lệch; đừng ghi giả như đã dùng thêm một lượt mã.
- Nếu không có chính sách bù, trình phương án mới hoặc dừng/hoàn.
- Việc nhả hàng sau quyết định dừng cũng không tự khôi phục lượt mã đã dùng trong một quyết định khác; mỗi sổ phải có tác động đúng phạm vi.

### 11.5. Nguồn tương lai và hàng theo lô

Hàng cùng mã nhưng lô không đủ chất lượng hoặc kho không phục vụ được địa chỉ không phải nguồn thay hợp lệ. Chuyển sang hàng sẽ về tuần sau là thay lời hứa, không phải chỉ “đổi kho kỹ thuật”. Nếu mô hình nhận chờ đã được xác nhận từ đầu, dùng hạn mức và nguồn tương lai của chính mô hình đó; không biến tồn vật lý âm thành bằng chứng đã cấp quyền.

## 12. Tiêu chí nghiệm thu theo bằng chứng

Bộ tiêu chí sau dùng để thảo luận sản phẩm và kiểm thử nghiệp vụ; cần gắn số liệu cụ thể của hệ thống khi triển khai.

| Mã | Cho trước | Khi | Kết quả bắt buộc |
| :--- | :--- | :--- | :--- |
| AC-01 | Quyền tạm đã hết, chưa có đơn được chấp nhận | Nhận kết quả thu hợp lệ | Ghi tiền đúng một lần; không tự chuyển quyền cũ thành còn hiệu lực |
| AC-02 | Quyền hết tại 10:10:00 theo cửa đóng đã công bố | Kiểm tra tại đúng 10:10:00 | Áp dụng đúng quy tắc ranh giới, không phụ thuộc tác vụ dọn chạy lúc nào |
| AC-03 | Thu tại nguồn trước hạn nhưng chỉ nhận thông báo sau hạn | Nguồn hàng đã có chủ khác | Không lấy thời điểm tiền làm căn cứ tước quyền hợp lệ |
| AC-04 | Đơn đã chấp nhận và chuyển quyền trước hạn | Tác vụ hết hạn tạm cũ chạy | Không nhả quyền bảo vệ đơn; chỉ hoàn thiện trạng thái quyền cũ theo quan hệ chuyển |
| AC-05 | Chưa có quyết định dừng, chính sách cho phục hồi | Cấp đủ quyền mới và điều kiện gốc còn hợp lệ | Chốt đúng một đơn từ lần mua gốc, không thu thêm và không lập hoàn toàn bộ |
| AC-06 | Phục hồi chỉ cấp được một phần quyền | Giỏ gốc yêu cầu đủ toàn bộ | Không hứa giao đủ; bù hoặc giữ phần theo chính sách rõ, không để quyền mồ côi |
| AC-07 | Một bình cuối đang thuộc quyền B | A đã thu tiền nhưng hết quyền | Không lấy bình của B, không làm tổng quyền hợp lệ vượt nguồn |
| AC-08 | Phương án thay đổi số lượng hoặc lịch giao | Chuẩn bị dùng tiền gốc cho phương án mới | Chỉ thực hiện sau chấp thuận cần thiết và dữ kiện mới có bằng chứng |
| AC-09 | Đã dừng và lập nghĩa vụ hoàn 750.000 | Nhận lại cùng khoản thu hoặc khách tra cứu | Nghĩa vụ vẫn 750.000, không sinh thêm lần thu/hoàn độc lập |
| AC-10 | Lệnh hoàn 750.000 đang xử lý hoặc chưa rõ | Nhân viên khác đề nghị hoàn lại | Không dùng trùng phần tiền đang được bảo vệ; tra cứu đúng lần thử |
| AC-11 | Chỉ có quyền thu chưa sử dụng | Quyết định không nhận đơn | Hành vi là hủy/giải phóng quyền theo nguồn, không ghi hoàn tiền đã thu |
| AC-12 | Hai giao dịch thu thật khác nhau cùng tiền cho một lần mua | Đối soát khoản đến sau | Ghi đủ sự thật tiền, mở ngoại lệ thừa; không tạo đơn thứ hai để ép khớp |
| AC-13 | Quyết định dừng và phục hồi cạnh tranh | Cả hai cùng nhận kết quả tiền | Có một hướng hiệu lực; mọi tác động phụ đọc được quyết định và được bù khi cần |
| AC-14 | Khách chỉ còn thấy trang báo lỗi, kết quả nguồn chưa rõ | Khách bấm thử lại | Khôi phục cùng lần mua, không coi lỗi giao diện là xác nhận thất bại tiền |
| AC-15 | Hoàn vừa được gửi nhưng chưa có kết quả | Hiển thị tiến độ khách | Nêu đang xử lý; không báo đã nhận lại tiền hoặc nghĩa vụ bằng 0 |
| AC-16 | Đã hoàn thành công và hàng lại có sẵn | Thông báo thu cũ đến lại | Không mở lại đơn; mua mới phải có lần xác nhận mới và kiểm điều kiện hiện tại |

Nhóm nghiệm thu phải đối chiếu ít nhất bốn kết quả riêng: **số đơn được chấp nhận, quyền hàng hiện hành, số tiền thu/hoàn thật và nghĩa vụ còn mở**. Chỉ kiểm “không có đơn trùng” có thể vẫn để lọt hai lần giữ hoặc hai lần hoàn.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả thực tế | Cách sửa |
| :--- | :--- | :--- |
| Thành công tiền luôn kéo theo thành công đơn | Hứa giao hàng không có quyền hoặc sai điều kiện | Tách khoản thu khỏi cửa chấp nhận và kiểm bằng chứng hàng |
| Dựa vào thời điểm đối tác để hồi tố quyền giữ | Tước hàng của khách khác hoặc tạo lịch sử giả | Ghi thời điểm nguồn riêng; dùng quyết định quyền/cam kết có thẩm quyền |
| Tác vụ dọn chạy muộn nghĩa là quyền vẫn còn | Khách được đối xử khác nhau theo độ trễ vận hành | Chốt hiệu lực tại ranh giới chính sách, không tại thời điểm tác vụ chạy |
| Hết TTL tạm là nhả cả hàng của đơn đã nhận | Tạo thiếu hàng sau khi đã hứa giao | Giữ quan hệ chuyển quyền; tác vụ cũ không áp dụng lên quyền kế thừa |
| Sửa hạn quyền cũ để phục hồi | Mất lịch sử và dễ nhả nhầm từ tác vụ cũ | Cấp quyền mới, nối quyết định phục hồi và giữ trạng thái cũ |
| Chỉ kiểm đủ tồn mà bỏ quyền ưu đãi/phí/giao | Tự tăng tiền hoặc đổi lời hứa khách chưa đồng ý | Kiểm toàn bộ bản xác nhận, nêu rõ thẩm quyền bù hoặc xin xác nhận mới |
| Một hồ sơ tiếp nhận có mã đơn được coi là đã chấp nhận | Báo thành công sai và tranh chấp cam kết | Phân biệt mã theo dõi với quyết định nhận đơn |
| Hoàn bị mất phản hồi thì gửi lệnh mới | Hai khoản hoàn cùng nghĩa vụ có thể thành công | Tra cứu và giữ phần đang xử lý/chưa rõ; thử thay thế sau kết luận có căn cứ |
| Chỉ chống trùng theo mã thông báo | Cùng khoản thu bị cộng nhiều lần qua các thông báo khác mã | Đối chiếu giao dịch nguồn, phạm vi tài khoản và tác động |
| Lập hoàn toàn bộ rồi vẫn nhận giỏ rút gọn | Vừa giao hàng vừa mất toàn bộ tiền | Chốt một hướng hiệu lực và kiểm nghĩa vụ/lệnh đã tồn tại trước đổi hướng |
| Chỉ có quyền thu nhưng ghi đã thu và đã hoàn | Báo cáo dòng tiền và trạng thái khách sai | Tách hủy quyền thu khỏi hoàn tiền đã thu |
| Hàng có sẵn trở lại thì tự mở đơn đã dừng | Khách bị đặt lại ngoài ý muốn và có thể thu trùng | Giữ kết quả cuối; mua mới cần ý định mới hoặc quy trình đổi hướng được cho phép |

## Bài thực hành

Các bài dưới đây là ca riêng. Không cộng số tiền, tồn hoặc các thời hạn của bài này vào ca `PI-2210-A`.

### Bài 1. Có tiền bị giữ nhưng chưa có khoản thu

`PI-A` muốn mua một tai nghe 900.000 đồng, miễn phí giao. Quyền tồn tạm hết lúc 14:05:00; chưa có quyết định nhận đơn. Đến 14:05:20, đối tác xác nhận **quyền thu 900.000 đã được cấp, chưa thu**. Tai nghe cuối hiện đang được giữ hợp lệ cho người khác. Chính sách ca không cho nhận chờ và không tự phục hồi khi không cấp đủ quyền mới.

Yêu cầu:

1. Phân loại sự thật hàng, đơn và tiền.
2. Nêu hành động tài chính cần xử lý và cách phản hồi cho khách khi hành động đó chưa có kết quả.
3. Chỉ ra ít nhất hai điều không được ghi vào báo cáo.

<details>
<summary>Tự đối chiếu bài 1</summary>

- Quyền tạm của `PI-A` đã hết và chưa có cam kết bán. Hàng đang thuộc quyền khác nên không có căn cứ nhận đơn gốc.
- Tiền mới là quyền thu 900.000, không phải khoản thu thành công. Cần yêu cầu hủy hoặc giải phóng quyền theo cơ chế thực tế của phương thức, giữ tham chiếu để theo dõi kết quả.
- Khi chưa xác minh xong, thông báo đã yêu cầu xử lý quyền thanh toán và đang theo dõi; không hứa số dư hiển thị của khách đã thay đổi ngay.
- Không ghi “đã thu 900.000, đã hoàn 900.000”. Không ghi “đã giao được tai nghe” hoặc lấy quyền hàng của khách khác để hợp thức hóa giao dịch.
- Nếu sau đó phát hiện khoản thu thật, phải mở xử lý theo khoản thu được xác minh, không tiếp tục dùng giả định chưa thu để đóng hồ sơ.

</details>

### Bài 2. Thời điểm tiền sớm hơn có cứu quyền đã hết không?

`PI-B` gồm một áo 400.000 và một bình 250.000. Tổng giảm 65.000 đã phân bổ áo 40.000, bình 25.000; phí giao 20.000. Quyền tạm hết lúc 09:10:00, chính sách chỉ chấp nhận khi có quyết định đủ tiền và quyền tại cửa chốt. Nguồn ghi nhận thu thành công lúc 09:09:59; cửa hàng nhận thông báo lúc 09:10:15. Chưa từng có quyết định nhận đơn. Lúc 09:10:03, người C đã giữ hợp lệ chiếc bình cuối.

Chính sách ca: không tự nhận một phần; không phục hồi được giỏ gốc thì dừng và hoàn toàn bộ.

Yêu cầu:

1. Tính tổng khoản thu cần ghi nhận và nghĩa vụ hoàn.
2. Giải thích vì sao không thu hồi bình của C dù thời điểm thu của B sớm hơn.
3. Mô tả số đã hoàn, nghĩa vụ còn lại khi lệnh đang xử lý và khi đã thành công.
4. Nêu kết quả khi nhận ba thông báo khác mã cho cùng giao dịch thu.

<details>
<summary>Tự đối chiếu bài 2</summary>

Tổng hàng thực trả là `400.000 + 250.000 - 65.000 = 585.000`; cộng phí 20.000 bằng **605.000 đồng**. Ghi một khoản thu 605.000 và, khi quyết định dừng có hiệu lực, một nghĩa vụ hoàn 605.000.

Thời điểm của nguồn thanh toán chứng minh tiền, không chứng minh cửa hàng đã cấp hoặc chuyển quyền trước hạn. Theo chính sách đã cho, B chưa có quyết định chấp nhận; quyền cũ hết và C được cấp quyền hợp lệ. Không được tước bình của C hoặc sửa hạn cũ của B.

| Mốc | Đã thu | Đã hoàn thành công | Nghĩa vụ còn lại | Phần đang xử lý |
| :--- | ---: | ---: | ---: | ---: |
| Sau lập lệnh, chưa có kết quả | 605.000 | 0 | 605.000 | 605.000 |
| Đã xác minh hoàn thành công | 605.000 | 605.000 | 0 | 0 |

Ba thông báo khác mã vẫn chỉ một tác động thu của giao dịch đó. Không tạo ba khoản thu, ba nghĩa vụ hoàn hoặc ba lệnh hoàn độc lập. Nếu thực sự có nhiều giao dịch thu riêng, phải ghi nhận và xử lý như ngoại lệ khác, không tự gộp dựa trên số tiền.

</details>

### Bài 3. Tác vụ hết hạn cũ đuổi theo một đơn đã nhận

`H-C` giữ ba áo đến 16:00:00. Nhà bán đã xác minh đủ tiền, có quyết định `DEC-C` nhận đơn `O-C` và chuyển toàn bộ ba áo sang quyền bảo vệ đơn lúc 15:59:58. Lúc 16:00:10, một thông báo thu bổ sung đến. Lúc 16:00:20, tác vụ dọn quyền tạm gửi yêu cầu nhả ba áo vì đọc hạn cũ.

Giỏ gốc là ba áo 200.000/chiếc, giảm cấp đơn 60.000 phân bổ đều, phí giao 25.000. Sau đó giao đủ; khách được trả một áo, không hoàn phí và không thu hồi giảm trên phần giữ.

Yêu cầu:

1. Có nên nhả ba áo hoặc chuyển đơn về chờ hàng vì đã quá 16:00 không?
2. Cần giữ quan hệ bằng chứng nào để chặn yêu cầu nhả cũ?
3. Tính tổng đã thu, khoản hoàn một áo và thu ròng sau hoàn thành công.
4. Viết một kết quả nghiệp vụ khi nhận lại thông báo thu và thông báo hoàn.

<details>
<summary>Tự đối chiếu bài 3</summary>

Không nhả ba áo chỉ vì TTL tạm đã qua. Quyết định `DEC-C` đã có hiệu lực trước hạn và đã chuyển quyền sang bảo vệ `O-C`. Cần giữ liên kết `H-C` → quyết định chuyển → quyền theo đơn, phạm vi ba áo và phiên bản trạng thái để tác vụ cũ nhận ra không còn phần tạm được giải phóng.

Tổng thu: `3 × 200.000 - 60.000 + 25.000 = 565.000`. Mỗi áo thực trả `200.000 - 20.000 = 180.000`, nên hoàn một áo 180.000. Thu ròng sau hoàn thành công là `565.000 - 180.000 = 385.000`, gồm hai áo 360.000 và phí 25.000.

Thông báo thu lặp không tăng thu vượt 565.000; thông báo của cùng giao dịch hoàn lặp không tăng hoàn vượt 180.000. Giữ lịch sử đã giao ba, nhận trả một và khách giữ hai; không giảm lịch sử giao xuống hai để thay cho hồ sơ trả.

</details>

### Bài 4. Chọn một hướng khi phục hồi và hoàn cùng được đề nghị

`PI-D` có hai hộp hàng, tiền thực trả từng hộp 360.000 và 240.000, phí giao 30.000, đã thu thành công 630.000. Quyền tạm hết, chưa có đơn được chấp nhận. Một luồng đang thử cấp quyền mới đúng giỏ; một nhân viên đồng thời đề nghị dừng và hoàn toàn bộ. Tại thời điểm kiểm tra, chỉ hộp 360.000 còn nguồn hợp lệ.

Dữ kiện chính sách:

- Giỏ gốc phải đủ hai hộp, không tự nhận một phần.
- Nếu đề nghị giỏ rút gọn trước khi khóa hướng dừng, phải có khách xác nhận và quyền hàng mới, giữ nguyên giá thực trả hộp và phí giao 30.000.
- Nếu đã chốt hoàn toàn bộ và lệnh hoàn còn có thể thành công, không tự dùng khoản thu đó để nhận giỏ rút gọn.

Yêu cầu:

1. Lập kết quả cho ba tình huống riêng: khách chưa trả lời; khách đồng ý giỏ rút gọn trước quyết định dừng; quyết định dừng và lệnh hoàn toàn bộ đã có trước câu trả lời đồng ý.
2. Với nhánh giỏ rút gọn hợp lệ, tính nghĩa vụ mới và phần phải hoàn.
3. Nêu bằng chứng tối thiểu cần bàn giao để hai luồng không cùng thắng.
4. Viết ba tiêu chí Cho trước–Khi–Thì bảo vệ quyết định và tiền.

<details>
<summary>Tự đối chiếu bài 4</summary>

| Tình huống | Kết quả cần đặc tả |
| :--- | :--- |
| Chưa có phản hồi của khách | Không chấp nhận giỏ thiếu; xử lý chờ đề nghị hoặc dừng theo chính sách, có hạn/trách nhiệm rõ; không coi im lặng là đồng ý |
| Khách đồng ý trước khi khóa hướng dừng, đủ quyền mới | Có thể chốt phương án rút gọn được phép, liên kết khoản thu gốc và quyết định điều chỉnh; chặn nhánh hoàn toàn bộ |
| Hoàn toàn bộ đã được chốt và lệnh có thể thành công | Không tự nhận giỏ rút gọn bằng cùng tiền; tiếp tục hướng đã khóa hoặc quy trình đổi hướng có thẩm quyền thực sự kiểm soát được tác động, không giả định hủy lệnh là đã hủy |

Nhánh rút gọn có nghĩa vụ mới `360.000 + 30.000 = 390.000`, phần phải hoàn `630.000 - 390.000 = 240.000`. Chỉ áp dụng con số này ở nhánh có chấp thuận và quyền mới hợp lệ. Nhánh hoàn toàn bộ có nghĩa vụ 630.000, không được cộng thêm 240.000.

Bản bàn giao cần định danh lần mua, bản giỏ gốc và bản đề nghị mới, kết quả cấp quyền mới, trạng thái và phiên bản quyết định hướng xử lý, xác nhận khách, khoản thu nguồn, nghĩa vụ hoàn cùng mọi lệnh đang xử lý/chưa rõ. Hai luồng phải kiểm cùng quyết định tại điểm chốt, không chỉ kiểm trạng thái màn hình.

Ba tiêu chí mẫu:

1. **Cho trước** quyết định dừng hoàn toàn bộ đã có hiệu lực, **khi** luồng phục hồi nhận đủ phản hồi hàng sau đó, **thì** không nhận đơn và xử lý quyền mới chưa dùng theo quy tắc bù; không đổi lịch sử quyết định để giữ hàng.
2. **Cho trước** giỏ rút gọn đã được khách xác nhận, cấp đủ quyền mới và quyết định chấp nhận đã thắng, **khi** luồng hoàn toàn bộ tiếp tục, **thì** nó đọc kết quả có hiệu lực và không lập nghĩa vụ 630.000; nghĩa vụ điều chỉnh chỉ là 240.000.
3. **Cho trước** lệnh hoàn của một nghĩa vụ đang xử lý hoặc chưa rõ, **khi** nhân viên bấm lại hoặc thông báo thu đến lần nữa, **thì** không tạo thêm tác động hoàn độc lập; phải tra cứu đúng lần thử và chỉ cập nhật tiền thật một lần.

</details>

Tiền đến muộn là một sự thật phải được xử lý đến cùng, không phải một quyền bỏ qua giới hạn hàng. Một bản đặc tả tốt giữ được cả hai điều: **khách không mất dấu khoản tiền đã trả và cửa hàng không hứa giao bằng một quyền giữ đã không còn**.

## Câu hỏi tự kiểm tra

1. Vì sao thời điểm khoản thu tại nguồn trước hạn không tự chứng minh cửa hàng đã chấp nhận đơn trước hạn?
2. Hết quyền giữ tạm khác hết quyền bảo vệ đơn đã chấp nhận ở điểm nào?
3. Khi phục hồi cùng lần mua, vì sao cấp quyền mới thay vì sửa lùi hạn quyền cũ?
4. Khoản hoàn đang xử lý ảnh hưởng thế nào đến nghĩa vụ còn lại và khả năng thử hoàn thêm?
5. Nếu nguồn có đủ hàng nhưng mức giá sau ưu đãi không còn đáp ứng được, có được tự nhận đơn rồi yêu cầu khách trả chênh lệch không?
6. Vì sao chỉ chống nhận trùng mã thông báo chưa đủ để ngăn ghi thu hoặc hoàn nhiều lần?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Nguồn thanh toán xác nhận sự thật tiền, còn chấp nhận đơn là quyết định của nhà bán dựa trên điều kiện hàng và cam kết tại cửa chốt. Nếu chưa từng có quyết định chuyển quyền, thời điểm tiền không tạo ngược một quyết định đã không xảy ra; nhưng nếu tìm thấy quyết định thật bị mất phản hồi thì phải bảo vệ nó.
2. Quyền tạm bảo vệ một lần checkout trong phạm vi hiệu lực riêng. Khi chuyển hợp lệ sang đơn, quyền theo đơn chịu vòng đời và điều kiện hủy của cam kết đó; tác vụ hết hạn cũ không còn thẩm quyền nhả lượng đã chuyển chỉ vì đọc đồng hồ tạm.
3. Quyền mới chứng minh lúc nào, nguồn nào và điều kiện nào được cấp sau khi quyền cũ hết. Sửa lùi hạn xóa khoảng trống lịch sử, có thể phủ nhận quyền người khác và khiến tác vụ hết hạn cũ tác động nhầm lên quyền đang bảo vệ đơn.
4. Nghĩa vụ chỉ giảm theo số hoàn thành công có căn cứ, không theo việc đã gửi lệnh. Phần đang xử lý hoặc chưa rõ vẫn được bảo vệ khỏi lần thử khác, nên không dùng lại dư địa ấy để hoàn thêm; chỉ thử thay thế sau kết luận có thẩm quyền và kiểm tra mọi lần thử liên quan.
5. Không. Đủ hàng chưa đủ điều kiện nhận đúng lời hứa. Nhà bán chỉ tiếp tục nếu có chính sách bù giá có thẩm quyền hoặc có phương án mới được khách xác nhận và đủ quyền; nếu không thì dừng/xử lý tiền, không tăng tiền bằng một thay đổi giấu trong “phục hồi”.
6. Nguồn có thể phát nhiều thông báo khác mã cho cùng một giao dịch. Cần nhận diện cả giao dịch nguồn, phạm vi tài khoản và tác động nghiệp vụ; đồng thời không gộp hai khoản thu thật chỉ vì chúng trùng số tiền. Nhận diện lần gửi và nhận diện tiền thật giải quyết hai rủi ro khác nhau.

</details>

## Checklist nghiệm thu

- [ ] Tách rõ thu tại nguồn, nhận thông báo, hiệu lực quyền giữ và quyết định chấp nhận; không dùng mốc này thay mốc kia.
- [ ] Mỗi nhãn hết hạn chỉ rõ đối tượng và chính sách ranh giới, không phụ thuộc thời điểm tác vụ dọn chạy.
- [ ] Tra cứu quyết định đã có hiệu lực trước khi thử nhận đơn hoặc lập nghĩa vụ hoàn; mất phản hồi không thành quyết định thất bại giả.
- [ ] Tác vụ quyền tạm cũ không giải phóng phần đã chuyển hợp lệ sang quyền bảo vệ đơn.
- [ ] Phục hồi chỉ dùng quyền mới có nguồn và phạm vi xác minh được; không sửa lịch sử quyền hết hoặc lấy hàng của người giữ hợp lệ.
- [ ] Kiểm cả giá, ưu đãi, phí và cam kết giao ngoài lượng hàng; thay đổi cần thiết có chấp thuận đúng phạm vi.
- [ ] Phục hồi và dừng/hoàn có đúng một hướng hiệu lực cho một lần mua; tác động chưa dùng được xử lý bù có truy vết.
- [ ] Phân biệt quyền thu chưa sử dụng với khoản thu thành công; hủy quyền thu không được ghi thành hoàn tiền đã thu.
- [ ] Nghĩa vụ hoàn liên kết khoản thu và quyết định nguồn; phần đang xử lý/chưa rõ không được dùng lại cho lệnh độc lập.
- [ ] Thử nhiều mã thông báo cho cùng giao dịch và hai giao dịch thật cùng tiền; mỗi sự thật được ghi đúng một lần, không bỏ hoặc cộng trùng.
- [ ] Ca chính đối chiếu thu 750.000, hoàn thành công 750.000 và thu ròng 0; các nhánh phục hồi/hậu mãi không cộng vào ca này.
- [ ] Thông điệp khách và bản bàn giao nói đúng kết quả đã xác minh, còn theo dõi hồ sơ chưa rõ và không lộ dữ liệu thanh toán thừa.

## Tài liệu tham khảo

1. [Stripe — Place a hold on a payment method](https://docs.stripe.com/payments/place-a-hold-on-a-payment-method): Tra phân biệt cấp quyền thanh toán, thu tiền và hiệu lực quyền thu để không nhầm với giữ tồn. Hạn của đối tác không thay chính sách giữ hàng của nhà bán.
2. [Stripe — Refund and cancel payments](https://docs.stripe.com/refunds): Tra hủy trước thu, hoàn sau thu, hoàn từng phần và trạng thái khoản hoàn; dùng để tách nghĩa vụ kinh doanh khỏi lần thử và kết quả tiền thực tế.
3. [Stripe — Receive Stripe events in your webhook endpoint](https://docs.stripe.com/webhooks): Tra xác minh thông báo, thứ tự sự kiện và gửi lặp; dùng để đặt yêu cầu bằng chứng nhận tiền, không coi thời điểm thông báo là quyết định nhận đơn.
