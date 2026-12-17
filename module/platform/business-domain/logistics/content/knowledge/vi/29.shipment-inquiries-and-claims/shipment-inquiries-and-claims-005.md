# Quản lý thời hạn phản hồi và thời gian chờ bổ sung thông tin

> **Trọng tâm bài học:** Thiết kế thời hạn phản hồi và khoảng chờ bổ sung có thể đối chiếu với sự kiện tiếp nhận, chứng cứ giao nhận và trách nhiệm từng bộ phận. **Nguyên tắc cốt lõi:** Chỉ loại trừ thời gian chờ khách có căn cứ, trong ngân sách cho phép; chờ nội bộ, chuyển nhóm và quét lại không được làm mới cam kết với khách.

## Mục tiêu học tập

- Phân biệt đồng hồ phản hồi, cập nhật tiến độ, xử lý tra soát và hoàn thành nghĩa vụ tiền.
- Tính hạn theo lịch làm việc, giới hạn từng đợt chờ, tổng ngân sách chờ và trần thời gian hồ sơ.
- Xác định mốc bắt đầu/kết thúc chờ từ chứng cứ đúng kiện, lần giao và kênh tiếp nhận.
- Thiết kế quy tắc chuyển trạng thái không đặt lại hạn khi quét trùng, đồng bộ sai thứ tự hoặc mất kết nối.
- Viết tiêu chí nghiệm thu cho giao một phần, chờ nội bộ và tra soát lệch COD mà không kết luận vượt chứng cứ.

Trong tra soát logistics, một hồ sơ có thể đang chờ người nhận gửi ảnh kiện hàng, chờ kho tìm nhật ký bàn giao và chờ tài chính đối chiếu bảng kê thu hộ cùng lúc. Nếu mọi việc chờ đều làm dừng thời hạn phản hồi, hồ sơ sẽ luôn có lý do để chưa đến hạn. Ngược lại, nếu không ghi nhận thời gian khách thực sự cần để bổ sung chứng cứ, bộ phận xử lý có thể bị đánh giá sai và vội kết luận khi thông tin chưa đủ.

Nhiệm vụ phân tích nghiệp vụ là xác định rõ **đồng hồ nào chạy, đồng hồ nào được dừng, từ sự kiện nào đến sự kiện nào và ai chịu trách nhiệm trong từng khoảng thời gian**. Đây là quy tắc vận hành xuyên suốt chăm sóc khách hàng, kho, trung chuyển, giao nhận và thu hộ; không phải chỉ là một trường “hạn xử lý” trên màn hình.

Bài học sử dụng các chính sách và hồ sơ hư cấu cho hàng hóa thông thường, không nguy hại, với khiếu nại hợp lệ. Các con số là giả định học tập, không phải quy định pháp luật hay cam kết mặc định của doanh nghiệp vận chuyển.

## 1. Đặt đúng đối tượng trước khi tính hạn

### Hồ sơ tra soát không đồng nhất với vận đơn

Một hồ sơ tra soát hoặc khiếu nại là đơn vị quản lý công việc và cam kết phản hồi. Nó có thể liên quan đến nhiều đối tượng vận hành:

| Đối tượng | Ý nghĩa đối với việc xác định hạn và thông tin cần bổ sung |
|---|---|
| Đơn hàng | Yêu cầu thương mại của người bán; có thể được chia thành nhiều kiện hoặc nhiều vận đơn |
| Kiện hàng | Đơn vị vật lý được quét, đóng bao, giao nhận và kiểm đếm; là nơi có thể phát sinh thiếu, hỏng hoặc chưa rõ vị trí |
| Vận đơn | Hồ sơ vận chuyển liên kết hành trình và dịch vụ; một vận đơn có thể quản lý nhiều kiện nếu mô hình doanh nghiệp cho phép |
| Lần giao | Một lần nhân viên thực hiện việc giao; lần giao thất bại trước đó không phải bằng chứng của lần giao thành công sau này |
| Hồ sơ tra soát | Công việc cần trả lời một vấn đề cụ thể, gắn với phạm vi kiện, lần giao, chứng từ hoặc khoản COD đang có tranh chấp |

Ví dụ, đơn `DH-701` có hai kiện `K-701A`, `K-701B` cùng vận đơn `VD-701`. Lần giao `LG-01` chỉ giao thành công kiện A; kiện B tiếp tục được xử lý. Hồ sơ hỏi “vì sao chưa nhận đủ hàng” không thể kết thúc chỉ vì vận đơn có một sự kiện “đã giao”. Người xử lý cần biết sự kiện đó áp dụng cho kiện nào, số lượng nào và lần giao nào.

Nếu hồ sơ còn hỏi về tiền thu hộ, cần liên kết thêm khoản phải thu, biên nhận giao hàng và dòng bảng kê COD. Thiếu bảng kê do tài chính chưa cung cấp là việc chờ nội bộ; không được chuyển thành “chờ khách bổ sung” chỉ để kéo dài hạn.

### Xác định đầu vào đủ để bắt đầu

Tách hai mốc:

- **Đủ để tiếp nhận:** nhận diện được người yêu cầu, vấn đề và ít nhất một tham chiếu có thể tra cứu. Từ đây doanh nghiệp đã có trách nhiệm phản hồi.
- **Đủ để kết luận:** có những chứng cứ tối thiểu cho loại khiếu nại đó, chẳng hạn nhật ký bàn giao, bằng chứng giao hàng và bảng kê thu hộ liên quan.

Không dùng yêu cầu “phải đủ toàn bộ hồ sơ mới tiếp nhận” để xóa thời gian khách đã chờ. Nếu thông tin chưa đủ để xác định kiện hoặc vận đơn, vẫn phải ghi nhận lần liên hệ, trả lời rõ phần còn thiếu và áp dụng quy tắc tiếp nhận sơ bộ đã công bố. Trong chính sách minh họa dưới đây, đồng hồ bắt đầu ngay khi kênh hỗ trợ đã nhận được một yêu cầu có thể nhận diện đối tượng và vấn đề; không chờ nhân viên bấm nhận việc.

## 2. Tách các loại thời hạn thay vì dùng một hạn chung

| Đồng hồ | Bắt đầu | Kết thúc hợp lệ | Có dừng khi chờ khách không? |
|---|---|---|---|
| Phản hồi có nội dung lần đầu | Kênh hỗ trợ nhận yêu cầu đủ điều kiện tiếp nhận | Gửi thành công thông tin có ích: kết quả kiểm tra ban đầu, bước xử lý cụ thể hoặc yêu cầu chứng cứ hợp lệ | Không |
| Cập nhật tiến độ | Mốc cập nhật trước hoặc mốc được chính sách chỉ định | Gửi bản cập nhật đúng phạm vi, có tiến độ và bước tiếp theo | Không tự dừng; phải có quy tắc riêng |
| Xử lý hồ sơ | Cùng mốc tiếp nhận | Có kết luận đúng thẩm quyền, đủ căn cứ và đáp ứng điều kiện kết thúc của loại hồ sơ | Chỉ dừng trong các khoảng được chính sách cho phép |
| Chờ bổ sung thông tin | Yêu cầu bổ sung hợp lệ đã gửi thành công | Nhận đủ phần thông tin thiết yếu, rút bỏ nhu cầu chờ hoặc hết giới hạn chờ | Bản thân nó đo khoảng chờ, không phải khoảng xử lý |
| Hoàn thành nghĩa vụ tiền | Quyết định hoàn, bồi hoàn hoặc điều chỉnh tiền có hiệu lực theo quy trình | Có xác nhận thực hiện và đối chiếu khoản tiền tương ứng | Theo chính sách tài chính riêng; không suy ra từ trạng thái tra soát |

Tin tự động “đã nhận yêu cầu” có giá trị xác nhận tiếp nhận nhưng không mặc nhiên là phản hồi có nội dung. Một yêu cầu bổ sung có thể được tính là phản hồi lần đầu chỉ khi nêu đúng thông tin còn thiếu, lý do cần và cách cung cấp; dòng chung chung “vui lòng chờ” không đạt.

Đối với COD, câu “đã xác minh cần điều chỉnh 100.000 đồng” và việc tiền đã được ghi có là hai kết quả khác nhau. Nếu doanh nghiệp tách hai quy trình, kết thúc bước tra soát phải tạo công việc tài chính có chủ sở hữu và hạn riêng. Không thông báo “đã hoàn tất hoàn tiền” khi mới chuyển yêu cầu sang tài chính.

## 3. Một chính sách minh họa đủ cụ thể để tính toán

Giả sử doanh nghiệp hư cấu An Tuyến áp dụng bộ quy tắc sau cho nhóm hồ sơ trong bài:

| Nội dung | Quy tắc minh họa |
|---|---|
| Lịch tính hạn | Thứ Hai đến Thứ Sáu, 08:00–12:00 và 13:00–17:00, múi giờ `Asia/Ho_Chi_Minh` |
| Ngày nghỉ | Theo lịch nghỉ có phiên bản; mọi ví dụ và bài tập bên dưới giả định không có ngày nghỉ bổ sung |
| Mốc bắt đầu | Thời điểm kênh hỗ trợ của doanh nghiệp đã nhận yêu cầu đủ điều kiện tiếp nhận |
| Phản hồi có nội dung lần đầu | Trong 4 giờ làm việc từ mốc bắt đầu |
| Mục tiêu xử lý | Trong 16 giờ làm việc xử lý thực, sau khi loại trừ thời gian chờ được công nhận |
| Chờ khách một đợt | Tối đa 8 giờ làm việc |
| Tổng thời gian dừng hợp lệ | Tối đa 16 giờ làm việc cho cùng hồ sơ, dù yêu cầu bổ sung nhiều đợt |
| Trần tổng thời gian hồ sơ | 32 giờ làm việc từ mốc tiếp nhận, không trừ thời gian chờ |
| Cập nhật khi chưa kết thúc | Ít nhất mỗi 8 giờ làm việc từ lần gửi phản hồi có nội dung gần nhất, kể cả đang chờ khách |
| Chờ kho, giao nhận, trung chuyển, đối tác hoặc tài chính | Không dừng đồng hồ xử lý đối với khách |
| Đúng hạn tại mốc biên | Sự kiện hoàn thành có thời điểm bằng hạn được tính là đúng hạn; sau mốc đó là trễ |

Yêu cầu đến ngoài giờ làm việc vẫn có thời điểm tiếp nhận thực. Phần thời gian tiêu hao theo lịch chỉ bắt đầu trong khung làm việc tiếp theo. Không đổi thời điểm tiếp nhận thành sáng hôm sau, vì như vậy sẽ mất dấu thời gian khách liên hệ và không còn tính được thời gian chờ theo giờ liên tục nếu cần báo cáo.

Trần 32 giờ làm việc ngăn việc kéo dài hồ sơ vô hạn bằng nhiều đợt yêu cầu bổ sung. Đây vẫn là trần theo **giờ làm việc**, không phải 32 giờ liên tục. Nếu dịch vụ cần cam kết theo giờ liên tục hoặc lịch xử lý cuối tuần, phải thiết kế lịch riêng, không tái sử dụng các phép tính của ví dụ này.

### Cách diễn đạt quy tắc tính

Gọi `B(a,b)` là số giờ thuộc lịch làm việc từ thời điểm `a` đến `b`. Với `t0` là mốc tiếp nhận:

```text
Thời gian phản hồi lần đầu = B(t0, thời điểm gửi phản hồi đạt yêu cầu)

Thời gian xử lý thực đến t
  = B(t0, t) - tổng các khoảng chờ hợp lệ đã phát sinh đến t

Đúng hạn xử lý khi đồng thời:
  - thời gian xử lý thực tại lúc kết luận <= 16 giờ;
  - B(t0, lúc kết luận) <= 32 giờ.
```

Các khoảng chờ chồng nhau phải lấy hợp, không cộng hai lần. Tại một thời điểm, hồ sơ không thể được trừ hai giờ cho một giờ thực tế chỉ vì cùng chờ cả ảnh kiện và biên nhận. Thời gian dừng của một đợt cũng không vượt phần ngân sách chờ còn lại.

Khi hồ sơ đang chờ, giao diện nên phân biệt:

- Hạn phản hồi hoặc cập nhật tiếp theo, vốn vẫn xác định được.
- Thời điểm tối đa của đợt chờ hiện tại.
- Số giờ xử lý còn lại.
- Hạn xử lý dự kiến nếu dùng hết thời gian chờ được phép của đợt này.
- Trần tổng thời gian hồ sơ.

Không trình bày một hạn xử lý đang thay đổi như thể nó là một cam kết cố định mới với khách. Khi khách bổ sung sớm, hệ thống phải tính lại hạn từ thời gian dừng thực tế, không mặc nhiên cộng đủ 8 giờ.

## 4. Khi nào được bắt đầu, tiếp tục và kết thúc chờ bổ sung?

### 4.1. Chỉ dừng khi yêu cầu bổ sung là cần thiết và đã gửi thành công

Một đợt chờ hợp lệ cần có đủ:

1. Danh sách thông tin thiết yếu còn thiếu, gắn với câu hỏi cần giải quyết và đúng kiện hoặc lần giao.
2. Lý do doanh nghiệp không thể lấy thông tin ấy từ chứng từ hay hệ thống đang có.
3. Người có thể cung cấp và kênh gửi cụ thể.
4. Nội dung yêu cầu đã gửi thành công, kèm hạn bổ sung rõ ràng.
5. Ngân sách chờ còn lại và người chịu trách nhiệm theo dõi hồ sơ.

Ví dụ hợp lệ: cần người nhận cung cấp ảnh tình trạng phần hàng bên trong khi mở kiện, vì ảnh giao hàng chỉ thể hiện vỏ ngoài. Ví dụ không hợp lệ: yêu cầu người nhận gửi lại ảnh bằng chứng giao hàng mà ứng dụng giao nhận của doanh nghiệp đã lưu đầy đủ.

Bấm “tạo yêu cầu” chưa đồng nghĩa khách đã nhận được yêu cầu. Nếu gửi thư thất bại hoặc tin nhắn bị trả về, không mở khoảng dừng. Nhân viên cần dùng kênh thay thế phù hợp và ghi nhận kết quả. “Gửi thành công” là trạng thái được kênh hỗ trợ xác nhận theo chính sách, không phải chứng minh khách đã đọc.

Nếu yêu cầu gửi sau khi hồ sơ đã trễ, không được lùi thời điểm bắt đầu chờ để làm mất vi phạm đã phát sinh. Tạm dừng hợp lệ từ hiện tại chỉ ảnh hưởng phần thời gian sau đó.

### 4.2. Khách bổ sung một phần không mặc định mở lại trọn ngân sách chờ

Mỗi phần thông tin cần có mã mục, ví dụ:

| Mục cần bổ sung | Vai trò | Cách xử lý khi nhận |
|---|---|---|
| Ảnh phần hàng hỏng của `K-701A` | Thiết yếu để đánh giá hiện trạng | Nếu ảnh đủ rõ, đánh dấu đã nhận đủ mục này |
| Mã mặt hàng bị ảnh hưởng | Thiết yếu để xác định phạm vi yêu cầu | Kiểm tra với đơn hàng và kiện liên quan |
| Thời điểm thuận tiện liên hệ lại | Hỗ trợ điều phối, không chặn kết luận | Không dùng mục này để kéo dài chờ xử lý |

Nếu hai mục thiết yếu đều cần để tiếp tục, nhận một mục chưa kết thúc đợt chờ, nhưng hạn đợt chờ và tổng ngân sách vẫn giữ nguyên. Nếu phần vừa nhận đã đủ để điều tra tiếp mà mục còn thiếu không còn thiết yếu, phải kết thúc chờ ngay; không đợi khách cung cấp cho đủ danh sách cũ.

Gửi lời nhắc hoặc bổ sung hướng dẫn cho cùng yêu cầu không tạo đợt chờ mới. Khi thật sự cần một thông tin mới sau khi đánh giá chứng cứ, đợt mới phải có lý do và được tính vào cùng ngân sách tổng. Không chia một danh sách đã biết thành nhiều lần hỏi để gia hạn.

### 4.3. Tiếp tục từ lúc nhận đủ, không phải lúc nhân viên rảnh để đọc

Đợt chờ kết thúc tại mốc sớm nhất trong các sự kiện sau:

- Kênh hỗ trợ đã nhận đủ thông tin thiết yếu và sau kiểm tra xác nhận thông tin đáp ứng yêu cầu.
- Nhân viên xác định có thể tiếp tục mà không cần phần còn thiếu.
- Hết giới hạn 8 giờ làm việc của đợt hoặc hết ngân sách chờ tổng.
- Chạm trần tổng thời gian hồ sơ.

Nếu khách gửi đủ lúc 10:00 nhưng nhân viên kiểm tra lúc 11:30, mốc kết thúc chờ là 10:00. Khoảng kiểm tra 10:00–11:30 là thời gian doanh nghiệp xử lý. Vì vậy cần lưu riêng thời điểm nhận và thời điểm đánh giá thông tin.

Nếu thông tin gửi đến không đọc được hoặc sai kiện, ghi rõ mục nào chưa đạt và thông báo phần cần làm rõ. Lần gửi chưa đạt không tự kết thúc đợt chờ, cũng không đặt lại hạn đợt cũ. Việc phân loại “chưa đạt” cần căn cứ kiểm tra; trưởng nhóm có thể rà soát để tránh kéo dài chờ bằng cách đánh giá thiếu nhất quán.

