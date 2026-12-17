# Trạng thái chờ xác minh khi chứng cứ giữa hai bên chưa khớp

> Chờ xác minh là một hồ sơ công việc để làm rõ một kết luận đang thiếu hoặc xung đột căn cứ, không phải nơi gom mọi kiện “có vấn đề”. Trong lúc xác minh, phải giữ rõ điều đã được xác nhận, điều mỗi bên đang khai báo, phần hàng hoặc tiền bị ảnh hưởng và người phải đưa ra quyết định tiếp theo.

## Mục tiêu học tập

- Phân biệt khai báo chưa xác minh, kết luận được chấp nhận và công việc xác minh của đúng kiện hoặc khoản tiền.
- Khoanh phạm vi tranh chấp bằng mã kiện, lần bàn giao, lần giao và loại bằng chứng thay vì chặn toàn đơn.
- Thiết kế hồ sơ có chủ xử lý, yêu cầu bổ sung, kiểm soát tạm và điều kiện chuyển cấp kiểm chứng được.
- Lập kết quả theo mốc biết dữ liệu khi POD hoặc chứng từ nhận giữ được đồng bộ muộn, trùng hay xung đột.
- Đối chiếu COD và quyết định đóng hoặc mở lại hồ sơ mà không sửa mất lịch sử giao nhận.

## Bối cảnh và phạm vi

Một trung tâm báo đã xuất hai kiện, nhưng kho đích chỉ xác nhận nhận một kiện. Nhân viên giao báo khách đã nhận hàng, trong khi ảnh bằng chứng lại mang mã kiện khác. Bảng kê ghi đã thu đủ tiền, nhưng bên nhận tiền xác nhận một số tiền thấp hơn. Nếu chỉ cho phép chọn “thành công” hoặc “thất bại”, người vận hành sẽ buộc phải khẳng định một điều chưa được chứng minh.

Bài học xây dựng cơ chế chờ xác minh theo đúng nghiệp vụ logistics: nối nhật ký quét, chứng từ bàn giao, bằng chứng giao hàng và bảng kê COD; phân biệt sự việc thực tế với việc hệ thống đã biết đến; giữ luồng xử lý cho phần hàng không bị tranh chấp. Các mã, thời hạn phản hồi và chính sách trong bài đều là giả định phục vụ học tập, không phải quy tắc chung hay kết luận pháp lý về trách nhiệm của các bên.

## 1. Chờ xác minh là chiều thông tin riêng, không thay thế mọi trạng thái

Khi chứng cứ không khớp, ít nhất cần tách ba lớp:

| Lớp | Nội dung cần thể hiện | Ví dụ |
|---|---|---|
| Sự việc được khai báo | Bên nào nói điều gì đã xảy ra, vào lúc nào | Trung tâm X khai báo đã bàn giao K-B lúc 09:00 |
| Kết luận đã được chấp nhận | Điều hệ thống đủ căn cứ xác nhận theo quy tắc dịch vụ | Kho Y chỉ nhận giữ K-A; K-B chưa có xác nhận hợp lệ của Y |
| Hồ sơ xác minh | Phần kết luận còn mở, căn cứ còn thiếu, người xử lý và hạn phản hồi | XM-02 kiểm phạm vi bàn giao K-B, chờ biên bản và kiểm vị trí |

Không được biến “chưa xác nhận Y đã nhận K-B” thành “chắc chắn X vẫn đang giữ K-B”. Kết luận an toàn hơn là: **bên nhận giữ được xác nhận gần nhất là X; vị trí thực tế hiện tại của K-B đang cần xác minh**. Một kiện có thể đã rời X ngoài thực tế dù chứng từ chưa đủ. Hệ thống phải thể hiện sự khác nhau đó để điều phối việc tìm hàng và ngăn bàn giao trùng.

Cũng không nên thay toàn bộ trạng thái của đơn bằng “chờ xác minh” rồi giấu hết diễn biến. Có thể trình bày:

- K-A: đã giao, POD hợp lệ; tiền thu của K-A còn chênh khi nộp.
- K-B: kết quả giao đang được xác minh; chưa chấp nhận báo cáo giao thành công.
- Vận đơn: giao một phần theo căn cứ hiện có; có ngoại lệ mở ở K-B.
- Đơn hàng: phần hàng tương ứng K-A đã được nhận; phần tương ứng K-B chưa đủ căn cứ kết luận.

**Trạng thái xác minh không phải kết quả điều tra.** “Chưa đủ bằng chứng”, “chứng từ xung đột” và “đã xác định giao nhầm” là ba kết luận khác nhau. Không dùng từ “mất”, “gian lận”, “bồi thường” hoặc “khách nhận rồi” chỉ vì quá hạn cung cấp chứng từ.

## 2. Xác định đúng đối tượng, phạm vi và câu hỏi cần chứng minh

Trước khi mở hồ sơ, phải viết được câu hỏi nghiệp vụ có thể trả lời bằng căn cứ cụ thể. “Kiểm tra đơn DH-391” quá rộng. “Xác minh kho Y có chấp nhận K-B trong lần bàn giao BG-09 lúc 09:00 hay không” xác định được đối tượng và sự việc.

### 2.1. Bốn đối tượng không được gộp

| Đối tượng | Câu hỏi phù hợp | Không được suy rộng |
|---|---|---|
| Đơn hàng | Phần yêu cầu thương mại nào đã được đáp ứng? | Một kiện giao xong không làm tất cả dòng đơn hoàn tất |
| Kiện hàng | Kiện nào đã được nhận giữ, giao, tìm thấy hoặc hoàn? | Quét vận đơn không chứng minh đã kiểm từng kiện |
| Vận đơn | Phạm vi dịch vụ nào còn mở hoặc có kết quả hỗn hợp? | Một chứng từ nhận một kiện không chứng minh nhận đủ phạm vi vận đơn |
| Lần giao | Lượt thực hiện nào, với kiện nào, tạo ra kết quả đang tranh chấp? | Một bản tin gửi lại không phải lượt giao mới |

Hồ sơ có thể cần thêm mã lần bàn giao, chuyến, bao gom, điểm quét, giao dịch thu và đợt nộp tiền. Đây là những quan hệ phục vụ truy vết, không phải lý do dùng một mã chung thay cho mọi đối tượng.

### 2.2. Phạm vi tranh chấp phải có đơn vị và ranh giới

Ví dụ, một bao chứa 20 kiện đến đích với niêm phong nguyên vẹn nhưng chưa mở kiểm. Cần làm rõ chính sách của lần bàn giao cho phép kết luận gì: nhận một bao theo niêm phong, hay nhận đủ 20 kiện sau kiểm đếm. Hai bên có thể cùng mô tả đúng phần việc của mình nhưng dùng hai mức kiểm khác nhau. Chưa cần kết luận bên nào sai, cần tách phạm vi được xác nhận.

