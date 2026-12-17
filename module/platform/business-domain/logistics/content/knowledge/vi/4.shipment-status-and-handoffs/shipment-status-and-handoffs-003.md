# Mốc tiếp nhận trách nhiệm qua mỗi lần giao và nhận hàng

> **Trọng tâm bài học:** Xác định mốc một bên thực sự chấp nhận nhận giữ đúng kiện bằng phạm vi, thẩm quyền và bằng chứng của mỗi lần bàn giao. **Nguyên tắc cốt lõi:** Kế hoạch, lượt quét và kết quả giao của một phần hàng không được tự đóng trách nhiệm đối với phần còn lại hoặc nghĩa vụ COD.

## Mục tiêu học tập

- Phân biệt nhận giữ hàng, nhận nhiệm vụ, hoàn tất chứng từ và chuyển giao tiền thu hộ.
- Xác định mốc có hiệu lực cho từng kiện khi nhận một phần, từ chối hoặc nhận có bất thường.
- Kiểm chứng phạm vi và giới hạn của xác nhận theo kiện, bảng kê hoặc bao niêm phong.
- Tái dựng chuỗi nhận giữ khi dữ liệu đến muộn, được gửi lại hoặc cần đính chính.
- Thiết kế bảng kết quả và tiêu chí nghiệm thu ngăn đóng sớm hàng, chứng từ và COD.

## Bối cảnh và phạm vi

Một kiện hàng đã được đọc mã tại cửa kho chưa chắc đã được kho chấp nhận tiếp nhận. Một bảng kê đã có đủ mã cũng chưa chứng minh bên nhận đang giữ đủ từng kiện. Muốn trả lời “ai phải tìm hàng, bảo quản hàng hoặc xử lý tiếp”, người phân tích nghiệp vụ phải nối được **đối tượng bàn giao, bên giao, bên nhận, điều kiện chấp nhận và bằng chứng của mốc chuyển trách nhiệm**.

Bài học tập trung vào trách nhiệm vận hành trong chuỗi lấy hàng, kho, trung chuyển, giao cuối và hoàn hàng. “Trách nhiệm” ở đây không tự đồng nghĩa với quyền sở hữu, bên gây tổn thất hay nghĩa vụ bồi thường pháp lý. Các mã, giờ, số tiền và điều kiện trong ví dụ là quy tắc giả định của một dịch vụ học tập; khi triển khai phải đối chiếu hợp đồng, quy trình và thẩm quyền thực tế.

## 1. Một lần bàn giao cần trả lời điều gì?

Trong vận hành logistics, hàng có thể được chuyển giữa chủ hàng, nhân viên lấy, kho nguồn, nhà thầu chặng trục, kho đích, nhân viên giao, người nhận và bên nhận hoàn. Mỗi lần giao–nhận là một giao dịch nghiệp vụ có phạm vi, không chỉ là một lần thay tên người phụ trách trên hồ sơ.

Một hồ sơ bàn giao dùng được phải trả lời ít nhất sáu câu hỏi:

1. **Đang bàn giao cái gì?** Một kiện độc lập, một bao niêm phong hay một tập kiện thuộc chuyến?
2. **Ai giao và ai được nhận?** Tổ chức, điểm vận hành và người xác nhận có đúng phạm vi được giao không?
3. **Điều gì thực sự xảy ra?** Đã xuất trình, đã kiểm đếm, đã nhận giữ tạm hay đã chấp nhận nhận chặng?
4. **Phạm vi nào được chấp nhận?** Nhận đủ, nhận một phần, nhận có ghi nhận bất thường hay từ chối?
5. **Mốc nào có hiệu lực?** Thời điểm sự việc đã được xác minh khác với thời điểm máy chủ nhận dữ liệu ra sao?
6. **Bằng chứng nào bảo vệ kết luận?** Danh sách mã, xác nhận bên nhận, biên bản, tình trạng, niêm phong và tham chiếu liên quan có đủ theo quy trình không?

Nếu chưa trả lời được, hệ thống có thể lưu sự kiện để điều tra nhưng chưa nên khẳng định một lần chuyển nhận giữ đã hoàn tất. Đặc biệt, phải giao người xử lý cho khoảng trống bằng chứng, thay vì tự chọn bên nhận dự kiến làm bên đang giữ được xác nhận.

**Hai góc nhìn cần tách:** hàng đang ở đâu trên thực tế và bên nào đang được hệ thống xác nhận nhận giữ. Khi dữ liệu chưa đến hoặc có tranh chấp, hai góc nhìn có thể chưa khớp. Không được giả vờ rằng lịch sử hệ thống đầy đủ; cần thể hiện mức xác minh và việc phải làm tiếp.

## 2. Tách các lớp trách nhiệm trước khi chuyển trạng thái

Một lần nhận hàng có thể ảnh hưởng đến nhiều công việc, nhưng không tự đóng tất cả các công việc đó.

| Lớp cần theo dõi | Câu hỏi vận hành | Ví dụ về điểm bắt đầu | Ví dụ về điểm kết thúc hoặc chuyển tiếp | Không được tự suy ra |
| --- | --- | --- | --- | --- |
| Nhận giữ hàng vật lý | Bên nào đã chấp nhận giữ kiện và phải bảo quản hoặc xuất trình nó? | Xác nhận nhận đúng kiện sau bước kiểm phù hợp | Bên nhận tiếp theo chấp nhận đúng kiện; hoặc có xử lý ngoại lệ được phê duyệt | Bên giữ hiện tại chắc chắn gây hỏng trước đó |
| Thực hiện công đoạn | Bên nào phải chia chọn, vận chuyển hoặc tổ chức giao? | Nhận nhiệm vụ đúng phạm vi và điều kiện | Có kết quả công đoạn đủ bằng chứng | Nhận nhiệm vụ là đã nhận hàng vật lý |
| Điều phối dịch vụ | Ai phải giải quyết phần việc chưa hoàn thành với khách hàng? | Chấp nhận yêu cầu dịch vụ | Các điều kiện dịch vụ tương ứng được nghiệm thu | Giao nhà thầu là đơn vị điều phối hết trách nhiệm |
| Chứng từ | Ai phải lập, bổ sung hoặc xác minh hồ sơ bàn giao? | Một sự kiện tạo nghĩa vụ chứng minh | Hồ sơ đầy đủ, được kiểm và liên kết đúng phạm vi | Hàng đã đến thì chứng từ chắc chắn đã hợp lệ |
| Tiền thu hộ | Ai đang phải thu, nộp hoặc đối chiếu khoản COD nào? | Có khoản phải thu hoặc thực thu theo dịch vụ | Bên nhận tiền xác nhận, đối soát theo bảng kê | Có POD là đã nộp tiền; nhận kiện là đã nhận tiền |