Khách có bằng chứng đã gửi trước đó qua một kênh được chấp nhận nhưng dữ liệu vào hệ thống muộn cần được xử lý theo quy tắc thời gian ở phần 7. Không lấy thời điểm nhân viên nhập lại làm mốc mặc định.

### 4.4. Hết chờ không phải hết quyền khiếu nại

Khi hết chờ mà chưa đủ thông tin, chính sách minh họa yêu cầu:

- Kết thúc khoảng dừng và tiếp tục chạy đồng hồ xử lý.
- Chuyển lý do xử lý thành “tiếp tục xác minh, còn thiếu chứng cứ”, không tự kết luận hồ sơ không hợp lệ.
- Thông báo phần còn thiếu, tình trạng hiện tại và bước tiếp theo có thể thực hiện.
- Chuyển trưởng nhóm khi không thể kết luận trong phần thời gian còn lại.

Không tự đóng hồ sơ, từ chối bồi hoàn hoặc sửa trạng thái vận đơn chỉ vì bộ đếm chờ hết giờ. Quyết định đối với khiếu nại cần căn cứ và thẩm quyền riêng. Khách không phản hồi là một dữ kiện, không phải bằng chứng kiện đã được giao đúng hoặc tiền đã được thu đủ.

## 5. Tổ chức trách nhiệm và trạng thái để đồng hồ không bị bỏ quên

Một cách mô hình hóa thực dụng là tách **trạng thái hồ sơ** khỏi **tình trạng tính thời gian**.

| Trạng thái công việc | Tình trạng đồng hồ xử lý | Người phải làm bước tiếp |
|---|---|---|
| Mới tiếp nhận | Đang chạy | Điều phối hỗ trợ phân công |
| Đang xác minh | Đang chạy | Người xử lý hồ sơ và bộ phận được giao việc |
| Chờ khách bổ sung hợp lệ | Tạm dừng trong giới hạn được phép | Khách cung cấp; người xử lý vẫn theo dõi và nhắc |
| Chờ khách nhưng đã hết ngân sách dừng | Đang chạy | Người xử lý và trưởng nhóm quyết định hướng xác minh |
| Chờ kho hoặc tài chính | Đang chạy | Đơn vị được giao; người xử lý hồ sơ vẫn chịu trách nhiệm với khách |
| Đã có kết luận, chờ gửi | Đang chạy | Người có thẩm quyền gửi kết luận |
| Đã gửi kết luận hợp lệ | Dừng đồng hồ tra soát theo chính sách | Theo dõi nghĩa vụ tiếp theo nếu có |

Trạng thái “quá hạn” nên là kết quả đo kèm hồ sơ, không thay thế hoàn toàn trạng thái công việc. Một hồ sơ vừa quá hạn vừa đang xác minh vẫn cần người chịu trách nhiệm và bước tiếp theo.

### Luồng kiểm soát thời hạn và khoảng chờ

```mermaid
flowchart TD
    A["Nhận yêu cầu đủ điều kiện tiếp nhận"] --> B["Khởi động các đồng hồ và phân công người giữ"]
    B --> C["Xác minh đúng kiện, lần giao và chứng từ"]
    C --> D{"Thiếu thông tin thiết yếu từ khách?"}
    D -->|Không hoặc chỉ chờ nội bộ| E["Tiếp tục xử lý; đồng hồ vẫn chạy"]
    D -->|Có| F{"Yêu cầu gửi thành công và còn ngân sách?"}
    F -->|Không| E
    F -->|Có| G["Mở đợt chờ có giới hạn; vẫn cập nhật khách"]
    G --> H{"Đã đủ thông tin, hết chờ hoặc không còn cần?"}
    H -->|Chưa| G
    H -->|Rồi| I["Chốt mốc hiệu lực và tính lại hạn"]
    I --> E
    E --> J{"Đủ căn cứ và đúng thẩm quyền?"}
    J -->|Chưa| C
    J -->|Rồi| K["Gửi kết luận hợp lệ; theo dõi nghĩa vụ tiền riêng"]
```

Nhánh tiếp tục xác minh không có nghĩa được lặp vô hạn: hạn phản hồi, hạn cập nhật và trần tổng vẫn được kiểm tra xuyên suốt; đến ngưỡng phải nhắc hoặc chuyển cấp như quy tắc dưới đây. Trạng thái chờ không chặn kho và giao nhận tiếp tục thu thập chứng cứ sẵn có.

### Điều phối giữa hỗ trợ, kho và giao nhận

Người giữ hồ sơ khách hàng giao các công việc con có hạn nội bộ ngắn hơn hạn đối với khách. Chẳng hạn, kho cần tìm bảng kê bàn giao trước 15:00 để hỗ trợ có thể tổng hợp trước 16:00. Việc giao cho kho không chuyển trách nhiệm phản hồi khách sang một người không tiếp xúc với khách.

Trong lúc chờ ảnh từ khách, kho vẫn có thể kiểm tra nhật ký quét và giao nhận có thể kiểm tra bằng chứng giao hàng. Tạm dừng đồng hồ xử lý theo chính sách không có nghĩa toàn bộ điều tra phải ngừng. Khi đã có đủ căn cứ từ nguồn khác, người giữ hồ sơ phải bỏ điều kiện chờ không còn cần thiết.

Mọi lần đổi người hoặc đổi ca cần bàn giao tối thiểu: vấn đề, phạm vi kiện/lần giao, hạn gần nhất, số giờ còn lại, phần thông tin đang thiếu, người đang được giao việc và lần cập nhật cuối cho khách. Chuyển nhóm không đặt lại bất kỳ đồng hồ đối ngoại nào.

### Nhắc và chuyển cấp theo hành động cần làm

Với chính sách minh họa, có thể thiết kế các cảnh báo vận hành sau:

- Còn 1 giờ làm việc đến hạn phản hồi lần đầu: nhắc người giữ hồ sơ; nếu chưa có người giữ thì nhắc điều phối.
- Đợt chờ còn 2 giờ làm việc: nhắc người giữ kiểm tra các kênh đã nhận và gửi lời nhắc nếu còn thực sự cần khách bổ sung.
- Còn 4 giờ xử lý thực: yêu cầu xác nhận kế hoạch kết luận và các công việc nội bộ còn thiếu.
- Tại hạn hoặc khi đã trễ: chuyển trưởng nhóm, ghi rõ hạn nào bị vi phạm và hành động tiếp theo.

Cảnh báo phải dựa trên phiên bản hạn mới nhất. Nhận đủ chứng cứ làm kết thúc chờ có thể đưa hạn xử lý về sớm hơn dự kiến; cảnh báo cũ phải được cập nhật. Một cảnh báo lặp do quét lại dữ liệu không được tạo hàng loạt công việc hoặc nhiều lời nhắc giống nhau cho khách.

## 6. Sản phẩm mẫu: Bộ quy tắc và phiếu thời hạn hồ sơ tra soát

### 6.1. Hồ sơ hỏng hàng có khoảng chờ hợp lệ

Hồ sơ hư cấu `TS-701` khiếu nại hỏng phần hàng trong kiện `K-701A` của đơn `DH-701`, vận đơn `VD-701`, được tiếp nhận Thứ Hai 09:00. Bằng chứng lần giao `LG-01` chỉ xác nhận giao kiện A; kiện B vẫn thuộc luồng giao hàng tiếp theo, không nằm trong kết luận về hư hỏng kiện A. Ảnh vỏ ngoài đã có, nhưng ảnh phần hàng bên trong chưa có nên cần người nhận bổ sung. Chính sách áp dụng đúng như phần 3; người giữ hồ sơ là nhân viên hỗ trợ, kho chịu trách nhiệm cung cấp nhật ký bàn giao.

| Mốc | Sự kiện | Hệ quả |
|---|---|---|
| Thứ Hai 09:00 | Nhận hồ sơ có thể tra cứu | Bắt đầu phản hồi 4 giờ và xử lý 16 giờ |
| Thứ Hai 11:00 | Gửi kết quả kiểm tra ban đầu và bước tiếp theo | Phản hồi lần đầu sau 2 giờ, đúng hạn |
| Thứ Hai 11:30 | Gửi thành công yêu cầu ảnh phần hàng hỏng, là thông tin thiết yếu chưa có | Bắt đầu chờ; đã dùng 2,5 giờ xử lý |
| Thứ Ba 10:00 | Kênh hỗ trợ nhận đủ ảnh phù hợp | Kết thúc chờ tại 10:00 |
| Thứ Ba 11:30 | Nhân viên xem và xác nhận ảnh đạt | Không được kéo mốc kết thúc chờ đến 11:30 |
| Thứ Tư 16:00 | Đã đối chiếu ảnh, nhật ký bàn giao và được duyệt kết luận về kiện A; gửi kết luận thành công | Kết thúc đồng hồ xử lý tra soát, không suy ra kiện B đã giao hoặc tiền đã hoàn |
| Thứ Tư 16:30 | Hạn xử lý sau khi tính chờ thực tế | Mốc dùng để đánh giá lần gửi kết luận ở trên |

