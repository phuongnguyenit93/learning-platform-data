# Giờ chốt nhận yêu cầu và thời gian chuẩn bị hàng của người gửi

> Giờ chốt nhận yêu cầu quyết định một yêu cầu được xét cho đợt lấy nào; giờ hàng sẵn sàng quyết định người lấy có thể thực sự nhận những kiện nào. Phải nối cả hai với khả năng tiếp cận, năng lực tuyến và bằng chứng bàn giao, không coi một yêu cầu gửi trước giờ chốt là cam kết rằng mọi kiện đã sẵn sàng hoặc đã được hãng nhận giữ.

Một cửa hàng gửi yêu cầu lúc 10:50, được xếp vào chuyến chiều, nhưng đến khi nhân viên tới thì mới đóng xong hai trong ba kiện. Nếu hệ thống chỉ có trường “giờ lấy” và nút “đã xử lý”, ba câu hỏi sẽ bị trộn: yêu cầu có kịp hạn đăng ký không, chuyến đã được xác nhận cho phạm vi nào, và hãng đã thực nhận bao nhiêu kiện. Sai ở bước này có thể lan sang tổng kiện đầu vào, số lượt lấy, thời điểm bắt đầu dịch vụ và nghĩa vụ COD.

Bài học phân tích các mốc trước khi lấy hàng và cách dùng chúng trong yêu cầu nghiệp vụ. Mọi mã, giờ chốt, thời gian xử lý, lịch làm việc và số tiền trong ví dụ là **cấu hình giả định của một dịch vụ học tập**, không phải chính sách chung của hãng vận chuyển. Các nguồn chính thức ở cuối bài dùng để đối chiếu cách biểu đạt cửa sổ lấy và thời điểm sự kiện, không cung cấp các ngưỡng giả định đó.

## Mục tiêu học tập

- Phân biệt giờ chốt nhận yêu cầu, giờ sẵn sàng, khoảng tiếp cận và cửa sổ lấy đã được xác nhận.
- Xác định mốc hợp lệ cùng ranh giới, múi giờ và phiên bản để kiểm chứng yêu cầu được xét cho đợt nào.
- Tính thời điểm bắt đầu và hoàn tất bàn giao của một phương án, kể cả thời gian chờ và giới hạn tiếp cận.
- Thiết kế kết quả nhận tách và lịch tiếp theo theo đúng tập kiện, không đóng sớm nghĩa vụ của yêu cầu gốc.
- Kiểm chứng lịch sử khi chỉ dẫn hoặc biên bản đồng bộ trùng, muộn và ngoại tuyến; phân biệt COD chưa thu với chênh lệch thiếu nộp.

## 1. Tách các mốc trước khi lập lịch lấy

Một lịch lấy dùng được cần thể hiện ít nhất bốn loại mốc, dù giao diện có thể gộp cách nhập cho thuận tiện.

| Mốc | Câu hỏi nghiệp vụ | Không được suy ra chỉ từ mốc này |
| --- | --- | --- |
| Giờ chốt nhận yêu cầu | Muộn nhất khi nào một yêu cầu đủ điều kiện được xét vào đợt/ngày dịch vụ này? | Đã có chỗ trên chuyến, hàng đã đóng xong |
| Thời điểm hàng dự kiến sẵn sàng | Khi nào người gửi dự kiến hoàn tất các điều kiện cần để xuất trình hàng? | Hãng đã kiểm hoặc nhận giữ hàng |
| Khoảng có thể tiếp cận | Từ lúc nào đến lúc nào xe/người lấy được vào đúng điểm, gặp đúng người và làm bàn giao? | Cả khoảng đó đều có hàng sẵn sàng hoặc có xe trống |
| Cửa sổ lấy được xác nhận | Khoảng thời gian hai bên đã chấp thuận cho một nhiệm vụ và phạm vi cụ thể | Đã lấy thành công, đã khởi hành chặng sau |

Cần phân biệt thêm **giờ nhân viên thực tế đến**, **giờ bắt đầu kiểm nhận**, **giờ chấp nhận từng kiện** và **giờ rời điểm**. Những mốc thực tế này dùng để giải thích kết quả, thời gian chờ và trách nhiệm nhận giữ. Chúng không được lấy mặc định bằng giờ đã hẹn.

Ví dụ, cửa hàng cho tiếp cận 13:00–16:00 nhưng báo hàng chỉ sẵn sàng từ 15:30. Khoảng có thể làm việc không phải toàn bộ ba giờ; với quy trình cần 20 phút kiểm và bàn giao thì phương án kết thúc sau 16:00 không còn phù hợp, trừ khi có chấp thuận thay đổi. Ngược lại, hàng đóng xong lúc 12:00 nhưng cổng kho chỉ mở 14:00 thì nhân viên không thể nhận lúc 12:30 chỉ vì thấy “sẵn sàng”.

### Phân biệt đúng đối tượng

- **Đơn hàng** mô tả nhu cầu thương mại hoặc phần yêu cầu cần thực hiện; có thể xuất từ nhiều điểm.
- **Kiện hàng** là đơn vị vật lý cụ thể phải xuất trình, kiểm nhận và bàn giao. Mức sẵn sàng có thể khác nhau giữa các kiện của cùng đơn.
- **Vận đơn** xác định phạm vi dịch vụ vận chuyển và liên kết các kiện theo mô hình đã chốt. Tạo vận đơn hoặc in nhãn chưa chuyển nhận giữ.
- **Nhiệm vụ/lượt lấy** là công việc đến nhận tại một điểm với phạm vi, người thực hiện và cửa sổ riêng. Không phải **lần giao** cho người nhận cuối; không tăng số lần giao chỉ vì phải tới cửa hàng lấy lại.

Khi chỉ một phần hàng sẵn sàng, cần trả lời chính sách có cho nhận tách không, phần còn lại được giữ trong yêu cầu cũ hay lập nhiệm vụ tiếp theo, ai được duyệt và nghĩa vụ vận chuyển có thay đổi hay không. Không mặc định “một đơn = một lượt lấy = một lần giao”.

## 2. Định nghĩa giờ chốt thành quy tắc có thể kiểm chứng

Câu “đặt trước 11 giờ được lấy chiều” chưa đủ để triển khai. Một quy tắc đầy đủ phải nêu phạm vi áp dụng, sự kiện được dùng để xét hạn, cách xử lý thiếu dữ liệu, ranh giới bằng đúng giờ chốt, lịch và kết quả sau khi xét.

### Sự kiện nào quyết định kịp giờ?

Phải thống nhất mốc dùng để so với giờ chốt. Ví dụ trong bài: **thời điểm cổng tiếp nhận của hãng nhận đủ yêu cầu hợp lệ**, không phải giờ khách bấm nút trên máy và cũng không phải lúc nhân viên sau đó mở danh sách. Đây là lựa chọn của dịch vụ giả định, không phải lựa chọn duy nhất cho mọi doanh nghiệp.

