# Kiểm tra tình trạng niêm phong trước khi dỡ hàng

> **Trọng tâm bài học:** phân tích cổng kiểm tra niêm phong theo đúng chuyến, chặng và khoang trước khi cho phép dỡ hàng, đồng thời bảo toàn bằng chứng bàn giao. **Nguyên tắc cốt lõi:** tách hồ sơ kỳ vọng, quan sát thực tế và quyết định cho mở; niêm phong đạt không đồng nghĩa đã nhận đủ kiện, giao thành công hay đã thu COD.

## Mục tiêu học tập

- Phân biệt kết quả kiểm tra từng vị trí niêm phong, quyền mở khoang và số kiện thực nhận của chuyến.
- Xây dựng điều kiện cho mở chuẩn, giữ chờ và mở theo ngoại lệ, có phạm vi và người quyết định rõ ràng.
- Đặc tả dữ liệu kỳ vọng, quan sát, bằng chứng và lịch sử hiệu chỉnh đủ để truy vết trách nhiệm bàn giao.
- Xử lý quét trùng, bản tin sai thứ tự và mất kết nối mà không hợp thức hóa một hành động mở chưa được phép.
- Viết tiêu chí nghiệm thu cho dỡ từng khoang, nhận thiếu kiện và các trạng thái không được suy ra như POD hoặc COD.

## 1. Điểm kiểm soát trước khi mở cửa khoang hàng

Khi một chuyến xe đến điểm nhận, việc ghi nhận xe đã đến chỉ xác nhận một sự kiện vận chuyển. Kho chưa có đủ căn cứ để mở cửa, dỡ hàng hoặc ghi nhận đã nhận đủ kiện. Trước khi dỡ, bộ phận tiếp nhận cần đối chiếu phương tiện, khoang hàng và niêm phong với hồ sơ bàn giao của chặng đang kết thúc.

**Mục tiêu của kiểm tra niêm phong là xác định có đủ căn cứ cho phép mở khoang hàng hay phải giữ chuyến để xử lý ngoại lệ, đồng thời bảo toàn bằng chứng tại thời điểm chuyển giao trách nhiệm.** Đây không phải là kết luận cuối cùng về số lượng, chất lượng hoặc giá trị hàng bên trong.

Bài học xét hàng hóa thông thường tại kho, bưu cục hoặc điểm trung chuyển. Loại niêm phong, người có quyền mở, yêu cầu có người chứng kiến và cơ chế xử lý hàng đặc thù phải theo quy trình được đơn vị phê duyệt. Các trạng thái và mã trong bài là mô hình minh họa để phân tích nghiệp vụ, không phải một tiêu chuẩn áp dụng cho mọi doanh nghiệp.

### Phân biệt các đối tượng trước khi đặt quy tắc

| Đối tượng | Ý nghĩa tại điểm nhận chuyến | Không được suy ra chỉ từ kết quả kiểm tra niêm phong |
|---|---|---|
| Đơn hàng | Yêu cầu thương mại hoặc yêu cầu dịch vụ của khách hàng | Đơn đã hoàn thành hoặc khách đã nhận hàng |
| Kiện hàng | Đơn vị vật lý có mã kiện để quét, kiểm đếm và bàn giao | Từng kiện có mặt, nguyên vẹn và đúng nội dung |
| Vận đơn | Hồ sơ/mã theo dõi vận chuyển; quan hệ với đơn và kiện tùy mô hình dịch vụ | Mọi vận đơn trong chuyến đã nhập kho hoặc đã giao thành công |
| Chuyến/chặng vận chuyển | Lần vận chuyển có điểm đi, điểm đến, phương tiện và bảng kê hàng dự kiến | Toàn bộ hàng trên bảng kê đã được nhận thực tế |
| Khoang hoặc phạm vi niêm phong | Không gian hàng được bảo vệ bởi một hoặc nhiều niêm phong | Các khoang khác cũng đủ điều kiện mở |
| Lần giao | Một lần thực hiện giao cho người nhận theo quy trình giao hàng | Có phát sinh lần giao chỉ vì xe vào kho trung chuyển |

Ví dụ, một chuyến có 120 kiện thuộc nhiều vận đơn. Kiểm tra hai niêm phong đạt chỉ mở đường cho dỡ và kiểm đếm 120 kiện dự kiến. Kho chỉ xác nhận số kiện nhận thực tế từ sự kiện nhận kiện, không từ số lượng niêm phong đạt. Bằng chứng kiểm tra niêm phong cũng không thay thế bằng chứng giao hàng cho người nhận cuối hoặc bảng kê thu hộ COD.

## 2. “Niêm phong đạt” phải dựa trên những gì?

Niêm phong có thể là seal đánh số, nhãn niêm phong hoặc hình thức khác được đơn vị chấp nhận. BA cần xác nhận chính xác loại nào nằm trong phạm vi hệ thống. Không gộp mọi thao tác kiểm tra khóa, dây buộc, bạt phủ hoặc nhãn kiện thành một loại “quét seal”. Các đối tượng này có mục đích và tiêu chí kiểm tra khác nhau.

Một kết quả đạt thường cần đồng thời thỏa các điều kiện đã định nghĩa:

1. Đúng chuyến, chặng, phương tiện và phạm vi khoang đang nhận.
2. Có hồ sơ niêm phong kỳ vọng hợp lệ cho chặng đó.
3. Có đủ niêm phong tại các vị trí bắt buộc.
4. Mã đọc được khớp hồ sơ kỳ vọng theo quy tắc chuẩn hóa đã thống nhất.
5. Tình trạng quan sát không có bất thường theo danh mục kiểm tra.
6. Bằng chứng và người thực hiện đáp ứng yêu cầu của quy trình.
7. Không có lệnh giữ chuyến hoặc ngoại lệ chưa được giải quyết đang chặn việc mở khoang.

“Không thấy bất thường” khác với “không kiểm tra được”. Mã không đọc được, vị trí bị che khuất hoặc thiếu ánh sáng phải có kết quả chưa đủ căn cứ, không mặc định là đạt. Không vì tài xế xác nhận “seal còn nguyên” mà bỏ qua ghi nhận của người nhận.

### Tách ba lớp thông tin

| Lớp | Nội dung | Ví dụ |
|---|---|---|
| Kỳ vọng | Niêm phong nào đáng lẽ đang bảo vệ phạm vi hàng này, được xác lập từ đâu | Khoang K1, seal `S09381`, theo biên bản đóng chuyến tại điểm đi |
| Quan sát | Người nhận thực tế thấy gì trước khi mở | Mã đọc `S09381`, vị trí đúng, chưa thấy dấu hiệu bất thường theo danh mục kiểm tra |
| Quyết định | Cho mở hay giữ lại, do ai quyết định và dựa trên căn cứ nào | Cho mở theo quy trình chuẩn; hoặc giữ chờ xử lý sai mã |

Không sửa thông tin kỳ vọng để làm cho mã quan sát trở nên khớp. Nếu hồ sơ gửi đến sai, cần ghi nhận việc hiệu chỉnh có thẩm quyền, lý do và phiên bản mới; dữ liệu ban đầu vẫn phải tra cứu được.

**Mã trùng khớp không đủ để kết luận đạt nếu tình trạng bất thường; tình trạng nhìn bình thường cũng không đủ nếu mã không khớp.** Kiểm tra bên ngoài không bảo đảm tuyệt đối rằng hàng bên trong không thiếu hoặc hư hỏng.

## 3. Nguồn đối chiếu và chuỗi bàn giao niêm phong

Nguồn đối chiếu nên là bản ghi đã được xác nhận ở điểm đóng chuyến hoặc một thay đổi hợp lệ trong hành trình, không phải chỉ là mã do người nhận tự nhập lại khi xe đến.

Tập dữ liệu tối thiểu trước khi nhận gồm:

- Mã chuyến, mã chặng và điểm nhận dự kiến.
- Phương tiện hoặc đơn vị chứa hàng được niêm phong; quan hệ giữa xe kéo, rơ-moóc, thùng hoặc khoang nếu có.
- Danh sách vị trí phải niêm phong, số lượng niêm phong và mã kỳ vọng tại từng vị trí.
- Người/điểm đã gắn hoặc xác nhận niêm phong, thời điểm và chứng từ bàn giao liên quan.
- Bảng kê hàng dự kiến theo chặng để liên hệ với phạm vi hàng bị ảnh hưởng khi có ngoại lệ.
- Các thay đổi niêm phong đã được phê duyệt trước khi xe đến, nếu có.