Kiểm tra phép tính:

- Hạn phản hồi lần đầu là Thứ Hai 14:00: 09:00–12:00 được 3 giờ, 13:00–14:00 được 1 giờ.
- Khoảng chờ: Thứ Hai 11:30–12:00 là 0,5 giờ, 13:00–17:00 là 4 giờ; Thứ Ba 08:00–10:00 là 2 giờ. Tổng **6,5 giờ làm việc**.
- Nếu khách chưa gửi, giới hạn 8 giờ của đợt sẽ tới vào Thứ Ba 11:30. Thực tế khách gửi sớm hơn nên chỉ trừ 6,5 giờ.
- Sau Thứ Ba 10:00 còn `16 - 2,5 = 13,5` giờ xử lý. Thứ Ba còn 6 giờ; Thứ Tư cần 7,5 giờ, đến **16:30**.
- Tổng thời gian theo lịch làm việc từ tiếp nhận đến hạn này là `16 + 6,5 = 22,5` giờ, chưa chạm trần 32 giờ.

Nếu nhân viên vẫn giữ “chờ khách” đến 11:30 Thứ Ba, báo cáo sẽ trừ dư 1,5 giờ và tính hạn sai sang ngày sau. Đây là lỗi ảnh hưởng trực tiếp đến việc đo cam kết, không chỉ là chậm cập nhật trạng thái.

Phản hồi có nội dung lúc Thứ Hai 11:00 đặt mốc cập nhật kế tiếp chậm nhất Thứ Ba 11:00 theo chu kỳ 8 giờ làm việc. Yêu cầu bổ sung hợp lệ lúc 11:30 cũng là một cập nhật có nội dung nên đặt lại mốc cập nhật thành Thứ Ba 11:30. Bằng chứng khách gửi lúc 10:00 không tự được tính là một bản cập nhật doanh nghiệp đã gửi cho khách.

**Phiếu thời hạn đầu ra hoàn chỉnh của TS-701**

| Trường kiểm soát | Giá trị sau khi gửi kết luận |
|---|---|
| Phạm vi kết luận | Hư hỏng phần hàng trong K-701A, liên kết LG-01; không đóng thay vấn đề kiện B |
| Mốc tiếp nhận / phản hồi đầu | Thứ Hai 09:00 / Thứ Hai 11:00; tiêu hao 2/4 giờ, đạt |
| Khoảng chờ được công nhận | Thứ Hai 11:30 đến Thứ Ba 10:00; 6,5/8 giờ của đợt, còn 9,5/16 giờ ngân sách tổng |
| Xử lý và trần tổng | Hạn xử lý Thứ Tư 16:30; trần tổng Thứ Sáu 09:00; kết luận gửi Thứ Tư 16:00 |
| Kết quả đo lúc kết luận | 22 giờ làm việc tổng, trừ 6,5 giờ chờ còn 15,5 giờ xử lý; đạt cả 16 giờ xử lý và trần 32 giờ |
| Cập nhật tiến độ | Giả định có bản cập nhật đạt yêu cầu Thứ Ba 11:00 và Thứ Tư 11:00; không có chu kỳ quá 8 giờ làm việc |
| Nghĩa vụ tiếp nối | Nếu kết luận phát sinh hoàn/bồi hoàn, mở việc tài chính với chủ sở hữu và hạn riêng; chưa có xác nhận tiền thì không báo đã trả |

**Ba điểm phân tích thiết kế**

1. Gắn kết luận với kiện và lần giao, không lấy trạng thái chung của vận đơn thay chứng cứ. Nhờ đó kết thúc TS-701 không làm biến mất việc theo dõi kiện B.
2. Tách mốc kênh nhận ảnh và mốc nhân viên kiểm tra, vì 1,5 giờ kiểm tra chậm thuộc trách nhiệm doanh nghiệp; hạn phải dựa trên 6,5 giờ chờ thực tế.
3. Giữ riêng hạn xử lý, trần tổng và chu kỳ cập nhật. Khách vẫn cần biết tiến độ khi hồ sơ đang tạm dừng; đạt hạn kết luận không tự chứng minh mọi lần cập nhật đều đúng hạn.

**Tiêu chí nghiệm thu của sản phẩm mẫu**

| Mã | Given — điều kiện | When — sự kiện | Then — kết quả có thể kiểm chứng |
|---|---|---|---|
| AC-701-1 | Yêu cầu ảnh thiết yếu đã gửi thành công Thứ Hai 11:30 | Cổng nhận đủ ảnh Thứ Ba 10:00, nhân viên xem 11:30 | Chờ kết thúc lúc 10:00, chỉ trừ 6,5 giờ, hạn xử lý là Thứ Tư 16:30 |
| AC-701-2 | Hạn chờ tối đa là Thứ Ba 11:30 | Khách chỉ gửi ảnh sai kiện và đến hạn chưa có ảnh đúng | Đợt dừng kết thúc tại 11:30, tổng dừng đợt là 8 giờ; tiếp tục xác minh và thông báo phần thiếu, không tự từ chối khiếu nại |
| AC-701-3 | Đã kết thúc chờ tại Thứ Ba 10:00 | Bản tin yêu cầu ảnh cũ tới lại sau đó | Không mở lại chờ, không đổi hạn; giữ mã sự kiện và lịch sử hiệu lực để giải thích |
| AC-701-4 | Kết luận đúng phạm vi đã được duyệt | Gửi thành công Thứ Tư 16:00 | Xử lý đạt 15,5/16 giờ; không cập nhật kiện B thành đã giao và không đánh dấu đã chi trả nếu chưa có xác nhận tiền |

AC-701-2 là nhánh ngoại lệ độc lập, không cộng vào dòng thời gian thực tế của TS-701. Nếu nhánh đó xảy ra, phải tính lại hạn theo 8 giờ chờ thực tế được công nhận thay vì giữ con số 6,5 giờ của nhánh chuẩn.

### 6.2. Hồ sơ lệch COD đang chờ nội bộ

Một hồ sơ khác được nhận Thứ Hai 15:30. Đơn `DH-880` gồm hai kiện trên vận đơn `VD-880` và được phép giao một phần:

- Kiện `K-880A` có COD phân bổ 300.000 đồng, có bằng chứng giao nhận ở lần giao `LG-02`.
- Kiện `K-880B` có COD phân bổ 200.000 đồng, chưa giao và chưa có nghĩa vụ thu ở lần giao đó.
- Bảng kê tạm của nhân viên giao nhận chỉ ghi nhận 200.000 đồng cho kiện A.

Khoản cần tra soát ban đầu là **100.000 đồng** giữa 300.000 đồng phải thu cho kiện đã giao và 200.000 đồng đã ghi trên bảng kê. Không mặc nhiên gọi 300.000 đồng là thiếu so với tổng COD 500.000 đồng của cả đơn. Cần kiểm tra tiếp việc thu thực tế, nộp tiền và phân bổ dòng bảng kê trước khi kết luận.

Lúc Thứ Hai 16:00, hỗ trợ yêu cầu tài chính đối chiếu bảng kê, biên nhận và khoản nộp. Đây là chờ nội bộ nên:

- Hạn phản hồi lần đầu vẫn là **Thứ Ba 10:30**.
- Hạn xử lý, nếu không có khoảng chờ khách hợp lệ nào, vẫn là **Thứ Tư 15:30**: Thứ Hai dùng 1,5 giờ, Thứ Ba 8 giờ, Thứ Tư 6,5 giờ.
- Việc đổi hồ sơ sang nhóm “đối soát COD” không làm bắt đầu lại 16 giờ.
- Tài chính chưa trả lời không cho phép gửi “đã giải quyết” hoặc chuyển trách nhiệm thiếu chứng từ sang người nhận.

Nếu đến hạn chỉ xác minh được một phần, phải cập nhật đúng phần đã biết, chuyển cấp và giữ dấu quá hạn. Thông báo đang xử lý tiếp không biến hồ sơ trễ thành đã xử lý đúng hạn.

## 7. Chọn mốc thời gian đáng tin cậy khi quét trùng, sai thứ tự hoặc mất kết nối

Các sự kiện vận hành thường có nhiều thời điểm. BA cần làm rõ ý nghĩa thay vì dùng một trường `updated_at` cho mọi phép tính:

| Mốc thời gian | Ý nghĩa và giới hạn |
|---|---|
| Thời điểm sự việc vận hành xảy ra | Ví dụ thực hiện giao hoặc chụp ảnh; cần xem nguồn và mức độ tin cậy |
| Thời điểm kênh tiếp nhận nhận dữ liệu | Ví dụ cổng hỗ trợ nhận ảnh hoặc hộp thư doanh nghiệp nhận thư; là mốc kết thúc chờ theo chính sách khi thông tin đáp ứng yêu cầu |
| Thời điểm hệ thống nghiệp vụ ghi nhận | Có thể muộn vì hàng đợi đồng bộ hoặc nhập lại |
| Thời điểm nhân viên xác nhận | Cho biết lúc con người kiểm tra, không mặc nhiên là lúc khách bổ sung |

### Sự kiện quét không thay thế sự kiện hồ sơ

Một bản quét “đã giao” đến muộn là chứng cứ mới cần kiểm tra phạm vi, không tự động là kết luận tra soát đã gửi cho khách. Tương tự, cập nhật vị trí kiện ở kho trung chuyển không đặt lại mốc tiếp nhận khiếu nại. Hành trình vận đơn và vòng đời hồ sơ phải liên kết nhưng có quy tắc chuyển trạng thái riêng.

Nếu quét trùng cùng kiện, điểm quét và sự kiện nguồn, hệ thống chỉ ghi nhận hiệu lực một lần. Không được vì quét trùng mà tính thêm một lần giao, mở thêm một hồ sơ hoặc gửi lại cùng yêu cầu ảnh rồi khởi động lại thời gian chờ.

### Dữ liệu đến sai thứ tự

Giả sử ảnh của khách được cổng hỗ trợ nhận Thứ Ba 10:00, nhưng đến 11:00 hệ thống tra soát mới nhận sự kiện; sự kiện “đã gửi yêu cầu bổ sung” của Thứ Hai lại đến lúc 11:05. Hệ thống cần xác định khoảng chờ theo các mốc hợp lệ Thứ Hai đến Thứ Ba 10:00, không xử lý thuần theo thứ tự sự kiện đến rồi để hồ sơ quay lại chờ.

Không xóa một sự kiện cũ chỉ vì có sự kiện mới. Cần giữ nguồn, mã sự kiện và quyết định hiệu lực để giải thích tại sao hạn được tính lại. Nếu dữ liệu mới làm thay đổi kết quả đúng/trễ, lưu cả lịch sử tính trước đó và lần hiệu chỉnh; không âm thầm làm mất một cảnh báo quá hạn đã từng được phát ra.

### Mất kết nối và chứng cứ gửi muộn

Ảnh lưu ngoại tuyến trên thiết bị giao nhận chưa đồng nghĩa hệ thống hỗ trợ đã nhận được ảnh. Giờ thiết bị có thể sai. Không dùng giờ chụp do thiết bị khai báo để tự động lùi mốc tiếp nhận hồ sơ hoặc kết thúc chờ khách.

Ngược lại, nếu ảnh đã được hộp thư doanh nghiệp nhận lúc 10:00 nhưng công cụ tra soát mất kết nối đến 13:00, có thể dùng mốc 10:00 của kênh tin cậy để hiệu chỉnh. Cần phân biệt **doanh nghiệp đã nhận nhưng đồng bộ muộn** với **dữ liệu chưa hề được gửi đến doanh nghiệp**.

Các điểm cần nghiệm thu về công nghệ đều gắn với vận hành: ai thấy hồ sơ vẫn đang chờ sai, khoản thời gian nào bị tính sai, có gửi nhắc nhầm hay không và trưởng ca có thể phục hồi xử lý bằng dữ liệu nào. Không cần lựa chọn kiến trúc kỹ thuật mới để mô tả được các kết quả nghiệp vụ này.

## 8. Dữ liệu và dấu vết cần có để giải thích một hạn xử lý

Một hồ sơ không chỉ cần `due_at`. Tối thiểu phải truy được:

| Nhóm | Nội dung cần lưu hoặc liên kết |
|---|---|
| Phạm vi | Mã hồ sơ, loại vấn đề, đơn hàng, vận đơn, danh sách kiện, lần giao, dòng COD liên quan |
| Tiếp nhận | Mốc nhận ở kênh gốc, kênh, mã thông điệp và mốc ghi nhận vào hệ thống |
| Chính sách | Phiên bản chính sách, lịch làm việc, múi giờ, thời điểm áp dụng và ngưỡng từng loại hạn |
| Phản hồi | Nội dung hoặc tham chiếu nội dung, thời điểm gửi, trạng thái gửi, người gửi, loại phản hồi |
| Đợt chờ | Mã đợt, các mục thiết yếu, lý do, người cần cung cấp, mốc gửi yêu cầu, giới hạn chờ và ngân sách còn lại |
| Thông tin bổ sung | Mã mục, mốc kênh nhận, phạm vi kiện/lần giao, kết quả kiểm tra và người xác nhận |
| Kết thúc chờ | Mốc hiệu lực, lý do đủ thông tin/không còn cần/hết ngân sách và người hoặc quy tắc thực hiện |
| Tính hạn | Lịch sử các hạn, thời gian đã dùng, thời gian được trừ, nguyên nhân và phiên bản phép tính |
| Điều phối | Người giữ hồ sơ, việc giao kho/giao nhận/tài chính, hạn nội bộ và các lần chuyển cấp |
| Kết luận | Căn cứ, thẩm quyền, phạm vi giải quyết, mốc gửi thành công và nghĩa vụ sau kết luận nếu có |

Ảnh và chứng từ chỉ nên được yêu cầu trong phạm vi cần cho vấn đề đang tra soát. Hạn chế quyền xem theo vai trò; không yêu cầu khách gửi dữ liệu tài khoản hoặc thông tin cá nhân không phục vụ xác minh. Thông báo nhắc việc không cần đính kèm toàn bộ bằng chứng hoặc thông tin người nhận.

Khi gộp hai hồ sơ trùng cùng vấn đề, phải bảo toàn mốc tiếp nhận sớm nhất phù hợp, lịch sử phản hồi, khoảng chờ đã dùng và dấu quá hạn. Không tạo hồ sơ mới để có một bộ đồng hồ sạch. Nếu đó là vấn đề thật sự khác, chẳng hạn khiếu nại thiếu hàng mới phát sinh sau khi đã xử lý câu hỏi vị trí kiện, xác định rõ phạm vi mới và liên kết hồ sơ; không dùng hồ sơ mới để thay thế vi phạm của hồ sơ trước.

Thay lịch nghỉ hoặc cam kết sau khi đã tiếp nhận cũng cần quy tắc chuyển tiếp có thẩm quyền. Mặc định trong tình huống này, hồ sơ giữ phiên bản lịch và chính sách tại lúc tiếp nhận. Mọi ngoại lệ hiệu lực hồi tố phải được giải thích và lưu dấu, không sửa hàng loạt để làm đẹp chỉ số.

## 9. Những tiêu chí nghiệm thu quan trọng

Các tiêu chí sau kiểm tra hành vi vận hành, không chỉ kiểm tra bộ đếm trên màn hình.

| Tình huống | Kết quả cần quan sát |
|---|---|
| Nhận Thứ Hai 11:00, chưa gửi phản hồi | Hạn phản hồi là Thứ Hai 16:00; nghỉ trưa không tiêu hao 1 giờ phản hồi |
| Nhận Thứ Sáu 16:00 | Hạn phản hồi là Thứ Hai 11:00 của tuần sau nếu không có ngày nghỉ bổ sung |
| Tin xác nhận tự động gửi ngay khi nhận | Có dấu đã tiếp nhận nhưng đồng hồ phản hồi có nội dung vẫn chạy |
| Tạo yêu cầu ảnh nhưng gửi thất bại | Không mở khoảng dừng; hiển thị việc liên hệ chưa thành công |
| Gửi thành công yêu cầu hợp lệ trước hạn phản hồi | Có thể đạt phản hồi lần đầu nếu nội dung đáp ứng quy tắc; chỉ đồng hồ xử lý được dừng |
| Nhận đủ thông tin trước giới hạn chờ | Kết thúc chờ theo mốc kênh nhận, tính lại hạn theo thời gian dừng thực tế |
| Nhận một trong hai mục thiết yếu | Không mở lại ngân sách; mục nào đã đủ không tiếp tục bị nhắc cung cấp |
| Một mục còn thiếu nhưng nay không cần để điều tra | Người xử lý kết thúc chờ với lý do; đồng hồ xử lý tiếp tục chạy |
| Hai yêu cầu bổ sung có thời gian trùng nhau | Thời gian trùng chỉ được trừ một lần, tổng dừng không vượt ngân sách |
| Hết 8 giờ của đợt khi chưa đủ chứng cứ | Tự kết thúc dừng; không tự từ chối hoặc đóng khiếu nại |
| Chờ kho tìm nhật ký bàn giao hoặc chờ đối tác chuyển POD | Đồng hồ xử lý với khách vẫn chạy, có việc nội bộ và người chịu trách nhiệm |
| POD chỉ xác nhận một trong hai kiện | Không coi toàn bộ yêu cầu giao thiếu đã giải quyết; xác định riêng kiện chưa có bằng chứng |
| Bản quét được gửi lặp hoặc đến sai thứ tự | Không tạo thêm lần giao, không đặt lại hạn, không quay lại trạng thái chờ đã kết thúc |
| Khách gửi đủ qua kênh tin cậy lúc 10:00, công cụ đồng bộ lúc 13:00 | Tính theo 10:00; lưu nguyên nhân và lịch sử hiệu chỉnh, hủy lời nhắc chờ không còn phù hợp |
| Hoàn thành tại đúng hạn | Được tính đúng hạn theo mốc hoàn thành đã định nghĩa, không dùng thời điểm nhân viên bấm đóng thay cho thời điểm gửi |
| Có kết luận COD nhưng chưa xác nhận ghi có | Không thông báo đã trả tiền; tạo hoặc giữ công việc tài chính theo phạm vi cam kết |