Nếu dữ liệu 10:58 thiếu điểm lấy, đến 11:04 mới bổ sung đủ, yêu cầu có được tính theo 10:58 không? Có ba chính sách có thể thiết kế, nhưng phải chọn rõ: giữ chỗ có thời hạn cho phần thiếu được phép, chỉ tính khi đủ dữ liệu, hoặc chuyển xét ngoại lệ. Không tự backdate mốc hợp lệ để làm đẹp tỷ lệ tiếp nhận đúng hạn. Nếu doanh nghiệp chấp nhận kênh đại lý ngoại tuyến, cần quy tắc ủy quyền, nguồn thời gian và bằng chứng riêng; không lấy đồng hồ thiết bị tự khai làm bằng chứng duy nhất.

### Bộ điều kiện của một cấu hình giờ chốt

| Thành phần cấu hình | Nội dung phải chốt | Ví dụ giả định |
| --- | --- | --- |
| Phạm vi | Khách, điểm lấy, vùng, sản phẩm, loại hàng, kênh hoặc hợp đồng | Dịch vụ S-CHIEU, vùng Z1, hàng thông thường |
| Lịch hiệu lực | Ngày áp dụng, ngày nghỉ, đợt phục vụ; ngoại lệ tạm thời | D0 và ngày dịch vụ tiếp theo theo lịch CAL-1 |
| Múi giờ | Múi giờ của điểm xét và cách lưu ngày đầy đủ | UTC+07:00 tại điểm lấy |
| Mốc xét | Sự kiện và trường thời gian có căn cứ | Cổng hãng nhận đủ yêu cầu hợp lệ |
| Ranh giới | Có nhận đúng giờ chốt không; độ chính xác thời gian | Không muộn hơn 11:00:00, tính đến giây |
| Kết quả | Được xét, chờ xếp, xác nhận hoặc từ chối | Kịp hạn chỉ vào danh sách được xét |
| Ngoại lệ | Ai được chấp thuận, dựa năng lực nào, lưu lý do gì | Điều phối trưởng duyệt thêm sau kiểm tải tuyến |
| Phiên bản | Bộ quy tắc nào đã được dùng cho quyết định | CT-Z1-v4, không ghi đè bản đã áp dụng |

Theo cấu hình ví dụ, 11:00:00 được xét D0; 11:00:01 không tự được xét D0. Nếu giao diện chỉ hiển thị phút, phải tránh cho người dùng thấy hai yêu cầu đều là 11:00 rồi nhận hai kết quả không giải thích được. Giao diện cần cách xem chi tiết thời gian và căn cứ; không sửa giây để khớp nhãn phút.

### Những mốc khác cũng được gọi là “giờ chốt”

Một mạng có thể đồng thời có giờ chốt nhận yêu cầu, chốt điều chỉnh lịch, chốt bàn giao vào kho và chốt xuất chuyến trục. Mỗi mốc thuộc một công đoạn khác nhau. Kịp giờ nhận yêu cầu không bảo đảm kịp giờ xuất chuyến nếu người gửi chuẩn bị muộn hoặc tuyến lấy đã hết khả năng.

Người phân tích cần nối các mốc bằng điều kiện vận hành: dự kiến hoàn tất bàn giao tại người gửi, thời gian di chuyển, thời gian vào kho và xử lý trước chặng sau. Không cộng đơn giản “lấy lúc 15:00” với một thời gian di chuyển trung bình rồi ghi thành cam kết chuyến trục. Đó mới là phương án cần kiểm nguồn lực và điều kiện thực tế.

## 3. Hàng sẵn sàng phải gắn với phần hàng và điều kiện xuất trình

“Hàng sẵn sàng 13 giờ” là một tuyên bố của người gửi có phạm vi, không phải một sự kiện nhận giữ của hãng. Để dùng trong điều phối, cần hiểu người gửi đang nói kiện nào, tại điểm nào và đã xong công việc gì.

Một định nghĩa phù hợp dịch vụ thông thường có thể bao gồm: hàng đúng phần yêu cầu; đóng gói và nhãn theo điều kiện đã chấp thuận; hồ sơ cần cho bước nhận được xuất trình; người có thẩm quyền bàn giao có mặt; vị trí tập kết được tiếp cận; lượng và kích thước dự kiến đã đủ để lập phương án. Đây là bộ điều kiện cho ví dụ, không yêu cầu kiểm nội dung hoặc giấy tờ ngoài phạm vi dịch vụ.

Cần tách ba mức bằng chứng:

1. **Dự báo sẵn sàng:** người gửi dự kiến hoàn tất lúc nào; dùng để đề xuất phương án, có thể còn thay đổi.
2. **Xác nhận sẵn sàng của người gửi:** người gửi tuyên bố phần hàng đã đáp ứng điều kiện; cần biết ai xác nhận, khi nào, cho phiên bản nào.
3. **Kết quả kiểm nhận tại lấy hàng:** nhân viên và bên bàn giao xác nhận từng kiện, tình trạng và chênh lệch theo mức kiểm được phép. Chỉ mốc này cùng quy tắc bàn giao mới xác định nhận giữ thực tế.

Một ảnh ba thùng tại cửa kho không tự chứng minh đủ nội dung hoặc đủ hồ sơ. Ngược lại, không được đòi người gửi làm bằng chứng không cần thiết chỉ để có nhãn “sẵn sàng”. Thiết kế cần nêu mục đích của từng dữ kiện và quyền truy cập; không thu thập giấy tờ cá nhân ngoài nhu cầu thực tế.

### Sẵn sàng từng phần

Với yêu cầu gồm K-A, K-B và K-C, có thể quản lý A/B đã xác nhận sẵn sàng còn C chưa xong. Trạng thái tổng nên thể hiện “hai trong ba kiện sẵn sàng” cùng phần chờ, không sao chép trạng thái của kiện đầu tiên lên tất cả.

Nếu chưa có mã kiện cuối cùng ở thời điểm đăng ký, vẫn phải chỉ ra phần dự kiến bằng dòng hàng hoặc nhóm đóng gói có định danh ổn định. Khi hình thành kiện thật, ánh xạ phần dự kiến sang mã kiện, giữ lịch sử thay đổi. Không tạo thêm nghĩa vụ hàng vì số dòng kế hoạch thay đổi sau khi đóng lại.

Phân bổ COD cũng phải theo phần hàng đã chốt. Việc chỉ lấy hai trong ba kiện không có nghĩa được thu toàn bộ COD ở lần giao đầu, hoặc chia đều theo số kiện. Yêu cầu thu theo phần nào, giao tách có được phép và kiện còn lại xử lý ra sao đều cần chính sách rõ ràng.

## 4. Kiểm tính khả thi của cửa sổ lấy, không chỉ so hai giờ

