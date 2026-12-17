# Quản lý giấy tờ định danh thay đổi theo thời gian

> **Trọng tâm bài học:** Quản lý quan hệ giữa người bệnh và các giấy tờ theo thời gian để tìm đúng hồ sơ, giữ đúng căn cứ của từng lượt khám và kiểm soát tác động đến lịch hẹn, kết quả, viện phí. **Nguyên tắc cốt lõi:** Đổi số giấy tờ không đổi danh tính nội bộ; phải tách hiệu lực giấy tờ, thời điểm cơ sở biết và quyết định sử dụng, đồng thời giữ phiên bản, căn cứ và người chịu trách nhiệm cho mỗi thay đổi.

## Mục tiêu học tập

- Phân biệt mã người bệnh, bản ghi giấy tờ, lịch hẹn, lượt khám, chỉ định và kết quả khi số giấy tờ thay đổi.
- Thiết kế các trường thời gian và trạng thái để tái hiện cả thông tin hiện tại lẫn giấy tờ thực tế đã dùng tại một lượt khám cũ.
- Xây dựng quy tắc xác minh, phê duyệt và phân quyền cho bổ sung giấy tờ, gộp hồ sơ trùng và điều chỉnh hành chính có lưu vết.
- Kiểm chứng đặt trùng lịch bằng hai số giấy tờ, xung đột cập nhật và hành vi gửi lặp yêu cầu trên dữ liệu giả lập.
- Đối chiếu riêng nghĩa vụ người bệnh, bên bảo đảm và khoản phải hoàn khi hủy dịch vụ đã thu tiền; không tự thay đổi phân bổ chỉ vì đổi định danh.

Một người bệnh có thể đổi giấy tờ khi được cấp mới, đổi thông tin cá nhân, hết hạn hoặc phát hiện sai sót. Nếu hệ thống chỉ có một ô “số giấy tờ hiện tại”, việc sửa ô này có thể làm mất căn cứ tiếp nhận cũ, làm lịch hẹn không tìm thấy hồ sơ hoặc khiến đối chiếu viện phí dùng nhầm thông tin. Ngược lại, giữ mọi số giấy tờ mà không quản lý trạng thái có thể làm hai người bị gắn vào cùng một hồ sơ.

Trong vận hành cơ sở y tế, mục tiêu không phải lưu càng nhiều bản chụp càng tốt mà là xác định đúng người, đúng giấy tờ, đúng thời điểm và biết ai đã kiểm chứng. Bài học tập trung vào yêu cầu nghiệp vụ cho tiếp nhận, lượt khám, kết quả, cấp phát thuốc và viện phí; không hướng dẫn chẩn đoán hoặc điều trị. Các mã, người và tình huống dưới đây đều giả lập. Các quy tắc hiệu lực, xác minh và phân quyền là quy ước bài tập, không thay thế quy định pháp lý hay chính sách của một cơ sở cụ thể.

## 1. Giấy tờ thay đổi nhưng người bệnh không trở thành người mới

### 1.1. Mã người bệnh là điểm neo

Mã người bệnh nội bộ cần ổn định qua các lần đổi giấy tờ. Không dùng số giấy tờ làm khóa duy nhất để liên kết toàn bộ hoạt động của người bệnh.

| Đối tượng | Nó đại diện cho điều gì? | Khi giấy tờ thay đổi |
|---|---|---|
| Hồ sơ người bệnh | Người được cơ sở y tế quản lý bằng mã nội bộ | Giữ mã hồ sơ; bổ sung lịch sử giấy tờ đã được xác minh |
| Giấy tờ định danh | Chứng cứ định danh có loại, cơ quan cấp, thời gian hiệu lực và trạng thái kiểm chứng | Tạo bản ghi hoặc phiên bản phù hợp, không mặc nhiên tạo người bệnh mới |
| Lịch hẹn | Cam kết dự kiến về thời gian và nguồn lực phục vụ | Tiếp tục liên kết mã người bệnh; cập nhật thông tin phục vụ liên hệ, kiểm tra theo quy tắc riêng |
| Lượt khám | Một lần người bệnh được tiếp nhận để thực hiện quy trình khám | Ghi nhận giấy tờ nào được dùng lúc tiếp nhận; không viết lại lịch sử chỉ vì có giấy tờ mới |
| Chỉ định dịch vụ | Yêu cầu thực hiện một dịch vụ gắn với lượt khám | Không tự hủy, tạo lại hoặc đổi trạng thái khi giấy tờ được cập nhật |
| Kết quả | Đầu ra của dịch vụ, có phiên bản và người chịu trách nhiệm | Không sửa nội dung kết quả qua chức năng sửa giấy tờ |
| Hồ sơ quyền lợi, viện phí | Dữ liệu dùng để xác định bên chịu tiền và đối chiếu khoản phải thu | Kiểm tra theo thời điểm dịch vụ và hồ sơ thanh toán liên quan, không suy ra từ số giấy tờ mới |

Một lần đổi giấy tờ có thể kéo theo yêu cầu rà soát nhiều đối tượng, nhưng không cho phép hệ thống âm thầm thay đổi mọi đối tượng đó. Phải phân biệt “cập nhật thông tin hiện tại” với “điều chỉnh chứng từ đã phát hành”.

### 1.2. Phân loại thay đổi trước khi chọn thao tác

| Trường hợp | Cách xử lý nghiệp vụ chính | Điều không nên làm |
|---|---|---|
| Cấp giấy tờ mới, số mới, đã chứng minh cùng người | Bổ sung giấy tờ mới và quan hệ thay thế với giấy tờ cũ | Ghi đè số cũ hoặc mở hồ sơ người bệnh mới chỉ vì số khác |
| Cấp lại giấy tờ, giữ nguyên số nhưng thay ngày cấp hoặc thời hạn | Tạo lần cấp/bản ghi giấy tờ mới; giữ thông tin lần cấp trước | Kết luận bản ghi trùng chỉ dựa vào số giống nhau |
| Nhân viên nhập sai số, giấy tờ thực tế không thay đổi | Lập điều chỉnh dữ liệu có lưu giá trị trước, sau và căn cứ | Giả lập một lần đổi giấy tờ không có thật |
| Giấy tờ mới thể hiện tên hoặc thông tin khác | Xác minh sự khác biệt; quản lý thay đổi thông tin nhân thân bằng luồng riêng có liên kết | Tự sửa mọi trường từ bản chụp chưa được xác minh |
| Không đủ căn cứ nối số cũ với số mới | Để yêu cầu ở trạng thái cần xác minh; xử lý tiếp nhận theo phương án được cơ sở cho phép | Dùng tên giống nhau làm bằng chứng duy nhất để nối hồ sơ |
| Phát hiện giấy tờ bị gắn nhầm người | Cách ly liên kết nghi ngờ và mở xử lý sự cố định danh | Chỉ đổi thành “giấy tờ cũ” rồi tiếp tục sử dụng lịch sử đã bị lẫn |

Giấy tờ của người đại diện không phải giấy tờ của người bệnh. Nếu người bệnh chưa có giấy tờ riêng hoặc được đại diện làm thủ tục, phải ghi rõ chủ thể của giấy tờ và quan hệ đại diện; không sao chép số của người đại diện vào trường định danh của người bệnh.

## 2. Mô hình thông tin phải trả lời được câu hỏi “đúng ở thời điểm nào?”

### 2.1. Bộ dữ liệu nghiệp vụ tối thiểu

| Nhóm | Dữ liệu cần làm rõ | Mục đích |
|---|---|---|
| Người bệnh | Mã nội bộ, trạng thái hồ sơ, liên kết hồ sơ trùng nếu có | Không phụ thuộc việc người bệnh dùng số giấy tờ nào |
| Nhận diện giấy tờ | Mã bản ghi giấy tờ, loại, số, nơi/quốc gia cấp nếu áp dụng, lần cấp | Phân biệt những giấy tờ có hình thức hoặc số gần giống |
| Thông tin thể hiện trên giấy tờ | Tên và các trường cần thiết cho nghiệp vụ được phép thu thập | Đối chiếu với hồ sơ, không mặc định mọi trường là dữ liệu hiện tại |
| Hiệu lực giấy tờ | Ngày cấp, ngày bắt đầu hiệu lực nếu có, ngày hết hạn nếu có | Kiểm tra khả năng sử dụng cho một nghiệp vụ tại một thời điểm |
| Quan hệ với người bệnh | Mã người bệnh, căn cứ liên kết, người xác minh, thời điểm xác minh | Biết vì sao giấy tờ này được xác nhận thuộc người này |
| Lịch sử thay thế | Mã giấy tờ trước, mã giấy tờ sau, lý do, mốc chuyển sử dụng | Theo dõi từ số cũ sang số mới mà không xóa dấu vết |
| Kiểm soát thay đổi | Người tạo, người sửa/duyệt, thời điểm ghi nhận, mã yêu cầu, giá trị trước và sau | Truy vết việc cập nhật hoặc điều chỉnh |
| Bằng chứng | Tham chiếu tài liệu được phép lưu, nguồn, mức xác minh, phạm vi truy cập | Kiểm tra lại mà không phát tán bản chụp vào mọi màn hình |