Trong một ví dụ giả định, kho đích đã chấp nhận một kiện từ nhà thầu thì mốc nhận giữ của nhà thầu đối với kiện đó kết thúc. Tuy nhiên, nhà thầu có thể vẫn phải bổ sung biên bản chặng hoặc giải trình chênh lệch. Nếu nhân viên giao đã bàn giao kiện cho khách và thu COD, nghĩa vụ giữ kiện kết thúc theo quy tắc giao cuối nhưng nghĩa vụ nộp khoản tiền vừa thu vẫn còn.

Một chỉ báo “bàn giao hoàn tất” vì thế cần nêu rõ là hoàn tất **nhận giữ**, **công đoạn**, **chứng từ** hay **tiền**. Tránh thiết kế một nút duy nhất làm tất cả các lớp chuyển sang “xong”.

## 3. Đơn hàng, kiện, vận đơn và lần giao có phạm vi khác nhau

Trước khi gắn trách nhiệm, cần chỉ rõ đối tượng mà bằng chứng đang xác nhận.

| Đối tượng | Dùng để mô tả | Phạm vi bàn giao cần làm rõ |
| --- | --- | --- |
| Đơn hàng | Yêu cầu hoặc cam kết thương mại, có thể gồm nhiều dòng hàng | Chủ hàng muốn thực hiện phần nào; không dùng một trạng thái đầu đơn thay cho tất cả kiện |
| Kiện hàng | Đơn vị vật lý có danh tính để theo dõi qua mạng | Bên nào đã nhận chính kiện đó, tình trạng và phạm vi kiểm ra sao |
| Vận đơn | Phạm vi dịch vụ vận chuyển và liên kết các kiện | Nhận một kiện không tự chứng minh đã nhận đủ mọi kiện trên vận đơn |
| Lần giao | Một lượt thực hiện giao trong phạm vi cụ thể | Kiện nào được mang đi, ai thực hiện, kết quả nào được chứng minh của lượt đó |
| Bao, lồng hoặc pallet gom | Một đơn vị chứa hoặc nhóm tải tại một thời điểm | Có chấp nhận danh sách thành phần đã chốt không; kiểm cấp ngoài hay kiểm từng kiện |

Ví dụ, vận đơn `VD-700` có ba kiện `K-A`, `K-B`, `K-C`. Kho nhận một bảng kê mang mã `VD-700`, nhưng xác nhận thực nhận chỉ liệt kê A và B. Kết quả đúng là A và B đã được kho nhận; C chưa có bằng chứng chuyển nhận giữ sang kho. Không đánh dấu “đã nhập kho đủ” rồi chờ người dùng tự phát hiện C thiếu.

Nếu lần giao `LG-01` chỉ bàn giao A cho khách, POD của A không kết thúc nhận giữ B hoặc C. Lần giao phải giữ kết quả riêng của từng kiện trong phạm vi được thực hiện. Việc khách ký một chứng từ có thể chứng minh nhiều kiện nếu quy trình cho phép và chứng từ xác định đầy đủ từng kiện; không mặc định một chữ ký luôn tương đương một kiện hoặc toàn bộ vận đơn.

## 4. Chuỗi mốc từ dự kiến đến chấp nhận thực tế

Các bước dưới đây là mô hình phân tích minh họa. Doanh nghiệp có thể gộp thao tác, nhưng phải giữ được ý nghĩa và phạm vi bằng chứng.

| Mốc | Sự việc | Được ghi nhận | Chưa đủ để kết luận |
| --- | --- | --- | --- |
| Dự kiến bàn giao | Lập chuyến, bảng kê hoặc phân công | Bên giao/nhận dự kiến và tập hàng mong đợi | Bên nhận đang giữ hàng |
| Xuất trình | Hàng được đưa tới vị trí kiểm nhận | Có hàng được xuất trình, có thời điểm và chủ thể | Đã kiểm đủ hoặc chấp nhận toàn bộ |
| Kiểm tra | Đếm mã, xem tình trạng ngoài, kiểm niêm phong hoặc kiểm sâu theo quyền | Kết quả của đúng mức kiểm đã thực hiện | Đã kiểm nội dung nếu chỉ nhìn bao bì |
| Quyết định nhận | Người có quyền chấp nhận, từ chối hoặc ghi nhận ngoại lệ | Kết quả từng kiện/phần hàng | Chấp nhận hàng không nêu trong phạm vi |
| Chốt bằng chứng | Lưu xác nhận hợp lệ và liên kết hồ sơ | Mốc chuyển nhận giữ đã được xác minh theo dịch vụ | Mọi tranh chấp chất lượng đã được giải quyết |
| Bàn giao tiếp | Một giao dịch mới được bên tiếp theo chấp nhận | Kết thúc khoảng nhận giữ trước cho đúng đối tượng | Mọi nghĩa vụ tiền và chứng từ của bên trước đã xong |

```mermaid
flowchart TD
    A["Lập phạm vi và bên nhận dự kiến"] --> B["Xuất trình đúng kiện tại điểm bàn giao"]
    B --> C["Kiểm mã, số lượng và tình trạng theo quyền"]
    C --> D{"Bên nhận quyết định thế nào?"}
    D -->|"Chấp nhận"| E["Xác nhận nhận giữ đúng phạm vi"]
    D -->|"Nhận có bất thường"| F["Ghi tình trạng, phạm vi bảo lưu và người xử lý"]
    D -->|"Từ chối"| G["Giữ rõ bên đang giữ hoặc lập nhận giữ tạm"]
    E --> H["Lưu bằng chứng và mốc có hiệu lực"]
    F --> H
    G --> I["Mở ngoại lệ, chưa nhận đủ chặng"]
    H --> J["Theo dõi công đoạn trong khoảng nhận giữ"]
    J --> K["Bàn giao tiếp bằng giao dịch mới"]
    I --> C
    K --> C
```

Nhận có ghi nhận bất thường không nhất thiết là từ chối. Ví dụ, kho được phép tiếp nhận kiện có bao bì rách khi hai bên ghi tình trạng, chụp bằng chứng và mở hồ sơ xử lý. Khi đó kho đã nhận giữ theo phạm vi chấp nhận, nhưng biên bản không biến tình trạng rách thành “hàng nguyên vẹn”. Cũng không từ biên bản đó suy ra ngay bên nào phải bồi thường.

**Nhận giữ tạm cần một loại hồ sơ riêng nếu vận hành có việc này.** Một kiện bị từ chối nhưng đã được đưa vào khu an toàn của kho không thể vẫn được mô tả như đang trên xe nếu thực tế không còn ở đó. Phải ghi rõ ai giữ tạm, mục đích, phạm vi, điều kiện xuất trả và người phải quyết định. Nhận giữ tạm không mặc nhiên là nhận hoàn thành công đoạn hoặc chấp nhận chất lượng; không dùng nó để xóa ngoại lệ đang mở.

## 5. Bộ dữ liệu tối thiểu của một hồ sơ bàn giao

Không cần bắt đầu bằng thiết kế công nghệ. Hãy bắt đầu từ các câu hỏi mà kho, điều phối, đối tác và đối soát phải trả lời được.