Một thời điểm dự kiến đến chỉ khả thi khi phần hàng đã sẵn sàng, điểm lấy còn cho tiếp cận, nhân viên có thể thực hiện đủ thao tác và không vượt ràng buộc tuyến. Chọn một giờ nằm giữa hai ô nhập chưa chứng minh điều đó.

Với một phương án cụ thể trong bài, đặt:

- `R`: thời điểm phần hàng sẵn sàng theo căn cứ được dùng.
- `O`: thời điểm bắt đầu cho tiếp cận điểm lấy.
- `[P1, P2]`: cửa sổ đến được xác nhận cho nhiệm vụ.
- `C`: thời điểm muộn nhất phải hoàn tất bàn giao tại điểm.
- `H`: thời gian kiểm nhận/xếp hàng dự kiến phù hợp lượng và loại kiện.
- `A`: thời điểm nhân viên đến trong phương án tuyến.

Điều kiện cơ bản của phương án này là `P1 ≤ A ≤ P2`, có thể bắt đầu không trước `max(R, O, A)` và dự kiến hoàn tất không muộn hơn `C`. Vì vậy cần kiểm `max(R, O, A) + H ≤ C`, rồi kiểm tiếp khả năng đáp ứng các điểm và chặng sau. Các khoảng chờ/di chuyển không có bảo đảm phải thể hiện như dự kiến, không biến công thức thành lời hứa chính xác.

Nếu `A < R`, đó là phương án đến sớm và có chờ. Có cho chờ không, chờ tối đa bao lâu và ai phê duyệt cần được chốt; nhân viên không mặc định phải bỏ các điểm sau để đợi. Nếu `R > P2`, hàng chỉ sẵn sàng sau cuối cửa sổ đến: phải xét liệu phương án đến trong cửa sổ có được phép chờ và còn đủ thời gian bàn giao hay không. Nếu vượt giới hạn chờ, tiếp cận hoặc ràng buộc tuyến thì cần thay phương án có chấp thuận; không suy cứ đến cuối cửa sổ là lấy được.

Ví dụ khác: hàng sẵn sàng 15:10, điểm phải kết thúc lúc 15:30, kiểm và xếp cần 25 phút. Dù nhân viên đến đúng 15:10, phương án hoàn tất 15:35 không đạt. Phương án có thể là điều chỉnh có chấp thuận, chia phần nếu được phép, đổi phương tiện/quy trình phù hợp hoặc chuyển đợt; không sửa `H` thành 15 phút khi chưa có căn cứ.

```mermaid
flowchart TD
    A["Nhận yêu cầu và mốc hợp lệ"] --> B["Xét giờ chốt cùng lịch áp dụng"]
    B --> C["Xác định phần hàng và thời điểm sẵn sàng"]
    C --> D["Đối chiếu tiếp cận, thời lượng và năng lực tuyến"]
    D --> E{"Phương án khả thi?"}
    E -->|Không| F["Đề xuất đợt khác hoặc ngoại lệ có thẩm quyền"]
    F --> G["Ghi chấp thuận và phiên bản phạm vi"]
    E -->|Có| G
    G --> H["Xác nhận nhiệm vụ và cửa sổ lấy"]
    H --> I["Theo dõi thay đổi trước khi tới điểm"]
    I --> J["Kiểm nhận và bàn giao từng kiện"]
    J --> K["Ghi phần thực nhận, phần chưa lấy và người xử lý"]
    K --> L["Theo dõi chặng sau, POD và COD riêng"]
```

Sơ đồ không bắt buộc mọi yêu cầu muộn đều được duyệt ngoại lệ. Nhánh ngoại lệ chỉ đưa ra phương án để người có thẩm quyền xem xét; chưa có chấp thuận thì giữ kết quả chờ/không đáp ứng và thông tin cho người gửi theo quy trình.

## 5. Quản lý thay đổi sau giờ chốt và sau khi điều phối

Sau giờ chốt không có nghĩa mọi thông tin đều bị khóa, nhưng thay đổi có thể không còn được đáp ứng trong phương án cũ. Cần phân loại tác động trước khi quyết định chấp nhận.

| Thay đổi | Điều cần kiểm | Kết quả không được tự động thực hiện |
| --- | --- | --- |
| Hàng sẵn sàng muộn hơn | Cửa sổ còn phù hợp, mức chờ, các điểm sau, giờ kho nhận | Đẩy giờ đến mà không có xác nhận tuyến |
| Tăng kiện hoặc kích thước | Tải và không gian xe, thời lượng, hồ sơ, COD/phạm vi | Nhận thêm hàng bằng số lượng cũ trên nhiệm vụ |
| Giảm một phần chưa sẵn sàng | Chính sách nhận tách, định danh phần chờ, kế hoạch tiếp | Đóng yêu cầu là lấy đủ khi thực nhận thiếu |
| Đổi địa điểm lấy | Vùng, tiếp cận, người bàn giao, tuyến và chỉ dẫn đã gửi | Sửa địa chỉ trên đầu đơn rồi cho rằng nhân viên đã biết |
| Đổi người bàn giao/hướng dẫn cổng | Quyền xác nhận, khả năng liên hệ, thời điểm hiệu lực | Coi bất kỳ người nghe điện thoại đều được bàn giao |
| Hủy sau khi nhân viên nhận hàng ngoại tuyến | Sự việc thực tế và căn cứ chấp nhận, vị trí giữ, lệnh dừng | Hủy trước nhận và xóa kiện đang được hãng giữ |

Mỗi sửa đổi cần có mốc đề nghị, người đề nghị, phạm vi, bản cũ/bản mới, mốc chấp thuận và bằng chứng đơn vị thực hiện nhận chỉ dẫn. “Máy chủ lưu rồi” không đồng nghĩa “nhân viên ngoài hiện trường đã áp dụng”. Khi mất kết nối, phải có cách nhận biết nhiệm vụ dùng bản nào và người xử lý xung đột; không chạy hai nhiệm vụ lấy cùng kiện mà thiếu kiểm soát.

Khi thay đổi chưa được duyệt, hệ thống cần giữ rõ “đề nghị mới đang chờ” và “phương án hiện hành”. Không để giao diện hiển thị giờ mới như lịch xác nhận trong khi nhân viên vẫn được giao cửa sổ cũ. Nếu điều kiện thực tế đã làm lịch cũ không thể thực hiện, cần ghi nguy cơ và đầu mối xử lý, không im lặng giữ lời hẹn không khả thi.

### Không gộp các nguyên nhân không lấy được

Hàng chưa đóng xong, cổng không cho vào, nhân viên đến ngoài cửa sổ, xe không đủ tải và chưa có người ký là các nguyên nhân khác nhau. Một mã “người gửi chưa sẵn sàng” chung có thể đẩy sai trách nhiệm và che mất lỗi điều phối. Cần ghi quan sát, phạm vi và căn cứ trước khi phân loại; nếu lời hai bên chưa khớp, mở xác minh thay vì kết luận lỗi chỉ từ một bên báo.