### Một chặng không nhất thiết dùng nguyên một seal từ đầu đến cuối hành trình

Một hành trình có điểm dỡ hợp lệ giữa đường có thể phát sinh mở và niêm phong lại. BA cần mô hình hóa lịch sử theo chặng, thay vì chỉ giữ một trường `seal_number` bị ghi đè liên tục.

Ví dụ:

| Sự kiện | Niêm phong | Căn cứ cần lưu |
|---|---|---|
| Kho A đóng chuyến đi B | Gắn `S09381` | Phạm vi khoang, người gắn, thời điểm, biên bản đóng chuyến |
| B nhận và mở theo quy trình | Kết thúc hiệu lực `S09381` | Kết quả kiểm tra trước mở, người mở, người chứng kiến nếu bắt buộc |
| B đóng lại phần hàng đi C | Gắn `S10526` | Danh sách hàng đi tiếp, lần bàn giao mới, quan hệ với sự kiện mở tại B |
| C tiếp nhận | Kỳ vọng `S10526` | Đối chiếu hồ sơ chặng B–C, không đối chiếu máy móc với seal ban đầu tại A |

Nếu xe đến C với mã mới nhưng không có hồ sơ thay đổi hợp lệ, đó là ngoại lệ phải xác minh. Việc mã mới xuất hiện trong một tin nhắn không tự động thay thế hồ sơ bàn giao. Hệ thống phải chỉ ra ai có quyền xác nhận thay đổi và tài liệu nào được chấp nhận.

Cần giữ cả phiên bản hồ sơ kỳ vọng mà người nhận đã dùng khi kiểm tra. Nếu hồ sơ được chỉnh sửa sau đó, người điều tra vẫn phải biết tại thời điểm ra quyết định hệ thống hiển thị thông tin gì.

## 4. Quy trình kiểm tra trước khi dỡ tải

### Bước 1: Xác nhận đúng chuyến và đúng đối tượng chứa hàng

Nhân viên tiếp nhận chọn hoặc quét mã chuyến, đối chiếu phương tiện và điểm nhận. Việc nhận diện phải dẫn đến đúng chặng đang đến, không chỉ tìm một chuyến bất kỳ có cùng biển số.

Nếu không khớp phương tiện, thiếu hồ sơ chặng hoặc chuyến đã được tiếp nhận trước đó, dừng luồng chuẩn để xác minh. Không chọn đại một chuyến nhằm “vào màn hình quét seal”.

### Bước 2: Xác định phạm vi và lấy dữ liệu kỳ vọng

Hiển thị các vị trí cần kiểm tra, mã kỳ vọng và yêu cầu chứng kiến. Có thể có nhiều niêm phong cho một khoang; kiểm tra một vị trí không làm các vị trí còn lại tự đạt.

Nếu quy trình cho phép chuyến không niêm phong, phải có loại chuyến hoặc điều kiện miễn đã được phê duyệt và biện pháp tiếp nhận tương ứng. “Không áp dụng niêm phong” là một kết quả có căn cứ, không phải cách bỏ qua tình trạng mất seal.

### Bước 3: Quan sát và lưu bằng chứng trước khi mở

Ghi nhận mã thực tế và tình trạng từng niêm phong khi cửa/khoang vẫn chưa được mở. Theo quy trình của đơn vị, chụp ảnh giúp nhận biết vị trí và liên hệ với khoang, ảnh đủ rõ để đọc mã, cùng ảnh bất thường nếu có. Các bằng chứng nên được gắn trực tiếp vào lượt kiểm tra để tránh nhầm với ảnh của chuyến khác.

Không yêu cầu nhân viên tự thực hiện thao tác gây mất an toàn để có ảnh. Nếu chưa thể kiểm tra an toàn, ghi rõ lý do và giữ trạng thái chờ kiểm tra tại vị trí phù hợp theo điều phối kho.

### Bước 4: Đối chiếu và kết luận lượt kiểm tra

Hệ thống đối chiếu các điều kiện bắt buộc. Người kiểm tra xác nhận phần quan sát; hệ thống không tự suy luận mọi tình trạng vật lý chỉ từ ảnh hoặc mã quét.

- Đủ điều kiện: chuyển sang chờ mở theo quy trình chuẩn.
- Có sai lệch: lập ngoại lệ, chặn mở và chuyển người có thẩm quyền xử lý.
- Chưa đủ thông tin: giữ chờ, không tạo kết quả đạt tạm thời.

### Bước 5: Ghi nhận quyền mở và sự kiện mở thực tế

“Được phép mở” và “đã mở” là hai sự kiện khác nhau. Trước khi mở thực tế, kiểm tra lại rằng quyền mở còn hiệu lực, đúng phạm vi và không có lệnh giữ mới.

Ghi nhận người mở, thời điểm, phạm vi được mở, quyết định cho phép liên quan và người chứng kiến khi cần. Cách xử lý niêm phong đã tháo, lưu mẫu hay chứng từ kèm theo phải theo quy trình của đơn vị. Không để hệ thống tự ghi “đã mở” ngay khi trưởng ca phê duyệt.

### Bước 6: Bàn giao sang dỡ hàng và kiểm đếm

Chỉ mở tác vụ dỡ cho phạm vi đã đủ điều kiện. Sau dỡ, sự kiện quét nhận kiện, số lượng thực nhận và hư hỏng là dữ liệu riêng. Nếu phát hiện thiếu kiện dù seal đạt, tạo ngoại lệ chênh lệch nhận hàng, liên kết lượt kiểm tra niêm phong nhưng không sửa ngược kết quả quan sát ban đầu.

```mermaid
flowchart TD
    A["Xe đến và xác nhận chuyến/chặng"] --> B["Lấy danh sách niêm phong kỳ vọng"]
    B --> C["Kiểm tra thực tế trước khi mở"]
    C --> D{"Đủ căn cứ và không có sai lệch?"}
    D -- Có --> E["Cho phép mở theo luồng chuẩn"]
    D -- Không --> F["Giữ phạm vi hàng và lập ngoại lệ"]
    F --> G{"Có quyết định xử lý hợp lệ?"}
    G -- Chưa --> F
    G -- "Có, cho mở có kiểm soát" --> H["Cho phép mở theo điều kiện ngoại lệ"]
    G -- "Không cho mở" --> I["Tiếp tục giữ hoặc xử lý theo quyết định"]
    E --> J["Ghi nhận mở thực tế"]
    H --> J
    J --> K["Dỡ và kiểm đếm kiện thực nhận"]
```

Luồng “cho mở có kiểm soát” không biến kết quả sai lệch thành đạt. Nó chỉ cho phép một hành động tiếp theo dưới điều kiện bổ sung đã được ghi nhận.

## 5. Trách nhiệm và quyền quyết định

Tên vai trò cụ thể có thể khác giữa các kho, nhưng cần tách rõ người quan sát, người bàn giao và người quyết định ngoại lệ.

| Vai trò | Trách nhiệm chính | Không mặc định có quyền |
|---|---|---|
| Nhân viên tiếp nhận | Đối chiếu chuyến, kiểm tra, ghi quan sát, bằng chứng và sai lệch | Tự sửa mã seal tại điểm đi hoặc tự bỏ qua ngoại lệ |
| Tài xế/người giao chuyến | Cung cấp hồ sơ, phối hợp đối chiếu và xác nhận ý kiến của bên giao | Quyết định thay cho kho rằng seal sai vẫn được dỡ |
| Trưởng ca/người được phân quyền | Xử lý hoặc phê duyệt ngoại lệ trong phạm vi được giao | Xóa lịch sử quan sát hoặc phê duyệt ngoài giới hạn ủy quyền |
| Nhân viên dỡ và kiểm đếm | Chỉ dỡ phạm vi được phép; ghi nhận kiện thực nhận | Dùng kết quả seal đạt thay cho kiểm đếm |
| Bộ phận kiểm soát/giải quyết sự cố | Xem xét bằng chứng và chuỗi bàn giao theo quy trình | Tự kết luận bồi thường chỉ từ một trường trạng thái |