Một vận đơn có ba kiện, chỉ K-C thiếu bằng chứng, không nhất thiết chặn giao K-A và K-B. Việc cho phần còn lại đi tiếp phụ thuộc chính sách giao tách và kiểm soát an toàn của dịch vụ. Quyết định chặn hay đi tiếp phải ghi rõ **phạm vi, lý do, người có quyền và điều kiện mở lại**, không suy từ tên trạng thái.

### 2.3. Phân loại kết luận cần giữ riêng

Trong cùng một hồ sơ giao hàng có thể có các câu hỏi độc lập:

1. Kiện có thực sự tới điểm Y không?
2. Y đã chấp nhận nhận giữ theo bằng chứng nào?
3. Người nhận cuối có chấp nhận đúng kiện trong đúng lần giao không?
4. Khoản COD nào đã thu từ khách?
5. Bên thu đã nộp bao nhiêu và bên nhận tiền đã xác nhận bao nhiêu?

Đáp án cho câu 3 không tự trả lời câu 5. Khi POD hợp lệ mà nộp tiền thiếu, không đảo kết quả giao chỉ để tạo cảm giác mọi thông tin đã khớp.

## 3. Nhận diện các dạng chưa khớp trước khi yêu cầu bằng chứng

Không phải mọi chênh lệch đều cần một cuộc điều tra rộng. Phân loại đúng giúp biết cần chờ đồng bộ, sửa liên kết hay kiểm hàng thực tế.

| Dạng chưa khớp | Dấu hiệu | Cần kiểm trước | Kết luận chưa được phép |
|---|---|---|---|
| Thiếu chứng từ một phía | Bên giao có bảng kê, bên nhận chưa có xác nhận | Phạm vi bảng kê, phương thức chấp nhận, chứng từ chưa đồng bộ | Bên nhận đã nhận đủ chỉ vì nằm trong kế hoạch |
| Khác phạm vi hàng | Xuất hai kiện nhưng nhận một kiện | Danh sách mã, mức kiểm, kiện bị bảo lưu hoặc từ chối | Một biên bản tổng đại diện cho mọi kiện |
| Khác định danh | POD ghi K-A nhưng kết quả gắn K-B | Mã nội bộ, mã đối tác, hiệu lực đổi nhãn | Hai mã nhìn giống nhau là một kiện |
| Khác thời điểm | Quét xuất tới sau quét nhận hoặc sau POD | Giờ phát sinh, giờ nhận dữ liệu, độ tin cậy đồng hồ | Bản tin đến sau phải thắng |
| Bằng chứng xung đột | Hai nguồn đưa ra hai nơi giữ hoặc hai kết quả giao | Nguồn, thẩm quyền, phạm vi và chuỗi sự kiện liên quan | Một nguồn luôn đúng cho mọi loại kết luận |
| Khác tiền | Bảng kê nộp thấp hơn khoản thực thu được xác nhận | Đợt nộp, khoản thu thuộc đợt, phiếu nhận tiền, điều chỉnh được duyệt | Giảm số thực thu để làm cân bảng kê |
| Dữ liệu gửi lại | Cùng sự kiện xuất hiện nhiều lần | Mã sự kiện, lần giao, nội dung và dấu vết gửi | Mỗi bản nhận là một kiện hoặc một khoản thu mới |
| Khác mức xác nhận | Người gửi nói giao đủ; người nhận chỉ ký tình trạng bao bì | Nội dung biểu mẫu và quyền của người ký | Có chữ ký nghĩa là chấp nhận mọi nội dung |

Một xung đột cần nhìn theo **loại kết luận**. Quét tại cửa ra có thể hỗ trợ việc kiện đã đi qua điểm đọc nhưng không đủ thay xác nhận nhận giữ của kho đích. Phiếu quỹ chứng minh nhận tiền ở một đợt, không chứng minh khách đã nhận đủ hàng. Không lập một thứ tự cứng “ảnh thắng quét, quét thắng bảng kê” cho mọi trường hợp.

Khi chỉ thiếu dữ liệu do mất mạng, vẫn phải quy định lúc nào chuyển từ theo dõi đồng bộ sang mở xác minh. Quy tắc giả định có thể yêu cầu: nếu quá 20 phút sau khi kho kết thúc nhận chuyến mà vẫn thiếu xác nhận của một kiện, mở hồ sơ và giao điều phối kho kiểm tra. Đây là **ngưỡng xử lý**, không phải bằng chứng kiện bị mất hay thời hạn pháp lý.

## 4. Bộ hồ sơ để hai bên cùng nhìn một câu hỏi

Hồ sơ tối thiểu nên chứa những nhóm thông tin sau. Chỉ thu dữ liệu liên quan đến câu hỏi, tránh đính toàn bộ ảnh hoặc thông tin người nhận không cần thiết.

| Nhóm | Nội dung | Ý nghĩa vận hành |
|---|---|---|
| Định danh | Mã hồ sơ, kiện, vận đơn, lần bàn giao/lần giao, đối tác | Không trộn hai sự việc có mã tương tự |
| Câu hỏi mở | Kết luận cần xác minh và phạm vi bị ảnh hưởng | Người xử lý biết điều gì sẽ làm hồ sơ đủ căn cứ |
| Căn cứ đã chấp nhận | Sự kiện, chứng từ và phiên bản quy tắc đang dùng | Không làm mất kết quả có giá trị trước khi điều tra |
| Khai báo các bên | Nội dung nguyên bản, người cung cấp, thời điểm cung cấp | Không biến lời khai thành kết luận hệ thống |
| Dấu vết thời gian | Giờ phát sinh, giờ nhận dữ liệu, giờ kiểm/chấp nhận | Tái dựng điều đã biết ở từng mốc |
| Bằng chứng | Tham chiếu, phiên bản, phạm vi, nguồn và mức xác minh | Tránh một ảnh dùng cho hai kiện hoặc bản cũ bị thay âm thầm |
| Kiểm soát tạm thời | Giữ hàng, chặn xuất, cho phần khác đi tiếp, hạn hiệu lực | Trạng thái dữ liệu phải dẫn tới hành động rõ ràng |
| Ownership | Một chủ hồ sơ, bên phải bổ sung, người được phê duyệt | Hai bên không cùng chờ bên kia |
| Hạn và chuyển cấp | Hạn phản hồi, lịch làm việc áp dụng, điểm chuyển cấp | Quá hạn tạo hành động tiếp theo, không tự kết luận |
| Quyết định | Kết luận, lý do, chứng cứ dùng/bác, người duyệt, hiệu lực | Người sau hiểu vì sao trạng thái được giữ hoặc sửa |
| Việc theo sau | Điều chỉnh liên kết, xử lý tiền, thông báo và xác nhận nhận | Đóng hồ sơ chứng cứ không làm biến mất nghĩa vụ vận hành |