Đến sớm khi chưa mở cửa không tự là lỗi người gửi. Đến đúng cửa sổ nhưng không có hàng cũng chưa đủ kết luận nếu nhân viên đang dùng địa điểm hoặc phiên bản yêu cầu cũ. Quy tắc phân loại phải xét cả phương án hiệu lực lẫn sự việc được xác minh.

## 6. Ví dụ hoàn chỉnh: hai kiện kịp chuyến, một kiện chuẩn bị muộn

### 6.1. Dữ kiện và chính sách đã chốt

Người gửi CH-62 tạo yêu cầu YCL-62 cho đơn DH-62 tại kho W-S. Phạm vi gồm ba kiện dự kiến A, B và C; sau đóng gói dùng mã K-62A, K-62B, K-62C. Vận đơn VD-62 liên kết cả ba theo cấu hình cho phép nhận và giao tách, mỗi lần nhận phải xác nhận đúng tập kiện.

| Kiện | Phần hàng giả định | COD phân bổ được người gửi duyệt |
| --- | --- | ---: |
| K-62A | Hàng A | 300.000 VND |
| K-62B | Hàng B | 450.000 VND |
| K-62C | Hàng C | 250.000 VND |
| Tổng | Ba phần hàng độc lập để giao tách | 1.000.000 VND |

Phí vận chuyển thanh toán riêng, không trộn trong COD. Chỉ thu COD của phần được người nhận chấp nhận; tiền thực thu, tiền nộp quỹ và tiền chuyển người gửi được theo dõi riêng.

Cấu hình CT-Z1-v4 áp dụng tại W-S, UTC+07:00: cổng hãng phải nhận đủ yêu cầu hợp lệ không muộn hơn 11:00:00 để xét đợt chiều D0. Việc kịp hạn không tự giữ chỗ. Sau kiểm năng lực, nhiệm vụ N-LAY-01 được xác nhận cửa sổ đến 13:00–15:00; điểm phải hoàn tất bàn giao trước hoặc đúng 15:30. Thời lượng dự kiến cho hai kiện là 15 phút. Nhân viên không tự chờ quá 10 phút, mọi thay đổi vượt phương án phải được điều phối duyệt. Ngày dịch vụ tiếp theo là D1 theo lịch đã chốt; không suy D1 luôn là ngày lịch kế tiếp ở mọi tình huống.

### 6.2. Nhật ký và quyết định theo đúng mốc

| Mốc sự việc | Dữ kiện/bằng chứng | Quyết định và điều chưa được kết luận |
| --- | --- | --- |
| D0 10:50 | Cổng tiếp nhận nhận đủ YCL-62-v1; người gửi dự kiến ba kiện sẵn sàng lúc 13:00 | Kịp giờ chốt để xét D0, chưa nhận giữ |
| D0 11:10 | Điều phối kiểm phương tiện, vùng và tiếp cận; xác nhận N-LAY-01 13:00–15:00 cho ba kiện | Có lịch được chấp thuận, chưa có kết quả lấy |
| D0 12:30 | CH-62 báo C chưa hoàn tất hồ sơ của bước nhận, dự kiến 14:40; A/B vẫn chuẩn bị theo lịch | Mở đề nghị v2 cho riêng C; không sửa ngược mốc hợp lệ 10:50 |
| D0 12:45 | Điều phối và người gửi chấp thuận lấy A/B trước; C chuyển xét nhiệm vụ D1, chưa xác nhận giờ D1 | N-LAY-01-v2 có phạm vi A/B; phần C còn mở, không hứa tự quay lại D0 |
| D0 12:50 | Người gửi xác nhận A/B đã sẵn sàng, đủ điều kiện xuất trình theo dịch vụ | Có căn cứ sẵn sàng từ người gửi; nhân viên còn phải kiểm nhận |
| D0 13:20 | Nhân viên đến đúng cổng, xuất trình N-LAY-01-v2; thiết bị tạm mất mạng | Bắt đầu kiểm nhận A/B; đến điểm không tự là đã nhận |
| D0 13:35 | Hai bên chấp nhận A/B theo biên bản BG-62-01, đúng phạm vi; nhân viên rời điểm | Hãng nhận giữ A/B lúc 13:35, không nhận C; 15 phút xử lý phù hợp phương án |
| D0 14:40 | CH-62 báo C sẵn sàng và đề nghị lấy ngay trong ngày | Đề nghị mới cần xét năng lực; không khôi phục C vào nhiệm vụ đã kết thúc |
| D0 14:50 | Điều phối xác nhận không có phương án D0 phù hợp, hai bên chấp nhận D1; sau kiểm năng lực chốt N-LAY-02 09:00–10:00 D1 | Ghi cửa sổ mới và giữ lý do; không ghi C đã lấy |
| D0 15:05 | Máy chủ nhận biên bản A/B; thiết bị gửi lại cùng sự kiện E-BG-01 lần nữa lúc 15:06 | Chỉ một kết quả nhận A/B; lưu dấu gửi lại, không tạo lượt lấy mới |
| D0 15:07 | Bản cập nhật cũ “chuẩn bị tới điểm, phạm vi ba kiện v1” đến muộn | Giữ lịch sử nguồn; không kéo A/B về chờ lấy hoặc thêm C vào thực nhận |
| D1 09:15–09:30 | Nhân viên N-LAY-02 kiểm và chấp nhận C theo BG-62-02 | Hãng bắt đầu nhận giữ C lúc 09:30 D1, tách khỏi mốc của A/B |

Tại D0 14:45, người điều hành không được ghi “đã lấy đủ ba” chỉ vì cửa sổ ban đầu chưa kết thúc và CH-62 vừa báo C sẵn sàng. Người lấy A/B đã rời điểm, nhiệm vụ v2 không còn C và chưa có phương án lấy C trong ngày. Thông tin đúng là **hai kiện đã được chấp nhận ngoài hiện trường nhưng biên bản chưa tới máy chủ; C còn ở người gửi và đang đề nghị phương án tiếp**. Màn hình chỉ biết dữ liệu đã đồng bộ phải ghi rõ phần chưa có căn cứ trên hệ thống, không tự xác nhận thay kết quả.

### 6.3. Sản phẩm đầu ra của người phân tích

| Đối tượng tại sau 15:07 D0 | Kết quả được chấp nhận | Phần việc tiếp theo |
| --- | --- | --- |
| YCL-62 | Đã thực hiện một phần: A/B nhận, C có lịch D1 được xác nhận sau 14:50 | Theo dõi N-LAY-02 và hồ sơ C |
| N-LAY-01-v2 | Hoàn tất đúng tập A/B; đến 13:20, nhận 13:35 | Không cho “gửi lại” sinh nhiệm vụ nhận lần hai |
| K-62A, K-62B | Đã bàn giao nhận giữ theo BG-62-01 | Theo dõi kho/chặng và lần giao riêng |
| K-62C | Chưa được hãng nhận; người gửi xác nhận sẵn sàng 14:40 | Nhận theo N-LAY-02 nếu kiểm đạt, không giả mốc nhận D0 |
| VD-62 | Phạm vi dịch vụ ba kiện, kết quả tiếp nhận chưa đủ tại D0 | Hiển thị phân bố hai nhận/một chờ, không lấy A làm đại diện |