Chỉ thu thập dữ liệu thực sự cần cho quy trình. Không thiết kế mặc định phải lưu bản chụp đầy đủ cho mọi trường hợp nếu cơ sở chưa xác định mục đích, quyền truy cập và thời hạn lưu. Với dữ liệu không có, phân biệt “không áp dụng”, “chưa cung cấp” và “chưa xác minh”; không tự điền ngày hết hạn hay ngày hiệu lực để vượt kiểm tra bắt buộc.

### 2.2. Tách các trục thời gian

Có ít nhất ba câu hỏi khác nhau:

1. **Giấy tờ có hiệu lực trong khoảng nào?** Đây là thông tin của giấy tờ, không phải thời điểm nhân viên nhập hệ thống.
2. **Cơ sở chấp nhận dùng giấy tờ này cho người bệnh, cho nghiệp vụ nào và trong khoảng nào?** Đây là quyết định vận hành có căn cứ. Giấy tờ còn hạn chưa chắc được phép dùng nếu đang có tranh chấp liên kết.
3. **Hệ thống biết và lưu thông tin này từ khi nào?** Đây là thời điểm ghi nhận. Nếu người bệnh mang giấy tờ mới tới muộn, ngày ghi nhận không được tự lùi để trông như cơ sở đã biết từ trước.

Ví dụ, giấy tờ B có hiệu lực từ 10/06/2030 nhưng cơ sở chỉ nhận và xác minh ngày 14/06/2030. Khi xem lại lượt khám ngày 12/06/2030 cần biết: lúc đó nhân viên thực tế dùng giấy tờ A. Việc phát hiện B sau này không làm bằng chứng tiếp nhận cũ tự biến thành B.

Nếu cần ghi nhận một mốc nghiệp vụ trong quá khứ, phải lưu cả mốc được áp dụng và thời điểm hệ thống nhận điều chỉnh, kèm căn cứ, người duyệt. Không cho sửa trực tiếp thời điểm tạo nhật ký.

Quy ước khoảng thời gian phải được thống nhất. Ví dụ, khoảng sử dụng ưu tiên `[14/06/2030, 20/08/2030)` nghĩa là có hiệu lực từ đầu ngày 14/06 đến trước đầu ngày 20/08 theo múi giờ cơ sở. Nếu nguồn ghi giấy tờ hết hạn vào cuối một ngày, phải chuyển đổi đúng quy ước trước khi so sánh; không tự coi ngày hết hạn là đầu ngày đó. Bản ghi cũ không có ngày kết thúc chưa chắc còn được dùng, vì quyết định sử dụng còn phụ thuộc trạng thái và phạm vi nghiệp vụ.

### 2.3. Không gộp tất cả ý nghĩa vào một trường “đang hoạt động”

Nên tách các chiều sau trong phân tích:

- **Kiểm chứng:** chưa kiểm chứng, đang đối chiếu, đã kiểm chứng, không đủ căn cứ hoặc bị bác bỏ.
- **Hiệu lực:** chưa đến hiệu lực, trong hạn, hết hạn, không xác định; có thể tính từ ngày và căn cứ bổ sung.
- **Quan hệ sử dụng:** được chọn ưu tiên cho nghiệp vụ, dùng bổ sung, đã được thay thế hoặc đang bị chặn do xung đột.
- **Liên kết sở hữu:** đã xác nhận thuộc người bệnh nào, đang tranh chấp hoặc đã xác nhận gắn nhầm.

Một giấy tờ có thể đã được kiểm chứng là thật sự thuộc người bệnh nhưng nay hết hạn. Nó vẫn có giá trị để tìm lịch sử theo quy tắc được phép, không mặc nhiên đủ điều kiện cho thủ tục hiện tại. Hai loại giấy tờ cũng có thể cùng hợp lệ; “một giấy tờ ưu tiên” là quy tắc lựa chọn trong một phạm vi, không có nghĩa mỗi người chỉ được tồn tại một giấy tờ.

## 3. Luồng tiếp nhận và xác minh thay đổi

### 3.1. Quy trình đề xuất

```mermaid
flowchart TD
    A["Nhận giấy tờ hoặc yêu cầu điều chỉnh"] --> B["Tìm hồ sơ theo mã nội bộ và dấu hiệu đối chiếu"]
    B --> C["Tạo yêu cầu thay đổi, lưu nguồn và lý do"]
    C --> D["Kiểm tra giấy tờ, mốc thời gian và xung đột"]
    D --> E{"Đủ căn cứ cùng người?"}
    E -- Chưa đủ --> F["Chờ xác minh, áp dụng luồng tiếp nhận ngoại lệ được phép"]
    E -- Có --> G{"Có xung đột hồ sơ hoặc liên kết?"}
    G -- Có --> H["Chặn tự động liên kết, chuyển người có thẩm quyền"]
    G -- Không --> I["Phê duyệt theo mức rủi ro"]
    H -- "Đã có kết luận xử lý xung đột" --> I
    I --> J["Được duyệt: lưu giấy tờ và lịch sử chuyển sử dụng"]
    I --> K["Bị từ chối: giữ căn cứ và lý do, không đổi hồ sơ chính"]
    J --> L["Rà soát tác động tới hoạt động và chứng từ liên quan"]
```

Nhánh “xử lý xung đột” không mặc định sẽ được duyệt. Chỉ khi người có thẩm quyền đã giải quyết và ghi nhận kết luận mới được áp dụng thay đổi. Một yêu cầu chờ xác minh cần có người phụ trách và hạn xử lý nội bộ; không để tình trạng chờ kéo dài mà không ai biết.

### 3.2. Các kiểm tra trước khi chấp nhận

- Tìm bằng số cũ, số mới và mã người bệnh, không chỉ bằng tên. Kết quả tìm kiếm theo giấy tờ cũ phải cho biết đó là giá trị lịch sử.
- Chuẩn hóa giá trị phục vụ tìm kiếm theo loại giấy tờ, nhưng giữ nguyên giá trị đã nhập/đã đối chiếu theo chính sách. Không bỏ số 0 ở đầu, không tự đổi ký tự dễ nhầm thành số.
- So khớp trên bộ thuộc tính thích hợp, ví dụ loại, nơi cấp và số; không áp một quy tắc duy nhất cho mọi loại giấy tờ hoặc mọi quốc gia.
- Cảnh báo nếu cùng một định danh chuẩn hóa đang được xác nhận ở hai người bệnh. Cảnh báo là lý do điều tra, không phải lệnh tự động gộp.
- Kiểm tra ngày cấp, ngày hiệu lực, ngày hết hạn có logic không; thiếu ngày phải xử lý theo ngoại lệ đã thống nhất, không bịa dữ liệu.
- Kiểm tra người bệnh và chủ thể trên giấy tờ. Tên, ngày sinh hoặc thông tin khác lệch nhau cần được giải thích bằng căn cứ, không xử lý bằng điểm tương đồng duy nhất.
- Kiểm tra quyền của người thao tác và yêu cầu tách người nhập/người duyệt trong trường hợp rủi ro cao: chuyển giấy tờ sang hồ sơ khác, gộp hồ sơ, đổi hiệu lực về quá khứ hoặc sửa dữ liệu đã dùng cho đối chiếu chi phí.

Một ảnh chụp do người bệnh gửi có thể là đầu vào của yêu cầu nhưng chưa phải kết luận đã xác minh. Cần phân biệt người gửi, nguồn tài liệu, người kiểm tra và mức xác minh đạt được. Khi chưa chắc chắn, cơ sở cần có phương án tiếp nhận ngoại lệ phù hợp với chính sách của mình; không để chức năng quản lý giấy tờ tự quyết định việc có cung cấp dịch vụ y tế hay không.

### 3.3. Sau khi duyệt: cập nhật có giới hạn