| Nhóm dữ liệu | Nội dung cần chốt | Lý do vận hành |
| --- | --- | --- |
| Danh tính giao dịch | Mã lần bàn giao bền vững, loại bàn giao, liên kết giao dịch trước/sau nếu có | Phân biệt gửi lại cùng giao dịch với một lần bàn giao mới |
| Phạm vi | Tập mã kiện hoặc đơn vị gom, danh sách thành phần/phiên bản nếu áp dụng | Đối chiếu thiếu, thừa và nhận một phần |
| Chủ thể | Bên giao, bên nhận, điểm, vai trò người xác nhận | Không nhầm người quét với người có quyền chấp nhận |
| Kết quả từng đối tượng | Chấp nhận, từ chối, chưa xác minh; tình trạng và mức kiểm | Không kéo trạng thái cả bảng kê theo một kiện |
| Thời điểm | Khi xảy ra, khi xác nhận, khi hệ thống nhận, múi giờ hoặc quy ước giờ | Giải thích dữ liệu muộn và khoảng chờ xác minh |
| Bằng chứng | Biên bản, người xác nhận, ảnh phù hợp, niêm phong, tham chiếu bảng kê | Chứng minh sự kiện và giới hạn của kết luận |
| Ngoại lệ | Phần chênh lệch, lý do, bên đang giữ được biết, người xử lý, hạn phản hồi theo quy trình | Không để hàng tồn tại trong một trạng thái “lỗi” vô chủ |
| Hiệu lực và sửa sai | Quy tắc áp dụng, hồ sơ hiệu chỉnh, lý do và người phê duyệt | Giữ lịch sử khi phát hiện ghi nhận sai |

Không đồng nhất bốn loại mã: mã kiện, mã lần bàn giao, mã sự kiện và mã lần giao khách. Một lần bàn giao có thể có nhiều lần gửi dữ liệu. Một lần giao khách có thể gồm nhiều kiện. Một kiện có thể trải qua nhiều lần bàn giao và nhiều lần giao khách không thành công.

Với bằng chứng số, chỉ thu thông tin cần cho mục đích xác nhận và theo quyền truy cập của dịch vụ. Người tra cứu hành trình không mặc nhiên cần xem ảnh người nhận, chữ ký hoặc dữ liệu liên lạc nguyên vẹn. Nội dung lưu, quyền xem và thời gian giữ phải được người có thẩm quyền chốt; bài học không đặt một thời hạn chung cho mọi doanh nghiệp.

### Khoảng nhận giữ và khoảng chưa xác minh

Có thể mô tả một khoảng nhận giữ bằng: **kiện + bên giữ + mốc nhận đã xác nhận + mốc bàn giao tiếp đã xác nhận + căn cứ**. Khi chưa có mốc bàn giao tiếp hợp lệ, không tự đóng khoảng cũ chỉ vì đã tạo kế hoạch xuất.

Tuy nhiên, khoảng cũ còn mở trên hệ thống không cho phép khẳng định bên đó chắc chắn còn giữ vật lý. Nếu có tin hàng đã được dỡ ở nơi khác nhưng thiếu xác nhận, cần giữ trạng thái “chờ xác minh bàn giao”, lưu thông tin quan sát và giao đầu mối kiểm tra hai bên. Đây là chênh lệch cần xử lý, không phải lý do xóa bằng chứng cũ hay bịa mốc mới.

Hai hồ sơ cùng khẳng định nhận giữ một kiện trong cùng khoảng thời gian cần được đối chiếu. Có thể có bản tin trùng, sai mã, sai thời điểm, hoặc một nhiệm vụ vận chuyển bị nhầm với nhận giữ. Không giải quyết bằng quy tắc “bên nào gửi sau thắng”.

## 6. Kiểm nhận một phần, đơn vị gom và thẩm quyền xác nhận

### Nhận một phần của bảng kê

Bảng kê dự kiến gồm 100 kiện, bên nhận xác nhận 98 kiện riêng biệt và ghi hai kiện thiếu. Kết quả phải có cả phần nhận và phần thiếu:

- 98 kiện đã nhận: mở khoảng nhận giữ tại bên nhận theo điều kiện được chấp nhận.
- Hai kiện chưa có xác nhận: không tự tạo mốc nhận; mở hồ sơ chênh lệch gắn bảng kê và bên phải phối hợp.
- Bảng kê có kết quả một phần: không lấy cờ “đã ký” ở đầu bảng kê để ghi đủ 100 kiện.
- Trạng thái công đoạn hoặc chuyến được chốt theo quy tắc riêng; chốt hành chính một chuyến không được làm biến mất hai kiện thiếu.

Nếu sau đó tìm thấy một kiện và bàn giao bổ sung, cần ghi mốc bổ sung có thời điểm thật và liên kết bảng kê cũ. Không sửa 98 thành 99 như thể cả 99 đã được nhận cùng lúc ban đầu.

### Nhận một bao niêm phong

Giả sử một bao chứa 20 kiện theo danh sách đã chốt. Bên nhận chỉ kiểm mã bao và niêm phong. Hồ sơ phải cho thấy đã kiểm **cấp bao**, danh sách nào được tham chiếu và có được dịch vụ cho phép suy tiếp nhận ở cấp kiện theo bao hay không.

Nếu chính sách cho phép nhận theo niêm phong, kết luận ở cấp kiện phải mang căn cứ đó, không ghi “đã kiểm đếm từng kiện”. Khi mở bao phát hiện chỉ có 19 kiện, lưu hồ sơ thiếu với mốc phát hiện và nối về danh sách, phiên bản gom, bằng chứng niêm phong và lần nhận. Không hồi tố sửa lịch sử thành “đã kiểm 19 kiện” nếu trước đó chưa từng mở kiểm.

Nếu không có danh sách thành phần đáng tin cậy hoặc niêm phong không đáp ứng điều kiện, không suy 20 mốc nhận từ một lượt quét bao. Cần luồng kiểm hoặc ngoại lệ đã được người vận hành chốt.

### Người quét và người nhận không luôn là một

Một nhân viên có thể quét để chuẩn bị kiểm, nhưng quyền chấp nhận bàn giao thuộc trưởng ca hoặc người được giao nhận chặng. Ngược lại, một nhà thầu có thể được ủy quyền xác nhận tại hiện trường cho đúng tuyến. Yêu cầu cần xác định theo vai trò, phạm vi và thời điểm hiệu lực, không chỉ theo tài khoản có nút “xác nhận”.

Bằng chứng hai bên, chữ ký điện tử, xác nhận thiết bị hay phương thức khác là cấu hình của dịch vụ. Không đặt một loại công nghệ làm điều kiện bắt buộc cho mọi bàn giao. Điều quan trọng là kết quả xác định được ai xác nhận điều gì và vì sao xác nhận đó đủ căn cứ.

## 7. Giao cuối, giao thất bại, chuyển hoàn và COD

Một lần giao khách thường bắt đầu bằng việc nhân viên giao nhận kiện từ điểm phát. Đây là bàn giao nhận giữ. Cuộc gọi đặt lịch hoặc việc nhận tuyến trước đó không thay thế mốc này.