Không nhất thiết gom mọi việc thành một bản ghi khổng lồ. Có thể mở hồ sơ nhận thiếu riêng và liên kết với hồ sơ POD sai phạm vi, trong khi chênh nộp tiền có chủ hồ sơ khác. Cần thể hiện quan hệ **liên quan đến** chứ không ép ba câu hỏi vào một trạng thái chung khó đóng.

Một bản mô tả hồ sơ rõ ràng có thể viết:

> XM-02: xác minh việc Y nhận giữ K-B trong BG-09. Kết luận hiện được chấp nhận: X là bên nhận giữ được xác nhận gần nhất của K-B; chưa có xác nhận Y nhận K-B tại BG-09. Y báo K-B không có trong khu nhận. Tạm dừng xuất tiếp K-B nếu tìm thấy tại X/Y cho đến khi ghi nhận vị trí và nhận giữ; K-A được xử lý riêng theo chính sách giao tách. Điều phối X chủ trì, quản lý ca Y cung cấp kết quả kiểm khu nhận và chứng từ trước 10:15. Quá hạn chuyển trưởng ca hai bên, không tự đánh dấu thất lạc.

Nếu có thông tin mới “K-B được kiểm thấy tại X lúc 10:20”, phải giữ ngày giờ của quan sát mới. Không dùng nó để tự sửa lịch sử rằng kiện chắc chắn chưa từng rời X trong mọi thời điểm trước đó.

## 5. Luồng xác minh từ mở hồ sơ đến đóng hoặc mở lại

```mermaid
flowchart TD
    A["Phát hiện chứng cứ chưa khớp"] --> B["Khoanh đúng đối tượng và kết luận"]
    B --> C["Giữ căn cứ đã chấp nhận và mở hồ sơ"]
    C --> D["Quyết định kiểm soát tạm theo phạm vi"]
    D --> E["Giao chủ hồ sơ và yêu cầu chứng cứ cụ thể"]
    E --> F["Đối chiếu nguồn, thời điểm và phạm vi"]
    F --> G{"Đủ căn cứ quyết định?"}
    G -->|Chưa| H["Bổ sung hoặc chuyển cấp có người nhận"]
    H --> E
    G -->|Đủ| I["Phê duyệt kết luận và hành động liên quan"]
    I --> J["Cập nhật đúng kết quả, giữ lịch sử"]
    J --> K["Xác nhận việc theo sau và đóng hồ sơ"]
    K --> L["Chứng cứ mới: đánh giá mở lại có căn cứ"]
```

### 5.1. Mở không đồng nghĩa hủy kết quả

Lúc mở hồ sơ, lưu rõ kết luận nào bị nghi vấn. Nếu cần tạm ngừng sử dụng một kết quả trong báo cáo, ghi phạm vi và lý do tạm ngừng. Không xóa sự kiện gốc, POD hoặc khoản thu để “làm lại từ đầu”. Quyết định thu hồi một kết luận đã chấp nhận phải có thẩm quyền và dấu vết riêng.

Ví dụ, POD của K-A đang hợp lệ nhưng một người báo nhầm đó là ảnh của K-B. Mở yêu cầu đối chiếu không tự làm K-A chuyển về đang giao. Người có quyền cần kiểm bản gốc, quan hệ mã và phạm vi. Nếu sau đó xác định POD gắn sai, ghi điều chỉnh kết luận K-A và tạo công việc theo sau; không chỉ sửa một ảnh rồi bỏ qua báo cáo đã phát hành.

### 5.2. Chọn kiểm soát tạm theo rủi ro cụ thể

- Chưa xác định đúng mã: không xuất kiện dựa trên nhận diện đang tranh chấp; kiểm nhãn và quan hệ mã trước.
- Thiếu xác nhận nhận giữ: giữ kế hoạch bàn giao sau ở trạng thái chờ với phạm vi bị ảnh hưởng; không tạo một lần nhận tự động cho đủ luồng.
- POD thiếu hoặc sai: chưa đưa báo cáo chưa xác minh vào số giao thành công; bảo toàn dữ kiện và giao đầu mối xác nhận với người giao theo quy trình.
- Tiền nộp chưa khớp: khóa việc chốt đợt nộp tương ứng nếu chính sách yêu cầu; không chặn mọi kiện của tài xế chỉ bằng một quy tắc mặc định không được duyệt.
- Hàng cần xử lý gấp: có thể cấp quyết định tạm thời trong phạm vi thẩm quyền, nhưng phải ghi điều kiện, thời hạn và căn cứ. “Đi tiếp để kịp giờ” không thay chứng từ chuyển nhận giữ.

Mỗi biện pháp phải có điều kiện kết thúc. Nếu hồ sơ đã đủ căn cứ mà chặn xuất vẫn còn bật, trạng thái quản lý và thực tế vận hành tiếp tục lệch nhau.

### 5.3. Đóng theo kết luận có thể kiểm chứng

Các kết quả đóng không nhất thiết chỉ có “bên A đúng/bên B sai”:

- Xác nhận sự việc và chấp nhận kết quả được báo.
- Xác nhận sai liên kết; sửa phạm vi, giữ chứng cứ gốc.
- Xác nhận một phần; phần còn lại tách sang hồ sơ có câu hỏi riêng.
- Xác định báo cáo không đủ căn cứ, không chấp nhận kết quả đó; tiếp tục công việc vận hành cần thiết.
- Chưa thể kết luận sau các bước đã quy định; chuyển sang xử lý ngoại lệ dài hơn với người tiếp nhận. Không gọi đây là đóng thành công và giấu phần chưa giải quyết.

Nên phân biệt “đã quyết định chứng cứ nào được chấp nhận” với “đã hoàn thành việc sau quyết định”. Xác định nhận thiếu chưa có nghĩa đã tìm được kiện. Xác định thiếu nộp 10.000 đồng chưa có nghĩa đã thu bổ sung đủ 10.000 đồng.

## 6. Sự kiện trùng, dữ liệu đến muộn và mất kết nối trong lúc xác minh

Cần quản lý ít nhất ba mốc: **sự việc xảy ra**, **hệ thống nhận dữ liệu**, **người hoặc quy tắc chấp nhận kết luận**. Ba mốc có thể khác nhau mà không chứng minh có gian lận. Thời gian thiết bị cung cấp chỉ là một căn cứ; nếu đồng hồ sai hoặc mâu thuẫn với diễn biến đã xác nhận, cần kiểm tra thêm.

### 6.1. Nhận lại cùng bản tin

Nếu thiết bị gửi lại cùng mã sự kiện và cùng nội dung, ghi dấu vết tiếp nhận nhưng không mở hồ sơ giống hệt, tạo thêm lần giao hoặc cộng thêm COD. Nếu cùng mã sự kiện nhưng nội dung khác, đó là xung đột cần phân loại; không chọn nội dung mới một cách im lặng. Hai sự kiện khác mã cũng có thể đang báo cùng kết quả, nên chỉ mã sự kiện chưa đủ để bảo đảm không đếm tiền hai lần.