Một thay đổi được duyệt cần hoàn thành như một đơn vị nhất quán: giấy tờ mới được liên kết, lựa chọn ưu tiên được cập nhật, quan hệ thay thế được lưu và nhật ký được ghi. Nếu một phần lỗi, không được trả kết quả “thành công” khiến màn hình này hiện số mới còn màn hình khác mất cả số cũ.

Đối với phần việc cần xử lý tiếp, tạo danh sách rõ ràng thay vì sửa ngầm. Ví dụ: lịch hẹn sắp tới cần kiểm tra thông tin tiếp nhận; hồ sơ bảo hiểm đang chờ phản hồi cần đánh giá có phải bổ sung định danh; bản kết quả đã phát hành cần xem có sai thông tin hành chính hay không. Mỗi đầu việc có người phụ trách, trạng thái và kết quả xử lý.

## 4. Quy tắc lịch sử và ảnh hưởng xuống quy trình y tế

### 4.1. Thông tin hiện tại khác với thông tin tại lúc phát sinh

Màn hình hồ sơ có thể hiển thị giấy tờ ưu tiên hiện tại. Lượt khám nên lưu tham chiếu đến phiên bản giấy tờ đã dùng khi tiếp nhận, kết quả xác minh và thông tin cần thiết để tái hiện chứng từ theo chính sách lưu trữ. Tránh hai cực đoan:

- Mọi chứng từ đều lấy dữ liệu hiện tại mỗi lần mở, làm lịch sử bị thay đổi sau khi sửa hồ sơ.
- Sao chép toàn bộ giấy tờ và ảnh sang mọi đối tượng, làm tăng rò rỉ và khó điều chỉnh có kiểm soát.

Giải pháp nghiệp vụ là xác định đối tượng nào dùng tham chiếu phiên bản bất biến, đối tượng nào cần bản ghi thông tin hành chính tại thời điểm phát sinh, và ai được xem dữ liệu đó. Khi in lại, phải phân biệt **in lại đúng bản đã phát hành** với **phát hành bản điều chỉnh**. Không gọi một bản đã thay nội dung là “in lại không thay đổi”.

### 4.2. Đặt trùng lịch không được che khuất bởi số mới

Nếu cùng một mã người bệnh có lịch hẹn trùng thời gian, việc thay giấy tờ không được làm kiểm tra trùng mất hiệu lực. Hệ thống dùng mã người bệnh đã xác nhận và tài nguyên đặt hẹn để kiểm tra theo quy tắc của cơ sở; không dùng số giấy tờ hiện tại làm khóa chống trùng duy nhất.

Nếu có hai hồ sơ nghi là cùng người nhưng chưa được xác minh, chỉ cảnh báo khả năng trùng để nhân viên đối chiếu. Không âm thầm chuyển lịch, hủy một lịch hoặc tiết lộ lịch của hồ sơ khác cho người yêu cầu. Sau khi xác nhận/gộp hồ sơ, phải rà soát lại xung đột lịch và giao người phụ trách giải quyết, thay vì mặc định giữ hoặc hủy tất cả.

### 4.3. Trả kết quả và cấp phát thuốc

Khi giấy tờ xuất trình khác giấy tờ lúc tiếp nhận, nhân viên được phân quyền cần tra cứu được quan hệ cũ, mới và kết luận xác minh. Hệ thống phải giữ cách xác nhận đúng người nhận theo quy trình cơ sở; số giấy tờ khớp chỉ là một dữ kiện, không thay thế mọi bước kiểm tra.

Người đại diện nhận kết quả hoặc nhận thuốc theo quy trình được phép phải được ghi nhận riêng: ai là người bệnh, ai là người thực hiện nhận và căn cứ được nhận. Không thay giấy tờ người bệnh bằng giấy tờ người nhận. Bài học không quyết định điều kiện chuyên môn hay hướng dẫn sử dụng thuốc.

### 4.4. Viện phí và quyền lợi của từng bên

Đổi giấy tờ không có nghĩa là thay bên phải trả tiền. Hồ sơ quyền lợi cần liên kết với đúng người bệnh, bên bảo đảm chi phí và thời điểm có hiệu lực theo điều kiện áp dụng. Phân tích phải xác định riêng:

- Phần người bệnh tự chịu, gồm khoản không thuộc phạm vi và phần cùng chi trả nếu có.
- Phần bên bảo hiểm hoặc bên bảo đảm khác dự kiến chịu.
- Phần cơ sở đang chờ đối chiếu, chưa được chấp nhận hoặc phải xử lý chênh lệch.
- Khoản người bệnh đã nộp, khoản phải thu còn lại, khoản cần hoàn và trạng thái hoàn.

Các con số dự kiến không được trình bày như quyết định chi trả cuối cùng. Nếu bên bảo đảm yêu cầu xác minh thêm vì số giấy tờ đã đổi, giữ được trạng thái đang chờ và phân công xử lý; không tự chuyển toàn bộ phần chờ đó thành nợ người bệnh hoặc tự xóa khoản phải thu. Quy tắc tạm thu, hoàn tiền, điều chỉnh và thông báo phải được chủ quy trình phê duyệt.

Hủy một dịch vụ đã thu tiền là luồng nghiệp vụ riêng có kiểm tra tình trạng thực hiện, chứng từ thu và quyền phê duyệt. Lý do “đổi giấy tờ” không phải quyền để xóa dịch vụ hay xóa biên nhận. Thông tin định danh sửa đúng chỉ hỗ trợ liên kết chứng từ với đúng người.

### 4.5. Điều chỉnh kết quả đã phát hành

Nếu kết quả chỉ sai thông tin hành chính, phải đi qua luồng điều chỉnh phù hợp: người được phép xác nhận phạm vi sai, duyệt bản thay thế/đính chính, giữ bản trước và liên kết các phiên bản. Nhật ký cần chỉ ra trường hành chính nào đã đổi, lý do, người duyệt, thời điểm và bản phát hành nào bị thay thế. Không sửa nội dung chuyên môn trong màn hình giấy tờ và không xóa dấu vết bản đã được gửi đi.

Nếu nghi kết quả thuộc sai người, đây không còn là sửa số giấy tờ thông thường. Cần chặn phân phối tiếp theo theo quy trình sự cố, rà soát đúng đối tượng bị ảnh hưởng và giao người có thẩm quyền xử lý. Không “chữa” bằng cách gắn kết quả sang người khác mà không có quy trình kiểm chứng và lưu vết.

## 5. Hồ sơ trùng, liên kết sai và cập nhật đồng thời

### 5.1. Gộp hồ sơ trùng cần nhiều hơn một số giấy tờ

Có thể xuất hiện hồ sơ A dùng số cũ và hồ sơ B dùng số mới. Trước khi gộp cần xác minh cả hai là cùng người, so sánh thông tin và liệt kê các hoạt động đang liên quan. Không gộp chỉ vì tên, số điện thoại hoặc một ảnh giống nhau.

Khi gộp được phê duyệt:

1. Chọn mã hồ sơ duy trì và lưu ánh xạ từ mã hồ sơ cũ sang mã duy trì; không tái cấp mã cũ cho người khác.
2. Giữ nguồn gốc mọi giấy tờ, lịch hẹn, lượt khám và chứng từ. Việc tìm bằng mã cũ vẫn tìm được hồ sơ duy trì trong phạm vi quyền xem.
3. Kiểm tra hai hồ sơ có lịch trùng, lượt đang mở, dịch vụ đã thu tiền, kết quả đã phát hành hoặc yêu cầu bảo đảm chi phí riêng hay không.
4. Tách danh sách xung đột phải xử lý. Gộp hồ sơ không đồng nghĩa cộng gộp số dư, xóa một khoản thu hoặc nhập hai yêu cầu thanh toán thành một.
5. Ghi nhận người đề nghị, người duyệt, căn cứ, thời điểm, phạm vi và danh sách liên kết trước/sau.

Phải có phương án xử lý gộp nhầm theo chính sách cơ sở. Đây là ca điều tra và khôi phục liên kết có kiểm soát, không phải nút “hoàn tác” đơn giản khi đã phát sinh thêm hoạt động trên hồ sơ duy trì.

### 5.2. Hai nhân viên sửa cùng lúc

Giả sử nhân viên thứ nhất xác minh giấy tờ B trong khi nhân viên thứ hai sửa lỗi số trên giấy tờ A. Nếu hệ thống chỉ lưu giá trị cuối cùng được gửi lên, một thay đổi có thể xóa mất thay đổi kia. Yêu cầu nghiệp vụ nên là:

- Trước khi lưu, đối chiếu phiên bản hồ sơ mà người thao tác đang sử dụng với phiên bản hiện tại.
- Nếu dữ liệu liên quan đã đổi, thông báo xung đột, cho xem phần thay đổi trong quyền truy cập và yêu cầu đối chiếu lại.
- Gửi lặp cùng một yêu cầu do mạng chậm không được tạo thêm giấy tờ hay thêm giao dịch điều chỉnh lần thứ hai.
- Không hiển thị thành công trước khi kết quả lưu và nhật ký được xác nhận.

Các nguyên tắc này bảo vệ tính nhất quán vận hành; bài phân tích không cần ấn định công nghệ lưu trữ cụ thể.

## 6. Phân quyền, hiển thị và dấu vết kiểm tra

Phân quyền không chỉ dựa vào chức danh mà còn theo cơ sở, phạm vi hồ sơ được phụ trách, mục đích sử dụng và nhiệm vụ hiện tại. Bảng sau là thiết kế mẫu cần được cơ sở xác nhận.

| Vai trò | Quyền phù hợp trong bài tập | Giới hạn quan trọng |
|---|---|---|
| Đặt lịch/tiếp nhận | Tìm đúng hồ sơ, xem số được che, gửi yêu cầu bổ sung, xác minh trong phạm vi được giao | Không tự chuyển giấy tờ sang hồ sơ khác hoặc gộp hồ sơ |
| Bộ phận quản lý hồ sơ | Đối chiếu lịch sử và bằng chứng, xử lý yêu cầu, đề nghị gộp/điều chỉnh | Thao tác rủi ro cao cần người duyệt theo cơ chế phân tách |
| Nhân viên thực hiện dịch vụ | Xem thông tin cần để đối chiếu đúng người trong lượt được phân công | Không cần mặc định xem mọi bản chụp hoặc toàn bộ số lịch sử |
| Thu ngân | Xem thông tin cần cho chứng từ và khoản thu của phạm vi phụ trách | Không sửa căn cứ định danh hoặc tự quyết phần bảo hiểm chịu |
| Bộ phận đối chiếu quyền lợi | Xem thông tin cần cho xác minh bên bảo đảm, trạng thái và hiệu lực | Không truy cập rộng vào thông tin không phục vụ đối chiếu |
| Người duyệt/kiểm tra được giao | Xem chi tiết thay đổi và căn cứ trong vụ việc được giao | Không có quyền tùy ý sửa/xóa nhật ký |
| Quản trị kỹ thuật | Quản lý cấu hình và quyền truy cập theo nhiệm vụ | Không mặc định có quyền nghiệp vụ duyệt hồ sơ hoặc xem mọi bản chụp |

Số giấy tờ nên được che trên màn hình danh sách và thông báo. Quyền xem toàn bộ số, tải tài liệu, xuất dữ liệu và sửa dữ liệu là các quyền riêng. Thông báo chuyển việc chỉ cần mã yêu cầu, mã hồ sơ và lý do ngắn; không đưa ảnh giấy tờ hoặc số đầy đủ vào kênh không được phê duyệt.

Nhật ký tối thiểu cần trả lời:

- Ai đã tạo, xem chi tiết hoặc xuất dữ liệu nhạy cảm khi chính sách yêu cầu ghi nhận?
- Ai đề nghị, xác minh, duyệt và áp dụng thay đổi?
- Giá trị nào thay đổi, từ phiên bản nào sang phiên bản nào, có hiệu lực khi nào và được ghi nhận lúc nào?
- Căn cứ nằm ở đâu, thuộc phạm vi truy cập nào?
- Lịch hẹn, lượt khám, kết quả hoặc hồ sơ viện phí nào đã được rà soát hay điều chỉnh tiếp?

Việc cần giữ dấu vết không có nghĩa giữ vô hạn tất cả tài liệu. Chủ quy trình và bên phụ trách dữ liệu phải xác định thời hạn lưu, điều kiện hạn chế truy cập, xóa/ẩn hoặc xử lý hết hạn lưu theo quy định áp dụng. Tránh đưa bản chụp vào chính nhật ký nếu chỉ cần mã tham chiếu; nhật ký có dữ liệu nhạy cảm cũng phải được bảo vệ.

## 7. Sản phẩm mẫu: số mới đến sau một lượt khám

### 7.1. Dữ kiện và quy ước

Toàn bộ dữ kiện là giả lập. Các chuỗi mã bắt đầu bằng `SIM-` không phải định dạng giấy tờ thật. Đơn vị tiền là đồng Việt Nam trong bài tập; tỷ lệ chia tiền chỉ là giả định nghiệp vụ.

- Hồ sơ `NB-SIM-021`: người bệnh giả lập Lê Minh Mẫu.
- Giấy tờ A: bản ghi `GT-SIM-A`, loại A, số `SIM-A-021`, được xác minh thuộc `NB-SIM-021` ngày 05/01/2030. Theo dữ kiện bài tập, A còn trong hạn tới hết ngày 30/06/2030.
- Giấy tờ B: bản ghi được đề nghị `GT-SIM-B`, loại B, số `SIM-B-021`, có hiệu lực từ 10/06/2030. Ngày 14/06/2030, bộ phận hồ sơ nhận đủ căn cứ cho thấy A và B thuộc cùng người và được người có thẩm quyền duyệt dùng B làm giấy tờ ưu tiên từ ngày này. A được giữ để tra lịch sử, không còn được chọn ưu tiên.
- Lượt khám `LK-SIM-0612` được tiếp nhận ngày 12/06/2030 bằng A. Tại thời điểm đó cơ sở chưa được thông báo về B.
- Lịch hẹn `LH-SIM-0620-1` đã có cho `NB-SIM-021`, từ 09:00 đến 09:30 ngày 20/06/2030, tài nguyên `PK-SIM-01`. Nhân viên đang thử tạo `LH-SIM-0620-2` cho cùng người và cùng tài nguyên từ 09:15 đến 09:45 bằng số B. Quy tắc bài tập không cho phép hai lịch này cùng được xác nhận.
- Hồ sơ `NB-SIM-099` được tạo tạm do người đặt lịch từng không tìm thấy số A, có số B chưa kiểm chứng. Người quản lý hồ sơ đã xác minh đây là hồ sơ trùng của `NB-SIM-021`, nhưng quyết định gộp vẫn cần được phê duyệt và ghi nhận.
- Dịch vụ `DV-SIM-02` trong `LK-SIM-0612` chưa thực hiện, tổng phí 500.000; đã thu 500.000 từ người bệnh. Trường hợp này không dùng bảo hiểm. Người có thẩm quyền đã phê duyệt hủy toàn bộ, không có phí giữ lại và cho phép hoàn toàn bộ khoản đã thu. Việc hoàn chưa được thực hiện.
- Một dịch vụ khác `DV-SIM-03` có tổng phí 1.000.000. Hồ sơ quyền lợi đã được chấp nhận theo giả định bài tập: bên bảo đảm chịu 700.000, người bệnh chịu 300.000 và đã nộp đủ 300.000. Bên bảo đảm chưa chuyển tiền. Dịch vụ này độc lập với `DV-SIM-02`.
- Kết quả `KQ-SIM-03-v1` của `DV-SIM-03` đã phát hành ngày 12/06/2030. Bản này ghi nhầm số `SIM-A-012` do lỗi nhập hành chính; bằng chứng tiếp nhận và các bước xác minh xác nhận dịch vụ thuộc đúng `NB-SIM-021`, dùng A có số đúng `SIM-A-021`. Bài tập chỉ yêu cầu điều chỉnh trường số giấy tờ hành chính, không thay nội dung chuyên môn.

### 7.2. Phạm vi bộ quy tắc cần nghiệm thu

1. Mô tả thông tin hiện tại của hồ sơ và thông tin phải còn xem lại được trên `LK-SIM-0612` sau ngày 14/06.
2. Xác định trạng thái của yêu cầu tạo lịch thứ hai; việc đổi số giấy tờ có cho phép bỏ qua kiểm tra trùng không?
3. Liệt kê căn cứ và bước phê duyệt trước khi gộp `NB-SIM-099`; nêu cách tìm lại bằng mã cũ.
4. Phân biệt hủy dịch vụ, hủy/xử lý chứng từ thu và hoàn tiền của `DV-SIM-02`. Sau phê duyệt hủy nhưng trước khi thực hiện hoàn, cơ sở còn nghĩa vụ gì với người bệnh?
5. Với `DV-SIM-03`, xác định mỗi bên chịu bao nhiêu, cơ sở còn chờ thu của ai, và liệu đổi giấy tờ có thay phân bổ này không.
6. Đề xuất cách phát hành bản điều chỉnh cho `KQ-SIM-03-v1`; giá trị nào là số đúng cần dùng và vì sao không thay trực tiếp bằng B?
7. Nêu ít nhất ba truy cập hoặc thao tác phải bị từ chối khi không đủ quyền.