Cần nghiệm thu cả việc kiểm soát ngoại lệ: người giữ hồ sơ không được tự nhập thời điểm chờ trong quá khứ mà không có chứng cứ và thẩm quyền; chuyển nhóm hay đổi người không được đặt lại hạn; hồ sơ đã quá hạn vẫn phải xuất hiện trong hàng việc đang xử lý.

## 10. Đọc chỉ số mà không che mất trải nghiệm chờ thực tế

Chỉ số đúng hạn xử lý sau khi trừ chờ là chưa đủ. Một nhóm có thể đạt chỉ số này dù khách mất nhiều ngày vì bị hỏi đi hỏi lại. Nên xem đồng thời:

- Tỷ lệ phản hồi có nội dung lần đầu đúng hạn.
- Tỷ lệ hồ sơ hoàn thành đúng cả mục tiêu xử lý và trần tổng thời gian.
- Thời gian từ tiếp nhận đến kết luận theo giờ làm việc chưa trừ chờ, kèm thời gian liên tục nếu cần phản ánh trải nghiệm khách.
- Thời gian xử lý thực sau khi trừ chờ hợp lệ.
- Số đợt và tổng giờ chờ khách; tỷ lệ hồ sơ chạm giới hạn chờ.
- Thời gian chậm kiểm tra thông tin: từ lúc kênh đã nhận đến lúc nhân viên xác nhận.
- Tỷ lệ vi phạm hạn cập nhật tiến độ, kể cả hồ sơ đang chờ khách.
- Hàng việc còn mở đã trễ, tách theo chủ sở hữu và nguyên nhân chờ nội bộ.

Mỗi báo cáo phải nói rõ mẫu số và thời điểm chốt. Tỷ lệ của hồ sơ đã kết thúc trong tuần không thay thế được danh sách hồ sơ đang mở đã trễ. Với hồ sơ đang chờ chưa có kết luận, chưa ghi nhận là hoàn thành đúng hạn chỉ vì đồng hồ xử lý đang dừng.

Khi phân tích nguyên nhân, tách thiếu thông tin thực sự từ khách khỏi việc doanh nghiệp yêu cầu lại thứ đã có, kiểm tra chậm hoặc đồng bộ chậm. Nhật ký quét, bằng chứng giao hàng và bảng kê COD giúp tìm nguyên nhân vận hành; một nhãn “khách chưa bổ sung” không đủ làm căn cứ phân loại.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Lấy tin tự động “đã nhận” làm phản hồi lần đầu | Đồng nhất xác nhận kỹ thuật với trả lời nghiệp vụ; khách chưa biết bước xử lý nhưng báo cáo vẫn đạt | Chỉ chốt đồng hồ khi gửi thành công nội dung có ích; lưu loại thông điệp và kiểm tra được kết quả xác minh hoặc yêu cầu bổ sung cụ thể |
| Chuyển “chờ tài chính” thành “chờ khách” | Dùng nhãn trạng thái thay căn cứ; loại trừ sai thời gian tìm bảng kê COD | Giữ đồng hồ chạy, giao việc tài chính có người nhận và hạn nội bộ; chỉ dừng nếu thực sự thiếu thông tin thiết yếu từ khách chưa có ở nguồn nội bộ |
| Dừng từ lúc soạn yêu cầu ảnh dù gửi thất bại | Nhầm tạo việc với gửi thành công; tính cả thời gian khách chưa được thông báo | Sai: dừng 09:00 lúc tạo. Đúng: chỉ mở chờ tại mốc kênh xác nhận gửi thành công, ghi lần thất bại để liên hệ lại |
| Gửi nhắc hoặc nhận một ảnh là cấp lại 8 giờ | Không định danh đợt và mục thông tin; kéo dài chờ bằng yêu cầu lặp | Dùng chung mã đợt, giữ hạn cũ và đánh dấu từng mục đã đủ; kết thúc sớm nếu phần còn thiếu không còn thiết yếu |
| Dùng lúc nhân viên đọc hoặc giờ ảnh ngoại tuyến làm mốc nhận | Nhầm thời gian xử lý với thời gian doanh nghiệp nhận; trừ sai giờ và nhắc nhầm khách | Lưu riêng giờ kênh nhận, giờ đồng bộ và giờ xác nhận; chỉ hiệu chỉnh theo chứng cứ kênh tin cậy, không tự lùi theo đồng hồ thiết bị |
| Cộng các khoảng chờ chồng nhau hoặc chỉ áp trần từng đợt | Không kiểm tra hợp khoảng và ngân sách tổng; một giờ bị trừ hai lần hoặc hồ sơ vượt 16 giờ dừng | Lấy hợp các khoảng hiệu lực, giới hạn đợt theo số dư tổng; khi hết ngân sách thì chạy lại đồng hồ dù còn thiếu ảnh |
| Đóng toàn đơn vì một POD hoặc đánh dấu hoàn tiền ngay khi duyệt | Gộp phạm vi kiện và nghĩa vụ tiền; che kiện chưa giao hoặc tiền chưa thực hiện | Kết luận đúng kiện/lần giao, đối chiếu COD phải thu của phần đã giao; tách việc tài chính đến khi có xác nhận thực hiện |

## Bài thực hành

Bốn bài độc lập, tăng dần từ tính hạn đến thiết kế xử lý ngoại lệ. Mỗi bài áp dụng lịch và chính sách hư cấu ở phần 3, không có ngày nghỉ bổ sung; không cộng thời gian hay số tiền giữa các bài.

### Bài 1. Phân biệt xác nhận tiếp nhận và phản hồi có nội dung

Hồ sơ `TS-911` hỏi vị trí kiện `K-911` đến Thứ Sáu 16:00. Hệ thống gửi tin tự động xác nhận lúc 16:01. Nhân viên gửi kết quả kiểm tra điểm quét và kế hoạch xử lý vào Thứ Hai 10:00 tuần kế tiếp. Không có khoảng chờ khách; hồ sơ chưa kết thúc sau lần phản hồi này.

Yêu cầu: tính hạn phản hồi đầu, đánh giá phản hồi đã gửi, tính hạn xử lý và hạn cập nhật kế tiếp. Giải thích tin 16:01 có làm dừng đồng hồ phản hồi không.

### Bài 2. Kết thúc chờ theo mốc nhận đủ ảnh

Áp dụng nguyên bộ chính sách hư cấu ở phần 3. Không có ngày nghỉ bổ sung.

Hồ sơ `TS-912` về tình trạng kiện hàng được nhận **Thứ Ba 15:00**. Các sự kiện:

1. Thứ Ba 16:00: gửi phản hồi có nội dung, kèm kết quả kiểm tra tuyến giao.
2. Thứ Ba 16:30: gửi thành công yêu cầu một ảnh thiết yếu của phần hàng bên trong, chưa có ở bất kỳ chứng từ hiện hữu nào. Hồ sơ bắt đầu chờ hợp lệ.
3. Thứ Tư 09:00: người giữ hồ sơ gửi lời nhắc cho đúng yêu cầu ấy; không yêu cầu mục thông tin mới.
4. Thứ Tư 15:00: cổng hỗ trợ nhận được ảnh đủ rõ, đúng kiện và đủ để tiếp tục xác minh.
5. Thứ Năm 09:00: người xử lý mới kiểm tra ảnh rồi chuyển việc cho kho đối chiếu biên bản bàn giao.

Hãy xác định:

- Hạn phản hồi lần đầu và kết quả đáp ứng.
- Hạn tối đa của đợt chờ nếu khách không gửi.
- Tổng thời gian chờ hợp lệ thực tế.
- Hạn xử lý sau khi kết thúc chờ.
- Việc gửi lời nhắc và chuyển cho kho có thay đổi các hạn hay không.
- Sai lệch nếu dùng Thứ Năm 09:00 làm mốc kết thúc chờ.