Khi nhân viên giao chấp nhận hai kiện, cả hai thuộc khoảng nhận giữ của nhân viên theo quy tắc minh họa. Nếu khách chỉ nhận một kiện:

- Kiện được nhận có POD và điều kiện chấp nhận phù hợp: kết thúc nhận giữ của người giao đối với kiện đó.
- Kiện bị từ chối hoặc khách chưa nhận: vẫn cần nơi giữ và hành động tiếp theo; một kết quả thất bại không làm kiện biến mất khỏi trách nhiệm của người giao.
- Nếu người giao trả kiện về điểm phát, điểm phát phải xác nhận nhận lại theo giao dịch mới. Nút “kết thúc ca” không tự tạo mốc trả hàng.
- Nếu có đổi người giao, chỉ chuyển nhận giữ khi người mới chấp nhận kiện; thay tên trên lịch giao là thay phân công, chưa là chuyển vật lý.

Đối với chuyển hoàn, cần tách ít nhất quyết định cho hoàn, bàn giao vào luồng hoàn, vận chuyển hoàn và bên có quyền nhận hoàn xác nhận. Có yêu cầu hoàn không chứng minh hàng đã về chủ hàng. Nếu nơi nhận hoàn khác nơi gửi ban đầu, cần căn cứ chỉ định và người nhận đúng quyền; không tùy tiện chọn một địa chỉ từng xuất hiện trên đơn.

COD tạo một chuỗi khác. Theo chính sách giả định, khách nhận A và trả 300.000 đồng thì nhân viên thực thu khoản đó. Khi nhân viên nộp cho quỹ, quỹ phải xác nhận số thực nhận. Một biên bản trả kiện B không xác nhận số tiền của A, dù hai hồ sơ thuộc cùng ca.

Tách các kết quả giúp người phân tích tránh hai lỗi ngược nhau: giữ trạng thái kiện “chưa giao” chỉ vì chưa nộp COD, hoặc đóng nghĩa vụ COD vì kiện đã giao xong. Giao nhận hàng, thu tiền, nộp tiền và chuyển tiền cho chủ hàng cần được nối nhưng không được dùng thay bằng chứng của nhau.

## 8. Sự kiện trùng, sai thứ tự, mất kết nối và sửa sai

| Tình huống | Điều cần giữ | Quyết định đúng về mốc nhận giữ |
| --- | --- | --- |
| Cùng bản xác nhận được gửi lại | Mã sự kiện gốc, kết quả xử lý và dấu vết tiếp nhận | Không mở thêm lần nhận giữ, lần giao hoặc khoản tiền |
| Sự kiện xuất cũ đến sau xác nhận nhận ở đích | Thời điểm xảy ra và quan hệ với bàn giao đã được chứng minh | Bổ sung lịch sử phù hợp, không tự kéo bên giữ hiện tại về bên cũ |
| Bên nhận xác nhận trên thiết bị khi mất mạng | Bằng chứng đã được lưu theo quy trình và mốc thực tế | Hệ thống trung tâm thể hiện chưa đủ dữ liệu; khi đồng bộ cần xác minh rồi ghi hiệu lực đúng, không giả định giờ tải lên là giờ giao |
| Hai bên ghi số lượng khác nhau | Hai lời khai, danh sách mã và mức kiểm | Chấp nhận phần có đủ căn cứ nếu quy trình cho phép; giữ chênh lệch, không tự cân số |
| Quét nhầm mã hoặc xác nhận nhầm kiện | Bản ghi gốc và hồ sơ đính chính được phê duyệt | Gỡ hiệu lực đúng phạm vi sai, lập căn cứ đúng; không xóa lặng lẽ toàn bộ lịch sử |
| POD và yêu cầu hoàn cùng tồn tại | Thứ tự sự việc, phạm vi, tính hợp lệ và người quyết định | Tạm chặn quyết định mâu thuẫn cho cùng kiện, giao xác minh; không chọn bản đến sau |

Sự kiện muộn không đương nhiên đúng hoặc sai. Nó cần được kiểm theo cùng điều kiện nghiệp vụ như sự kiện đúng giờ. Nếu chỉ có lời khai chưa xác minh, nên giữ mức chứng cứ đó, không ghi một mốc nhận giữ đã được xác nhận cho tiện báo cáo.

Một hiệu chỉnh tốt trả lời được: hồ sơ nào sai, phần nào bị thay hiệu lực, lý do và bằng chứng mới là gì, ai duyệt và kết quả hiện tại thay đổi ra sao. Nếu mốc sai đã ảnh hưởng điều phối, đối soát hoặc báo cáo, cần chỉ ra các kết quả liên quan phải được rà soát. Bản sửa không được tạo ra lần nhận vật lý thứ hai khi chỉ đang sửa tên bên nhận của lần cũ.

## 9. Ví dụ hoàn chỉnh: hai kiện đi vào mạng, một kiện giao và một kiện hoàn

### 9.1. Đầu vào và quy tắc dịch vụ giả định

Đơn `DH-531` được lập cho ba kiện dự kiến thuộc vận đơn `VD-531`:

| Kiện | COD được phân bổ | Tình trạng tại giờ lấy |
| --- | ---: | --- |
| `K-531-A` | 300.000 đồng | Có hàng thực tế |
| `K-531-B` | 250.000 đồng | Có hàng thực tế |
| `K-531-C` | 450.000 đồng | Chưa được chủ hàng chuẩn bị |
| **Tổng kế hoạch** | **1.000.000 đồng** | Ba kiện dự kiến, chỉ hai kiện sẵn sàng |

Dịch vụ cho phép nhận và giao từng kiện. Khi xác nhận nhận giữ phải xác định mã kiện, bên nhận, mốc thực tế và bằng chứng phù hợp. Nhận kiện có bao bì bất thường được phép nếu bên nhận chấp thuận rõ, lưu tình trạng và mở ngoại lệ. Từ chối nhận chỉ kết thúc việc kiểm lần đó; kiện vẫn phải có bên giữ. COD chỉ thu theo kiện khách thực nhận, phí vận chuyển xử lý riêng. Không có nghiệp vụ nhận giữ tạm trong diễn biến chính dưới đây.

Các bên gồm chủ hàng `CH-01`, nhân viên lấy `NV-L`, kho nguồn `KHO-N`, nhà thầu chặng trục `NT-09`, kho đích `KHO-D`, điểm phát `BC-P`, nhân viên giao `NV-G` và người nhận `NN-01`. Giờ là giờ địa phương trong cùng ngày D, trừ dòng ghi D+1.

### 9.2. Nhật ký và phạm vi chuyển nhận giữ