Nếu một người được phép kiêm nhiều vai trò ở điểm nhỏ, quy trình vẫn phải quy định điều kiện kiêm nhiệm và bằng chứng bổ sung. Với ngoại lệ rủi ro cao theo chính sách đơn vị, có thể cần người phê duyệt độc lập; không nên giả định mọi kho luôn có cùng cơ cấu nhân sự.

Trường hợp người giao không đồng ý với ghi nhận hoặc không ký xác nhận, phải lưu ý kiến/từ chối và áp dụng quy trình chứng kiến thay thế đã được phê duyệt. Không ký thay hoặc gắn một chữ ký chung cho cả hai bên. Chữ ký ghi nhận hiện trạng không tự đồng nghĩa nhận lỗi hoặc chấp nhận trách nhiệm tài chính.

## 6. Ma trận ngoại lệ trước khi mở

| Tình huống | Ghi nhận đúng | Quy tắc chặn và hướng xử lý |
|---|---|---|
| Mã khớp, đủ vị trí, không thấy bất thường | Đạt theo danh mục kiểm tra | Chỉ cho mở khi đủ bằng chứng và không có lệnh giữ khác |
| Mã thực tế khác mã kỳ vọng | Sai mã; giữ cả hai giá trị | Chặn mở; đối chiếu lịch sử thay seal và quyết định có thẩm quyền |
| Mã khớp nhưng niêm phong có dấu hiệu bất thường | Bất thường tình trạng | Chặn mở; không cho phép kết quả quét mã ghi đè đánh giá vật lý |
| Thiếu một niêm phong bắt buộc | Thiếu tại vị trí cụ thể | Chặn phạm vi liên quan; xác định có được tiếp nhận theo ngoại lệ hay không |
| Mã không đọc được | Không xác định mã | Không coi là mã khớp; bổ sung kiểm tra/chứng kiến theo quy trình |
| Không tiếp cận hoặc quan sát an toàn được | Chưa kiểm tra được | Giữ chờ điều kiện an toàn; không dùng ảnh cũ thay ảnh hiện tại |
| Không có hồ sơ niêm phong kỳ vọng | Thiếu căn cứ đối chiếu | Chặn luồng đạt; xác minh hồ sơ hoặc xử lý theo ngoại lệ hợp lệ |
| Hồ sơ miễn niêm phong hợp lệ | Không áp dụng, kèm căn cứ | Đi theo kiểm soát thay thế đã định nghĩa, không đánh dấu “seal nguyên vẹn” |
| Niêm phong đã bị mở trước khi nhân viên kiểm tra | Đã mở trước kiểm tra | Lập ngoại lệ; không thể xác nhận hồi tố tình trạng trước mở như đã trực tiếp quan sát |
| Hai nhân viên ghi nhận khác nhau | Có xung đột quan sát | Giữ cả hai lượt, chặn kết luận tự động và yêu cầu xác minh |
| Có yêu cầu nghiệp vụ khẩn cấp | Nhu cầu ưu tiên, không phải kết quả kiểm tra | Không tự vượt kiểm soát; áp dụng luồng khẩn cấp nếu đã có và đúng thẩm quyền |

Quyết định xử lý ngoại lệ cần nêu rõ phạm vi: cho mở khoang nào, ai phải có mặt, kiểm đếm/chứng kiến thế nào, hàng được đưa đến khu nào và điều kiện đóng ngoại lệ. Một nút “Duyệt” không có nội dung quyết định sẽ không đủ cho nhân viên dỡ thực hiện đúng.

Không tự kết luận thiếu hàng, gian lận hoặc bên nào chịu trách nhiệm chỉ vì sai seal. Sai lệch là tín hiệu cần xác minh. Kết luận trách nhiệm cần kết hợp lịch sử bàn giao, thời điểm phát hiện, kiểm đếm, chứng từ và chính sách hợp đồng áp dụng.

### Dỡ một phần: phạm vi nào được giải phóng?

Có hai tình huống cần phân biệt:

- **Cùng một khoang:** nếu các kiện dùng chung một phạm vi niêm phong đang có ngoại lệ, không chọn một vài vận đơn “không nghi ngờ” để tự dỡ trước. Khi mở khoang, hiện trạng niêm phong của cả phạm vi đã thay đổi.
- **Nhiều khoang độc lập:** chỉ cho dỡ khoang đạt khi quy trình cho phép kiểm soát độc lập, ranh giới vật lý rõ và việc mở khoang đó không làm mất kiểm soát khoang đang giữ. Quyền mở, tác vụ dỡ và trạng thái phải gắn từng khoang. Nếu không đáp ứng các điều kiện này, giữ toàn bộ phạm vi liên quan.

Trong cả hai tình huống, “đã dỡ một phần” không được biến thành “chuyến đã nhận đủ”. Danh sách kiện còn trên xe và phần trách nhiệm chưa bàn giao phải còn rõ ràng.

## 7. Dữ liệu và nhật ký cần để truy vết

BA nên mô hình hóa lượt kiểm tra và từng quan sát thay vì chỉ thêm một checkbox “seal OK” vào phiếu nhận hàng.

| Nhóm dữ liệu | Trường tiêu biểu | Quy tắc nghiệp vụ |
|---|---|---|
| Định danh | Mã lượt kiểm tra, chuyến, chặng, điểm nhận, phương tiện, khoang/vị trí | Phải liên kết đúng đối tượng trước khi kết luận |
| Kỳ vọng | Mã seal kỳ vọng, loại, vị trí, phiên bản hồ sơ và nguồn | Không bị sửa bởi thao tác nhập mã quan sát |
| Quan sát | Mã đọc gốc, mã chuẩn hóa, cách nhập, tình trạng, lý do chưa kiểm tra được | Giữ giá trị gốc để đối chiếu khi nhận dạng hoặc nhập sai |
| Thời gian | Thời điểm quan sát, thời điểm thiết bị ghi, thời điểm máy chủ nhận | Phân biệt thời gian nghiệp vụ và thời gian đồng bộ |
| Tác nhân | Người kiểm tra, bên giao, người chứng kiến, thiết bị | Tài khoản dùng chung làm yếu khả năng truy trách nhiệm |
| Bằng chứng | Ảnh, biên bản, xác nhận, lý do thiếu và quyết định cho phép thiếu nếu có | Gắn vào lượt kiểm tra và phạm vi cụ thể |
| Ngoại lệ | Loại sai lệch, mức giữ, ý kiến các bên, người xử lý, hạn xử lý theo quy trình | Ngoại lệ chưa đóng không được biến mất khi cập nhật chuyến |
| Quyền mở | Luồng chuẩn/ngoại lệ, người phê duyệt, phạm vi, điều kiện, hiệu lực | Là căn cứ riêng cho hành động mở thực tế |
| Mở thực tế | Ai mở, lúc nào, khoang nào, căn cứ cho phép | Không được suy ra từ thời điểm phê duyệt |
| Liên kết nhận hàng | Phiếu nhận, bảng kê, các sự kiện quét nhận kiện sau mở | Dùng để điều tra chênh lệch, không thay bằng chứng niêm phong |

### Quy tắc mã và bằng chứng

- Chốt quy tắc bảo toàn số 0 đầu mã. `S00918` không được tự biến thành `S918`.
- Chỉ loại bỏ khoảng trắng hoặc thay đổi chữ hoa/thường khi quy tắc của loại mã cho phép. Không “sửa gần đúng” để tự cho khớp.
- Nếu dùng OCR, mã nhận dạng là đề xuất cho người dùng xác nhận, không phải bằng chứng rằng seal đạt.
- Nếu nhập tay thay quét, ghi nhận cách nhập và yêu cầu đối chiếu bổ sung theo quy trình. Không giả mạo nguồn dữ liệu là quét.
- Yêu cầu ảnh phải nói rõ mục đích: nhận diện phạm vi, đọc mã, thể hiện tình trạng. Một ảnh rõ mã nhưng không biết thuộc xe nào có thể chưa đủ bằng chứng.
- Không dùng ảnh không có liên hệ đáng tin cậy với lượt kiểm tra hiện tại để hoàn thành yêu cầu bằng chứng.
- Chỉ thu thập thông tin cá nhân cần thiết; phân quyền xem và thời hạn lưu bằng chứng theo chính sách dữ liệu của đơn vị.