Trong lúc XM-02 đang mở, quét K-B lặp ba lần không tạo ba hồ sơ tìm hàng. Nếu có một quan sát thực sự mới tại địa điểm khác, nối vào hồ sơ và đánh giá tác động. Không gộp mọi bản quét thành một bản duy nhất rồi làm mất mốc di chuyển có giá trị.

### 6.2. Chứng từ đến muộn sau một kết luận

Nếu POD đến muộn nhưng chứng minh lần giao đã xảy ra trước mốc chốt, có thể cần tính lại kết quả theo dữ kiện mới. Báo cáo cũ phải vẫn giải thích được: “tại 17:35 chưa đủ căn cứ; tại 18:30 đã chấp nhận POD của sự việc 15:20”. Không ghi lại giờ giao thành 18:30 chỉ vì đó là giờ tiếp nhận, cũng không sửa lịch sử dữ liệu như thể hệ thống đã biết POD từ 15:20.

Nếu hồ sơ đã đóng, chứng cứ mới phải đi qua điều kiện mở lại. Không tự sửa kết luận cuối cùng chỉ vì một bản quét xuất kho cũ vừa tải lên. Cần kiểm sự kiện thuộc trước hay sau kết luận, đúng kiện/lần giao, có thay đổi phạm vi và có cần quyết định mới không.

### 6.3. Thao tác ngoại tuyến và phê duyệt tập trung

Thiết bị ngoại tuyến có thể lưu quan sát, ảnh, người thực hiện và định danh lần giao. Điều đó không mặc nhiên trao quyền chấp nhận một ngoại lệ mà dịch vụ yêu cầu phê duyệt tập trung. Cần nói rõ công việc nào được thực hiện ngoại tuyến, công việc nào phải chờ, ai tiếp quản khi không liên lạc được và làm sao tránh hai người cùng xuất một kiện.

Hệ thống báo “đã đồng bộ” chỉ nói bản tin đã được tiếp nhận ở một mức kỹ thuật đã xác định. Nó không thay thế việc chứng từ hợp lệ, hàng đã bàn giao hoặc tiền đã được quỹ xác nhận.

## 7. Ví dụ hoàn chỉnh: nhận thiếu, POD sai phạm vi và thiếu nộp COD

### 7.1. Dữ kiện và quy tắc đã chốt

Dịch vụ giả định có chủ hàng CH, trung tâm X, kho phát Y, nhân viên giao G và quỹ Q. Đơn DH-391 gồm hai phần hàng, đóng thành K-A và K-B dưới vận đơn VD-391:

| Kiện | Giá trị COD phân bổ | Quy tắc giao |
|---|---:|---|
| K-A | 360.000 đồng | Cho giao riêng; thu đúng phần này nếu khách nhận |
| K-B | 240.000 đồng | Cho giao riêng; thu đúng phần này nếu khách nhận |
| Tổng | 600.000 đồng | Không chia đều theo số kiện |

Hai bên thống nhất: nhận giữ tại kho Y chỉ được chấp nhận theo danh sách kiện được Y xác nhận; báo giao thành công cần POD đúng kiện và đúng lần giao; bản quét không thay POD. Quỹ xác nhận tiền thực nhận theo từng khoản nộp, không lấy tiền phải thu làm tiền đã nhận. Có thể xử lý K-A trong khi K-B có hồ sơ xác minh nếu không có ràng buộc chặn chung khác.

Mọi thời điểm bên dưới thuộc cùng ngày giả định và cùng múi giờ UTC+07. Các mốc chốt là mốc hệ thống đã nhận và xử lý bằng chứng nêu trong bảng, không chỉ là giờ sự việc ngoài thực tế.

### 7.2. Nhật ký và ba câu hỏi độc lập

| Mốc | Dữ kiện mới | Cách xử lý đúng |
|---|---|---|
| 08:00 | X xác nhận nhận giữ đủ K-A/K-B từ chủ hàng | Cả hai đã vào mạng, X là bên giữ được xác nhận |
| 09:00 | X lập BG-09 khai báo bàn giao hai kiện; Y kiểm và chỉ xác nhận K-A | Chấp nhận Y nhận K-A; mở XM-02 cho K-B, không nhận đủ theo bảng kê dự kiến |
| 09:10 | Y trả lời chưa thấy K-B ở khu nhận | Lưu khai báo và yêu cầu kiểm X/Y; chưa kết luận kiện mất |
| 10:20 | X kiểm thấy K-B tại khu chờ xuất, có kiểm đếm gắn mã và người kiểm | Ghi nhận quan sát mới; đủ căn cứ bác kết luận Y đã nhận K-B lúc 09:00 theo BG-09 |
| 10:25 | X và Y hoàn thành lần bàn giao mới BG-10 cho K-B, Y chấp nhận | Cập nhật Y nhận giữ từ mốc này; không sửa BG-09 thành nhận đủ hồi tố |
| 14:00 | G giao K-A trong LG-A-01, có POD-A hợp lệ; thu THU-A 360.000 | K-A đã giao; có khoản thực thu 360.000, chưa suy tiền đã nộp |
| 15:20 | G thực hiện LG-B-01 khi mất mạng; sự việc chưa tới máy chủ | Tại thời điểm hệ thống chưa biết, không tự tạo kết luận dựa trên sự việc chưa được nhận |
| 17:00 | Q xác nhận nhận NOP-A là 350.000, chỉ áp vào THU-A | Mở XM-TIEN-A: chênh nộp 10.000; không đảo K-A về chưa giao |
| 17:20 | Máy chủ nhận báo K-B giao thành công nhưng tệp đính kèm tham chiếu POD-A và LG-A-01 | Mở XM-POD-B; không chấp nhận POD của K-A làm căn cứ giao K-B |
| 17:25 | G gửi lại nguyên báo cáo 17:20 với cùng mã sự kiện | Không tạo lần giao/khoản thu/hồ sơ mới; gắn dấu vết gửi lại |
| 18:10 | Thiết bị gửi hồ sơ gốc của LG-B-01: POD-B đúng K-B, bằng chứng thu THU-B 240.000; người có quyền kiểm nhận đạt | Chấp nhận K-B đã giao tại sự việc 15:20, ghi mốc chấp nhận 18:10; bác liên kết POD-A trong báo cáo trước |
| 18:15 | Q xác nhận NOP-B 240.000 áp riêng vào THU-B | THU-B đã nộp đủ; không bù trừ thiếu của A một cách ngầm định |
| 18:25 | Bản quét xuất K-B của BG-10 lúc 10:25 mới tới máy chủ | Bổ sung lịch sử đúng BG-10; không kéo K-B từ đã giao về đang chuyển |