Bộ quy tắc nghiệm thu rút ra từ sản phẩm:

1. **Xét giờ chốt:** YCL-62-v1 hợp lệ 10:50 được xét D0; thay đổi sẵn sàng của C không xóa lịch sử quyết định đó. Yêu cầu mới sau chốt phải có kết quả xét riêng.
2. **Phạm vi lịch:** N-LAY-01-v2 chỉ nhận A/B; báo C sẵn sàng 14:40 không tự tái mở nhiệm vụ đã kết thúc hoặc cấp xe ngoài tuyến.
3. **Nhận giữ:** A/B có mốc 13:35 D0, C có mốc 09:30 D1. Một vận đơn không buộc ba kiện dùng cùng mốc bắt đầu nhận giữ.
4. **Đồng bộ:** E-BG-01 gửi lại không tăng tổng thực nhận từ hai lên bốn, không tạo thêm chứng từ có hiệu lực hay tác vụ vào kho trùng.
5. **Chỉ dẫn cũ:** Bản v1 đến muộn được nhận diện theo phiên bản/phạm vi; không làm mất kết quả v2 hoặc tạo kết luận thực nhận C.
6. **Lịch tiếp theo:** C chỉ được hiển thị 09:00–10:00 D1 sau khi có xác nhận 14:50; trước đó là đề nghị/chờ phương án.

Ba lựa chọn thiết kế quan trọng là **giữ mốc hợp lệ của yêu cầu riêng với mốc sửa**, **ghi sẵn sàng và nhận giữ ở cấp kiện**, và **kết thúc nhiệm vụ theo đúng tập đã chấp nhận**. Nhờ vậy có thể giải thích cả việc đăng ký đúng hạn, lấy một phần và chuẩn bị muộn mà không ép chúng thành một kết quả đúng/sai cho toàn đơn. Giữ phiên bản còn giúp xử lý bản tin v1 đến sau v2 mà không phụ thuộc thứ tự mạng.

### 6.4. Theo tiếp đến giao nhận và COD

Để kiểm chứng rằng quyết định lấy tách không làm sai nghĩa vụ tiền, xét các kết quả tiếp theo của cùng tình huống. K-62A giao tại LG-A-01 ở D1, có POD-A và thực thu 300.000. K-62B có LG-B-01 không thành công do người nhận vắng, chưa thu tiền; LG-B-02 ở D2 giao được, có POD-B và thu 450.000. K-62C sau khi được lấy D1 đến lần giao LG-C-01 ở D3 mới có POD-C và thu 250.000. Đây là ba khoản thu theo kiện, không phải ba lần lấy.

Với riêng bảng kê nộp của A/B, tiền thực thu hợp lệ là 750.000. Quỹ xác nhận nhận 740.000 nên mở chênh lệch thiếu nộp 10.000; chưa có căn cứ quy thành phí hoặc kết luận gian lận. C có khoản thu 250.000 và bảng kê riêng, không cộng vào số tiền quỹ đã nhận của A/B để che chênh lệch. Sau khi cả ba giao thành công, tổng thực thu khách là 1.000.000, nhưng kết quả đó không chứng minh đã nộp đủ hoặc đã chuyển hết cho chủ hàng.

Nếu POD-A được tải lại, chỉ giữ một kết quả giao và một khoản thu A. Nếu dữ liệu “chờ lấy A” cũ tới sau POD, hệ thống không lùi trạng thái hàng hoặc mở thu lại. C chưa được lấy ở D0 chỉ tạo **nghĩa vụ hàng còn mở**, không tạo khoản tiền khách đã trả mà thất thoát. Đó là lý do bộ dữ liệu cần giữ liên kết từ phần yêu cầu, kiện, nhiệm vụ lấy đến lần giao và khoản thu, nhưng không gộp chúng làm một đối tượng.

### 6.5. Nhánh biên độc lập: C sẵn sàng muộn nhưng vẫn xin lấy D0

Giả sử tại 12:30 người gửi xin giữ C trong nhiệm vụ D0 thay vì nhận tách; đây là nhánh thay thế, không cộng vào nhật ký chính. C dự kiến sẵn sàng 14:40, cần 20 phút kiểm và xếp, điểm kết thúc tiếp cận 15:30. Nếu có phương án đến 14:50 trong cửa sổ thì kết thúc dự kiến 15:10, mới đạt điều kiện thời gian tại điểm. Điều phối vẫn phải kiểm tải, chặng sau và việc dời các điểm khác trước khi chấp thuận.

Nếu phương án chỉ có thể đến 15:15, dù cổng còn mở thì đã ngoài cửa sổ đến 13:00–15:00, và kết thúc dự kiến 15:35 cũng quá giờ tiếp cận. Không được ghi “còn 15 phút trước đóng cửa nên nhận được”. Cần đề xuất thay đổi được hai bên chấp nhận hoặc chuyển đợt. Nếu cuối cùng không có phương án đạt, giữ C chưa nhận và chỉ định người chốt lịch mới; không sửa giờ sẵn sàng về 14:00 để cho phép xếp tuyến.

## 7. Dữ liệu thời gian và bằng chứng để xử lý ngoại lệ

Một hồ sơ thời gian tốt không cần thu mọi thứ, nhưng phải giải thích được vì sao đã xếp lịch và vì sao kết quả khác kế hoạch. Các dữ kiện tối thiểu nên bám vào câu hỏi nghiệp vụ:

| Nhóm | Dữ kiện nên giữ | Mục đích |
| --- | --- | --- |
| Yêu cầu | Mã và nguồn, thời điểm nhận đủ hợp lệ, phiên bản, phạm vi | Chứng minh kịp/không kịp giờ chốt và tránh yêu cầu trùng |
| Sẵn sàng | Phần hàng, dự kiến/xác nhận, điểm, người báo, thời điểm, phần thiếu | Không điều phối theo một giờ chung sai cho cả đơn |
| Tiếp cận | Cổng/khu vực đúng, khoảng vào và hoàn tất, người bàn giao, giới hạn thực hiện | Kiểm cửa sổ có thể làm việc, phân biệt đến sớm với không có hàng |
| Lịch | Nhiệm vụ, tập kiện, cửa sổ, người duyệt, thời điểm xác nhận, phiên bản chỉ dẫn | Biết phương án nào hiệu lực với người lấy |
| Thực hiện | Đến, bắt đầu kiểm, kết quả từng kiện, bên giao/nhận, rời điểm, chứng từ | Xác định mức thực nhận và nhận giữ thật |
| Ngoại lệ | Quan sát, nguyên nhân đang xét, người xử lý, hạn phản hồi, quyết định | Không bỏ phần chưa lấy vào trạng thái chung không có chủ thể |
| Đồng bộ | Mã sự kiện, nguồn/thiết bị/người, giờ sự việc và giờ nhận, liên hệ sửa sai | Chống gửi lại, sai thứ tự và giải thích báo cáo theo mốc chốt |