| Mốc sự việc | Sự kiện và căn cứ | Bên giữ sau sự việc được xác nhận | Kết luận cần chặn |
| --- | --- | --- | --- |
| D 08:00 | Lập bảng kê dự kiến A, B, C; chưa bàn giao | CH-01 đối với hàng đang có tại nguồn | Cả ba đã được mạng vận chuyển nhận |
| D 08:10 | NV-L và CH-01 xác nhận thực giao A, B; C ghi chưa sẵn sàng | NV-L giữ A, B; không có mốc mạng nhận C | Quét vận đơn làm C tự thành đã lấy |
| D 08:45 | KHO-N kiểm mã và nhận A, B theo `BG-02` | KHO-N giữ A, B | Kho đã kiểm nội dung sản phẩm nếu chỉ kiểm mã/ngoài kiện |
| D 10:00 | NT-09 nhận A, B tại kho nguồn theo `BG-03` | NT-09 giữ A, B | KHO-D đã nhận vì chuyến đã xuất |
| D 12:00 | KHO-D nhận A; B có vỏ rách, từ chối ở lượt kiểm đầu; B vẫn trên xe NT-09 | KHO-D giữ A; NT-09 vẫn giữ B | KHO-D đã nhận cả B theo đầu bảng kê |
| D 12:40 | Hai bên lập `BB-01`, ghi tình trạng B; KHO-D chấp thuận nhận B theo quyền ngoại lệ | KHO-D giữ A và B; hồ sơ tình trạng B còn mở | B được nhận nguyên vẹn hoặc NT-09 chắc chắn gây rách |
| D 13:30 | BC-P nhận A, B từ KHO-D theo danh sách xác nhận `BG-05` | BC-P giữ A, B | Đã giao khách vì đã đến điểm phát |
| D 14:00 | CH-01 chấp thuận hoàn B sau trao đổi tình trạng | BC-P vẫn giữ A, B | B đã rời điểm phát hoặc đã nhận hoàn |
| D 14:15 | NV-G chỉ nhận A cho lần giao `LG-A-01` | NV-G giữ A; BC-P giữ B | Nhận tuyến làm NV-G nhận cả B |
| D 15:00 | NN-01 nhận A; POD-A hợp lệ, NV-G thu 300.000 đồng | NN-01 nhận A; BC-P vẫn giữ B | Đã thu 1.000.000 đồng hoặc đã đóng toàn vận đơn |
| D 16:00 | NT-H nhận B vào chuyến hoàn, có `BG-H-01` | NT-H giữ B trong luồng hoàn | CH-01 đã nhận B |
| D 17:00 | Quỹ xác nhận nhận từ NV-G 290.000 đồng thuộc khoản thu A | Không thay đổi kết quả hàng | Tiền đã nộp đủ vì A có POD |
| D+1 10:00 | CH-01 nhận B từ NT-H theo `BG-H-02`, tình trạng được ghi rõ | CH-01 giữ B, phần nhận giữ luồng hoàn đã kết thúc | Ngoại lệ hư hỏng/bồi thường hoặc COD A tự được giải quyết |

Mốc kết thúc nhận giữ B của NT-09 là **12:40**, không phải 12:00 và không phải lúc chủ hàng duyệt hoàn. Tại 12:00, B bị từ chối và vẫn ở trên xe. Tại 12:40, kho đã chấp thuận nhận thực tế với ghi nhận bất thường. Quyết định 14:00 chỉ thay đổi hướng xử lý tiếp; việc bàn giao vào luồng hoàn xảy ra ở 16:00.

Bản xác nhận nhận A lúc 12:00 được thiết bị KHO-D gửi thành công lúc 12:25 do mất mạng. Máy chủ nhận thêm bản tin “NT-09 rời kho nguồn” lúc 12:30, dù bản tin đó mô tả sự việc xảy ra từ 10:10. Sau khi kiểm đủ bằng chứng, lịch sử phải giữ cả hai sự việc nhưng bên nhận giữ hiện tại của A không bị kéo ngược về NT-09. Khi thiết bị gửi lại cùng xác nhận A, không tạo lần nhận A mới.

### 9.3. Sản phẩm đầu ra cần có

Bảng kết quả tại D+1 10:00:

| Đối tượng | Kết quả hàng | Phần việc chưa được phép đóng |
| --- | --- | --- |
| A | Đã giao NN-01 theo POD-A và LG-A-01 | Khoản thu 300.000 đồng mới nộp xác nhận 290.000 đồng; còn chênh 10.000 đồng cần xử lý |
| B | CH-01 đã nhận hoàn, có chuỗi chặng hoàn riêng | Hồ sơ tình trạng vỏ rách cần được xử lý theo thẩm quyền, không tự kết luận trách nhiệm gây hỏng |
| C | Chưa có bằng chứng được mạng nhận | Yêu cầu lấy/gửi của C còn mở hoặc được hủy bằng nghiệp vụ riêng; không ghi thất lạc trong mạng chỉ vì có trên kế hoạch |
| VD-531 | Kết quả hỗn hợp theo từng kiện | Không gắn một nhãn “đã giao” cho cả ba kiện |
| DH-531 | Kết quả thương mại tổng hợp theo phạm vi hàng | Xử lý phần chưa gửi và phần hoàn thuộc quy tắc của chủ hàng, không suy từ trạng thái A |

COD kế hoạch là 1.000.000 đồng nhưng chỉ có **300.000 đồng thực thu**. B và C chưa tạo khoản thực thu trong diễn biến này. Chênh giữa kế hoạch và thực thu là 700.000 đồng không phải số tiền người giao thiếu nộp. Chênh phải đối chiếu của khoản thu A là **300.000 − 290.000 = 10.000 đồng**, chưa có căn cứ gọi đó là phí, thất thoát hay gian lận.

Bộ tiêu chí nghiệm thu mẫu:

1. **Nhận một phần:** Given bảng kê dự kiến A/B/C, When NV-L xác nhận A/B và C chưa sẵn sàng, Then chỉ A/B mở khoảng nhận giữ tại NV-L; C có kết quả chưa nhận rõ ràng.
2. **Từ chối B:** Given B còn trên xe ở 12:00, When KHO-D từ chối lượt đầu, Then không tạo mốc KHO-D nhận B và không đóng khoảng nhận giữ NT-09.
3. **Chấp nhận có bất thường:** Given biên bản BB-01 và quyền nhận ngoại lệ hợp lệ, When KHO-D nhận B ở 12:40, Then mốc nhận giữ có hiệu lực 12:40 và tình trạng rách vẫn được bảo toàn.
4. **Dữ liệu muộn:** Given A đã được xác minh nhận lúc 12:00, When bản xuất 10:10 đến máy chủ lúc 12:30, Then bổ sung lịch sử mà không lùi bên giữ của A.
5. **Giao cuối:** Given NV-G chỉ nhận A, When POD-A hợp lệ ở 15:00, Then chỉ A kết thúc nhận giữ tại NV-G; B không bị kéo sang đã giao.
6. **Chuyển hoàn:** Given quyết định hoàn B ở 14:00, When chưa có BG-H-01, Then B vẫn do BC-P giữ; đến khi NT-H nhận mới chuyển mốc nhận giữ.
7. **Thu hộ:** Given khoản thực thu A là 300.000 đồng, When quỹ xác nhận 290.000 đồng, Then mở chênh 10.000 đồng; không sửa POD hoặc lấy COD B/C để bù.
8. **Quét trùng:** Given cùng xác nhận A được gửi lại, When hệ thống nhận bản gửi lại, Then không tăng số kiện nhận, số lần bàn giao hoặc khoản thực thu.