Hồ sơ XM-02 về nhận giữ, XM-POD-B về chứng cứ giao và XM-TIEN-A về tiền được liên kết theo đối tượng nhưng có điều kiện đóng khác nhau. Việc tiền thiếu của A không được dùng làm lý do bác POD-B, và việc K-B đã giao không tự làm hết chênh nộp của A.

### 7.3. Sản phẩm đầu ra theo hai mốc chốt

**Tại 17:35:**

| Phạm vi | Kết luận đủ căn cứ | Nội dung còn mở |
|---|---|---|
| K-A / LG-A-01 | Đã giao, thực thu 360.000 | THU-A đã nộp 350.000, chênh 10.000 |
| K-B / LG-B-01 | Y đã nhận giữ tại BG-10; báo giao chưa đủ căn cứ | XM-POD-B kiểm POD đúng phạm vi; không khẳng định G vẫn đang giữ ngoài thực tế |
| VD-391 | Một kiện giao đã xác nhận; kết quả kiện còn lại đang xác minh | Không ghi cả vận đơn giao thành công |
| DH-391 | Phần hàng K-A đã được nhận theo căn cứ có lúc này | Phần K-B chưa đủ căn cứ kết luận giao |
| COD | Chỉ 360.000 thực thu đã được chấp nhận; 350.000 đã nộp | Không đưa 240.000 của B vào thực thu chỉ theo báo giao sai POD |

**Tại 18:30:**

| Phạm vi | Kết quả được chấp nhận | Việc còn lại |
|---|---|---|
| K-A | Đã giao tại 14:00 | Theo dõi nộp thiếu của THU-A |
| K-B | Đã giao tại 15:20, kết luận được chấp nhận lúc 18:10 | Giữ dấu vết bác liên kết POD-A và bản tin xuất đến muộn |
| VD-391 và phần hàng DH-391 | Hai kiện đã có kết quả giao; nhu cầu hàng trong ví dụ đã được đáp ứng | Không đồng nghĩa mọi nghĩa vụ tiền đã đóng |
| Thực thu | 360.000 + 240.000 = **600.000 đồng** | Không cộng lại báo cáo gửi lặp |
| Quỹ xác nhận nhận | 350.000 + 240.000 = **590.000 đồng** | Chênh nộp **10.000 đồng** gắn THU-A/NOP-A |

Không có dữ kiện về tiền chuyển trả cho chủ hàng, vì vậy không được ghi đã thanh toán chủ hàng 590.000 hoặc 600.000. Tiền quỹ nhận và tiền chủ hàng nhận là hai mốc khác nhau.

### 7.4. Quyết định và lý do thiết kế

1. **Đóng XM-02 bằng kết luận có giới hạn:** BG-09 chỉ xác nhận K-A; K-B được Y nhận tại BG-10. Quan sát K-B ở X lúc 10:20 và bàn giao mới đủ để sửa phạm vi nhận giữ trong mô hình này, không tạo kết luận bồi thường hoặc lỗi pháp lý.
2. **Đóng XM-POD-B sau chứng cứ mới:** chấp nhận POD-B đúng kiện/lần giao; giữ báo cáo gắn nhầm POD-A trong lịch sử và ghi rõ không dùng nó làm căn cứ. Không xóa báo cáo cũ để kết quả trông “sạch”.
3. **Giữ XM-TIEN-A mở:** đã xác định chênh 10.000 nhưng chưa có khoản nộp bổ sung hoặc quyết định điều chỉnh hợp lệ. Xác minh số tiền thiếu xong chưa có nghĩa xử lý tiền xong.
4. **Giữ báo cáo theo mốc biết dữ liệu:** phiếu 17:35 không sai vì lúc đó chưa có POD-B hợp lệ; phiếu 18:30 là phiên bản mới với căn cứ mới. Phải nối được hai phiên bản và giải thích thay đổi.

Một nhánh biên độc lập: nếu hồ sơ 18:10 vẫn không xác định được POD-B thuộc K-B, giữ XM-POD-B mở và chuyển cấp theo hạn; không dùng “đã quá lâu” làm căn cứ đánh dấu giao thành công. Nhánh này thay thế diễn biến từ 18:10, không cộng thêm một khoản THU-B thứ hai vào ví dụ chính.

## 8. Quy tắc nghiệm thu

Các tiêu chí dưới đây dùng để kiểm hành vi hệ thống và công việc thực tế, không chỉ kiểm có một nhãn “chờ xác minh” trên màn hình.

| Mã | Điều kiện đầu vào | Kết quả cần có |
|---|---|---|
| AC-01 | Bên giao khai hai kiện, bên nhận chỉ chấp nhận một | Chỉ kiện đã chấp nhận đổi nhận giữ; phần thiếu có hồ sơ riêng |
| AC-02 | Một kiện có hồ sơ mở, kiện kia được phép giao riêng | Luồng kiện kia không tự bị chặn ngoài phạm vi quyết định |
| AC-03 | POD tham chiếu kiện/lần giao khác | Không chấp nhận kết quả đang xét; giữ tệp và lý do không dùng |
| AC-04 | Cùng sự kiện gửi lại, nội dung không đổi | Không tăng lần giao, số thu hoặc số hồ sơ |
| AC-05 | Cùng mã sự kiện nhưng nội dung thay đổi | Tạo yêu cầu xử lý xung đột, không thay bản cũ âm thầm |
| AC-06 | POD hợp lệ đến muộn sau báo cáo chốt | Lưu giờ sự việc và giờ chấp nhận riêng; báo cáo mới có quan hệ với bản cũ |
| AC-07 | Quét xuất cũ tới sau giao thành công | Bổ sung lịch sử, không làm lùi kết quả được xác nhận |
| AC-08 | Giao hợp lệ, nộp tiền thấp hơn thực thu | Giữ kết quả giao; chênh tiền có chủ hồ sơ và căn cứ riêng |
| AC-09 | Quá hạn phản hồi nhưng chưa có chứng cứ mới | Chuyển cấp đến người cụ thể; không kết luận thất lạc/thành công tự động |
| AC-10 | Quyết định đã duyệt nhưng chặn vận hành chưa gỡ | Hồ sơ chưa coi hoàn tất các việc theo sau; phát sinh nhiệm vụ gỡ chặn |
| AC-11 | Chứng cứ mới phủ định kết luận hồ sơ đã đóng | Đánh giá mở lại có liên kết quyết định cũ và mới |
| AC-12 | Một nhóm người được xem chứng từ | Chỉ thấy thông tin cần cho vai trò, không lộ dữ liệu người nhận ngoài phạm vi |

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả vận hành | Cách sửa |
|---|---|---|
| Cho toàn đơn về “chờ xác minh” vì một kiện thiếu POD | Giấu phần đã giao; chặn các công việc không liên quan | Tách phạm vi kiện, kết luận đang xét và trạng thái tổng hợp |
| Ghi người giữ gần nhất là vị trí chắc chắn hiện tại | Điều phối tìm nhầm nơi, bỏ qua khả năng đã di chuyển | Gắn nhãn “được xác nhận gần nhất”, giữ khai báo và quan sát mới riêng |
| Đóng hồ sơ ngay khi tìm ra nguyên nhân | Chặn xuất, tiền thiếu hoặc yêu cầu bàn giao còn treo | Theo dõi quyết định và hoàn tất hành động theo sau tách biệt |
| Chọn nguồn đúng theo một bảng ưu tiên cố định | Dùng bằng chứng đúng nhưng trả lời sai câu hỏi | Xét nguồn, phạm vi, loại kết luận và thẩm quyền trong từng quy tắc |
| Quá hạn tự chuyển thành mất hoặc đã giao | Sản sinh kết quả không có chứng cứ | Chuyển cấp, giữ trạng thái chưa kết luận và người chịu trách nhiệm xử lý |
| Xóa POD/sự kiện sai để chỉ còn bản đúng | Không tái dựng được quyết định hoặc báo cáo đã phát hành | Lưu bản gốc cùng quyết định bác/sửa, tham chiếu bản thay thế |
| Sửa thực thu cho bằng tiền nộp | Che thiếu nộp và làm sai nghĩa vụ COD | Đối chiếu khoản thu–đợt nộp, mở chênh lệch; sửa chỉ theo chứng cứ được duyệt |
| Chấp nhận dữ liệu đến sau mà không xét mốc phát sinh | Kết quả đã giao quay về đang vận chuyển | Phân loại bản tin muộn, kiểm quan hệ và giữ kết quả có căn cứ mạnh phù hợp |