Đồng hồ thiết bị có thể sai; không phải cứ lưu hai thời điểm là đã xác định được thứ tự đúng. Khi bằng chứng xung đột, cần xem nguồn, trình tự nghiệp vụ và xác nhận phù hợp. Không tự lấy thời gian nhỏ nhất hoặc bản tin mới đến nhất để giải quyết mọi trường hợp. Thay đổi thời gian đã chấp nhận cần lưu căn cứ hiệu chỉnh và phạm vi báo cáo bị ảnh hưởng.

Khi đánh giá vận hành, nên tách **tỷ lệ yêu cầu kịp giờ chốt**, **tỷ lệ hàng được người gửi xác nhận sẵn sàng theo lịch**, **tỷ lệ nhân viên đến trong cửa sổ**, **tỷ lệ nhận đủ phạm vi đã chấp thuận** và **thời gian chờ có căn cứ**. Mỗi tỷ lệ phải có mẫu số/phạm vi và cách xử lý hủy/đổi lịch rõ ràng. Không chuyển hết phần C sang ngày khác rồi xóa khỏi báo cáo để tạo tỷ lệ lấy đủ 100% cho yêu cầu gốc.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả vận hành | Cách sửa cụ thể |
| --- | --- | --- |
| Dùng một trường “giờ lấy” cho chốt đăng ký, sẵn sàng và cửa sổ | Không biết ai cần chuẩn bị gì; hẹn không khả thi | Tách ý nghĩa và căn cứ, liên kết bằng nhiệm vụ/phạm vi |
| Gửi trước chốt thì tự ghi chắc chắn lấy cùng ngày | Bán quá năng lực tuyến và làm khách hiểu sai kết quả | Kịp hạn chỉ được xét; chốt lịch sau kiểm năng lực và chấp thuận |
| Cập nhật giờ mới nhưng không có xác nhận người thực hiện | Người lấy chạy theo bản cũ, có thể nhận thiếu hoặc tới sai điểm | Theo dõi phiên bản, thu hồi/thay nhiệm vụ có căn cứ và trạng thái nhận chỉ dẫn |
| Một kiện sẵn sàng thì đánh dấu cả đơn sẵn sàng | Nhân viên mất thời gian chờ, thiếu kiện đầu vào bị che | Ghi theo tập kiện/phần hàng, cho thấy phần chưa đáp ứng và phương án tiếp |
| Nhận hai kiện trong ba nhưng đóng yêu cầu “lấy đủ” | Mất đầu mối lấy phần còn lại; mốc nhận giữ sai | Hoàn tất nhiệm vụ đúng tập, giữ nghĩa vụ yêu cầu còn mở và lịch tiếp |
| Gửi lại biên bản bị tính thành lượt lấy hoặc số kiện mới | Đếm kép, tạo tác vụ kho trùng, sai chi phí | Chống trùng theo danh tính sự kiện/kết quả, không đếm số bản tin |
| Dùng giờ máy chủ nhận làm giờ nhận hàng thực tế | Đánh giá sai chuẩn bị/đúng hẹn và trách nhiệm | Giữ giờ sự việc có bằng chứng và giờ nhận riêng, xác minh khi xung đột |
| Gọi tiền của kiện chưa lấy là thiếu nộp COD | Gán sai trách nhiệm tài chính | Tách kế hoạch thu, thực thu và quỹ thực nhận theo khoản và bảng kê |

## Bài thực hành

### Bài 1 — Đúng ranh giới giờ chốt

Dịch vụ S1 xét yêu cầu hợp lệ không muộn hơn 10:30:00, UTC+07:00; yêu cầu sau chốt chuyển xét ngày dịch vụ tiếp theo, không có cơ chế giữ chỗ cho hồ sơ thiếu. Y1 nhận đủ lúc 10:30:00. Y2 có dữ liệu lần đầu 10:29:40 nhưng thiếu điểm lấy, bổ sung đủ lúc 10:30:20. Y3 người gửi bấm lúc 10:29:50, cổng hãng nhận đủ 10:30:02. Cả ba đều báo hàng sẵn sàng 13:00.

Yêu cầu: lập bảng kết quả xét hạn cho từng yêu cầu, chỉ ra mốc dùng và điều chưa được cam kết. Nêu cách phản hồi để người gửi không nhầm được xét với có lịch lấy xác nhận.


### Bài 2 — Hàng sẵn sàng nhưng không đủ khoảng bàn giao

Nhiệm vụ N2 đã xác nhận cửa sổ đến 14:00–15:00, điểm phải hoàn tất bàn giao 15:15. Người gửi đổi giờ sẵn sàng từ 14:00 sang 14:50; kiểm và xếp dự kiến 30 phút. Phương án xe có thể đến 14:40 hoặc 15:00, không có căn cứ giảm thời lượng. Chính sách không cho tách phần hàng ở nhiệm vụ này, cũng chưa có chấp thuận nới thời gian tiếp cận.

Yêu cầu: kiểm hai phương án bằng giờ có thể bắt đầu và hoàn tất; cho biết có được giữ lịch cũ như đã đáp ứng không. Đề xuất đầu ra hồ sơ điều chỉnh thay vì tự chọn một phương án không đạt.


### Bài 3 — Nhận tách, tải muộn và đối chiếu tiền

Y3 có K-A COD 200.000, K-B COD 350.000, được phép nhận/giao tách. Lịch N3-v2 chấp thuận chỉ lấy A hôm nay, B ngày dịch vụ sau vì B chưa sẵn sàng. Biên bản E3 xác nhận A được nhận 13:10 nhưng tải lên 14:00, gửi lại 14:01; bản N3-v1 ghi hai kiện chờ lấy đến máy chủ 14:02. Sau đó A có POD và khoản thu 200.000; quỹ xác nhận nhận 195.000. B chưa được lấy, chưa có POD hoặc khoản thu.

Yêu cầu: lập bảng theo yêu cầu, từng kiện, nhiệm vụ và COD sau 14:02 rồi sau kết quả giao A; nêu ba điều kiện nghiệm thu về gửi lại, phiên bản cũ và phân loại chênh lệch.


### Bài 4 — Báo sẵn sàng sớm hơn sau khi nhiệm vụ đã lấy một phần

Tình huống độc lập Y4, UTC+07:00: yêu cầu đủ hợp lệ lúc 10:58; giờ chốt nhận là 11:00:00, ranh giới bao gồm. Hai kiện K-4A/K-4B có COD được duyệt 260.000/440.000 đồng và được phép nhận/giao tách. N4-v1 được xác nhận cửa sổ đến 13:00–14:00 cho cả hai; phải hoàn tất tại điểm trước hoặc đúng 14:20. Kiểm một kiện cần 10 phút, hai kiện cần 20 phút; nhân viên không được tự chờ quá 5 phút.