### Bài 3. Giới hạn ngân sách còn lại khi nhận bổ sung một phần

Hồ sơ `TS-913` được tiếp nhận Thứ Năm tuần trước 08:00. Đến Thứ Hai tuần này 10:00, hai đợt chờ đã khép lại có tổng 12 giờ làm việc hợp lệ, không chồng nhau; ngoài các đợt đó không có khoản dừng nào khác. Thứ Hai 10:00, hỗ trợ gửi thành công một yêu cầu mới có căn cứ, gồm hai mục thiết yếu về kiện `K-913`: ảnh bên trong và mã mặt hàng. Đây là thông tin chỉ phát hiện cần bổ sung sau khi kiểm tra chứng cứ mới, không phải tách nhỏ yêu cầu cũ. Ảnh đủ rõ đến Thứ Hai 14:00, mã mặt hàng đến Thứ Ba 11:00. Bản tin yêu cầu lúc 10:00 còn được đồng bộ lặp lại lúc 10:05.

Yêu cầu: xác định số giờ dừng tối đa còn được dùng, mốc kết thúc dừng, tổng dừng hợp lệ toàn hồ sơ, hạn xử lý và trần tổng. Nêu cách xử lý ảnh một phần và bản tin lặp; nếu đến hạn vẫn chưa đủ căn cứ kết luận thì phải làm gì?

### Bài 4. Thiết kế xử lý giao một phần, lệch COD và đồng bộ muộn

Hồ sơ `TS-914` được nhận Thứ Hai 15:30, phản hồi có nội dung gửi lúc 16:00. Đơn `DH-914`, vận đơn `VD-914` có hai kiện: `K-914A` phân bổ COD 480.000 đồng, `K-914B` phân bổ COD 120.000 đồng. Chính sách cho giao một phần; bằng chứng giao hàng của lần `LG-02` chỉ xác nhận kiện A, kiện B chưa giao nên chưa phát sinh thu trong lần đó. Dòng bảng kê tạm gắn kiện A là 450.000 đồng; chưa đủ chứng cứ xác nhận thực thu hoặc khoản nộp. Hỗ trợ chờ tài chính đối chiếu từ Thứ Hai 16:10, không có yêu cầu khách bổ sung hợp lệ.

Thứ Ba 10:00, hộp thư doanh nghiệp đã nhận chứng từ nộp tiền bổ sung từ nhân viên giao nhận nhưng công cụ tra soát chỉ đồng bộ lúc 13:00. Một bản quét giao của kiện A đến hai lần cùng mã sự kiện nguồn; giao diện vận đơn đang ghi chung “đã giao”.

Yêu cầu: tính hai hạn phản hồi và xử lý; xác định số tiền cần tra soát sơ bộ, không kết luận ai giữ tiền. Lập bốn quy tắc nghiệm thu Given–When–Then cho chờ tài chính, đồng bộ muộn, quét trùng và giao một phần. Nêu điều kiện để kết thúc tra soát khác với xác nhận nghĩa vụ tiền đã hoàn tất.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4</summary>

**Bài 1.** Hạn phản hồi là **Thứ Hai 11:00**: Thứ Sáu còn 1 giờ, Thứ Hai cần 3 giờ. Nội dung gửi lúc 10:00 tiêu hao 3 giờ làm việc nên đạt; tin tự động 16:01 không đạt tiêu chí phản hồi có nội dung. Không có dừng nên 16 giờ xử lý gồm Thứ Sáu 1 giờ, Thứ Hai 8 giờ và Thứ Ba 7 giờ, hạn **Thứ Ba 16:00**. Hạn cập nhật từ Thứ Hai 10:00 thêm 8 giờ làm việc là **Thứ Ba 10:00**; không tính từ tin xác nhận tự động vì nó không mang tiến độ nghiệp vụ.

**Bài 2.**

**Phản hồi lần đầu:** từ Thứ Ba 15:00 đến 17:00 có 2 giờ; cộng Thứ Tư 08:00–10:00 đủ 4 giờ. Hạn là **Thứ Tư 10:00**. Phản hồi Thứ Ba 16:00 được gửi sau 1 giờ làm việc, nên đúng hạn.

**Giới hạn đợt chờ:** Thứ Ba 16:30–17:00 có 0,5 giờ. Thứ Tư 08:00–12:00 có 4 giờ, còn 3,5 giờ tính từ 13:00. Hạn đợt chờ là **Thứ Tư 16:30**. Lời nhắc lúc 09:00 không đặt lại mốc này.

**Thời gian chờ thực tế:** kết thúc ở mốc cổng hỗ trợ nhận đủ ảnh **Thứ Tư 15:00**, không phải lúc người xử lý đọc ảnh. Tổng chờ là `0,5 + 4 + 2 = 6,5` giờ làm việc, vẫn trong giới hạn 8 giờ của đợt.

**Hạn xử lý:** trước khi chờ, đã dùng 1,5 giờ từ Thứ Ba 15:00 đến 16:30; còn `16 - 1,5 = 14,5` giờ. Sau khi tiếp tục, Thứ Tư 15:00–17:00 có 2 giờ; Thứ Năm có 8 giờ; còn 4,5 giờ vào Thứ Sáu. Hạn là **Thứ Sáu 13:30**. Tổng thời gian theo lịch tại hạn này là 22,5 giờ, không vượt trần 32 giờ.

**Chuyển cho kho:** đó là bước xử lý nội bộ nên không được dừng đồng hồ. Hồ sơ vẫn do người giữ hồ sơ chịu trách nhiệm theo dõi và cập nhật cho khách.

**Nếu dùng mốc kiểm tra ảnh:** khoảng từ Thứ Tư 15:00 đến Thứ Năm 09:00 có thêm 3 giờ làm việc. Nếu trừ toàn bộ, sẽ ghi sai 9,5 giờ chờ, vượt cả giới hạn một đợt. Ngay cả khi hệ thống chặn tối đa 8 giờ, nó vẫn trừ dư 1,5 giờ so với 6,5 giờ hợp lệ và tính hạn muộn sai thành Thứ Sáu 15:00. Cần sửa khoảng chờ dựa trên bằng chứng kênh nhận, không chỉ áp trần rồi coi số liệu đã đúng.

**Bài 3.** Ngân sách tổng còn `16 - 12 = 4` giờ, nhỏ hơn trần 8 giờ của đợt. Từ Thứ Hai 10:00 cộng 4 giờ làm việc đạt **Thứ Hai 15:00**; đây là mốc kết thúc dừng dù mã mặt hàng chưa đến. Ảnh lúc 14:00 mới đủ một trong hai mục thiết yếu nên không kết thúc sớm; bản tin lặp 10:05 không làm mới đợt. Tổng dừng toàn hồ sơ là **16 giờ**, không phải 20 giờ hoặc tổng hai khoảng riêng cho từng mục.

Từ Thứ Năm tuần trước 08:00 đến Thứ Hai 10:00 là `8 + 8 + 2 = 18` giờ làm việc. Trừ 12 giờ chờ trước đó đã dùng 6 giờ xử lý, còn 10 giờ. Sau khi hết dừng lúc Thứ Hai 15:00 còn 2 giờ trong ngày và 8 giờ Thứ Ba, nên hạn xử lý là **Thứ Ba 17:00**, cũng là trần 32 giờ từ lúc tiếp nhận (`8 + 8 + 8 + 8`). Mã hàng đến Thứ Ba 11:00 không tạo thêm dừng vì ngân sách đã hết. Nếu không thể kết luận đúng hạn, phải cập nhật khách, chuyển trưởng nhóm và giữ dấu quá hạn sau hạn; không gia hạn bằng yêu cầu lặp hoặc tự từ chối hồ sơ.

**Bài 4.** Hạn phản hồi **Thứ Ba 10:30** (Thứ Hai còn 1,5 giờ; Thứ Ba cần 2,5 giờ); phản hồi 16:00 đạt sau 0,5 giờ. Không có chờ khách hợp lệ nên hạn xử lý **Thứ Tư 15:30** (1,5 + 8 + 6,5 giờ). Khoản cần tra soát sơ bộ là `480.000 - 450.000 = 30.000 đồng`, không phải 150.000 đồng so với COD cả đơn; đó chưa phải kết luận mất tiền hay thiếu nộp.