## Bài thực hành

Các tình huống dưới đây độc lập với VD-391 và độc lập với nhau. Không cộng hàng hoặc tiền giữa các bài.

### Bài 1 — Nhận một bao chưa phải kiểm từng kiện

X bàn giao bao B-51 được khai chứa K-51A, K-51B, K-51C. Y ký nhận bao với niêm phong S-51 nguyên vẹn lúc 08:00, nhưng biểu mẫu quy định chữ ký này chỉ xác nhận nhận một bao theo niêm phong. Lúc 08:20 mở kiểm, Y có K-51A/K-51B, chưa thấy K-51C. X yêu cầu ghi nhận đủ ba kiện dựa vào chữ ký 08:00.

**Yêu cầu:** viết kết luận được phép tại 08:00 và 08:20; xác định câu hỏi của hồ sơ xác minh; nêu hai loại bằng chứng cần bổ sung và một biện pháp vận hành có phạm vi. Không kết luận ai làm mất K-51C.


### Bài 2 — Báo cáo giao đến muộn và tiền thiếu nộp

K-62 có COD 420.000 đồng. Lần LG-62-01 giao tại 13:40, thiết bị ngoại tuyến. Đến 15:00 hệ thống chỉ nhận báo giao nhưng chưa có POD và khoản thu hợp lệ. Lúc 16:00 bộ hồ sơ đúng kiện/lần giao được kiểm nhận, xác nhận POD tại 13:40 và thu 420.000. Quỹ nhận 410.000 lúc 16:20, cùng phạm vi khoản thu. Không có phí được khấu trừ hoặc khoản chuyển trả chủ hàng trong dữ kiện.

**Yêu cầu:** lập hai dòng kết luận tại 15:10 và 16:30; tính tiền thiếu nộp; chỉ rõ hồ sơ nào có thể đóng và việc nào còn mở. Viết hai tiêu chí nghiệm thu để ngăn báo cáo gửi lặp làm tăng COD và ngăn chênh tiền đảo kết quả giao.


### Bài 3 — Chứng cứ mới sau khi hồ sơ đã đóng

Hồ sơ XM-73 đã đóng lúc 11:00 với kết luận Y nhận K-73 trong BG-73 lúc 09:30. Lúc 13:00 xuất hiện tệp gốc có xác nhận của Y cho K-74, trong khi bản nhập trước đó ánh xạ nhầm K-73. K-73 đang có kế hoạch giao, chưa xuất khỏi Y theo dữ kiện hệ thống. Kho X và Y chưa hoàn tất kiểm thực tế. Người nhập dữ liệu đề nghị xóa tệp cũ, đổi mã trên bản xác nhận và giữ hồ sơ đã đóng để khỏi chậm tuyến.

**Yêu cầu:** mô tả điều kiện mở lại và kiểm soát tạm, liệt kê các kết luận không còn được dùng nguyên trạng, người cần tham gia và thông tin phải giữ trong lịch sử. Thiết kế một đầu ra sau khi xác minh theo hai nhánh: tìm thấy K-73 tại Y; hoặc chưa xác định được K-73.


### Bài 4 — Một hồ sơ đủ căn cứ, việc theo sau vẫn còn mở

Đơn DH-84 có hai kiện được phép xử lý riêng: K-84A với COD 270.000 đồng và K-84B với COD 280.000 đồng. Mọi mốc cùng một ngày UTC+07, là mốc dữ liệu đã được kiểm nhận trừ khi ghi khác. Quy tắc giả định: chủ hồ sơ phải chuyển cấp ngay sau hạn nếu câu hỏi chưa đủ căn cứ, không tự coi im lặng là chấp nhận.

- 10:00, X khai đã giao cả hai kiện; Y chỉ xác nhận nhận A. XM-NHAN-B do điều phối X phụ trách, hạn 10:30, hỏi riêng việc Y nhận K-84B.
- 10:05, ảnh mã B ở cửa nhận Y được lưu; ảnh chỉ chứng minh một quan sát, chưa phải xác nhận nhận giữ.
- 10:20, quản lý ca Y có thẩm quyền xác nhận nhận đúng K-84B, biểu mẫu nêu nhận giữ nhưng bao bì móp và chưa kiểm bên trong. Chủ hồ sơ kiểm chữ ký/phạm vi đạt, kết luận việc nhận giữ đã đủ căn cứ; lệnh chặn xuất vì thiếu xác nhận nhận giữ vẫn chưa được gỡ.
- XM-HONG-B được mở riêng, quản lý ca Y phụ trách kiểm tình trạng và xin quyết định xử lý trước 10:45; đến mốc chốt vẫn chưa có kết quả. Chính sách yêu cầu giữ B để kiểm hỏng, không giữ A vì hồ sơ này.
- 10:25, bản xác nhận 10:20 được gửi lại nguyên nội dung. 11:00, A có POD hợp lệ trong LG-A-84 và khoản thực thu 270.000 đồng; B chưa được giao và chưa thu COD. 11:40, bản quét X xuất B lúc 09:50 tới muộn.
- 12:00, quỹ xác nhận nộp 265.000 đồng áp riêng vào khoản thu A; không có khấu trừ được duyệt. XM-TIEN-A do đối soát Q phụ trách, hạn phản hồi 12:30; chưa có khoản bổ sung hoặc quyết định điều chỉnh.