### 9.4. Vì sao chọn cách mô hình hóa này?

- **Mốc theo kiện thay vì theo đầu bảng kê:** tách A được nhận và B bị từ chối lúc 12:00 mà vẫn giữ bảng kê chung để tra cứu.
- **Nhận có bất thường là kết quả có phạm vi:** biết KHO-D phải xử lý B sau 12:40, đồng thời không làm mất chứng cứ tình trạng hoặc kết luận trước về bên gây hỏng.
- **Kế hoạch và sự việc là hai lớp:** C chưa vào mạng không tạo “khoảng mất dấu” giả; quyết định hoàn chưa làm B nhảy về chủ hàng.
- **Thời điểm và tiền được đối chiếu riêng:** bản tin muộn không đảo chuỗi nhận giữ, còn thiếu nộp 10.000 đồng có đầu mối riêng mà không phá kết quả giao đã được xác nhận.

Nhánh biên độc lập: nếu B đã được đưa xuống khu an toàn của KHO-D trong lượt kiểm đầu nhưng kho chưa chấp nhận nhận chặng, phải có hồ sơ nhận giữ tạm hoặc cơ chế tương đương do quy trình quy định. Không sử dụng nguyên kết luận “B vẫn trên xe NT-09” của diễn biến chính cho nhánh này. Dữ kiện vị trí vật lý đã thay đổi thì hồ sơ nhận giữ cần phản ánh đúng mức xác nhận, quyền xuất trả và người phải quyết định tiếp.

## Lỗi thường gặp và cách sửa

| Cách làm chưa đúng | Hệ quả thực tế | Cách sửa yêu cầu |
| --- | --- | --- |
| Lập bảng kê đồng nghĩa đã giao | Bên nhận bị gán giữ kiện chưa xuất hiện | Tách danh sách dự kiến với kết quả thực nhận có phạm vi mã |
| Một lượt quét làm chuyển toàn vận đơn | Mất dấu kiện thiếu hoặc bị từ chối | Kết quả theo từng kiện; chỉ tổng hợp khi đủ phạm vi |
| Người có tài khoản quét nào cũng được nhận chặng | Có xác nhận ngoài quyền hoặc sai tuyến | Chốt vai trò, phạm vi và hiệu lực ủy quyền nhận |
| Ghi “nhận đủ, nguyên vẹn” khi chỉ nhìn bao niêm phong | Báo cáo vượt quá mức kiểm thực sự | Lưu rõ kiểm cấp ngoài, căn cứ suy theo bao và ngoại lệ khi mở |
| Bị từ chối là không cần ghi bên đang giữ | Kiện nằm ở khu chờ hoặc trên xe nhưng không có đầu mối | Ghi nơi giữ, bên giữ được xác minh hoặc nhận giữ tạm cùng người xử lý |
| Bản tin đến sau tự thay bên giữ hiện tại | Mất mạng làm hành trình đi lùi | Xác minh thời điểm sự việc, quan hệ bàn giao và hồ sơ hiệu chỉnh |
| Giao một kiện là hoàn tất cả đơn và tiền | Không còn theo dõi kiện chưa giao, hoàn và khoản thiếu nộp | Tách phạm vi hàng, lần giao và chuỗi tiền; tổng hợp riêng |
| Sửa lỗi bằng xóa bản nhận cũ | Không giải thích được báo cáo trước và kết quả điều phối | Giữ hồ sơ gốc, thêm hiệu chỉnh có căn cứ và rà soát tác động |

## Bài thực hành

Các bài dưới đây độc lập với ví dụ DH-531 và với nhau. Dùng đúng dữ kiện của từng bài, không cộng số lượng hoặc tiền giữa các bài.

### Bài 1. Nhận một phần tại cửa kho

Bảng kê `BK-61` dự kiến bốn kiện A/B/C/D từ bên X sang kho Y. Lúc 09:00, Y kiểm mã A/B/C; C có vỏ móp và Y từ chối, hàng C vẫn trên xe X. D chưa xuất trình. Lúc 09:20, hai bên lập biên bản và Y chấp thuận nhận C có ghi nhận bất thường. A/B được Y xác nhận nhận ngay từ 09:00.

**Yêu cầu:** lập bảng mốc nhận giữ của bốn kiện đến 09:20; chỉ ra mốc kết thúc nhận giữ C của X; viết hai tiêu chí nghiệm thu ngăn đóng đủ cả bảng kê khi mới nhận A/B. Không kết luận bên gây móp C.

### Bài 2. Xác nhận muộn và gửi lại

Kiện `K-77` được kho A bàn giao cho tuyến T lúc 11:00. Kho B xác nhận thực nhận lúc 13:00 trên thiết bị mất mạng; bản xác nhận hợp lệ tải lên lúc 14:00. Máy chủ nhận bản “T bắt đầu vận chuyển” mô tả sự việc 11:10 vào lúc 14:05. Lúc 14:10, thiết bị kho B gửi lại cùng mã sự kiện nhận 13:00. Giả định bằng chứng nhận ở B đã được xác minh theo quy trình.

**Yêu cầu:** dựng thứ tự sự việc, phân biệt với thứ tự tiếp nhận dữ liệu; xác định bên giữ được xác nhận sau 14:10; nêu điều có thể và không thể thông báo tại 13:30 khi trung tâm chưa nhận bản xác nhận B.

### Bài 3. Kết thúc giao hàng nhưng chưa hết nghĩa vụ

Nhân viên G nhận hai kiện A/B từ điểm phát P. Dịch vụ cho phép giao tách: A có COD 200.000 đồng, B có COD 400.000 đồng. Khách nhận A và trả đủ 200.000 đồng, có POD hợp lệ. Khách từ chối B; G mang B về điểm P nhưng lúc chốt P chưa kiểm nhận lại. Quỹ xác nhận nhận từ G 180.000 đồng. Chưa có phí được chấp thuận hoặc chứng từ bù trừ nào.

**Yêu cầu:** lập bảng hàng và tiền còn mở; chỉ rõ bằng chứng cần thêm để kết thúc nhận giữ B ở G; tính chênh nộp COD và viết một tiêu chí ngăn dùng POD-A để đóng cả ca.

### Bài 4. Sửa nhận nhầm nhưng không tạo lần bàn giao giả

Tình huống độc lập có hai kiện X và Y thuộc bảng kê dự kiến từ nhà thầu T đến kho W. Lúc 10:00, người kiểm của W có quyền xác nhận nhận chặng. Người này thấy X, xác nhận nhận X và kiện được đưa vào khu hàng đã nhận. Y vẫn trên xe T. Do chọn nhầm dòng, người kiểm còn ghi một bản nhận Y vào 10:00, nhưng không có ảnh hoặc kiểm mã Y.