| Given | When | Then |
|---|---|---|
| TS-914 đang chờ tài chính, không thiếu thông tin thiết yếu từ khách | Đổi nhóm xử lý sang đối soát COD | Đồng hồ xử lý vẫn chạy từ tiếp nhận; hạn Thứ Tư 15:30 không đổi, có người giữ việc và hạn nội bộ |
| Chứng từ đã vào hộp thư doanh nghiệp Thứ Ba 10:00, công cụ nhận lúc 13:00 | Đồng bộ phục hồi | Lưu cả hai mốc, dùng mốc kênh nhận để giải thích tiến độ; không tạo khoảng dừng hay biến chờ nội bộ thành chờ khách |
| Hai bản quét có cùng mã sự kiện nguồn của kiện A và cùng lần giao | Nhận bản lặp | Chỉ một hiệu lực giao và một lần giao; không mở lại hồ sơ, tạo thêm nghĩa vụ COD hoặc đặt lại hạn |
| POD LG-02 chỉ xác nhận K-914A, K-914B chưa giao | Màn hình vận đơn ghi “đã giao” | Chỉ ghi nhận phạm vi A theo chứng cứ, giữ B chưa giao; khoản phải thu lần này là 480.000 đồng, không phải 600.000 đồng |

Chỉ kết thúc tra soát khi đã đối chiếu đầy đủ biên nhận, phân bổ bảng kê và khoản nộp, có kết luận đúng thẩm quyền và gửi thành công cho khách. Nếu phát sinh điều chỉnh/hoàn tiền, giữ công việc tài chính và hạn riêng đến khi có xác nhận thực hiện, đối chiếu đúng khoản. Chứng từ mới đến chưa tự chứng minh nghĩa vụ tiền đã hoàn tất.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không nên chờ đủ chứng cứ kết luận rồi mới bắt đầu đồng hồ phản hồi?
2. Một hồ sơ đang tạm dừng xử lý hợp lệ có còn nghĩa vụ cập nhật tiến độ không? Vì sao?
3. Phân biệt thời điểm chụp ảnh ngoại tuyến, thời điểm kênh doanh nghiệp nhận ảnh và thời điểm nhân viên xác nhận ảnh.
4. Tại sao trạng thái “quá hạn” không nên thay thế trạng thái công việc và người chịu trách nhiệm?
5. Điều gì xảy ra với thời gian chờ đã dùng và dấu vi phạm khi gộp hai hồ sơ trùng cùng vấn đề?
6. Vì sao chỉ số xử lý đúng hạn sau trừ chờ chưa đủ đánh giá trải nghiệm của khách?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án Câu 1–6</summary>

1. **Phải tách tiếp nhận khỏi kết luận.** Khi đã nhận diện được đối tượng và vấn đề, doanh nghiệp có trách nhiệm phản hồi; đợi đủ chứng cứ mới bắt đầu sẽ xóa thời gian khách đã chờ và khuyến khích trì hoãn tiếp nhận.
2. **Vẫn còn.** Theo chính sách bài này, chu kỳ cập nhật tối đa 8 giờ làm việc không dừng theo xử lý. Người giữ hồ sơ phải thông báo tiến độ và bước tiếp theo, vì tạm dừng không có nghĩa không ai theo dõi hồ sơ.
3. **Ba mốc phục vụ ba việc.** Giờ chụp mô tả sự việc và cần kiểm tra độ tin cậy; giờ kênh doanh nghiệp nhận là căn cứ chốt chờ nếu ảnh đạt; giờ xác nhận cho biết độ trễ kiểm tra nội bộ. Gộp chúng sẽ chuyển phần chậm của doanh nghiệp sang khách.
4. **Quá hạn là kết quả đo, không phải bước làm việc.** Hồ sơ vẫn có thể đang xác minh hoặc chờ tài chính; cần giữ chủ sở hữu và hành động tiếp để vi phạm không biến thành một hàng việc không người xử lý.
5. **Bảo toàn và đối chiếu lịch sử.** Giữ mốc tiếp nhận sớm nhất phù hợp, các phản hồi, hợp khoảng chờ và dấu vi phạm; không cộng đôi khoảng trùng hoặc cấp lại ngân sách. Nếu không, thao tác gộp sẽ vô tình làm mới cam kết đối ngoại.
6. **Khách trải nghiệm cả khoảng chờ.** Chỉ số đã trừ chờ có thể đẹp dù khách bị hỏi nhiều lần hoặc kiểm tra ảnh chậm. Cần xem thêm tổng thời gian chưa trừ chờ, số đợt chờ, độ trễ kiểm tra và hồ sơ còn mở đã trễ để tìm đúng nguyên nhân vận hành.

</details>

## Checklist nghiệm thu

- [ ] Xác định được đơn hàng, vận đơn, từng kiện, lần giao và dòng COD mà hồ sơ đang hỏi; không dùng POD một kiện để đóng toàn đơn.
- [ ] Lưu mốc kênh tiếp nhận đủ điều kiện, phiên bản chính sách, lịch nghỉ và múi giờ để người rà soát tính lại được hạn.
- [ ] Phân loại tin tự động, phản hồi có nội dung và kết luận; chỉ chốt từng đồng hồ bằng đúng sự kiện gửi thành công.
- [ ] Mỗi đợt chờ có mục thiết yếu, lý do không lấy được nội bộ, mốc gửi thành công và người giữ hồ sơ; gửi thất bại không được trừ giờ.
- [ ] Kiểm thử giới hạn 8 giờ/đợt, tổng 16 giờ, hợp khoảng chồng nhau và trần 32 giờ; không cấp lại ngân sách khi gửi nhắc hoặc gộp hồ sơ.
- [ ] Kết thúc chờ tại mốc nhận đủ ở kênh tin cậy hoặc mốc giới hạn sớm hơn; tách riêng thời điểm kiểm tra và đồng bộ.
- [ ] Chờ kho, trung chuyển, giao nhận hoặc tài chính vẫn tiêu hao xử lý; có việc nội bộ, người nhận và hạn phù hợp.
- [ ] Kiểm thử quét trùng, sự kiện đến sai thứ tự và đồng bộ sau mất kết nối: không đặt lại hạn, không nhắc lại mục đã đủ, giữ lịch sử hiệu chỉnh.
- [ ] Cảnh báo cập nhật theo phiên bản hạn mới nhất; hồ sơ đang chờ vẫn phải đáp ứng chu kỳ cập nhật 8 giờ và có chuyển cấp khi sắp trễ.
- [ ] Đối chiếu COD theo phần được giao và bằng chứng thực thu/nộp; không thông báo đã trả tiền chỉ từ quyết định điều chỉnh.
- [ ] Thử nghiệm hoàn thành đúng mốc biên và sau biên; dấu quá hạn được giữ khi chuyển nhóm, thay người hoặc sửa dữ liệu có căn cứ.
- [ ] Chỉ yêu cầu chứng cứ cần thiết, giới hạn quyền xem và không gửi toàn bộ dữ liệu người nhận trong thông báo nhắc việc.

## Kết luận

Một quy tắc thời hạn tốt phải giải thích được từng khoảng thời gian của hồ sơ: khách chờ doanh nghiệp bao lâu, phần nào thật sự chờ khách và bộ phận nào phải hành động tiếp. Tách đồng hồ phản hồi, xử lý, chờ bổ sung và thực hiện nghĩa vụ tiền; dùng đúng chứng cứ ở cấp kiện, lần giao và khoản COD; bảo toàn mốc thời gian khi dữ liệu đến muộn. Khi đó, hạn xử lý mới là cam kết vận hành có thể kiểm chứng, thay vì một ngày hẹn có thể bị đặt lại qua mỗi lần đổi trạng thái.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu nguyên tắc xử lý khiếu nại và truy xuất chứng cứ. Bộ số 4/8/16/32 giờ trong bài là chính sách hư cấu, không được suy ra là thời hạn pháp lý hay cam kết của các tổ chức này.

1. [ISO — ISO 10002:2018, Quality management — Customer satisfaction — Guidelines for complaints handling in organizations](https://www.iso.org/)  
   Tra cứu theo mã ISO 10002:2018 về tiếp nhận, theo dõi, điều tra và phản hồi khiếu nại; đối chiếu trách nhiệm và khả năng giải thích tiến độ, không lấy tiêu chuẩn làm nguồn cho SLA minh họa.
2. [Universal Postal Union — Công ước Bưu chính thế giới và Convention Manual](https://www.upu.int/)  
   Tra cứu mục Acts/Convention Manual và nội dung enquiries để đối chiếu cách tổ chức tra soát, thông tin cần trao đổi và trách nhiệm giữa các đơn vị bưu chính; kiểm tra phạm vi áp dụng trước khi đưa thời hạn vào hợp đồng dịch vụ cụ thể.
3. [GS1 — EPCIS and Core Business Vocabulary](https://www.gs1.org/standards/epcis)  
   Tra cứu cách mô tả sự kiện truy xuất và mốc sự kiện/ghi nhận để phân biệt chứng cứ vận hành với sự kiện phản hồi hồ sơ; hỗ trợ nghiệm thu khi quét trùng hoặc đồng bộ muộn mà không tự đặt lại thời hạn.