- Lúc 12:40 người gửi báo B lùi giờ sẵn sàng sang 14:10. Lúc 12:50, điều phối và người gửi chấp thuận N4-v2 chỉ lấy A; B chuyển sang xét ngày dịch vụ tiếp theo nhưng chưa có cửa sổ mới. Người lấy xác nhận đã nhận chỉ dẫn v2.
- Lúc 13:10 nhân viên đến; A được hai bên chấp nhận theo E4 lúc 13:20, người lấy rời điểm và nhiệm vụ v2 kết thúc. Thiết bị mất mạng; E4 đến máy chủ lúc 14:05, gửi lại cùng nội dung lúc 14:06.
- Một cập nhật của người gửi phát sinh 13:25 báo B sẽ sẵn sàng lúc 13:30, máy chủ nhận 13:50. Chưa có chấp thuận đưa B lại vào D0; điều phối xác nhận không có lượt quay lại D0 phù hợp. B vẫn ở người gửi.
- Ở mốc tiếp theo, A giao có POD và thực thu 260.000; quỹ nhận 255.000. B chưa được lấy, chưa thu COD. Phí vận chuyển thanh toán riêng.

Yêu cầu: (a) xét giờ chốt và khả năng của phương án v1 khi B được báo sẵn sàng 14:10 nếu xe tới 14:00; (b) lập bảng kết quả theo yêu cầu, kiện, nhiệm vụ và tiền sau 14:06 rồi sau kết quả giao A; (c) giải thích vì sao cập nhật sẵn sàng 13:30 không tự khôi phục phạm vi v1; (d) viết ba tiêu chí nghiệm thu cho phiên bản, gửi lại và nghĩa vụ tiền. Không thay giờ của những sự việc đã xảy ra để tạo một phương án giả định mới.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1 — Đúng ranh giới:**

   | Yêu cầu | Mốc hợp lệ dùng để xét | Kết quả |
   | --- | --- | --- |
   | Y1 | 10:30:00 | Được xét đợt hiện tại vì ranh giới bao gồm |
   | Y2 | 10:30:20 | Chuyển xét ngày dịch vụ sau; bản thiếu 10:29:40 không giữ chỗ |
   | Y3 | 10:30:02 tại cổng hãng | Chuyển xét ngày dịch vụ sau; giờ bấm 10:29:50 không phải mốc đã chốt |

   Cả ba chỉ có kết quả xét hạn, chưa có lịch hoặc nhận giữ. Phản hồi nêu ngày/đợt được xét, mốc cùng quy tắc, và trạng thái chờ kiểm năng lực/xác nhận lịch. Như vậy người gửi không hiểu nhầm “kịp hạn” là “chắc chắn lấy được”.

2. **Bài 2 — Thiếu khoảng bàn giao:**

   | Xe đến | Bắt đầu sớm nhất | Hoàn tất dự kiến | So với hạn 15:15 |
   | --- | --- | --- | --- |
   | 14:40 | 14:50 khi hàng sẵn sàng | 15:20 | Quá 5 phút |
   | 15:00 | 15:00 | 15:30 | Quá 15 phút |

   Hai phương án đều không đạt dù giờ đến nằm trong cửa sổ. Hồ sơ phải giữ đề nghị lùi sẵn sàng, căn cứ thời lượng 30 phút, hai kết quả không đạt, người điều phối xử lý và phương án đang chờ chấp thuận. Chỉ nhận phương án mới sau khi nới tiếp cận có căn cứ, đổi nguồn lực/quy trình hợp lệ hoặc đổi đợt; không tự giảm thời lượng hay báo đã xác nhận.

3. **Bài 3 — Nhận tách và tiền:**

   | Phạm vi | Sau 14:02 khi E3 đã được chấp nhận | Sau kết quả giao A |
   | --- | --- | --- |
   | Y3 | Nhận một phần: A nhận, B còn mở | A giao; B vẫn chờ lấy theo phần còn lại |
   | K-A | Nhận giữ thật lúc 13:10 | Giao có POD; thực thu 200.000 |
   | K-B | Chưa nhận giữ | Chưa lấy/chưa giao/chưa thu 350.000 COD |
   | N3-v2 | Hoàn tất đúng tập A | Không mở lại vì POD hay biên bản được gửi lại |
   | COD của A | Chưa có dữ kiện thu trong mốc chỉ xét E3 | Thực thu 200.000; quỹ nhận 195.000; thiếu nộp 5.000 |

   Ba tiêu chí: cùng E3 gửi lại không tạo thêm kiện/lượt hoặc tác vụ kho; v1 đến muộn không lùi A về chờ hay kéo B vào thực nhận; số thiếu nộp bằng 200.000 − 195.000 = 5.000, không cộng 350.000 chưa thu của B. Bảng phải giữ giờ sự việc và giờ nhận khác nhau vì chúng phục vụ hai câu hỏi khác nhau.

4. **Bài 4 — Giữ hiệu lực phạm vi và dấu vết:** Y4 hợp lệ 10:58 nên kịp xét D0; điều đó không giữ chỗ cho mọi thay đổi. Với giả định v1 và B sẵn sàng 14:10, xe đến 14:00 phải chờ 10 phút, vượt 5 phút được tự chờ; nếu bắt đầu 14:10 thì hai kiện xong 14:30, cũng quá 14:20. Phương án đó không đạt cả hai điều kiện. Kết quả này không thay thế sự việc v2 đã được thực hiện.

   | Phạm vi | Sau 14:06 | Sau giao A và quỹ xác nhận |
   | --- | --- | --- |
   | Y4 | Đã nhận một phần, còn nghĩa vụ B | A giao; B vẫn mở, lịch ngày sau chưa được xác nhận |
   | K-4A | Nhận giữ tại 13:20 theo E4 | Có POD; thực thu 260.000 |
   | K-4B | Người gửi báo sẵn sàng 13:30, chưa có bằng chứng hãng nhận | Chưa lấy, chưa thu COD 440.000 |
   | N4-v2 | Hoàn tất đúng A, chỉ có một E4 có hiệu lực | Không mở lại hoặc tính thêm lượt từ bản gửi lại |
   | Lịch của B | Chờ phương án ngày dịch vụ sau, chưa có cửa sổ | Tiếp tục có chủ công việc chốt lịch, không giả giờ đã xác nhận |
   | Tiền | Chưa được suy thu từ việc lấy A | 260.000 thực thu − 255.000 quỹ nhận = 5.000 thiếu nộp; B là 440.000 chưa thu riêng |

   Cập nhật sẵn sàng là tuyên bố của người gửi, không phải chấp thuận đổi phạm vi. Nó phát sinh sau khi A đã được nhận và nhân viên đã rời điểm, nên không thể tự đưa B vào N4-v2 đã kết thúc, cũng không khôi phục chỉ dẫn v1. Ba tiêu chí: v2 đã được xác nhận chỉ áp dụng A và lịch sử v1 vẫn được giữ; E4 gửi lại tạo đúng một kết quả nhận A lúc 13:20; bảng tiền giữ 5.000 thiếu nộp riêng khỏi 440.000 chưa thu. Mọi đề nghị lấy B tiếp phải có nhiệm vụ/phương án được kiểm và chấp thuận, không sửa mốc hợp lệ hay biên bản cũ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao yêu cầu gửi trước giờ chốt chưa chứng minh có chỗ trên tuyến và hàng sẵn sàng?