**Yêu cầu:** tại mốc **12:10**, lập bảng ba hồ sơ với câu hỏi, kết luận đã có, việc còn mở, chủ xử lý, hạn và hành động chuyển cấp. Chỉ ra lệnh chặn nào phải gỡ hoặc còn giữ, tổng COD thực thu/quỹ nhận/chênh lệch, và viết ba tiêu chí nghiệm thu cho gửi lại, bản tin muộn và đóng việc sau quyết định. Không kết luận nguyên nhân bao bì móp hay trách nhiệm bồi thường.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1 — Nhận bao và kiểm nội dung:** chữ ký 08:00 xác nhận nhận bao theo điều kiện đã nêu, không tự chứng minh nội dung đủ. Tại 08:20 có kết quả kiểm hai kiện và một phần thiếu đang xác minh. Cần đối chiếu phiên bản danh sách đóng bao, chứng cứ đóng/niêm phong và kiểm mở bao có người thực hiện. Có thể cho hai kiện đã kiểm đi tiếp nếu chính sách cho phép và giữ hồ sơ thiếu của K-51C; phải ghi rõ quyết định, không tự mặc định được tách. Câu hỏi hồ sơ là K-51C có được đóng trong B-51 ở lần niêm phong S-51 và có bằng chứng nhận đúng phạm vi nào. Biện pháp tạm phải do người có quyền chốt: bảo toàn bao/niêm phong và chứng cứ mở kiểm; hai kiện đã kiểm chỉ đi tiếp khi có quyết định cho tách, vì nhận bao và nhận đủ nội dung không cùng mức xác nhận.

2. **Bài 2 — Hai mốc báo cáo và tiền:** tại 15:10, báo giao chưa đủ căn cứ, không cộng 420.000 vào thực thu được chấp nhận. Tại 16:30 có thể chấp nhận giao tại 13:40 với mốc kiểm nhận 16:00; thực thu 420.000, quỹ nhận 410.000, chênh 10.000. Hồ sơ POD có thể đóng sau các việc theo quyết định; chênh nộp vẫn mở nếu chưa có xử lý. Không suy ra chủ hàng đã nhận tiền và không đếm lại khoản thu khi cùng kết quả được gửi lần nữa. Hai tiêu chí có thể nghiệm thu: (a) gửi lại cùng báo cáo LG-62-01 không tạo khoản thu thứ hai hoặc tăng tổng 420.000; (b) xác nhận quỹ nhận 410.000 tạo hồ sơ chênh 10.000, không thu hồi POD hợp lệ. Hồ sơ chứng cứ giao chỉ đóng khi quyết định và các việc theo sau của nó hoàn tất; hồ sơ tiền có đầu mối thu bổ sung/xử lý theo thẩm quyền riêng.

3. **Bài 3 — Mở lại có căn cứ:** tệp gốc mâu thuẫn trực tiếp với phạm vi kết luận, nên cần đánh giá mở lại, lưu quan hệ với quyết định 11:00 và không xuất dựa trên danh tính chưa được xác minh. Không coi “chưa xuất” là chứng minh kiện hiện có ở Y. Nếu tìm thấy, ghi quan sát và xác nhận nhận giữ hợp lệ với mốc thật, không sửa hồi tố tệp thành K-73. Nếu chưa xác định, giữ công việc tìm hàng/chuyển cấp có người nhận; không biến kết quả nhận K-74 thành kết quả của K-73. Bản nhập sai, tệp gốc, người duyệt và báo cáo bị ảnh hưởng phải nối được trong lịch sử. Người duyệt kết luận cũ, quản lý kho X/Y và chủ hồ sơ cần xác nhận phạm vi ảnh hưởng; nếu kết quả đã đến điều phối hoặc báo cáo thì giao người cập nhật các bản dẫn xuất đó. Đầu ra nhánh tìm thấy gồm mã K-73, địa điểm/người kiểm, mốc quan sát thật, căn cứ nhận giữ mới và quyết định cho xuất; nhánh chưa tìm thấy giữ kết luận nhận Y đang bị xét lại, lệnh không xuất theo nhận diện tranh chấp và hạn/chủ công việc tìm tiếp. Không đổi mã của bằng chứng K-74 để giải quyết hồ sơ K-73.

4. **Bài 4 — Kết luận và việc theo sau:** bảng tại 12:10 như sau.

   | Hồ sơ | Câu hỏi và kết luận được chấp nhận | Việc còn mở, chủ xử lý và hạn | Hành động tại 12:10 |
   |---|---|---|---|
   | XM-NHAN-B | Y đã nhận giữ đúng K-84B tại 10:20; không xác nhận bên trong nguyên vẹn | Điều phối X hoàn tất việc gỡ lệnh chặn do thiếu xác nhận; hạn cung cấp căn cứ ban đầu 10:30 đã được đáp ứng | Không chuyển cấp vì thiếu bằng chứng nhận giữ nữa; giao người thực hiện/xác nhận gỡ chặn lỗi thời, chưa đánh dấu mọi việc hoàn tất khi lệnh còn bật |
   | XM-HONG-B | Bao bì móp đã được ghi; tình trạng bên trong/nguyên nhân chưa kết luận | Quản lý ca Y kiểm tình trạng và xin quyết định, hạn 10:45 | Đã quá hạn nên chuyển cấp có người nhận ngay, giữ B theo chính sách kiểm hỏng; không chặn A hoặc suy ai gây hỏng |
   | XM-TIEN-A | Thực thu A 270.000, quỹ nhận 265.000, chênh nộp 5.000 | Đối soát Q yêu cầu bổ sung/giải trình trước 12:30 | Chưa tới hạn tại 12:10, giữ công việc mở và theo dõi; không chuyển cấp vì quá hạn, không giảm thực thu hoặc đảo POD A |

   Tổng thực thu được chấp nhận **270.000 đồng**, quỹ đã nhận **265.000 đồng**, chênh **5.000 đồng**; 280.000 của B chưa thu nên không tính là tiền thiếu nộp. Không có dữ kiện chuyển trả chủ hàng. Gỡ lệnh chặn thiếu xác nhận không đồng nghĩa được xuất B: lệnh giữ kiểm hỏng vẫn còn hiệu lực và phải có căn cứ kết thúc riêng.

   Ba tiêu chí nghiệm thu: (a) gửi lại bản 10:20 chỉ bổ sung dấu vết gửi, không tạo lần nhận/hồ sơ mới; (b) bản xuất 09:50 đến 11:40 bổ sung lịch sử, không kéo B từ Y về X; (c) hồ sơ nhận giữ có quyết định đủ căn cứ nhưng còn hành động gỡ chặn chưa xác nhận phải hiển thị việc theo sau còn mở, không âm thầm bỏ cả lệnh giữ do hỏng. Ba tiêu chí tách hiệu lực quyết định và hoàn tất thao tác, tránh mở lại câu hỏi nhận giữ đã có đáp án chỉ vì một ngoại lệ khác còn tồn tại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “bên giữ được xác nhận gần nhất là X” khác với “kiện chắc chắn đang ở X”?