Lúc 10:15, hai bên đối chiếu, cùng xác nhận Y chưa xuống xe. Quy trình giả định cho phép trưởng ca duyệt hồ sơ đính chính: giữ bản gốc và gỡ hiệu lực đúng phần nhận sai, không xóa lịch sử. Hồ sơ được duyệt lúc 10:25 với thời điểm nhận sai được tham chiếu là 10:00. Lúc 10:30, Y thực sự được dỡ vào khu giữ tạm của W để xử lý vỏ rách; có biên bản giữ tạm được T và W chấp nhận. Theo quy trình này, W chịu bảo quản vật lý từ 10:30 nhưng chưa nhận hoàn tất chặng; T còn đầu mối giải quyết chênh lệch của chặng. Đến 10:50, W được phép và xác nhận nhận chặng Y có ghi tình trạng rách. Một bản gửi lại của xác nhận nhầm 10:00 đến máy chủ lúc 11:00.

**Yêu cầu:** lập bảng kết quả cho X/Y tại 10:25, 10:35 và 11:00; nêu bản ghi cần giữ khi sửa sai; viết ba tiêu chí nghiệm thu phân biệt nhận giữ tạm, chấp nhận chặng và gửi lại bản sai. Không kết luận T gây rách Y; không nhập nhận giữ tạm vào nhận chặng.

<details>
<summary>Đáp án gợi ý Bài thực hành (1–4)</summary>

1. **Nhận một phần tại cửa kho:** Bảng mốc tại 09:20 phải giữ phạm vi từng kiện:

| Kiện | Mốc Y nhận giữ | Kết quả còn phải theo dõi |
| --- | --- | --- |
| A | 09:00 | Đã nhận theo xác nhận riêng của Y |
| B | 09:00 | Đã nhận theo xác nhận riêng của Y |
| C | 09:20 | Nhận có ghi móp; hồ sơ bất thường chưa tự đóng |
| D | Chưa có | Chưa xuất trình, cần đối chiếu và giao đầu mối xử lý |

   Khoảng nhận giữ C của X kết thúc lúc 09:20 vì đến lúc đó Y mới chấp nhận thực tế; từ chối lúc 09:00 khi C còn trên xe không tạo mốc Y nhận. Hai tiêu chí mẫu: (a) Given Y chỉ xác nhận A/B, When chốt kết quả 09:00, Then chỉ A/B nhận thành công, C từ chối và D chưa xuất trình, bảng kê chưa nhận đủ; (b) Given C được nhận bổ sung 09:20, When ghi mốc bổ sung, Then giữ D chưa nhận và không sửa hồi tố C thành nhận 09:00. Không suy ai gây móp từ việc ai giữ C tại mốc sau.

2. **Xác nhận muộn và gửi lại:** Thứ tự sự việc là tuyến T nhận 11:00, bắt đầu vận chuyển 11:10, B nhận 13:00. Thứ tự trung tâm có dữ liệu phải được tách như sau:

| Nội dung | Giờ sự việc | Giờ máy chủ nhận đã được đề nêu | Cách xử lý |
| --- | --- | --- | --- |
| A bàn giao T | 11:00 | Chưa nêu | Giữ bằng chứng bàn giao; không bịa giờ trung tâm nhận |
| T bắt đầu vận chuyển | 11:10 | 14:05 | Bổ sung lịch sử, không đảo mốc B nhận đã xác minh |
| B nhận K-77 | 13:00 | 14:00 | Mốc nhận giữ có hiệu lực 13:00 sau khi kiểm chứng |
| Gửi lại cùng xác nhận B | Vẫn sự việc 13:00 | 14:10 | Liên kết bản gốc, không tạo lần nhận thứ hai |

   Sau 14:10, bên giữ được xác nhận là B, không phải T; thứ tự tải lên không thay thứ tự bàn giao có căn cứ. Tại 13:30, trung tâm có thể thông báo mốc nhận T đã được xác minh nếu mốc đó có trong hồ sơ và đang kiểm tra việc B nhận; chưa được khẳng định B đã nhận chỉ vì kiện đã đến giờ dự kiến. Phải ghi mức dữ liệu đang có và đầu mối xác minh, không giả vờ lịch sử đã đầy đủ.

3. **Kết thúc giao hàng nhưng chưa hết nghĩa vụ:** Bảng phần việc còn mở:

| Phạm vi | Kết quả được phép chốt | Phần còn mở hoặc căn cứ cần bổ sung |
| --- | --- | --- |
| Hàng A | Đã giao khách theo POD-A, kết thúc nhận giữ A tại G | Không dùng kết quả A để chốt B |
| Hàng B | Lần giao bị từ chối; có thông tin G mang về P | Cần P kiểm và xác nhận nhận lại đúng B; đối chiếu vị trí thực tế nếu thiếu xác nhận, không tự tạo mốc trả chỉ từ chốt ca |
| Khoản thu A | Thực thu 200.000 đồng, quỹ xác nhận 180.000 đồng | Mở chênh 20.000 đồng có đầu mối đối soát; chưa có căn cứ bù trừ |
| COD B | 400.000 đồng chưa thực thu | Xử lý theo luồng giao/hoàn của B, không cộng vào tiền G thiếu nộp |

   Chênh nộp là **200.000 − 180.000 = 20.000 đồng**, không phải 420.000 đồng; nghĩa vụ dự kiến chưa thu khác với tiền đã thu nhưng chưa nộp đủ. Tiêu chí mẫu: Given POD-A hợp lệ nhưng P chưa xác nhận nhận lại B và quỹ mới nhận 180.000 đồng, When chốt phần việc của ca, Then chỉ hoàn tất giao A, giữ B chờ xác minh nhận lại và chênh 20.000 đồng còn mở; không cho một thao tác chốt POD-A đóng cả ba phạm vi.

4. **Sửa nhận nhầm nhưng không tạo lần bàn giao giả:** Bảng kết quả sau xác minh cần phân biệt bên bảo quản với kết quả chặng:

| Mốc chốt | Kiện X | Kiện Y | Căn cứ và phần còn mở |
| --- | --- | --- | --- |
| 10:25 | W đã nhận từ 10:00 | T vẫn giữ; bản nhận W lúc 10:00 đã bị gỡ hiệu lực | Lưu bản sai và hồ sơ sửa đã duyệt; không tạo một lần Y trả từ W về T vì Y chưa từng xuống xe |
| 10:35 | Không đổi | W giữ tạm vật lý từ 10:30; nhận chặng chưa hoàn tất | Biên bản giữ tạm nêu mục đích, quyền xuất trả và đầu mối T/W; ngoại lệ vỏ rách còn mở |
| 11:00 | Không đổi | W đã nhận chặng từ 10:50 có ghi nhận bất thường | Gửi lại bản sai không khôi phục hiệu lực nhận 10:00 và không xóa mốc giữ tạm 10:30 |

   Cần giữ mã bản xác nhận nhầm, bằng chứng đối chiếu hai bên, lý do/phạm vi hiệu chỉnh, người duyệt và thời điểm duyệt, biên bản giữ tạm, xác nhận nhận chặng 10:50. Ba tiêu chí mẫu: (a) khi hồ sơ gỡ hiệu lực nhận Y được duyệt, chỉ loại kết luận nhận chặng Y lúc 10:00, không đổi nhận X; (b) khi có giữ tạm hợp lệ 10:30, ghi W bảo quản nhưng không tự đóng việc nhận chặng; (c) khi bản sai được gửi lại lúc 11:00, nhận diện cùng bản gốc đã hiệu chỉnh và không tạo mốc nhận giữ hoặc khôi phục kết quả cũ. Sửa dữ liệu không phải một lần di chuyển hàng mới; giữ tạm và nhận chặng là hai kết quả khác nhau đã được quy trình xác định.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một người đã nhận nhiệm vụ tuyến chưa chắc đã bắt đầu nhận giữ kiện?
2. Một kiện được chấp nhận với biên bản bao bì rách có làm ngoại lệ chất lượng tự đóng không?
3. Khi chỉ kiểm một bao niêm phong, cần lưu điều gì để không mô tả thành đã kiểm từng kiện bên trong?
4. Tại sao thời điểm máy chủ nhận xác nhận có thể khác mốc nhận giữ có hiệu lực?
5. Khoảng nhận giữ cũ còn mở trên hệ thống có đủ để khẳng định bên cũ vẫn giữ hàng vật lý không?
6. Chứng từ nhận hoàn kiện B có thể dùng để chốt khoản COD đã thu của kiện A cùng ca không?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra (1–6)</summary>

1. Nhận nhiệm vụ xác nhận trách nhiệm thực hiện công việc; nhận giữ cần việc nhận đúng kiện cùng điều kiện và bằng chứng tương ứng. Phân công tuyến có thể diễn ra trước khi nhân viên tới lấy hàng nên không được tạo mốc bàn giao vật lý từ lịch phân công.
2. Không. Kho đã chấp nhận nhận giữ trong phạm vi được duyệt nhưng tình trạng rách vẫn là sự việc cần lưu và xử lý. Mốc nhận giữ không tự kết luận nguyên vẹn, bên gây hỏng hoặc trách nhiệm bồi thường.
3. Lưu mã bao, danh sách thành phần và phiên bản đang hiệu lực, mức kiểm cấp ngoài, kết quả niêm phong và quy tắc cho phép suy tiếp nhận theo bao. Nhờ vậy người đọc biết căn cứ của kết quả và không nhầm một phép suy theo quy trình với việc đã mở đếm từng kiện.
4. Thiết bị có thể mất mạng hoặc gửi lại dữ liệu. Sau khi bằng chứng được kiểm, mốc có hiệu lực phản ánh sự việc thực, còn thời điểm máy chủ nhận giải thích khi nào hệ thống biết sự việc; lấy giờ tải lên thay mốc thực sẽ làm sai chuỗi nhận giữ.
5. Không. Nó chỉ cho biết trung tâm chưa có mốc bàn giao tiếp đủ căn cứ. Nếu có tin hàng đã dỡ ở nơi khác, cần lưu quan sát, đánh dấu chờ xác minh và giao người đối chiếu hai bên thay vì khẳng định vị trí hoặc tự dựng mốc nhận mới.
6. Không. Nhận hoàn B xác nhận việc nhận hàng đúng phạm vi; COD A cần khoản thu, bảng kê nộp và xác nhận bên nhận tiền. Liên kết chung ca chỉ giúp tra cứu, không thay thế chứng cứ về tiền hoặc tự giải quyết chênh lệch.

</details>

## Checklist nghiệm thu

- [ ] Mỗi mốc bàn giao chỉ rõ loại đối tượng và danh sách kiện/phạm vi có hiệu lực.
- [ ] Bên giao, bên nhận, điểm nhận và quyền xác nhận được kiểm tại đúng thời điểm.
- [ ] Kế hoạch, xuất trình, kiểm nhận, chấp nhận và bàn giao tiếp được phân biệt.
- [ ] Nhận một phần giữ riêng kiện chưa nhận; xác nhận đầu bảng kê không kéo toàn bộ sang hoàn tất.
- [ ] Nhận có bất thường bảo toàn tình trạng và người xử lý, không tự kết luận bên gây hỏng.
- [ ] Nhận theo bao nêu rõ danh sách thành phần, niêm phong, mức kiểm và giới hạn suy tiếp nhận.
- [ ] Nhận giữ tạm có bên bảo quản, mục đích, điều kiện xuất trả và kết quả chặng riêng.
- [ ] Dữ liệu trùng hoặc đến muộn không tạo thêm lần nhận và không tự đảo bên giữ hiện tại.
- [ ] Đính chính giữ bản gốc, căn cứ, phạm vi gỡ hiệu lực và kiểm tra tác động điều phối/đối soát.
- [ ] Giao cuối, nhận hoàn, thu COD, nộp COD và xử lý chênh lệch đều có bằng chứng riêng.

## 10. Ghi nhớ

Mốc tiếp nhận trách nhiệm chỉ dùng được khi gắn với **đúng đối tượng, đúng bên có quyền, đúng phạm vi chấp nhận, đúng thời điểm và bằng chứng đủ mức**. Kế hoạch, mã quét, trạng thái đầu bảng kê hoặc một lời báo nhận không tự thay thế các điều kiện đó.

Khi có ngoại lệ, mục tiêu không phải ép mọi hồ sơ về “đã bàn giao” mà là biết phần nào đã được xác nhận, phần nào chưa rõ, hàng đang được giữ ra sao và ai phải hành động tiếp. Giữ riêng nhận giữ hàng, hoàn thành công đoạn, chứng từ và COD sẽ giúp chuỗi vận hành không bị đóng sớm khi giao một phần, mất kết nối, dữ liệu đến muộn hoặc tiền chưa khớp.

## Tài liệu tham khảo

- [GS1 — Core Business Vocabulary (CBV) Standard 2.0](https://ref.gs1.org/standards/cbv/2.0.0/): tra cứu cách phân biệt các bước vận hành như loading, shipping, receiving, accepting và inspecting khi thống nhất ý nghĩa sự kiện; tên bước chuẩn không tự xác định trách nhiệm bồi thường hay điều kiện nhận của ví dụ.
- [GS1 Web Vocabulary — Accepting Party](https://ref.gs1.org/voc/OrganizationRoleType-ACCEPTING_PARTY): tham khảo vai trò bên chấp nhận trong quá trình nhận hàng, phân biệt vai trò tiếp nhận với người hoặc tổ chức liên quan khác.
- [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/): tra cứu mô hình sự kiện theo dõi và các trường liên quan đến đối tượng, thời điểm, địa điểm khi liên kết thông tin giữa các bên; bộ quy tắc chuyển nhận giữ và COD trong bài vẫn là tình huống giả định riêng.