2. Xác nhận sẵn sàng của người gửi khác bằng chứng hãng nhận giữ ở điểm nào?
3. Với cửa sổ đến đã xác nhận, vì sao vẫn phải kiểm thời điểm hoàn tất và mức chờ?
4. Có được dùng cùng một giờ nhận giữ cho tất cả kiện của vận đơn khi hãng lấy nhiều đợt không?
5. Bản chỉ dẫn cũ đến máy chủ sau biên bản nhận mới phải được lưu và áp dụng như thế nào?
6. Vì sao COD của kiện chưa được lấy không được cộng vào tiền thiếu nộp của kiện đã giao?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Giờ chốt chỉ cho biết đợt được xét theo quy tắc đã chốt. Năng lực tuyến, thời điểm hàng sẵn sàng và lịch được hai bên chấp thuận là những điều kiện khác, chưa được chứng minh bởi thời điểm gửi.
2. Người gửi xác nhận điều kiện xuất trình của phần hàng; hãng chưa chắc đã tới hoặc kiểm nhận. Nhận giữ cần đúng phần kiện, bên giao/nhận và bằng chứng chấp nhận theo quy tắc bàn giao.
3. Xe có thể đến đúng giờ nhưng phải chờ hàng hoặc không kịp kiểm/xếp trước khi hết tiếp cận. Phải kiểm giờ bắt đầu, thời lượng, mức chờ được phép và tác động tới chặng sau, không chỉ vị trí của giờ đến trong cửa sổ.
4. Không, nếu thực tế và bằng chứng xác nhận các đợt khác nhau. Mỗi kiện giữ mốc chấp nhận thật của mình; vận đơn tổng hợp phần đã nhận/chưa nhận, không tự ép chung mốc từ một kiện đại diện.
5. Lưu nguồn, phiên bản và thời điểm để tra soát, nhưng đánh giá hiệu lực theo phạm vi đã được chấp nhận và sự việc thực tế. Không dùng thứ tự tải lên để hạ kết quả đã có chứng cứ hoặc thêm kiện chưa nhận vào biên bản.
6. Chưa lấy thường chưa có khoản thu từ người nhận, nên đó còn là nghĩa vụ hàng/thu theo kế hoạch. Thiếu nộp phải đối chiếu khoản thực thu hợp lệ với quỹ thực nhận trong đúng bảng kê; trộn phần chưa thu sẽ gán sai trách nhiệm tài chính.

</details>

## Checklist nghiệm thu

- [ ] Mỗi cấu hình giờ chốt chỉ rõ phạm vi, ngày dịch vụ, múi giờ, độ chính xác và ranh giới bằng đúng hạn.
- [ ] Mốc nhận đủ yêu cầu hợp lệ và lịch sử bổ sung được giữ riêng, không dùng giờ bấm hoặc bản thiếu để lùi mốc.
- [ ] Kết quả được xét, chờ xếp và lịch đã xác nhận có nhãn phân biệt và căn cứ kiểm năng lực tương ứng.
- [ ] Mỗi tuyên bố sẵn sàng nêu đúng tập kiện/phần hàng, điểm, người xác nhận và phiên bản.
- [ ] Phương án đến kiểm cả giờ bắt đầu, thời lượng, giới hạn chờ và giờ phải hoàn tất bàn giao.
- [ ] Sửa giờ hoặc phạm vi giữ cả bản cũ, đề nghị, quyết định chấp thuận và việc người thực hiện nhận chỉ dẫn.
- [ ] Nhận tách chỉ đóng nhiệm vụ đúng tập đã chấp nhận; phần còn lại có đầu mối và trạng thái lịch tiếp rõ ràng.
- [ ] Biên bản nhận ghi thời điểm sự việc cùng bằng chứng từng kiện; bản gửi lại không tạo nhận giữ hay lượt mới.
- [ ] Chỉ dẫn đến muộn không làm lùi kết quả có chứng cứ; xung đột thời gian có hồ sơ xác minh và căn cứ sửa.
- [ ] COD chưa thu, thực thu, nộp quỹ và chênh lệch được đối chiếu đúng khoản/bảng kê, không dùng để che phần hàng còn mở.

## 8. Ghi nhớ khi chốt yêu cầu và lịch lấy

Một giờ chốt có giá trị khi gắn với đúng lịch, vùng, dịch vụ, mốc nhận hợp lệ và ranh giới. Một giờ sẵn sàng có giá trị khi gắn với đúng phần hàng, điều kiện xuất trình và người xác nhận. Hai dữ kiện này chỉ dẫn tới lịch lấy sau khi có phương án khả thi và chấp thuận; chúng không tự tạo bằng chứng hãng đã nhận hàng.

Khi điều kiện thay đổi, hãy lần theo bốn lớp: **yêu cầu nào đã được nhận**, **lịch nào đang hiệu lực**, **kiện nào thực sự đã bàn giao**, **phần việc và tiền nào còn mở**. Giữ được bốn lớp ấy giúp xử lý nhận một phần, mất mạng, quét trùng, dữ liệu sai thứ tự và đối soát COD mà không làm mất nghĩa vụ ban đầu.

## Tài liệu tham khảo

- [UPS Việt Nam — Schedule a Parcel Collection](https://wwwapps.ups.com/apps/pickup/request?loc=en_VN): đối chiếu việc khai thời điểm hàng sẵn sàng và giờ muộn nhất hãng có thể tiếp cận lô hàng; không lấy biểu mẫu làm nguồn cho giờ chốt giả định trong bài.
- [DHL Việt Nam — Prepare your shipment on MyDHL+](https://www.dhl.com/discover/en-vn/starter-hub/prepare-shipment-on-mydhl): tham khảo cách chuẩn bị và đặt lấy, lưu ý khả năng đáp ứng giờ ưu tiên phụ thuộc tuyến; không đồng nhất giờ mong muốn với cam kết chính xác.
- [GS1 — EPCIS and CBV Linked Data Model: ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent): tra cứu đối tượng sự kiện và phân biệt thông tin sự việc với thời điểm repository ghi nhận; các quyết định về giờ chốt, nhận giữ và COD trong bài là quy tắc nghiệp vụ riêng của tình huống.