### 7.3. Đầu ra nghiệp vụ hoàn chỉnh và diễn giải

**Thông tin hồ sơ và thời gian.** Hồ sơ duy trì là `NB-SIM-021`. Từ 14/06, B là giấy tờ ưu tiên đã được kiểm chứng và duyệt theo dữ kiện. A vẫn tồn tại với lịch sử xác minh và trạng thái đã chuyển ưu tiên sang B; không ghi A là hết hạn ngày 14/06 chỉ để đóng quan hệ sử dụng. Lượt `LK-SIM-0612` vẫn phản ánh đã tiếp nhận bằng A, số `SIM-A-021`. Ngày có hiệu lực của B và ngày cơ sở biết B phải được lưu riêng.

**Lịch hẹn.** Yêu cầu xác nhận `LH-SIM-0620-2` phải bị chặn theo quy tắc bài tập vì khoảng 09:15–09:30 chồng lấn với lịch đã có trên cùng tài nguyên và cùng người bệnh. Hệ thống đưa về xử lý đổi lịch hoặc giải quyết xung đột có chủ đích, không tự hủy lịch cũ. Nếu trước khi gộp chỉ tìm thấy hồ sơ tạm, cần cảnh báo trùng và chuyển đối chiếu; không dùng số B để né kiểm tra.

**Gộp hồ sơ.** Số B chưa kiểm chứng trên hồ sơ tạm không tự chứng minh sở hữu. Phải dùng kết luận xác minh cùng người, căn cứ liên kết A/B, danh sách hoạt động hai hồ sơ và quyết định phê duyệt. Sau gộp, mã `NB-SIM-099` trở thành mã tham chiếu lịch sử dẫn tới `NB-SIM-021` trong phạm vi được phép, không bị cấp lại. Rà soát lịch và chứng từ còn mở, giữ nguồn gốc từng liên kết.

**Dịch vụ hủy.** `DV-SIM-02` được chuyển trạng thái hủy theo quyết định đã duyệt nhưng chứng từ thu 500.000 không biến mất. Tạo liên kết giữa yêu cầu hủy, chứng từ điều chỉnh phù hợp và hồ sơ hoàn 500.000. Trước khi khoản hoàn thực sự được thực hiện và đối soát, trạng thái phải là còn phải hoàn/chờ hoàn, không phải “đã hoàn”. Sau hoàn đủ, người bệnh không còn chịu khoản phí của dịch vụ này theo dữ kiện; phải kiểm tra chứng từ chi trả và số dư tương ứng.

**Phần chịu tiền.** Với `DV-SIM-03`: 700.000 do bên bảo đảm chịu và chưa chuyển; 300.000 do người bệnh chịu và đã nộp. Tổng bằng 1.000.000. Cơ sở còn chờ thu 700.000 từ bên bảo đảm, không ghi người bệnh còn nợ 700.000. Đổi giấy tờ không đổi phân bổ đã được chấp nhận này. Không lấy khoản hoàn của `DV-SIM-02` bù trừ tự động vào `DV-SIM-03`, vì đề không cho phép bù trừ và hai nghiệp vụ độc lập.

**Kết quả điều chỉnh.** Bản điều chỉnh hành chính phải sửa từ `SIM-A-012` thành `SIM-A-021`, là số của A thực tế dùng tại lượt khám. Giữ `KQ-SIM-03-v1`, tạo phiên bản điều chỉnh liên kết với v1, ghi trường thay đổi, lý do và người có quyền duyệt/phát hành. Không dùng B để viết lại bằng chứng của ngày 12/06. Nếu cần thể hiện thông tin hiện tại, phải ghi riêng có nhãn và căn cứ, không thay thế thông tin lịch sử. Việc gửi lại bản điều chỉnh cho bên đã nhận phải theo luồng phân phối được phép và được ghi nhận.

**Giới hạn quyền.** Ví dụ: nhân viên đặt lịch không được xem ảnh giấy tờ đầy đủ chỉ vì tìm lịch; thu ngân không được sửa liên kết giấy tờ; người nhập không được tự duyệt gộp rủi ro cao nếu quy tắc yêu cầu tách người; quản trị kỹ thuật không được sửa bản kết quả hoặc xóa nhật ký bằng quyền quản trị hệ thống.

### 7.4. Bộ tiêu chí chấp nhận của sản phẩm mẫu

Bộ tiêu chí dưới đây là đầu ra phân tích để chủ quy trình và nhóm kiểm thử cùng nghiệm thu. Mọi trạng thái là quy ước bài tập, không phải mã trạng thái chuẩn bắt buộc.

| Mã | Cho trước (Given) | Khi (When) | Thì (Then) |
|---|---|---|---|
| AC-01 | A/B đã có căn cứ cùng người và B được duyệt ưu tiên từ 14/06 | Áp dụng yêu cầu đổi giấy tờ | Hồ sơ vẫn là NB-SIM-021; B ưu tiên từ 14/06; A còn lịch sử và không bị đổi ngày hết hạn 30/06 |
| AC-02 | Lượt LK-SIM-0612 tiếp nhận bằng A trước khi cơ sở biết B | Xem hoặc in lại đúng bản đã phát hành | Tái hiện dữ liệu hành chính của bản gốc; chức năng này không tự thay bằng B và không tự sửa số nhập sai trên kết quả v1 |
| AC-03 | LH-SIM-0620-1 đã xác nhận; B đã liên kết đúng người | Xác nhận LH-SIM-0620-2 | Từ chối xác nhận do chồng lấn 09:15–09:30; giữ lịch cũ, trả mã xung đột cho người có quyền xử lý |
| AC-04 | NB-SIM-099 đã xác minh trùng nhưng chưa có phê duyệt gộp | Nhân viên chỉ có quyền đề nghị yêu cầu gộp | Không thực hiện gộp; chuyển người có quyền duyệt, không tiết lộ dữ liệu ngoài phạm vi được giao |
| AC-05 | Gộp đã được người có thẩm quyền phê duyệt, chọn NB-SIM-021 duy trì | Áp dụng gộp | NB-SIM-099 dẫn tới NB-SIM-021 trong phạm vi quyền xem; còn nguồn gốc liên kết và danh sách xung đột; không xóa khoản thu |
| AC-06 | DV-SIM-02 chưa thực hiện, đã thu 500.000, được duyệt hủy/hoàn đủ | Ghi nhận quyết định hủy nhưng chưa chi hoàn | Dịch vụ đã hủy; khoản phải hoàn là 500.000, trạng thái chờ hoàn; chứng từ thu gốc và tham chiếu điều chỉnh vẫn còn |
| AC-07 | DV-SIM-03 được chấp nhận phân bổ 700.000/300.000, người bệnh nộp đủ | Đổi định danh hoặc đối chiếu công nợ | Người bệnh còn phải trả 0; bên bảo đảm còn phải trả 700.000; không tự bù trừ khoản hoàn của DV-SIM-02 |
| AC-08 | Xác minh kết quả đúng người nhưng v1 sai trường số giấy tờ | Người có quyền duyệt và phát hành bản điều chỉnh | Tạo KQ-SIM-03-v2, sửa SIM-A-012 thành SIM-A-021, liên kết v1; giữ nội dung chuyên môn, lý do, người duyệt và lịch sử phân phối |
| AC-09 | Một yêu cầu cập nhật đã hoàn tất và nhật ký đã ghi | Nhận lại đúng mã yêu cầu do mạng chậm | Trả kết quả đã xử lý; không thêm giấy tờ, phiên bản kết quả hay giao dịch hoàn tiền lần hai |

**Bốn quyết định thiết kế và lý do:**