2. Tại sao một ảnh có mã kiện đúng vẫn có thể không đủ để kết luận bên nhận đã chấp nhận nhận giữ?
3. Hồ sơ có được tự đóng khi hết hạn mà bên còn lại không phản hồi không? Hành động phù hợp là gì?
4. Khi POD hợp lệ đến muộn, phải giữ riêng những mốc nào để giải thích báo cáo trước và sau?
5. Đã xác định thiếu nộp COD nhưng chưa nhận tiền bổ sung thì có thể coi nghĩa vụ tiền hoàn tất không?
6. Một chứng cứ mới khác với bản gửi lại cùng sự kiện ở điểm nào đối với hồ sơ đang mở hoặc đã đóng?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Câu đầu nói giới hạn căn cứ được chấp nhận, câu sau khẳng định vị trí thực tế hiện tại. Kiện có thể đã di chuyển nhưng chứng từ chưa đồng bộ; phải dùng khai báo, quan sát và kiểm thực tế để xác minh thay vì điều phối theo một điều chưa được chứng minh.
2. Ảnh chứng minh một quan sát theo phạm vi của nó, chưa chắc có ý chí/thẩm quyền chấp nhận nhận giữ hoặc kiểm đủ hàng. Cần xác nhận đúng lần bàn giao, bên nhận, phạm vi kiện và điều kiện dịch vụ; ảnh không tự biến thành biên bản nhận đủ.
3. Không. Hết hạn là điều kiện chuyển cấp đến người cụ thể, giữ câu hỏi chưa đủ căn cứ và kiểm soát tạm phù hợp; im lặng không chứng minh hàng mất, đã giao hay đã được nhận giữ.
4. Giữ giờ sự việc giao xảy ra, giờ nhận POD và giờ kiểm/chấp nhận kết luận; lưu mốc dữ liệu của từng báo cáo. Nhờ đó có thể giải thích báo cáo trước thiếu căn cứ và báo cáo sau chấp nhận giao ở giờ thực tế, không sửa lịch sử như thể đã biết sớm hơn.
5. Không. Đã chứng minh chênh lệch chỉ giải quyết câu hỏi số tiền lệch; nghĩa vụ xử lý còn cần khoản bổ sung hoặc quyết định hợp lệ và xác nhận việc theo sau. POD và kết quả giao cũng không bị đảo chỉ để làm cân tiền.
6. Bản gửi lại không đổi nội dung chỉ thêm dấu vết tiếp nhận, không tạo hồ sơ hoặc hiệu lực mới. Chứng cứ mới có thể bổ sung, thay đổi phạm vi kết luận hoặc phủ định quyết định trước; phải được kiểm và liên kết, đánh giá mở lại nếu hồ sơ đã đóng, chứ không mặc nhiên ghi đè.

</details>

## Checklist nghiệm thu

- [ ] Câu hỏi xác minh chỉ rõ kiện, lần bàn giao/lần giao hoặc khoản thu, không chỉ ghi mã đơn chung.
- [ ] Khai báo các bên, kết luận đã chấp nhận và điều chưa biết được hiển thị tách biệt.
- [ ] Bên nhận giữ gần nhất không bị trình bày như vị trí thực tế chắc chắn khi đang tranh chấp.
- [ ] Mỗi hồ sơ có chủ xử lý, bằng chứng phải bổ sung, hạn phản hồi và người tiếp nhận chuyển cấp.
- [ ] Lệnh chặn/cho đi tiếp có phạm vi, người duyệt và điều kiện gỡ riêng; không lan sang kiện không liên quan.
- [ ] Bản tin gửi lại không tạo lượt giao, khoản thu hoặc hồ sơ xác minh trùng; cùng mã khác nội dung được xử lý xung đột.
- [ ] POD đúng kiện và lần giao mới được chấp nhận; tệp gắn nhầm vẫn có dấu vết bị bác/sửa.
- [ ] Sự việc đến muộn giữ giờ xảy ra, giờ biết/chấp nhận và liên kết phiên bản báo cáo, không làm lùi trạng thái theo thứ tự tải lên.
- [ ] Chênh COD được đối chiếu đúng khoản thu/đợt nộp và có công việc riêng, không điều chỉnh mất kết quả giao để cân số.
- [ ] Đóng/mở lại hồ sơ giữ quyết định và chứng cứ cũ; mọi việc theo sau hoặc lệnh chưa gỡ vẫn có người phụ trách.

## 9. Ghi nhớ khi vận hành hàng chờ xác minh

Mỗi hồ sơ phải trả lời được: **đang xác minh điều gì, cho phần hàng/tiền nào, căn cứ nào đã được chấp nhận, còn thiếu gì, ai làm tiếp và khi nào chuyển cấp**. Nếu không trả lời được, nhãn chờ xác minh chỉ làm phần tồn đọng khó nhìn hơn.

Giữ ranh giới giữa điều chưa biết và điều đã xảy ra; giữa nhận giữ được xác nhận gần nhất với vị trí thực tế đang tranh chấp; giữa giao thành công và hoàn thành nghĩa vụ tiền. Khi có chứng cứ mới, thay đổi kết luận đúng phạm vi và giữ lý do để giải thích được cả báo cáo cũ lẫn báo cáo mới. Không dùng hết hạn, bản tin mới nhất hoặc nhu cầu làm cân số liệu để thay bằng chứng.

## Tài liệu tham khảo

- [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/): tra cứu mô hình sự kiện, thời điểm phát sinh/ghi nhận và cơ chế khai báo sai sót. Tài liệu không quy định trạng thái chờ xác minh, COD hoặc thời hạn phản hồi giả định của bài.
- [GS1 — EPCIS and CBV Linked Data Model: ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent): đối chiếu các thành phần mô tả đối tượng, bối cảnh và dấu vết sửa sai khi xây dựng câu hỏi xác minh sự kiện; không suy trách nhiệm pháp lý từ schema.
- [GS1 — EPCIS Workbench FAQ](https://epcisworkbench.gs1.org/ui/faq): tra cứu cách nhìn sự kiện lỗi và sự kiện hiệu chỉnh mà vẫn giữ quan hệ với thông tin gốc; bài học dùng quy trình nghiệp vụ minh họa riêng, không yêu cầu triển khai EPCIS.