Sửa nhầm phải tạo bản hiệu chỉnh: ai sửa, sửa trường nào, giá trị trước/sau, lý do và bằng chứng. Không xóa quan sát sai ra khỏi lịch sử. Nếu sự hiệu chỉnh ảnh hưởng quyền mở đã cấp nhưng chưa dùng, phải đánh giá lại quyền mở đó.

## 8. Quy tắc trạng thái và sự kiện vận hành

Cần tách trạng thái chuyến, kết quả kiểm tra và quyền thực hiện hành động. Nếu gom tất cả vào một trạng thái “Đã nhận”, người vận hành sẽ không biết đang chờ seal, chờ phê duyệt hay chờ kiểm đếm.

### Trạng thái minh họa cho một phạm vi niêm phong

| Từ trạng thái | Sự kiện/điều kiện | Sang trạng thái | Tác động |
|---|---|---|---|
| Chờ kiểm tra | Bắt đầu kiểm tra đúng chuyến và phạm vi | Đang kiểm tra | Chưa cho mở |
| Đang kiểm tra | Đủ quan sát, đối chiếu và bằng chứng; mọi điều kiện đạt | Đạt kiểm tra | Có thể cấp quyền mở chuẩn nếu không còn chặn khác |
| Đang kiểm tra | Có sai lệch hoặc xung đột cần xử lý | Giữ chờ xử lý | Chặn mở |
| Đang kiểm tra | Chưa đủ căn cứ kết luận | Chờ bổ sung | Chặn mở |
| Chờ bổ sung | Bổ sung đủ dữ liệu | Đang kiểm tra | Đánh giá lại, không tự đạt |
| Giữ chờ xử lý | Có quyết định cho mở có kiểm soát hợp lệ | Được mở theo ngoại lệ | Giữ nguyên kết quả sai lệch, hiển thị điều kiện mở |
| Đạt kiểm tra | Cấp quyền mở chuẩn còn hiệu lực | Được mở theo chuẩn | Chỉ áp dụng đúng phạm vi |
| Được mở theo chuẩn/ngoại lệ | Người thực hiện ghi nhận mở hợp lệ | Đã mở | Cho dỡ trong phạm vi đã mở |

Có thể triển khai quyền mở thành một đối tượng riêng thay vì một trạng thái. Điều quan trọng là giữ nguyên ý nghĩa và điều kiện chuyển. Một quyết định từ chối cho mở giữ phạm vi ở trạng thái bị chặn, kèm hướng xử lý tiếp theo; không cần ép mọi ngoại lệ đều kết thúc bằng dỡ hàng.

### Các bất biến phải giữ

1. Không có sự kiện mở hợp lệ trước kết quả kiểm tra và căn cứ cho phép mở tương ứng, trừ quy trình ngoại lệ được xác định rõ và vẫn có nhật ký.
2. Một niêm phong bắt buộc chưa kiểm tra thì cả phạm vi chưa thể đạt.
3. Kết quả giữ ở khoang K1 không bị xóa bởi kết quả đạt tại K2.
4. Sự kiện mở chỉ ghi một lần cho cùng một vòng niêm phong. Mở rồi niêm phong lại tạo vòng mới, không tái dùng bản ghi cũ như chưa từng mở.
5. Sửa quan sát không được tự động xóa ngoại lệ, phê duyệt hoặc lịch sử mở đã diễn ra.
6. Niêm phong đạt không tự sinh sự kiện nhận từng kiện, POD, lần giao thành công hoặc tiền COD đã thu/đã nộp.
7. Một chuyến có thể đã đến nhưng chưa được mở; đã mở nhưng chưa dỡ xong; dỡ xong nhưng chưa đối soát xong chênh lệch.

Những bất biến này cần được kiểm tra tại nơi thực thi quyết định, không chỉ bằng việc ẩn nút trên màn hình. Nếu một thiết bị khác gửi yêu cầu mở cho phạm vi đang bị giữ, hệ thống vẫn phải từ chối hoặc chuyển qua luồng ngoại lệ được phép.

## 9. Quét trùng, cập nhật sai thứ tự và mất kết nối

Các vấn đề đồng bộ có thể làm sai lịch sử bàn giao nếu hệ thống dùng bản tin đến sau cùng làm sự thật duy nhất.

### Quét trùng

Một người quét lại cùng seal vì không thấy phản hồi, hoặc thiết bị gửi lại sau khi mạng khôi phục. Hệ thống cần phân biệt:

- **Gửi lại cùng một sự kiện:** nhận diện bằng mã sự kiện/khóa chống lặp; trả kết quả đã xử lý, không tạo thêm lượt kiểm tra hay mở thêm tác vụ dỡ.
- **Quan sát mới có chủ đích:** ví dụ kiểm tra lại vì ảnh mờ hoặc có tranh chấp. Lưu lượt kiểm tra mới và liên kết lượt trước, không xóa như một bản tin trùng.

Không chỉ dùng mã seal làm khóa chống lặp. Một seal có thể được quan sát ở nhiều thời điểm và nhiều điểm bàn giao; những quan sát đó không phải cùng một sự kiện.

### Bản tin đến sai thứ tự

Giả sử bản tin ghi nhận mở đến máy chủ trước bản tin kết quả kiểm tra do mạng chậm. Máy chủ không được tự đổi thời gian kiểm tra cho sớm hơn hoặc cho qua vì “sau đó cũng sẽ có dữ liệu”. Cần có cơ chế giữ bản tin chờ đủ sự kiện phụ thuộc hoặc đánh dấu cần đối soát.

Phân biệt bản tin cập nhật muộn với hành động vật lý thực hiện sai quy trình. Chỉ khi có căn cứ đáng tin cậy cho chuỗi hành động hợp lệ mới xác nhận đó là chậm đồng bộ. Nếu nhân viên thực tế đã mở trước khi được phép, phải giữ ngoại lệ quy trình, không hợp thức hóa bằng cách nhập lùi thời điểm.

### Mất kết nối

BA phải chốt rõ kho có được mở khi chưa đồng bộ hay không. Có thể chọn một trong các chính sách tùy khả năng kiểm soát:

- Không cho mở cho đến khi kết nối lại và kiểm tra được lệnh giữ/phê duyệt hiện hành.
- Cho phép một luồng ngoại tuyến đã phê duyệt, với dữ liệu kỳ vọng còn hiệu lực, người chịu trách nhiệm và bằng chứng bắt buộc. Luồng này không được tự áp dụng cho mọi trường hợp sai seal.

Không coi “đã lưu trên thiết bị” là “đã ghi nhận trên hệ thống trung tâm”. Màn hình phải phân biệt chờ đồng bộ, đồng bộ thành công và xung đột. Nếu ảnh bắt buộc còn chưa được lưu bền vững, điều kiện bằng chứng chưa được thỏa mãn trừ khi quy trình có phương án thay thế hợp lệ.

Ví dụ, nhân viên quan sát lúc 08:10 và máy chủ nhận bản tin lúc 08:24. Cần giữ cả hai mốc. Nếu một lệnh giữ phát sinh trong khoảng đó, không giải quyết bằng cách lấy bản tin đến muộn hơn ghi đè. Hệ thống cần đối chiếu hiệu lực quyền mở, thời điểm hành động thực tế, chính sách ngoại tuyến và chuyển trường hợp xung đột cho người có thẩm quyền.

## 10. Sản phẩm mẫu: hồ sơ quyết định tiếp nhận CH-047

### Dữ kiện

Kho B tiếp nhận chặng A–B của chuyến `CH-047`, một khoang hàng K1. Bảng kê dự kiến có 80 kiện, thuộc nhiều vận đơn. Hồ sơ đóng chuyến tại A ghi hai vị trí niêm phong bắt buộc:

| Vị trí | Mã kỳ vọng | Quan sát tại B trước mở |
|---|---|---|
| V1 | `S09381` | Đọc được `S09381`, chưa thấy bất thường theo danh mục |
| V2 | `S09382` | Đọc được `S09392`, chưa thấy bất thường theo danh mục |

Đây là một tình huống minh họa độc lập. Không có dữ kiện xác nhận thay seal hợp lệ trong hành trình. Bằng chứng quan sát hai vị trí đã được ghi nhận. Nhân viên quét V1 hai lần vì thiết bị phản hồi chậm. Tài xế đề nghị dỡ trước để giải phóng xe.

### Diễn giải đúng