1. **Mã hồ sơ ổn định, giấy tờ có vòng đời riêng:** tìm bằng số cũ hay số mới đều có thể về cùng người đã xác minh, nhưng việc chọn giấy tờ dùng cho thủ tục vẫn xét trạng thái và thời điểm. Nhờ đó đổi số không sinh đường vòng qua kiểm tra trùng lịch.
2. **Tách hiệu lực và thời điểm biết:** B có hiệu lực từ 10/06 nhưng chỉ được nhận biết/duyệt ưu tiên ngày 14/06; lưu riêng hai mốc giúp giải thích được quyết định ngày 12/06 mà không viết lại quá khứ.
3. **Phân tách thay đổi hồ sơ với phát hành lại:** màn hình định danh không được sửa thẳng kết quả; v2 sửa lỗi nhập của A, không chép B từ hồ sơ hiện tại. Điều này phân biệt in lại bản gốc với đính chính có trách nhiệm.
4. **Sổ nghĩa vụ tách theo dịch vụ và bên chịu tiền:** 500.000 phải hoàn không phải khoản người bệnh nợ âm để tùy ý bù vào 700.000 chờ bên bảo đảm. Tách trạng thái hủy, điều chỉnh và chi hoàn giúp kiểm tra tiền thực sự đã trả hay chưa.

**Nhánh ngoại lệ:** nếu sau đó căn cứ cho thấy B thuộc người khác, dừng tự động liên kết B và chuyển vụ việc cho người có thẩm quyền. Không gộp NB-SIM-099 theo quyết định dựa trên căn cứ đã bị nghi ngờ; rà soát lịch, kết quả và chứng từ từng bị tác động trong phạm vi quyền được giao. Nếu nghi kết quả sai người, dùng luồng sự cố thay vì tiếp tục AC-08 như một lỗi hành chính. Khi truy vấn hồ sơ khác ngoài quyền, chỉ báo cần đối chiếu và mã yêu cầu, không trả ảnh hoặc số đầy đủ.

## 8. Ma trận ca kiểm chứng trước khi đưa quy trình vào sử dụng

Các ca dưới đây dùng dữ liệu giả lập, không dùng ảnh hay số giấy tờ thật trong môi trường thử nghiệm.

| Ca kiểm chứng | Kết quả cần quan sát |
|---|---|
| Thêm B đã đủ căn cứ thay A | Không tạo người bệnh mới; tìm bằng A hoặc B đều về đúng hồ sơ trong quyền xem; hiện đúng trạng thái lịch sử |
| Xem lại lượt khám trước khi cơ sở biết B | Tái hiện giấy tờ đã dùng khi tiếp nhận; không tự lấy số B từ hồ sơ hiện tại |
| A hết hạn nhưng thuộc đúng người bệnh | Có thể tìm lịch sử nếu được phép; không tự coi A đủ điều kiện cho thủ tục hiện tại |
| Hai giấy tờ cùng hợp lệ thuộc hai loại khác nhau | Không bắt xóa một giấy tờ; lựa chọn ưu tiên rõ phạm vi và mốc thời gian |
| Số mới đang gắn vào hồ sơ khác | Cảnh báo xung đột; không tự chuyển giấy tờ, gộp người hoặc tiết lộ chi tiết hồ sơ kia |
| Hai nhân viên cập nhật cùng phiên bản | Người lưu sau được yêu cầu đối chiếu lại; không mất thay đổi của người lưu trước |
| Gửi lặp một yêu cầu đã thành công | Không sinh thêm giấy tờ, phiên bản hoặc bút toán điều chỉnh ngoài ý muốn |
| Tạo lịch bằng số mới khi đã có lịch bằng số cũ | Kiểm tra trùng dựa trên người bệnh và tài nguyên; không tạo đường vòng qua số giấy tờ |
| Duyệt gộp hồ sơ trùng | Còn ánh xạ mã cũ, nguồn gốc dữ liệu và danh sách xung đột; không tự xóa giao dịch tài chính |
| Hủy dịch vụ đã thu tiền | Dịch vụ, chứng từ thu/điều chỉnh và hồ sơ hoàn có trạng thái riêng, liên kết và đối soát được |
| Sửa sai số trên kết quả đã phát hành | Tạo bản điều chỉnh, giữ bản trước; không sửa nội dung chuyên môn qua luồng giấy tờ |
| Người không đủ quyền xem hoặc xuất toàn bộ số | Bị từ chối theo quyền và phạm vi hồ sơ; không rò dữ liệu qua tìm kiếm, thông báo hay xuất tệp |

Sau kiểm chứng, người phân tích phải trả lời được bốn câu hỏi vận hành: **đây là cùng người bệnh dựa trên căn cứ nào; giấy tờ nào được dùng ở thời điểm nào; thay đổi ảnh hưởng những đối tượng nào; và ai được phép xem, quyết định, điều chỉnh?** Nếu chỉ biết số giấy tờ hiện tại mà không trả lời được bốn câu hỏi này, mô hình vẫn chưa đủ để quản lý thay đổi định danh an toàn trong quy trình cơ sở y tế.


## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Ghi đè SIM-A-021 bằng SIM-B-021 trên mọi lượt khám | Dùng một ô số hiện tại làm toàn bộ lịch sử; không giải thích được căn cứ tiếp nhận ngày 12/06 | Sai: đổi trực tiếp mọi chứng từ. Đúng: thêm bản ghi B, giữ A và tham chiếu phiên bản đã dùng; điều chỉnh chứng từ qua luồng riêng |
| Đặt ngày hết hạn A thành 14/06 chỉ vì chuyển ưu tiên sang B | Nhầm hạn giấy tờ với quyết định sử dụng; làm sai dữ liệu tra cứu và kiểm tra thủ tục | Giữ hạn 30/06 của A theo dữ kiện; kết thúc quan hệ ưu tiên tại 14/06 ở trường riêng và ghi căn cứ |
| Tạo hồ sơ mới hoặc cho đặt lịch thứ hai chỉ vì số mới chưa tìm thấy | Dùng số giấy tờ làm khóa người bệnh; bỏ sót lịch chồng lấn và sinh hồ sơ trùng | Tìm thêm mã nội bộ/số lịch sử trong quyền; liên kết sau xác minh; kiểm tra lịch theo người bệnh và tài nguyên trước khi xác nhận |
| Tự gộp hai hồ sơ có cùng tên hoặc số chưa kiểm chứng | Nhầm tín hiệu cảnh báo với bằng chứng sở hữu; lịch sử, kết quả và công nợ của hai người có thể bị trộn | Chặn gộp tự động, lập hồ sơ xác minh, rà soát liên kết đang mở, duyệt tách người theo rủi ro; lưu ánh xạ mã cũ sau gộp đúng |
| Đánh dấu đã hoàn ngay khi dịch vụ bị hủy; chuyển nợ bảo đảm sang người bệnh | Gộp trạng thái dịch vụ với trạng thái dòng tiền và bên chịu; báo sai nghĩa vụ, dễ thu trùng hoặc bỏ hoàn | Giữ chứng từ thu, tạo hồ sơ điều chỉnh/hoàn riêng, chỉ ghi đã hoàn sau chi trả và đối soát; giữ khoản chờ bên bảo đảm đúng bên |
| Cho mọi nhân viên xem ảnh/số đầy đủ hoặc cho quản trị sửa nhật ký | Đồng nhất quyền tìm hồ sơ, xem chứng cứ và phê duyệt; làm lộ dữ liệu, mất khả năng giải trình | Che số theo màn hình, tách quyền xem/xuất/sửa/duyệt, giới hạn theo hồ sơ được giao; chặn sửa/xóa nhật ký tùy ý và kiểm thử cả thông báo/tệp xuất |

## Bài thực hành

Năm bài độc lập dưới đây dùng người bệnh, mã giấy tờ và tài nguyên hoàn toàn giả lập. Không cộng dồn tiền hay quan hệ hồ sơ giữa các bài. Không dùng giấy tờ thật để thay thế dữ kiện.

### Bài 1. Tái hiện thời điểm sử dụng

**Đầu vào:** NB-SIM-401 đã dùng GT-SIM-401A, số SIM-A-401, còn hạn đến hết 31/08/2030. Giấy tờ B có số SIM-B-401 có hiệu lực từ 01/08/2030; cơ sở nhận đủ căn cứ và duyệt B ưu tiên từ 04/08/2030. Lượt LK-SIM-401 diễn ra ngày 02/08/2030, thực tế tiếp nhận bằng A; trước 04/08 cơ sở chưa biết B.

**Đầu ra:** Lập bảng bốn dòng: giấy tờ ưu tiên hiện tại ngày 05/08, căn cứ tại lượt ngày 02/08, ngày hiệu lực B và ngày cơ sở biết/duyệt B. Với mỗi dòng ghi giá trị và lý do; nêu có được đổi ngày hết hạn A thành 04/08 hay không.