1. V1 đạt phần kiểm tra của vị trí đó; hai lần gửi cùng một sự kiện không tạo hai niêm phong đạt.
2. V2 sai mã. “Nhìn còn nguyên” không loại bỏ sai lệch định danh.
3. K1 chưa được phép mở; chuyến có thể ở trạng thái đã đến, chờ xử lý niêm phong.
4. Không phát sinh 80 sự kiện nhận kiện từ bảng kê dự kiến. Chưa thể kết luận kho đã nhận đủ hoặc nhận thiếu.
5. Đề nghị dỡ trước không phải phê duyệt ngoại lệ. Cần người có thẩm quyền xác minh và quyết định.

### Một nhánh xử lý đã được phê duyệt

Giả sử sau khi xác minh, người có thẩm quyền quyết định mở K1 theo ngoại lệ, có bên giao và người chứng kiến, kiểm đếm toàn bộ, tách riêng kiện có bất thường. Đây là **giả định bổ sung của ví dụ**, không phải quyền mặc định khi seal sai.

Hệ thống lưu quyết định, điều kiện và người phê duyệt; tiếp đó ghi sự kiện mở thực tế rồi mới nhận quét kiện. Kết quả dỡ có 78 kiện thuộc bảng kê, không có kiện ngoài bảng kê. Khi đó:

- Dự kiến: 80 kiện.
- Đã nhận thực tế: 78 kiện.
- Chênh lệch chưa nhận: 2 kiện.

Cần xác định hai mã kiện chưa nhận từ danh sách dự kiến trừ danh sách nhận thực tế, không chỉ ghi một con số thiếu. Ngoại lệ sai seal và ngoại lệ thiếu kiện liên kết cùng chuyến nhưng có bằng chứng và kết luận riêng. Sai seal không đủ để quy trách nhiệm thiếu hai kiện cho tài xế. Cũng không sửa “78 thực nhận” thành “80” chỉ để đóng chuyến.

Nếu sau đó phát hiện một kiện đã quét trùng trong 78 lượt quét, phải tính lại theo kiện hợp lệ duy nhất, không theo số lượt quét. Ví dụ này giả định 78 là số kiện duy nhất đã xác minh; việc phát hiện quét trùng là một nhánh khác cần hiệu chỉnh có lịch sử.

Không có dữ kiện về giao cuối hoặc COD trong tình huống này. Vì vậy, không cập nhật “đã giao”, không tạo POD và không ghi nhận tiền COD đã thu chỉ từ hoạt động mở/dỡ tại B.

### Sản phẩm đầu ra: bảng quyết định và hồ sơ bàn giao

Với đúng dữ kiện CH-047, BA có thể giao bộ đặc tả sau cho vận hành và nhóm phát triển. Các mã HS-01 đến HS-06 dưới đây là mã dòng của sản phẩm mẫu, không phải mã sự kiện đã có trong dữ liệu nguồn.

| Mã | Đầu vào và điều kiện | Quyết định/đầu ra cần lưu | Điều không được phát sinh |
|---|---|---|---|
| HS-01 | Đã xác nhận CH-047, chặng A–B, khoang K1; bảng kê 80 kiện | Lượt kiểm tra gắn đúng K1, phiên bản hồ sơ kỳ vọng với V1: S09381 và V2: S09382 | Chưa tạo quyền mở hoặc ghi nhận 80 kiện |
| HS-02 | V1 đọc S09381, đủ bằng chứng; thiết bị gửi lại cùng sự kiện | Một quan sát có hiệu lực cho V1, giữ thông tin gửi lại để tra soát | Không tính thành hai vị trí đã kiểm tra |
| HS-03 | V2 đọc S09392, khác S09382; chưa có hồ sơ thay seal hợp lệ | Kết quả V2 sai mã, K1 giữ chờ xử lý; lưu đồng thời kỳ vọng và quan sát | Không sửa kỳ vọng, không cấp quyền mở chuẩn |
| HS-04 | Có quyết định ngoại lệ đúng quyền như nhánh giả định, đủ điều kiện chứng kiến và kiểm đếm | Quyền mở ngoại lệ cho riêng K1, liên kết người quyết định, lý do và điều kiện | Không đổi V2 thành đạt, không tự ghi đã mở |
| HS-05 | Người thực hiện ghi nhận mở K1 thực tế, căn cứ quyền còn hiệu lực | Sự kiện mở riêng có thời điểm, người thực hiện và liên kết quyết định; mở tác vụ dỡ K1 | Không tự nhận kiện từ bảng kê dự kiến |
| HS-06 | Quét nhận xác minh 78 mã kiện duy nhất thuộc bảng kê 80 kiện | Thực nhận 78, chưa nhận 2; lập ngoại lệ nhận thiếu kèm hai mã xác định từ hiệu tập hợp bảng kê và thực nhận | Không hoàn tất nhận đủ, không tạo POD hoặc ghi thu COD |

Hồ sơ bàn giao cuối nhánh có ba phần liên kết: **ngoại lệ niêm phong V2**, **quyết định và sự kiện mở K1**, **kết quả nhận 78/80 cùng ngoại lệ hai kiện chưa nhận**. Bài chỉ cho số lượng nên không tự bịa hai mã thiếu; trên hệ thống thật, HS-06 chỉ đủ điều kiện chốt danh sách chênh lệch khi đã có bảng kê chi tiết và tập mã thực nhận. Nếu một trong hai tập chưa đủ, lưu số liệu tạm theo bằng chứng và giữ tác vụ đối soát, không tự xác định mã kiện thiếu.

### Tiêu chí Given–When–Then cho sản phẩm mẫu

1. **Given** K1 có hai vị trí bắt buộc, V1 đạt và V2 sai mã như dữ kiện; **When** nhân viên xin mở chuẩn; **Then** hệ thống chặn mở, hiển thị sai lệch V2 và không sửa giá trị kỳ vọng.
2. **Given** sự kiện V1 đã xử lý; **When** cùng mã sự kiện được gửi lại; **Then** trả kết quả cũ, chỉ một quan sát có hiệu lực và không tạo tác vụ dỡ mới.
3. **Given** quyết định mở ngoại lệ K1 đã có thẩm quyền và đủ điều kiện; **When** ghi nhận mở thực tế; **Then** lưu sự kiện mở liên kết quyết định, giữ nguyên kết quả sai mã và chỉ giải phóng tác vụ dỡ K1.
4. **Given** bảng kê có 80 mã và 78 mã nhận duy nhất đã xác minh; **When** đối soát sau dỡ; **Then** danh sách chưa nhận có hai mã, trạng thái nhận chưa đủ và có ngoại lệ nhận thiếu riêng.
5. **Given** quyền mở đã cấp nhưng chưa sử dụng; **When** phát sinh lệnh giữ mới áp dụng cho K1; **Then** không cho dùng quyền cũ để mở cho đến khi lệnh giữ được xử lý đúng thẩm quyền.

### Vì sao chọn thiết kế này?

- **Tách vị trí và phạm vi:** V1 đạt không che khuất V2 sai; quyền mở gắn K1 để không giải phóng nhầm khoang khác hoặc cả chuyến.
- **Tách kết quả khỏi quyền hành động:** quyết định ngoại lệ cho phép bước tiếp theo nhưng không xóa bằng chứng sai mã, giúp điều tra sau bàn giao không mất dấu vết.
- **Tách thời điểm quyết định khỏi thực thi:** có quyền chưa có nghĩa đã mở; lệnh giữ mới phải được kiểm tra tại lúc thực hiện, tránh dùng phê duyệt cũ ngoài điều kiện.
- **Đếm theo mã kiện duy nhất:** số lần quét không thể thay số kiện nhận; ngoại lệ nhận thiếu được tính độc lập với việc seal đạt hay sai.

Nhánh biên bổ sung: nếu quyền mở bị từ chối hoặc không đủ người chứng kiến theo điều kiện đã phê duyệt, HS-05 chưa được thực hiện và HS-06 chưa phát sinh từ việc dỡ K1. Không điền kết quả nhận giả định 78 kiện vào một nhánh chưa mở; đây là hai kết cục khác nhau của cùng điểm quyết định.

## 11. Tiêu chí nghiệm thu hướng vào kết quả vận hành

Các tiêu chí dưới đây giúp BA kiểm chứng quy tắc với kho, điều phối và nhóm phát triển. Cần thay tên vai trò, trạng thái và yêu cầu bằng chứng bằng cấu hình đã được nghiệp vụ phê duyệt.

| Mã | Điều kiện và hành động | Kết quả mong đợi |
|---|---|---|
| NP-01 | Chuyến đúng, mọi vị trí bắt buộc khớp và đạt, đủ bằng chứng, không có lệnh giữ | Có thể cấp quyền mở chuẩn cho đúng phạm vi; chưa ghi nhận kiện thực nhận |
| NP-02 | Hai vị trí bắt buộc nhưng mới kiểm tra một | Không thể kết luận cả khoang đạt hoặc cho mở chuẩn |
| NP-03 | Mã khớp nhưng ghi tình trạng bất thường | Tạo ngoại lệ và chặn mở; mã khớp không ghi đè tình trạng |
| NP-04 | Mã sai nhưng người dùng chọn “tiếp tục dỡ” không có thẩm quyền | Từ chối hành động, giữ ngoại lệ và ghi nhật ký yêu cầu |
| NP-05 | Có quyết định mở theo ngoại lệ đúng quyền, đúng khoang, đủ điều kiện | Cho ghi nhận mở ngoại lệ; không đổi kết quả kiểm tra thành đạt |
| NP-06 | Gửi lại cùng mã sự kiện quét vì mất phản hồi | Chỉ một sự kiện có hiệu lực, không nhân đôi lượt kiểm tra hoặc tác vụ dỡ |
| NP-07 | Một người kiểm tra lại sau tranh chấp bằng sự kiện mới | Lưu quan sát mới có liên kết; không xóa quan sát trước như dữ liệu trùng |
| NP-08 | Bản tin mở đến trước bản tin kiểm tra phụ thuộc | Không tự xác nhận chuỗi hợp lệ; giữ chờ hoặc đưa vào đối soát theo thiết kế |
| NP-09 | Thiết bị mất mạng khi kho không được phép mở ngoại tuyến | Lưu nháp quan sát nếu hỗ trợ nhưng chặn quyền mở; hiển thị rõ chưa đồng bộ |
| NP-10 | Quy trình ngoại tuyến cho phép nhưng khi đồng bộ có xung đột lệnh giữ | Giữ cả lịch sử, báo xung đột để xử lý; không dùng bản tin cuối ghi đè |
| NP-11 | Mã có số 0 đầu, quét hoặc nhập tay | Giữ đúng mã theo quy tắc định danh, lưu nguồn nhập; không so khớp gần đúng |
| NP-12 | Bằng chứng bắt buộc thiếu hoặc tải lên thất bại | Không kết luận đủ bằng chứng; không hiện hoàn tất chỉ vì đã chọn ảnh trên thiết bị |
| NP-13 | Xe có hai khoang độc lập, một khoang bị giữ | Chỉ mở khoang còn lại nếu đủ điều kiện kiểm soát độc lập đã phê duyệt; không giải phóng toàn chuyến |
| NP-14 | Niêm phong đạt nhưng dỡ thiếu kiện | Giữ kết quả quan sát niêm phong; mở ngoại lệ nhận thiếu theo mã kiện thực tế |
| NP-15 | Hiệu chỉnh mã quan sát sau khi đã cấp quyền mở nhưng chưa mở | Lưu trước/sau và đánh giá lại quyền mở; không giữ quyền cũ một cách mặc định |
| NP-16 | Kiểm tra seal hoàn tất tại kho trung chuyển | Không tự cập nhật giao thành công, POD hay số tiền COD |
| NP-17 | Kho nhận chặng B–C sau lần mở và gắn seal mới hợp lệ tại B | Đối chiếu seal có hiệu lực của chặng B–C, truy được lịch sử seal trước |
| NP-18 | Người giao từ chối ký xác nhận sai lệch | Ghi rõ từ chối và áp dụng luồng chứng kiến thay thế; không ký thay, không tự xóa ngoại lệ |

Ngoài kiểm thử từng dòng, nên thử đồng thời hai thiết bị: một thiết bị ghi bất thường trong khi thiết bị kia đang xin mở. Kết quả phải bảo toàn lệnh giữ và quyền quyết định hiện hành, không phụ thuộc màn hình nào được mở trước.

## 12. Câu hỏi cần chốt với vận hành

Trước khi đóng yêu cầu, BA cần lấy được câu trả lời cụ thể cho những điểm chưa thể suy ra từ một trường “mã seal”:

- Niêm phong bảo vệ xe, thùng, từng khoang hay một đơn vị chứa hàng khác? Mỗi phạm vi có bao nhiêu vị trí bắt buộc?
- Hồ sơ kỳ vọng được chốt lúc nào, bởi ai? Thay seal giữa hành trình được phê duyệt và truyền sang điểm nhận thế nào?
- Danh mục tình trạng nào là đạt, bất thường hoặc chưa thể kết luận? Cần bằng chứng gì cho mỗi loại?
- Ai được dừng mở, ai được cho mở theo ngoại lệ? Khi đổi ca, người nhận việc thấy được điều kiện đang treo ở đâu?
- Trường hợp nào được miễn niêm phong hoặc được mở ngoại tuyến? Có điều kiện hiệu lực và cách đối soát xung đột nào?
- Có được dỡ riêng một khoang không? Bảng kê nào chỉ ra các kiện thuộc khoang đó?
- Nếu phát hiện đã mở trước kiểm tra, ai xử lý và cần thu thập những bằng chứng còn lại nào mà không tạo xác nhận hồi tố sai sự thật?
- Sau khi mở, số kiện và tình trạng hàng được chuyển sang phiếu nhận nào? Khi thiếu kiện, hồ sơ niêm phong liên kết với ngoại lệ nhận hàng ra sao?
- Khi người giao không đồng ý hoặc không có người chứng kiến theo kế hoạch, quy trình thay thế là gì?
- Ai được xem/sửa dữ liệu, dữ liệu được giữ bao lâu và cách tra cứu chuỗi bàn giao khi có tranh chấp là gì?

Một số chỉ số hữu ích là tỷ lệ lượt kiểm tra đủ bằng chứng, thời gian từ phát hiện ngoại lệ đến quyết định, số lần mở trước khi có quyền và số xung đột đồng bộ chưa giải quyết. Khi đo thời gian chờ, tách chờ bến, chờ kiểm tra, chờ xác minh và chờ dỡ để không ép nhân viên bỏ kiểm soát chỉ nhằm giảm một chỉ số tổng.

**Điểm cốt lõi:** kiểm tra niêm phong là một cổng kiểm soát có phạm vi, bằng chứng và người chịu trách nhiệm. Thiết kế tốt phải cho biết ai đã quan sát điều gì trước khi mở, căn cứ nào cho phép dỡ, phần hàng nào thực sự được nhận và ngoại lệ nào còn cần xử lý. Nó không chỉ là một lần quét mã thành công.


## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Quét đúng mã là đánh dấu cả khoang đạt | Bỏ qua tình trạng và vị trí còn thiếu, khiến phạm vi chưa đủ điều kiện vẫn được dỡ | Sai: V1 khớp nên K1 đạt. Đúng: chỉ V1 đạt; tổng hợp đủ mọi vị trí, bằng chứng và lệnh giữ trước khi cấp quyền mở |
| Sửa mã kỳ vọng thành mã quan sát để hết cảnh báo | Trộn nguồn bàn giao với dữ liệu hiện trường, làm mất căn cứ điều tra sai lệch | Giữ hai giá trị; nếu nguồn sai, tạo hiệu chỉnh có thẩm quyền và phiên bản mới, đánh giá lại quyền mở chưa dùng |
| Phê duyệt ngoại lệ đồng thời đổi sai seal thành đạt | Nhầm quyền tiếp tục vận hành với kết luận kiểm tra, khiến báo cáo không còn phản ánh rủi ro thực tế | Lưu riêng kết quả sai mã và quyết định mở ngoại lệ, liên kết điều kiện, người phê duyệt và sự kiện mở thực tế |
| Dùng mã seal làm khóa chống lặp cho mọi sự kiện | Cùng seal được quan sát ở nhiều lượt hợp lệ; hệ thống có thể xóa nhầm bằng chứng kiểm tra lại | Chống lặp theo định danh sự kiện và phạm vi nghiệp vụ; sự kiện kiểm tra lại có ID mới, lý do và liên kết lượt trước |
| Bản tin mở đến trước thì cho hợp lệ vì kết quả kiểm tra sẽ đến sau | Lấy thứ tự nhận mạng thay cho chuỗi hành động và hiệu lực quyền; có thể hợp thức hóa mở sai quy trình | Giữ sự kiện phụ thuộc để đối soát, so thời điểm thực tế, quyền, lệnh giữ và chính sách ngoại tuyến; không nhập lùi để làm đẹp lịch sử |
| Seal đạt rồi sao chép số kiện dự kiến sang thực nhận | Đánh đồng cổng cho dỡ với kiểm đếm, làm mất chênh lệch và chuyển trách nhiệm nhận hàng sai | Chỉ tính thực nhận từ mã kiện hợp lệ duy nhất sau dỡ; lập ngoại lệ theo mã chưa nhận, giữ POD và COD ngoài phép suy luận này |