### Bài 2. Chặn trùng nhưng không chặn nhầm thời điểm liền kề

**Đầu vào:** Hai số SIM-C-402 và SIM-D-402 đã xác minh thuộc NB-SIM-402. Tại PK-SIM-402 ngày 15/09/2030 đã có lịch xác nhận 08:00–08:20 theo số C. Hai đề nghị dùng số D lần lượt là X: 08:10–08:30 và Y: 08:20–08:40. Quy tắc dùng khoảng đầu đóng, cuối mở; cấm chồng lấn trên cùng người bệnh và tài nguyên. Ngoài lịch đã nêu, không có xung đột hay ràng buộc khác.

**Đầu ra:** Bảng quyết định cho X/Y gồm chồng lấn hay không, được xác nhận hay không và hành động với lịch cũ. Nêu khóa nghiệp vụ dùng để kiểm tra, không chọn số giấy tờ làm khóa duy nhất.

### Bài 3. Gộp có kiểm soát và giữ truy cập mã cũ

**Đầu vào:** Bộ phận hồ sơ đã có căn cứ kết luận NB-SIM-403 và NB-SIM-493 là cùng người; chọn NB-SIM-403 duy trì. NB-SIM-493 có một lượt đang mở và một dịch vụ đã thu 200.000, chưa có quyết định hủy hay hoàn. Nhân viên HS-SIM-01 lập đề nghị gộp nhưng chỉ có quyền đề nghị; chính sách yêu cầu người duyệt khác. Người được giao duyệt HS-SIM-02 chưa ký. Tiếp nhận chỉ được xem dữ liệu tối thiểu của hồ sơ trong phạm vi được giao.

**Đầu ra:** Viết năm bước từ đề nghị tới sau gộp, chỉ rõ điểm phải chờ phê duyệt và cách xử lý nếu HS-SIM-01 thử tự duyệt. Nêu kết quả tìm bằng NB-SIM-493 sau gộp và cách giữ lượt, khoản thu 200.000, nguồn gốc và giới hạn quyền.

### Bài 4. Tách tiền phải hoàn khỏi tiền chờ bảo đảm

**Đầu vào:** NB-SIM-404 vừa đổi số định danh đã xác minh. Dịch vụ A chưa thực hiện, giá 600.000, người bệnh đã trả 600.000, không dùng bảo hiểm; đã duyệt hủy và hoàn toàn bộ, không giữ phí, chưa chi hoàn. Dịch vụ B độc lập có giá 900.000; đã được chấp nhận bên bảo đảm chịu 540.000, người bệnh chịu 360.000 và nộp đủ 360.000; bên bảo đảm chưa trả. Không có ủy quyền bù trừ.

**Đầu ra:** Bảng riêng cho A/B gồm trạng thái dịch vụ theo dữ kiện, phần người bệnh chịu sau quyết định đã nêu, khoản người bệnh còn phải nộp, khoản chờ bên bảo đảm và khoản phải hoàn. Giải thích vì sao không được báo đã hoàn hoặc tự bù tiền A vào khoản B. Không tự suy trạng thái thực hiện của B nếu đề không cho biết.

### Bài 5. Bộ tiêu chí điều chỉnh kết quả và xung đột cập nhật

**Đầu vào:** KQ-SIM-405-v1 đã phát hành cho đúng NB-SIM-405 nhưng sai số hành chính SIM-E-450; giấy tờ thực tế dùng lúc tiếp nhận là SIM-E-405. Số ưu tiên hiện tại là SIM-F-405. Nhân viên tiếp nhận TN-SIM-01 chỉ được gửi đề nghị, không có quyền phát hành; người duyệt/phát hành KQ-SIM-02 có quyền trong hồ sơ được giao. Hai nhân viên có quyền cập nhật hồ sơ cùng đọc phiên bản 7; người thứ nhất lưu thành phiên bản 8 trước khi người thứ hai gửi thay đổi. Một mã yêu cầu điều chỉnh được gửi lại sau khi đã thành công.

**Đầu ra:** Viết ít nhất năm tiêu chí Given–When–Then bao phủ: số cần sửa trên v2, giữ v1 và dấu vết, từ chối phát hành trái quyền, cập nhật từ phiên bản cũ, chống gửi lặp. Không viết tiêu chí sửa nội dung chuyên môn.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1.**

| Dòng cần mô tả | Giá trị | Giải thích |
|---|---|---|
| Ưu tiên tại ngày 05/08 | B, số SIM-B-401 | Quyết định ưu tiên được duyệt và áp dụng từ 04/08 |
| Căn cứ LK-SIM-401 ngày 02/08 | A, số SIM-A-401 | Đây là giấy tờ thực tế dùng, trước khi cơ sở biết B |
| Hiệu lực giấy tờ B | Từ 01/08/2030 | Là mốc của giấy tờ, không phải mốc nhập hệ thống |
| Cơ sở biết/duyệt B | 04/08/2030 | Phải giữ ngày nhận biết thực tế, không lùi về 01/08 |

Không đổi hạn A thành 04/08: A vẫn có hạn hết 31/08 theo đầu vào; chỉ kết thúc lựa chọn ưu tiên từ mốc đã duyệt. Nếu in lại bản gốc của lượt 02/08 phải giữ căn cứ A, không chép B từ hồ sơ hiện tại.

**Bài 2.**

| Đề nghị | Chồng lấn với lịch 08:00–08:20 | Quyết định | Lịch cũ |
|---|---|---|---|
| X: 08:10–08:30 | Có, đoạn 08:10–08:20 | Không xác nhận; chuyển xử lý xung đột/đổi lịch được phép | Giữ nguyên |
| Y: 08:20–08:40 | Không, hai khoảng chỉ tiếp giáp | Được xác nhận theo dữ kiện | Giữ nguyên |

Y bắt đầu đúng lúc lịch cũ kết thúc nên không chồng lấn theo khoảng đầu đóng, cuối mở. Khóa kiểm tra là NB-SIM-402 đã xác minh, PK-SIM-402, ngày và khoảng thời gian; số D không làm mất lịch đặt bằng C. X bị từ chối nên không trở thành lịch mới để tính xung đột với Y.

**Bài 3.** (1) HS-SIM-01 lập đề nghị, đính tham chiếu căn cứ cùng người và mã duy trì. (2) Rà soát lượt đang mở, dịch vụ, thu 200.000, lịch/kết quả nếu có; ghi danh sách xung đột và nguồn gốc. (3) Chờ HS-SIM-02 duyệt đúng phạm vi; từ chối HS-SIM-01 tự duyệt vì người lập không có quyền và phải tách người. (4) Chỉ sau duyệt mới áp dụng gộp nhất quán, lưu ánh xạ NB-SIM-493 → NB-SIM-403, người duyệt, thời điểm và liên kết trước/sau. (5) Kiểm tra tìm bằng mã cũ dẫn về mã duy trì trong quyền; lượt đang mở và thu 200.000 còn truy được nguồn gốc, không tự hủy, hoàn hay xóa khoản thu. Tiếp nhận không vì mã cũ chuyển hướng mà được xem toàn bộ ảnh hoặc dữ liệu ngoài nhiệm vụ. Việc gộp thay cách nhận diện hồ sơ, không phải quyết định thay nghĩa vụ tài chính.

**Bài 4.** Đơn vị: đồng Việt Nam giả lập.

| Dịch vụ | Trạng thái dịch vụ | Người bệnh chịu sau quyết định | Người bệnh còn phải nộp | Chờ bên bảo đảm | Phải hoàn người bệnh |
|---|---|---:|---:|---:|---:|
| A | Đã duyệt hủy; áp dụng trạng thái hủy theo quy trình | 0 | 0 | 0 | 600.000, chờ hoàn |
| B | Đề không nêu trạng thái thực hiện | 360.000 | 0 | 540.000 | 0 |

A vẫn còn nghĩa vụ hoàn 600.000 vì mới duyệt, chưa thực chi; giữ chứng từ thu gốc và liên kết điều chỉnh/hoàn. B có tổng 540.000 + 360.000 = 900.000, người bệnh đã trả đủ phần mình nên 540.000 không phải nợ của họ. Không tự bù trừ vì hai dịch vụ độc lập và không có ủy quyền; đổi số định danh cũng không đổi bên chịu tiền. Chỉ chuyển khoản hoàn sang đã hoàn sau bằng chứng chi trả và đối soát phù hợp.