## Bài thực hành

Các bài dưới đây độc lập với nhau và với CH-047. Chỉ phân tích quyền, bằng chứng, nhật ký và kết quả nghiệp vụ; không mô tả kỹ thuật tháo hoặc xử lý vật lý niêm phong.

### Bài 1. Từ kiểm tra đạt đến quyền mở

**Đầu vào:** CH-101 có một khoang K3, 12 kiện dự kiến. Hai vị trí bắt buộc là V1: S00111 và V2: S00112; quan sát đúng cả hai mã, tình trạng đạt theo danh mục, ảnh đã lưu bền vững, đúng người kiểm tra. Không có lệnh giữ; người thực hiện đủ quyền cấp mở chuẩn. Chưa có sự kiện mở hoặc quét nhận kiện.

**Yêu cầu đầu ra:** viết kết luận cho từng vị trí và K3; liệt kê hai sự kiện tiếp theo theo đúng thứ tự từ cấp quyền đến mở thực tế; nêu những dữ liệu về số kiện, giao hàng và COD chưa được tự cập nhật.

### Bài 2. Ngoại lệ và dỡ từng khoang

**Đầu vào:** CH-202 có hai khoang độc lập K1 và K2; quy trình đã cho phép dỡ riêng từng khoang nếu quyền và tác vụ gắn đúng phạm vi, không làm mất kiểm soát khoang kia. K1 có một seal, kỳ vọng S00201 nhưng quan sát S00209. K2 có một seal, mã S00202 khớp, tình trạng đạt, đủ bằng chứng và không có lệnh giữ. Quan sát K2 có mã sự kiện E-202-2 được gửi ba lần. Chưa có phê duyệt ngoại lệ cho K1.

**Yêu cầu đầu ra:** lập bảng kết quả K1/K2, quyết định có thể cấp quyền mở chuẩn cho phạm vi nào và điều kiện còn phải giữ; xác định số quan sát K2 có hiệu lực; nêu cách xử lý nếu một nhân viên kiểm tra lại K2 có chủ đích sau đó.

### Bài 3. Nhật ký muộn không phải quyền mở hồi tố

**Đầu vào:** tại CH-303/K1, chính sách kho không cho mở ngoại tuyến. Thiết bị mất mạng từ 09:00. Sự kiện C-303 ghi quan sát đủ và khớp lúc 09:01, máy chủ nhận lúc 09:10. Lệnh giữ H-303 được máy chủ ban hành lúc 09:02, áp dụng ngay cho K1. Thiết bị báo sự kiện O-303 “đã mở thực tế lúc 09:03”, máy chủ nhận lúc 09:09. Không có quyết định mở chuẩn, quyết định ngoại lệ hoặc căn cứ cho phép ngoại tuyến. Các mốc thời gian là dữ liệu được báo cáo, vẫn phải xác minh bằng chứng khi đối soát.

**Yêu cầu đầu ra:** sắp chuỗi theo thời điểm nghiệp vụ và theo thời điểm máy chủ nhận; chỉ ra ít nhất ba kiểm soát cần áp dụng để không hợp thức hóa O-303; mô tả cách giữ quan sát, lệnh giữ và sự kiện mở đã được báo cáo mà không tạo một chuỗi “hợp lệ” giả.

### Bài 4. Đặc tả nghiệm thu đầu-cuối và chênh lệch nhận

**Đầu vào:** CH-404 có một khoang K1, hai vị trí bắt buộc, 32 mã kiện dự kiến từ K01 đến K32. Lượt kiểm tra đầu ghi cả hai vị trí đạt và đã cấp quyền P-404, chưa mở. Sau đó nhân viên hiệu chỉnh quan sát V2 từ S00401 thành S00410 trong khi kỳ vọng vẫn là S00401; không có hồ sơ thay seal hợp lệ. Trưởng ca đúng thẩm quyền xác minh và cấp quyết định ngoại lệ X-404 mới, có người chứng kiến, yêu cầu kiểm đếm toàn bộ; mọi điều kiện quyết định đã thỏa. K1 được ghi nhận mở thực tế theo X-404. Máy chủ nhận 31 bản tin quét: mỗi mã K01 đến K30 một sự kiện hợp lệ và thêm một bản gửi lại đúng mã sự kiện của K07. Không có kiện ngoài bảng kê, dữ kiện về giao cuối hay tiền COD.

**Yêu cầu đầu ra:** viết tối thiểu năm tiêu chí Given–When–Then bao phủ hiệu chỉnh V2, quyền cũ, mở theo ngoại lệ, chống lặp và kết quả nhận; tính số kiện thực nhận duy nhất và liệt kê mã chưa nhận; nêu các ngoại lệ và trạng thái phải còn truy vết sau khi kết thúc dỡ.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** V1 và V2 đạt; K3 đạt kiểm tra vì đầy đủ quan sát và bằng chứng, không còn chặn khác. Trình tự là cấp quyền mở chuẩn đúng K3 rồi ghi nhận mở thực tế theo quyền còn hiệu lực. Trước khi mở chưa thể ghi “đã mở”; trước quét nhận chưa xác định thực nhận 12 kiện. Không tạo POD, lần giao thành công hay tiền COD vì đây là tiếp nhận chuyến tại kho, chưa có bằng chứng tương ứng.

**Bài 2.**

| Phạm vi | Kết quả | Quyền mở và giới hạn |
|---|---|---|
| K1 | Sai mã S00209 so với S00201, giữ chờ xử lý | Không cấp mở chuẩn, chưa có quyền mở ngoại lệ |
| K2 | Đạt theo dữ kiện | Có thể cấp quyền chuẩn riêng K2 nếu điều kiện độc lập vẫn đúng lúc thực hiện; không giải phóng K1 |

Ba lần gửi E-202-2 chỉ cho một quan sát có hiệu lực vì là cùng một sự kiện. Kiểm tra lại có chủ đích tạo ID mới, lưu lý do và liên kết E-202-2; không loại bỏ như bản gửi trùng. Chuyến không được đánh dấu nhận đủ chỉ vì một khoang đã đủ điều kiện mở, vì chưa có quét nhận và K1 còn bị giữ.

**Bài 3.** Theo nghiệp vụ được báo cáo: quan sát 09:01 → lệnh giữ 09:02 → mở 09:03. Theo máy chủ: H-303 lúc 09:02 → O-303 lúc 09:09 → C-303 lúc 09:10. Thứ tự đến của O-303 trước C-303 cần đối soát phụ thuộc, nhưng ngay cả khi C-303 đến đủ thì vẫn không có quyền mở hợp lệ và chính sách đã cấm mở ngoại tuyến.

Ba kiểm soát tối thiểu: (1) không tạo quyền mở hồi tố từ một quan sát đạt; (2) giữ lệnh giữ có hiệu lực, không để C-303 ghi đè; (3) kiểm chứng quyền, mốc thời gian và bằng chứng, phân biệt bản tin chậm với hành động sai quy trình. Lưu O-303 như báo cáo hành động thực tế cần xác minh và ngoại lệ mở chưa được phép, không xóa sự việc chỉ vì nó không hợp lệ. Giữ nguyên C-303 với cả thời điểm quan sát và đồng bộ; kết quả quan sát có thể đạt trong khi quyền mở vẫn bị chặn. Chuyển người có thẩm quyền xử lý theo quy trình an toàn, đối soát bàn giao và kiểm đếm, không tự suy ra đã nhận đủ hàng.

**Bài 4.** Một bộ tiêu chí đủ bao phủ là:

1. **Given** V2 đã ghi đạt; **When** hiệu chỉnh thành S00410; **Then** lưu trước/sau, lý do, người sửa và xác định sai mã với kỳ vọng S00401, không sửa mã kỳ vọng.
2. **Given** P-404 đã cấp nhưng chưa dùng; **When** sai lệch mới được ghi nhận; **Then** P-404 không còn tự động được dùng, quyền mở phải được đánh giá lại và K1 bị chặn chờ quyết định phù hợp.
3. **Given** X-404 đúng thẩm quyền và mọi điều kiện đã thỏa; **When** ghi mở K1 thực tế theo X-404; **Then** lưu người mở, thời điểm, người chứng kiến và liên kết X-404, giữ kết quả V2 sai mã.
4. **Given** sự kiện K07 đã có hiệu lực; **When** nhận lại cùng mã sự kiện; **Then** không thêm kiện hoặc tác vụ mới, vẫn tra được lần gửi lại.
5. **Given** 32 mã dự kiến và tập nhận K01 đến K30; **When** đối soát kết thúc dỡ; **Then** ghi 30 kiện duy nhất, chưa nhận K31 và K32, mở ngoại lệ nhận thiếu và không đánh dấu nhận đủ.
6. **Given** không có dữ kiện giao cuối và COD; **When** hoàn tất các bước nhận tại kho; **Then** không tạo POD, lần giao thành công hoặc tiền thu/nộp COD.

Kết quả là 31 bản tin nhưng 30 kiện thực nhận; 32 − 30 = 2 mã chưa nhận. Hồ sơ còn truy được hiệu chỉnh V2, ngoại lệ sai seal, quyết định X-404, lịch sử đánh giá lại P-404 và ngoại lệ thiếu K31/K32. Nếu quy trình cho phép kết thúc tác vụ dỡ thì vẫn không tự đóng các ngoại lệ hoặc gắn trạng thái nhận đủ: kết thúc thao tác và hoàn tất đối soát là hai kết quả khác nhau.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “mã khớp” và “tình trạng đạt” phải là hai điều kiện riêng?
2. Kiểm tra niêm phong đạt xác nhận được gì, và không xác nhận được gì về một vận đơn nhiều kiện?
3. Khi điểm B mở hợp lệ rồi gắn seal mới cho chặng B–C, điểm C đối chiếu với hồ sơ nào? Vì sao vẫn cần lịch sử seal cũ?
4. “Không áp dụng niêm phong” khác “thiếu một niêm phong bắt buộc” như thế nào?
5. Vì sao phải lưu thời điểm quan sát lẫn thời điểm máy chủ nhận khi mất kết nối?
6. Nếu người giao từ chối ký ghi nhận sai lệch, có được xóa ngoại lệ để chuyến tiếp tục hoặc ký thay không? Cần giữ thông tin gì?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Mã dùng để đối chiếu định danh niêm phong kỳ vọng; tình trạng phản ánh quan sát vật lý theo danh mục. Mã khớp nhưng tình trạng bất thường vẫn phải xử lý ngoại lệ, còn nhìn bình thường nhưng sai mã vẫn thiếu căn cứ cho mở chuẩn.
2. Kết quả đạt cho biết phạm vi niêm phong đáp ứng bộ điều kiện kiểm tra trước mở theo quy trình, có thể làm căn cứ cấp quyền mở nếu không có chặn khác. Nó không xác nhận từng kiện của vận đơn đã đến, không xác nhận đủ nội dung hay chất lượng, và không thay POD hoặc kết quả thu COD.
3. C đối chiếu seal có hiệu lực theo hồ sơ chặng B–C đã được xác nhận, không dùng máy móc mã chặng A–B. Lịch sử cũ cho biết lần mở và bàn giao hợp lệ ở B, nhờ đó phân biệt thay đổi đã được phép với mã mới không có căn cứ.
4. Không áp dụng phải có loại chuyến hoặc điều kiện miễn được phê duyệt cùng kiểm soát thay thế. Thiếu seal bắt buộc là sai lệch tại vị trí cần có, phải bị chặn hoặc xử lý theo ngoại lệ; đổi nhãn thành không áp dụng sẽ che giấu sự cố.
5. Hai mốc giúp phân biệt thời điểm hành động thực tế với độ trễ mạng, đối chiếu hiệu lực quyền và lệnh giữ. Nếu chỉ giữ thời điểm nhận, hệ thống có thể đảo lịch sử bàn giao; nếu chỉ giữ thời điểm thiết bị, không thấy độ trễ và xung đột cần xác minh.
6. Không ký thay hoặc xóa ngoại lệ vì sự từ chối. Lưu việc từ chối, ý kiến các bên và bằng chứng hiện có; áp dụng cơ chế chứng kiến thay thế đã được phê duyệt. Chữ ký hoặc sự thiếu chữ ký không tự chứng minh trách nhiệm tài chính, nên quyết định tiếp theo vẫn cần đúng thẩm quyền và căn cứ.

</details>

## Checklist nghiệm thu

- [ ] Mỗi lượt kiểm tra định danh đúng chuyến, chặng, phương tiện và khoang; thử một biển số có nhiều chặng để phát hiện chọn nhầm.
- [ ] Mọi vị trí bắt buộc có kết quả riêng; thiếu một vị trí thì không thể kết luận cả phạm vi đạt.
- [ ] Kỳ vọng và quan sát được lưu tách biệt, bảo toàn số 0 đầu mã và phiên bản nguồn dùng tại lúc quyết định.
- [ ] Mã khớp nhưng tình trạng bất thường hoặc thiếu bằng chứng vẫn bị chặn; không có nút tiếp tục vượt quyền.
- [ ] Quyền mở chuẩn/ngoại lệ có người quyết định, đúng phạm vi và điều kiện hiệu lực; lệnh giữ mới chặn quyền chưa dùng.
- [ ] Sự kiện mở thực tế không tự sinh khi phê duyệt; lưu được tác nhân, thời điểm và căn cứ cho phép riêng.
- [ ] Gửi lại cùng mã sự kiện không nhân đôi kết quả; kiểm tra lại có chủ đích vẫn lưu được quan sát mới liên kết lượt cũ.
- [ ] Bản tin sai thứ tự hoặc mất mạng không tạo quyền hồi tố; lưu đủ thời điểm, trạng thái chờ đồng bộ và cơ chế giải quyết xung đột.
- [ ] Dỡ riêng khoang chỉ được giải phóng phạm vi độc lập đã được phép; khoang còn giữ không bị đổi trạng thái theo.
- [ ] Sau dỡ, số nhận dựa trên mã kiện duy nhất và truy ra danh sách chênh lệch; seal đạt không sinh nhận đủ, POD hoặc COD.
- [ ] Hiệu chỉnh giữ trước/sau, lý do và người sửa; ngoại lệ và quyền mở bị ảnh hưởng được đánh giá lại thay vì xóa lịch sử.
- [ ] Từ chối ký có ghi nhận và luồng chứng kiến thay thế; bằng chứng được phân quyền xem, có thời hạn lưu theo chính sách đơn vị.

## Tài liệu tham khảo

- [IMO/ILO/UNECE — Code of Practice for Packing of Cargo Transport Units (CTU Code)](https://unece.org/) — Tìm CTU Code trên cổng chính thức để tra cứu trách nhiệm trong chuỗi vận tải và nội dung tiếp nhận, kiểm tra đơn vị vận tải trước khi dỡ; áp dụng phần phù hợp loại đơn vị chứa hàng của doanh nghiệp.
- [World Customs Organization — SAFE Framework of Standards](https://www.wcoomd.org/) — Tra cứu khuôn khổ an ninh chuỗi cung ứng và nội dung kiểm soát niêm phong, hồ sơ bàn giao; tìm SAFE Framework trên cổng chính thức, không coi ví dụ trạng thái trong bài là yêu cầu bắt buộc của WCO.
- [GS1 — EPCIS and Core Business Vocabulary](https://www.gs1.org/standards/epcis) — Tra cứu mô hình sự kiện truy xuất và ngữ cảnh nghiệp vụ để thiết kế nhật ký quan sát, thời gian và liên kết đối tượng; chuẩn sự kiện không tự quyết định ai có quyền cho mở khoang.