**Bài 5.** Bộ tiêu chí mẫu:

1. **Given** kết quả đúng người, sai SIM-E-450 và đã có căn cứ tiếp nhận; **When** KQ-SIM-02 duyệt/phát hành điều chỉnh hành chính; **Then** v2 ghi SIM-E-405, không ghi SIM-F-405 vì F là số hiện tại chứ không phải số dùng lúc phát sinh.
2. **Given** v1 đã phát hành; **When** v2 được phát hành; **Then** giữ v1, liên kết v2 với v1, ghi trường trước/sau, lý do, người duyệt và thời điểm; nội dung chuyên môn không bị thay đổi qua luồng này. Có danh sách phân phối bản điều chỉnh được phép để không bỏ sót bên đã nhận bản cũ.
3. **Given** TN-SIM-01 không có quyền phát hành; **When** người này thử phát hành; **Then** từ chối, chỉ cho gửi đề nghị và lưu sự kiện theo chính sách; không tạo một v2 có vẻ hợp lệ.
4. **Given** phiên bản hiện tại là 8; **When** người thứ hai gửi thay đổi dựa trên phiên bản 7; **Then** báo xung đột, yêu cầu tải/đối chiếu lại trong quyền, không ghi đè thay đổi đầu tiên. Quyền cập nhật không miễn kiểm tra phiên bản.
5. **Given** mã yêu cầu điều chỉnh đã thành công; **When** nhận lại cùng mã và cùng nội dung; **Then** trả kết quả đã xử lý, không sinh thêm phiên bản phát hành. Nếu cùng mã nhưng nội dung khác phải báo không khớp và yêu cầu xử lý rõ ràng, không giả định đó là yêu cầu mới.

</details>

## Câu hỏi tự kiểm tra

1. Một giấy tờ đã được kiểm chứng, còn trong hạn nhưng không được chọn ưu tiên có mâu thuẫn không? Vì sao?
2. Tại sao cần giữ cả ngày có hiệu lực của giấy tờ và ngày cơ sở nhận biết nó?
3. Vì sao không thể kết luận hai giấy tờ thuộc cùng người chỉ từ một chuỗi số giống nhau ở hai loại hoặc nơi cấp khác nhau?
4. Nếu giấy tờ đã hết hạn, có phải xóa khỏi tìm kiếm lịch sử để tránh dùng nhầm không?
5. Tại sao gộp đúng hai hồ sơ trùng vẫn chưa đủ để tự hủy một lịch hoặc tự cộng gộp công nợ?
6. Dấu vết nguồn gốc một phiên bản kết quả và nhật ký ai đã xem/xuất hồ sơ phục vụ hai câu hỏi khác nhau nào? Có được mở cả hai cho mọi nhân viên không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không mâu thuẫn. Kiểm chứng trả lời giấy tờ có thuộc đúng người và căn cứ đã được kiểm tra chưa; hạn trả lời thời gian hiệu lực; ưu tiên là lựa chọn sử dụng theo phạm vi. Trộn ba chiều thành một cờ sẽ làm mất ý nghĩa nghiệp vụ.
2. Giấy tờ có thể có hiệu lực trước khi người bệnh cung cấp. Hai mốc giúp tái hiện cơ sở thực sự biết gì lúc tiếp nhận và đánh giá điều chỉnh về quá khứ; không được sửa ngày nhật ký để giả lập biết sớm.
3. Số chỉ có nghĩa trong loại/phạm vi cấp thích hợp. Một chuỗi trùng là tín hiệu cần đối chiếu nguồn cấp và căn cứ sở hữu, không phải kết luận cùng người hoặc lệnh gộp tự động.
4. Không xóa chỉ vì hết hạn. Giữ khả năng tìm lịch sử trong phạm vi được phép, gắn nhãn hết hạn và kiểm tra điều kiện khi dùng cho thủ tục hiện tại; chính sách lưu trữ mới quyết định giữ, ẩn hay xử lý hết hạn lưu.
5. Gộp xác nhận cùng người và chọn mã duy trì; lịch có tài nguyên, thời gian và trạng thái riêng, còn tiền có dịch vụ, bên chịu và chứng từ riêng. Phải xử lý từng xung đột được giao và có phê duyệt tương ứng thay vì biến gộp thành quyền xóa giao dịch.
6. Nguồn gốc phiên bản trả lời ai/căn cứ nào tạo hoặc sửa ra bản này; nhật ký truy cập trả lời ai đã xem/xuất/thực hiện hành động và kết quả kiểm soát. Không mở rộng cho mọi nhân viên vì cả hai có thể chứa dữ liệu nhạy cảm; giới hạn theo mục đích, quyền và hồ sơ được giao.

</details>

## Checklist nghiệm thu

- [ ] Thêm số mới đã xác minh không tạo mã người bệnh mới; tìm bằng số cũ/mới về đúng mã duy trì trong quyền xem.
- [ ] Hiệu lực giấy tờ, thời điểm nhận biết và thời gian ưu tiên lưu riêng; không đổi ngày hết hạn để mô phỏng việc ngừng ưu tiên.
- [ ] Mở lại lượt khám cũ tái hiện giấy tờ đã dùng; in lại bản gốc và phát hành đính chính là hai thao tác khác nhau.
- [ ] Ca đặt bằng số mới nhưng trùng người/tài nguyên bị chặn; lịch tiếp giáp được đánh giá đúng quy ước khoảng thời gian.
- [ ] Gộp có căn cứ, phê duyệt đúng quyền và ánh xạ mã cũ; giữ nguồn gốc lượt, kết quả và chứng từ, không tự xóa giao dịch.
- [ ] Hủy dịch vụ đã thu tiền có liên kết quyết định, chứng từ điều chỉnh và hồ sơ hoàn; không báo đã hoàn khi mới duyệt.
- [ ] Khoản người bệnh chịu, đã trả, phải hoàn và khoản chờ bên bảo đảm được đối chiếu riêng, không tự chuyển bên chịu hoặc bù trừ.
- [ ] Sửa số hành chính trên kết quả đã phát hành tạo phiên bản có liên kết, giữ bản trước, lý do và người duyệt; sai người đi luồng sự cố.
- [ ] Kiểm thử từ chối xem/xuất số đầy đủ, tự duyệt gộp và phát hành trái quyền; danh sách, thông báo và tệp xuất không làm lộ dữ liệu ngoài phạm vi.
- [ ] Xung đột phiên bản không làm mất thay đổi; gửi lặp cùng yêu cầu không tạo giấy tờ, phiên bản hoặc hoàn tiền lần hai; dấu vết có chính sách lưu và bảo vệ.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu chính thức HL7 FHIR R4 v4.0.1, dùng làm điểm đối chiếu mô hình thông tin y tế và truy vết. Đây là một phiên bản tham chiếu xác định, không khẳng định là phiên bản mới nhất. Quy tắc gộp, ưu tiên, thời hạn lưu, phân quyền và chia tiền trong bài là thiết kế giả lập cần cơ sở phê duyệt; tài liệu trao đổi dữ liệu không tự quyết định điều kiện pháp lý hay quyền lợi bảo hiểm tại Việt Nam.

1. [HL7 FHIR R4 — Patient](https://hl7.org/fhir/R4/patient.html): Tra cứu nhiều định danh của một hồ sơ và liên kết giữa các hồ sơ cùng người, gồm cơ chế liên kết hồ sơ được thay thế. Dùng đối chiếu mã người bệnh ổn định và ánh xạ sau gộp, không xem chuẩn là bằng chứng tự động để gộp.
2. [HL7 FHIR R4 — Identifier](https://hl7.org/fhir/R4/datatypes.html#Identifier): Tra cứu phạm vi định danh, giá trị, loại, thời gian sử dụng và bên cấp. Dùng làm cơ sở trao đổi trường dữ liệu; ba trục thời gian của bài là quyết định thiết kế nghiệp vụ, không đồng nhất tất cả với một trường thời gian của chuẩn.
3. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): Tra cứu tác nhân, hoạt động và nguồn dữ liệu tạo hoặc thay đổi một phiên bản; hỗ trợ phân tích căn cứ, người chịu trách nhiệm và liên kết phiên bản điều chỉnh.
4. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): Tra cứu ghi nhận sự kiện phục vụ kiểm tra an ninh và sử dụng dữ liệu; đối chiếu nhật ký truy cập/thao tác với kiểm soát quyền, khác với dấu vết nguồn gốc nội dung.
