# Xử lý sửa đồng thời và ngăn phiên bản cũ ghi đè bản đã duyệt

> **Trọng tâm bài học:** Đặc tả cách giữ đúng bản kết quả đã duyệt khi nhiều người cùng sửa nháp hoặc cùng đề nghị điều chỉnh trên một bản nền. **Nguyên tắc cốt lõi:** Chỉ chấp nhận thay đổi khi quyền, trạng thái, bản nền và ảnh chụp nội dung vẫn khớp tại điểm ghi nhận quyết định; gặp xung đột phải giữ bản có hiệu lực và đối chiếu có trách nhiệm, không ghi đè hoặc hợp nhất ngầm.

## Mục tiêu học tập

- Phân biệt bản kết quả có hiệu lực, bản nền, lần sửa nháp và ảnh chụp được trình trong một yêu cầu điều chỉnh.
- Xác định điều kiện chấp nhận hoặc chuyển đối chiếu tại các bước lưu, trình và duyệt khi có thay đổi xen vào.
- Mô tả luồng so sánh ba phía và quyết định mới có thể truy nguyên đến đúng nội dung được duyệt.
- Viết tiêu chí chấp nhận cho nháp cũ, đề nghị cùng bản nền, quyền bị thu hồi và hành động chưa rõ kết quả.
- Kiểm chứng bản thực tế đã giao, quan hệ thay thế và phạm vi người được xem mà không làm lộ dữ liệu ngoài quyền.
- Đối soát phần người bệnh chịu, phần bảo hiểm chịu và tiền thực nhận độc lập với số phiên bản kết quả.

## 1. Phạm vi nghiệp vụ

Trong quy trình trả và điều chỉnh kết quả, nhiều nhân sự có thể cùng mở một phiếu: người lập yêu cầu điều chỉnh, người rà soát và người được phân quyền duyệt. Nếu một người lưu dữ liệu đã mở từ trước sau khi người khác hoàn tất điều chỉnh, thông tin mới có thể bị mất hoặc trạng thái đã duyệt bị trả ngược về trạng thái cũ.

Bài học tập trung vào cách BA mô tả quyền quyết định, phiên bản làm căn cứ, luồng đối chiếu và bằng chứng chấp nhận thay đổi. Người học cần xác định được yêu cầu nào còn hợp lệ, ai được xử lý xung đột và bản nào đang có hiệu lực để chuyển giao. Đây là phân tích vận hành cơ sở y tế, không trình bày lại kỹ thuật BA nền tảng.

> **Ranh giới:** Toàn bộ mã, nhân sự, nội dung ghi chú, số tiền và diễn biến dưới đây đều giả lập. Chỉ dùng các trường hành chính như ghi chú giao nhận, mã yêu cầu, người duyệt và kênh trả đã được phép. Không đánh giá nội dung chuyên môn của kết quả, không có hướng dẫn chẩn đoán, điều trị, phương pháp xét nghiệm, khai thác lỗ hổng hoặc tái hiện sự cố bảo mật.

Chính sách trong ví dụ là một phương án thiết kế nghiệp vụ để học và thảo luận. Cơ sở thực tế cần xác nhận chính sách phê duyệt, lưu trữ và công bố phù hợp với quy định áp dụng trước khi triển khai.

## 2. Xác định đúng đối tượng đang bị thay đổi

Không thể ngăn ghi đè nếu yêu cầu chỉ nói chung rằng “khóa hồ sơ người bệnh”. Một hồ sơ có nhiều lịch hẹn, lượt khám, chỉ định và kết quả. Phạm vi kiểm soát phải đủ nhỏ để không chặn công việc không liên quan, nhưng đủ rõ để bảo vệ đúng bản đã duyệt.

| Đối tượng | Mã giả lập | Vai trò trong bài |
|---|---|---|
| Hồ sơ người bệnh | NB-019 | Định danh người bệnh; không phải một phiên bản kết quả |
| Lịch hẹn | LH-051 | Giữ chỗ phục vụ tiếp nhận; sửa lịch hẹn không tạo bản kết quả mới |
| Lượt khám | LK-083 | Ngữ cảnh phục vụ phát sinh từ tiếp nhận; không đồng nhất với lịch hẹn |
| Chỉ định dịch vụ | CD-271 | Ghi nhận dịch vụ được yêu cầu trong lượt khám |
| Kết quả logic | KQ-204 | Đối tượng có dòng phiên bản được điều chỉnh trong bài |
| Bản kết quả có hiệu lực | KQ-204/R03 | Bản cụ thể đã được duyệt, đang được dùng để trả kết quả |
| Yêu cầu điều chỉnh | DC-A, DC-B | Từng đề nghị sửa, có người chịu trách nhiệm và lý do riêng |
| Lần sửa của bản nháp | DC-A/d1, DC-A/d2 | Phân biệt các lần lưu trong cùng một yêu cầu, chưa có giá trị thay thế R03 |
| Quyết định duyệt | QD-501 | Bằng chứng ai duyệt chính xác bản nháp nào, trên căn cứ nào |

KQ-204 giữ nguyên liên kết tới CD-271, LK-083 và NB-019 trong toàn bộ tình huống. Đổi người nhận hoặc ghi chú giao nhận không được âm thầm chuyển kết quả sang một chỉ định khác. Nếu phát hiện nhầm liên kết định danh, cần chuyển sang quy trình xác minh liên kết có thẩm quyền; không coi đó là một cách giải quyết xung đột thông thường.

Tương tự, hai lịch hẹn trùng nhau không có nghĩa hai kết quả là cùng một đối tượng. Gộp hồ sơ người bệnh trùng cần quyết định xác minh riêng, quan hệ trước/sau và nhật ký; không được tự động gộp các dòng phiên bản kết quả chỉ vì hồ sơ người bệnh đã được gộp.

## 3. Ba lớp thông tin cần tách biệt

### 3.1. Bản đã duyệt, bản nháp và quyết định duyệt

**Bản đã duyệt** là ảnh chụp nội dung được chấp nhận tại một quyết định cụ thể. Trong mô hình bài học, không sửa trực tiếp ảnh chụp này. Khi cần điều chỉnh, tạo bản kế tiếp và giữ bản trước để truy nguyên.

**Bản nháp** là đề xuất đang làm việc. Nhiều yêu cầu điều chỉnh có thể cùng tham chiếu một bản nền; việc tồn tại song song chưa phải lỗi. Xung đột xuất hiện khi một hành động muốn lưu, trình hoặc duyệt dựa trên thông tin không còn đáp ứng điều kiện của hành động đó.

**Quyết định duyệt** gắn với đúng ảnh chụp bản nháp, mã lần sửa và bản có hiệu lực làm căn cứ. Duyệt DC-A/d2 không đồng nghĩa duyệt mọi nội dung DC-A có thể được sửa thêm về sau.

Trong bài, hành động “duyệt” bao gồm xác lập bản mới có hiệu lực cho việc trả kết quả. Việc gửi thông báo hoặc chuyển tài liệu đến từng bên là luồng giao nhận riêng. Nếu cơ sở tách “duyệt” và “công bố” thành hai bước, phải mô tả thêm cổng kiểm tra tại bước công bố, trạng thái chờ và cách xử lý khi có một quyết định khác xen vào; không suy rộng mô hình hai bước từ ví dụ này.

### 3.2. Hai loại mã phiên bản

| Khái niệm | Ví dụ | Câu hỏi được trả lời |
|---|---|---|
| Bản kết quả làm nền | R03 | Đề nghị này được soạn dựa trên bản đã duyệt nào? |
| Bản kết quả đang có hiệu lực | R04 | Hiện tại hệ thống phải trả bản nào cho người có quyền? |
| Lần sửa của bản nháp | DC-B/d2 | Người lưu hoặc duyệt đã xem đúng nội dung nháp mới nhất chưa? |

Có hai rủi ro khác nhau: hai người sửa cùng một bản nháp làm mất công của nhau; hoặc hai yêu cầu khác nhau cùng dựa trên R03 nhưng một yêu cầu đã làm R04 có hiệu lực. Chỉ kiểm tra một trong hai loại mã sẽ bỏ sót rủi ro còn lại.

Các nhãn R03, R04, d1, d2 được sắp số cho dễ học. Trong hệ thống thực, mã phiên bản có thể không phải số tăng dần; hợp đồng nghiệp vụ cần so khớp danh tính phiên bản, không tự suy rằng chuỗi có số lớn hơn là bản hợp lệ hơn. HL7 FHIR R4 mô tả cập nhật có nhận biết phiên bản để tránh mất thay đổi khi nhiều bên cập nhật cùng tài nguyên. Bài này vận dụng nguyên tắc đối chiếu phiên bản, không quy định giao diện tích hợp. [HL7 FHIR R4, Managing Resource Contention](https://hl7.org/fhir/R4/http.html#concurrency)

### 3.3. Dấu thời gian không thay thế mã phiên bản

Thời điểm mở, thời điểm lưu và thời điểm duyệt giúp giải thích diễn biến. Chúng không tự chứng minh nội dung đã được xem hoặc phê duyệt. Hai thao tác có thể được hiển thị trong cùng một phút; một màn hình mở muộn cũng có thể nhận dữ liệu cũ.

Vì vậy, tiêu chí “chấp nhận thao tác có thời gian mới nhất” không đủ. Phải trả lời được: thao tác này biết đến bản nền nào, biết đến lần sửa nháp nào và có còn quyền tại thời điểm được chấp nhận không?

## 4. Những điều kiện luôn phải giữ đúng

Các điều kiện sau là chính sách giả lập của cơ sở trong bài, không phải trích nguyên văn từ một tiêu chuẩn:

1. **Một bản đang có hiệu lực cho một kết quả logic.** KQ-204 không đồng thời được đánh dấu có hiệu lực ở cả R03 và R04. Bản cũ vẫn được giữ trong lịch sử có phân quyền.
2. **Không ghi đè bản đã duyệt.** Điều chỉnh được chấp nhận tạo bản kế tiếp, có liên kết tới bản bị thay thế và yêu cầu điều chỉnh nguồn.
3. **Bản nền phải còn phù hợp.** Muốn trình hoặc duyệt đề nghị dựa trên R03 thì phải đối chiếu R03 với bản đang có hiệu lực. Nếu hiện tại là R04, phải đối chiếu lại trước khi trình tiếp.
4. **Cùng một nháp không nhận lưu mù.** Lưu dựa trên DC-A/d1 chỉ được chấp nhận nếu lần sửa hiện hành vẫn là d1 và nháp còn cho phép sửa. Nếu người khác đã tạo d2, giữ d2 và yêu cầu đối chiếu.
5. **Duyệt đúng nội dung đã xem.** Quyết định phải gắn với bản nháp cố định đang chờ duyệt. Thay đổi nội dung sau khi trình cần rút về, tạo lần sửa mới và trình lại.
6. **Chỉ kiểm tra trước khi bấm là chưa đủ.** Điều kiện về quyền, trạng thái, bản nền và lần sửa nháp phải còn đúng tại điểm quyết định được ghi nhận. Hai quyết định tranh chấp không thể cùng thành công trên cùng bản nền cũ.
7. **Từ chối không làm mất dữ liệu đã được chấp nhận.** Không đổi con trỏ bản có hiệu lực, không xóa bản đã duyệt, không biến nháp xung đột thành bản chính thức.
8. **Giao nhận có danh tính phiên bản.** Tài liệu hoặc thông báo phải chỉ rõ đang nói về bản nào; tình trạng đã gửi không được đánh đồng với đã nhận hoặc đã đọc.
9. **Quyền và tài chính không được suy ra từ việc điều chỉnh.** Có quyền lập nháp không có nghĩa có quyền duyệt, mở rộng người nhận, hủy dịch vụ hay hoàn tiền.

Nếu thao tác gặp lỗi và chưa biết quyết định đã được ghi nhận hay chưa, trạng thái trả cho người dùng phải thể hiện “đang xác minh kết quả xử lý”. Không nên kết luận ngay “chưa duyệt” rồi tạo một yêu cầu khác để làm lại.

## 5. Vai trò, quyền và phạm vi dữ liệu

| Vai trò giả lập | Được thực hiện trong ví dụ | Không được tự thực hiện |
|---|---|---|
| Nhân sự A/B được phân công | Mở bản trong phạm vi công việc; tạo, sửa nháp của yêu cầu được giao; trình yêu cầu | Sửa trực tiếp bản đã duyệt; tự cấp quyền xem cho người khác |
| Điều phối viên đối chiếu | Đọc các phần được cấp quyền, tổ chức so sánh và ghi nhận phương án xử lý | Tự duyệt vì đã xử lý xung đột, nếu không có vai trò duyệt |
| Người duyệt Q | Xem căn cứ và ảnh chụp được trình; chấp thuận hoặc trả lại theo phân quyền | Duyệt nội dung chưa xem; bỏ qua xung đột bằng quyền quản trị |
| Bộ phận trả kết quả | Chuyển đúng phiên bản được phép đến đúng người nhận được xác minh | Phát hành nháp; dùng tài liệu cũ như bản đang có hiệu lực |
| Thu ngân/đối soát | Xem mã dịch vụ, trạng thái liên quan và thông tin tài chính cần thiết | Sửa nội dung kết quả, duyệt điều chỉnh hoặc hoàn tiền không có căn cứ |
| Người nhận hợp lệ | Nhận bản được cấp phép và thông tin thay thế cần thiết | Xem các nháp hoặc nhật ký nội bộ chỉ vì đã nhận một bản kết quả |

Ví dụ áp dụng tách người lập và người duyệt: A không tự duyệt yêu cầu do A lập. Đây là lựa chọn kiểm soát nội bộ của tình huống, cần được cơ sở xác nhận. Quyền cần được kiểm tra lại khi ghi nhận hành động, kể cả khi màn hình đã mở trước lúc điều chuyển công tác hoặc thu hồi phân công.

Màn hình so sánh không được trở thành cách mở rộng quyền truy cập. Nếu B không có quyền xem một phần dữ liệu, hệ thống chỉ nêu rằng có thay đổi cần người có thẩm quyền đối chiếu; không đưa nội dung bị hạn chế vào thông báo xung đột, bản tải xuống tạm hoặc nhật ký phổ thông.

## 6. Luồng xử lý đề xuất

### 6.1. Mở và lưu nháp

Khi tạo DC-A, ghi nhận mã KQ-204, bản nền R03, người lập, lý do hành chính và phạm vi trường dự kiến thay đổi. Mỗi lần lưu phải biết lần sửa nháp mà người lưu đã đọc.

Nếu một bên khác đã thay đổi nháp, hệ thống không tự lấy nội dung lưu sau đè lên nội dung lưu trước. Phần đang nhập có thể được giữ trong vùng nháp riêng theo chính sách lưu trữ và quyền truy cập, nhưng phải ghi rõ chưa được hợp nhất và chưa được chấp nhận.

Nếu bản chính đã đổi từ R03 sang R04, cơ sở có thể cho giữ đề xuất như tài liệu làm việc. Trong mô hình bài này, đề xuất đó được đánh dấu cần đối chiếu, không được tiếp tục trình/duyệt trên nền R03. Không đổi nhãn bản nền thành R04 nếu chưa có đối chiếu thực sự.

### 6.2. Trình và đóng băng nội dung

Khi trình, kiểm tra bản nền, lần sửa nháp, trạng thái và quyền. Hệ thống ghi nhận ảnh chụp cố định của đề nghị. Trong lúc chờ duyệt, nội dung này không được sửa tại chỗ.

Muốn thay đổi sau khi trình, người có quyền rút yêu cầu về nháp theo quy trình. Ảnh chụp cũ và sự kiện rút vẫn được giữ. Bản được trình lại phải có danh tính khác để người duyệt không nhầm rằng lần xem trước còn đủ căn cứ.

### 6.3. Duyệt và xác lập bản có hiệu lực

Người duyệt nhìn thấy bản nền, bản có hiệu lực hiện tại, nội dung đề xuất và các khác biệt được phép xem. Quyết định chỉ thành công nếu tại điểm ghi nhận:

- Yêu cầu vẫn đang chờ duyệt và đúng ảnh chụp đã được xem.
- Bản nền vẫn là bản có hiệu lực dùng làm căn cứ.
- Người duyệt còn đủ quyền và điều kiện tách vai trò được đáp ứng.
- Không có quyết định khác đã làm thay đổi các điều kiện trên.

Khi thành công, kết quả nghiệp vụ phải nhất quán: có quyết định duyệt, có bản mới, có quan hệ thay thế và chỉ có một bản có hiệu lực. Nếu không thể hoàn thành trọn bộ, không được trả trạng thái “đã duyệt thành công” với dữ liệu chỉ ghi nhận được một phần. Cách bảo đảm kỹ thuật do nhóm triển khai lựa chọn; BA chịu trách nhiệm mô tả kết quả quan sát được và cách đối soát khi chưa xác định được kết quả.

### 6.4. Đối chiếu khi có thay đổi xen vào

```mermaid
flowchart TD
    A[Đề nghị dựa trên bản nền] --> B[Đối chiếu quyền, trạng thái và phiên bản]
    B --> C{Còn đủ điều kiện?}
    C -- Có --> D[Trình ảnh chụp cố định]
    D --> E[Kiểm tra lại tại điểm ghi nhận duyệt]
    E --> F{Điều kiện vẫn đúng?}
    F -- Có --> G[Tạo bản mới có hiệu lực và lưu quyết định]
    F -- Không --> H[Dừng duyệt và đưa vào đối chiếu]
    C -- Không --> H
    H --> I[So sánh bản nền, bản hiện tại và đề xuất]
    I --> J{Còn cần thay đổi?}
    J -- Có --> K[Lập đề xuất mới trên bản hiện tại]
    K --> B
    J -- Không --> L[Đóng yêu cầu với lý do, giữ lịch sử]
    G --> M[Chuyển giao đúng bản và theo dõi xác nhận]
```

Đối chiếu cần ba phía: bản nền cho biết người sửa đã thấy gì; bản hiện tại cho biết người khác đã thay đổi gì; đề xuất cho biết phần còn muốn bổ sung. Chỉ đặt hai bản nháp cạnh nhau sẽ thiếu căn cứ phát hiện phần nào đã bị loại bỏ hoặc đã được giải quyết.

Không mặc định hợp nhất vì hai người sửa hai trường khác nhau. Ghi chú giao nhận và kênh trả có thể liên quan về nghĩa. Trong ví dụ, mọi hợp nhất đều cần người có quyền xác nhận, tạo đề xuất mới trên bản hiện tại và được duyệt lại.

## 7. Sản phẩm mẫu: hai đề nghị cùng dựa trên R03

### 7.1. Dữ kiện đầu vào

Cơ sở giả lập Bình An có KQ-204 thuộc NB-019, LK-083 và CD-271. Không có nội dung chuyên môn trong dữ liệu học tập. R03 đã có hiệu lực với các thông tin hành chính:

| Trường | Giá trị tại R03 |
|---|---|
| Ghi chú giao nhận | Nhận tại quầy Q1 |
| Kênh trả được phép | Tại quầy |
| Người nhận được xác minh | Chính người bệnh NB-019 |
| Trạng thái chuyển giao | Chưa bàn giao |
| Bản đang có hiệu lực | R03 |

A được giao sửa ghi chú giao nhận từ Q1 thành Q2 theo phiếu điều phối đã xác nhận. B được giao bổ sung “mang mã nhận phiếu” vào ghi chú. Cả hai có quyền xem trường cần sửa; Q là người duyệt độc lập. Không ai được mở rộng người nhận hoặc chuyển kênh trả trong hai yêu cầu này.

Về tài chính, CD-271 có giá giả lập 600.000 đồng, người bệnh chịu 200.000 đồng và bên bảo hiểm chịu 400.000 đồng theo dữ kiện đã xác nhận riêng. Cơ sở đã thu 200.000 đồng từ người bệnh, chưa nhận khoản 400.000 đồng từ bảo hiểm. Ca này không hủy dịch vụ, không điều chỉnh giá và không hoàn tiền.

### 7.2. Diễn biến theo thứ tự sự kiện

| Sự kiện | Hành động | Trạng thái cần quan sát |
|---|---|---|
| E1 | A và B cùng mở R03, tạo DC-A và DC-B riêng | Cả hai đề xuất đều ghi bản nền R03 |
| E2 | A lưu và trình DC-A/d2: “Nhận tại quầy Q2” | Ảnh chụp DC-A/d2 được cố định, R03 vẫn có hiệu lực |
| E3 | Q xem DC-A/d2 và duyệt khi điều kiện còn đúng | QD-501 tạo R04 có ghi chú Q2; R03 chuyển thành bản lịch sử bị thay thế |
| E4 | B tiếp tục đề nghị trên màn hình cũ: “Nhận tại quầy Q1; mang mã nhận phiếu” | Hệ thống giữ đề xuất nhưng đánh dấu cần đối chiếu; không tạo bản có hiệu lực |
| E5 | B đối chiếu R03, R04 và DC-B dưới quyền hiện có | Thấy vị trí nhận đã đổi; nhận diện đề xuất của mình còn mang Q1 cũ |
| E6 | B tạo lần sửa mới DC-B/d2 trên nền R04: “Nhận tại quầy Q2; mang mã nhận phiếu” và trình lại | Lưu căn cứ đối chiếu; ảnh chụp mới không được dùng quyết định cũ của DC-A |
| E7 | Q xem đúng DC-B/d2, đối chiếu điều kiện và duyệt | QD-502 tạo R05; R04 được giữ trong lịch sử, R05 có hiệu lực |
| E8 | Bộ phận trả kết quả xử lý công việc chuyển giao | Chỉ R05 được chuyển như bản có hiệu lực ở thời điểm giao; ghi nhận bản thực tế đã giao |

Chuỗi kết quả cuối cùng là R03 → R04 → R05. Có ba bản đã từng có hiệu lực, không phải ba kết quả dịch vụ độc lập. Hai yêu cầu DC-A và DC-B không tạo thêm chỉ định, lượt khám hoặc khoản thu.

### 7.3. Vì sao không chấp nhận đề nghị của B ngay tại E4?

Nếu chỉ lưu toàn bộ màn hình của B thành bản mới, Q1 sẽ thay thế Q2 dù B không chủ ý đảo ngược quyết định QD-501. Nếu chỉ tự lấy phần “mang mã nhận phiếu” ghép vào R04 mà không xác nhận, hệ thống đã tự quyết định nội dung cuối mà Q chưa xem.

Phương án được chọn giữ nguyên R04, bảo toàn đề xuất của B trong phạm vi quyền, yêu cầu đối chiếu và duyệt lại đúng ảnh chụp. Quyết định QD-501 vẫn chỉ gắn với DC-A/d2; nó không được dùng để hợp thức hóa DC-B/d2.

### 7.4. Đối soát tài chính sau điều chỉnh

| Đại lượng | Trước E1 | Sau E8 | Giải thích |
|---|---:|---:|---|
| Giá dịch vụ | 600.000 | 600.000 | Không có quyết định điều chỉnh giá |
| Phần người bệnh chịu | 200.000 | 200.000 | Không thay đổi quyền lợi theo ca này |
| Phần bảo hiểm chịu | 400.000 | 400.000 | Chưa có quyết định đối soát khác |
| Tiền đã thu từ người bệnh | 200.000 | 200.000 | Không phát sinh thu mới hoặc hoàn |
| Khoản bảo hiểm chưa thanh toán | 400.000 | 400.000 | Điều chỉnh ghi chú không phải xác nhận đã nhận tiền |

Cơ sở ghi nhận tổng trách nhiệm 600.000 = 200.000 + 400.000 đồng; tiền đã nhận chỉ là 200.000 đồng. Không coi ba phiên bản kết quả là ba lần thực hiện để nhân ba giá dịch vụ. Nếu có yêu cầu hủy dịch vụ đã thu tiền, phải dùng hồ sơ hủy và hoàn riêng có căn cứ, thẩm quyền, khoản tiền và kết quả chi trả; không suy ra hoàn tiền từ trạng thái “đã điều chỉnh kết quả”.

### 7.5. Hồ sơ đầu ra và lý do thiết kế

Sau E8, bộ hồ sơ nghiệp vụ hoàn chỉnh của ca chính phải đối chiếu được như sau. Giả định việc giao R05 cho đúng người nhận đã được xác nhận tại E8; đây không phải nhánh giao nhận còn chờ ở mục 9.

| Thành phần đầu ra | Giá trị nghiệm thu của ca chính |
|---|---|
| Liên kết nghiệp vụ | KQ-204 thuộc CD-271, LK-083, NB-019; không đổi liên kết |
| Bản có hiệu lực | R05; ghi chú “Nhận tại quầy Q2; mang mã nhận phiếu”; kênh tại quầy, người nhận NB-019 |
| Dòng lịch sử | R03 → R04 → R05; R03 và R04 được giữ như bản lịch sử, không còn hiệu lực |
| Quyết định thứ nhất | QD-501: Q duyệt DC-A/d2 trên nền R03, tạo R04 |
| Quyết định thứ hai | QD-502: Q duyệt DC-B/d2 trên nền R04 sau đối chiếu, tạo R05 |
| Xử lý đề nghị cũ | DC-B dựa trên R03 tại E4 không được duyệt thẳng; lưu lý do cần đối chiếu và liên kết đến lần trình mới |
| Bằng chứng giao nhận | Ghi R05 là bản thực tế đã giao tại quầy cho NB-019; trạng thái xác nhận có căn cứ riêng, không suy từ việc đã duyệt |
| Tài chính | Một dịch vụ 600.000 đồng; người bệnh chịu/đã trả 200.000; bảo hiểm chịu/còn phải trả 400.000; không thu hoặc hoàn mới |

Bốn điểm thiết kế quyết định tính đúng của sản phẩm:

1. **Tách dòng kết quả khỏi lần sửa nháp:** R04 và DC-B/d2 trả lời hai câu hỏi khác nhau, nên không thể chỉ ghi một trường “phiên bản mới nhất” rồi suy ra đã duyệt đúng nội dung.
2. **Đối chiếu ba phía trước khi trình lại:** So R03, R04 và đề xuất B giúp giữ thay đổi Q2 đã được chấp nhận, đồng thời nhận diện phần bổ sung còn cần. Người có quyền xác nhận ý nghĩa cuối thay vì hệ thống tự ghép.
3. **Gắn mỗi quyết định với một ảnh chụp:** QD-502 có căn cứ riêng trên R04; không dùng lại QD-501. Khi nội dung thay đổi sau trình, ảnh chụp và quyết định cũ không tự đi theo nội dung mới.
4. **Tách duyệt, giao nhận và thu tiền:** R05 có hiệu lực không chứng minh đã giao hoặc bảo hiểm đã trả. Mỗi luồng có bằng chứng riêng, tránh báo hoàn tất giả hoặc thu thêm do đếm phiên bản.

Nhánh ngoại lệ của ca là E4: R04 vẫn có hiệu lực trong lúc B đối chiếu. Nếu B không còn quyền đọc phần cần so sánh, chuyển người được phân công có quyền xử lý; không gửi toàn bộ khác biệt cho B. Nếu B không còn cần bổ sung, đóng yêu cầu với lý do, không tạo R05 chỉ để kết thúc công việc.

## 8. Tiêu chí chấp nhận nghiệp vụ với dữ liệu giả lập

Các mục dưới đây mô tả điều kiện nghiệm thu hành chính và kết quả cần có trên hồ sơ giả lập. Chúng không phải phương pháp thử nghiệm kỹ thuật hoặc hướng dẫn tái hiện lỗ hổng. Các nhánh độc lập không cộng dồn số phiên bản hay số tiền với nhau.

| Mã | Cho trước và khi xảy ra | Kết quả phải đạt |
|---|---|---|
| AC-01 | DC-A/d2 dựa trên R03; R03 còn hiệu lực, Q còn quyền và yêu cầu đang chờ duyệt | Một quyết định tạo một bản kế tiếp; bản nền và ảnh chụp đã duyệt được truy nguyên; không có hai bản có hiệu lực |
| AC-02 | Một người đã lưu DC-A/d2; người khác còn nội dung mở từ DC-A/d1 và đề nghị lưu | Không ghi đè d2; giữ đề xuất chưa được hợp nhất theo chính sách; người dùng biết cần đối chiếu và ai xử lý |
| AC-03 | DC-B dựa trên R03 trong khi R04 đã có hiệu lực | Không trình/duyệt thẳng trên R03; yêu cầu ở trạng thái cần đối chiếu; R04 không bị thay đổi |
| AC-04 | Hai người có quyền đồng thời đề nghị duyệt hai yêu cầu đều dựa trên R03 | Tối đa một yêu cầu được chấp nhận trên nền R03; yêu cầu còn lại phải đối chiếu với bản mới, không sinh hai nhánh có hiệu lực |
| AC-05 | DC-A/d2 đang chờ duyệt; người lập cần bổ sung nội dung | Không sửa ảnh chụp d2 tại chỗ; rút/trả lại theo quyền, tạo lần sửa mới rồi trình lại; người duyệt nhìn thấy đúng lần sửa mới |
| AC-06 | Q đã mở ảnh chụp cũ nhưng yêu cầu đã bị rút, hoặc có bản mới có hiệu lực trước khi quyết định được ghi nhận | Không ghi nhận duyệt dựa vào màn hình cũ; giữ bản đang có hiệu lực và giải thích điều kiện đã thay đổi |
| AC-07 | Một quyết định đã thành công nhưng người dùng chưa nhận được xác nhận và gửi lại cùng mã hành động | Tra lại cùng kết quả đã có; không tạo thêm bản hoặc quyết định trùng. Cùng mã nhưng nội dung khác phải dừng để xác minh |
| AC-08 | Người dùng mở nháp khi còn quyền nhưng quyền đã bị thu hồi trước lúc lưu/trình/duyệt | Không chấp nhận hành động chỉ dựa vào quyền lúc mở màn hình; không làm lộ nội dung so sánh ngoài quyền hiện tại |
| AC-09 | R04 đã có hiệu lực nhưng thông báo chuyển giao chưa hoàn tất | Giữ R04; ghi trạng thái chuyển giao chưa hoàn tất và người chịu trách nhiệm; không hủy duyệt hoặc tự sinh R05 để gửi lại |
| AC-10 | Sau đối chiếu, B muốn giữ Q1 thay vì Q2 đã được duyệt | Xem đó là đề nghị đảo ngược một thay đổi đã duyệt, nêu lý do và trình trên nền hiện tại; không khôi phục R03 bằng cách ghi đè |
| AC-11 | Một lịch hẹn khác bị hủy hoặc hồ sơ NB-019 có yêu cầu gộp trùng đang chờ xác minh | Không tự gộp kết quả, chuyển chỉ định hay hoàn tiền; chuyển người có thẩm quyền xác minh khi ảnh hưởng căn cứ định danh |
| AC-12 | Chuỗi R03 → R04 → R05 của ca chính hoàn thành, không có quyết định tài chính riêng | Các khoản trong bảng tài chính giữ nguyên; không tạo chỉ định hay dòng thu mới chỉ vì có bản kết quả mới |

Mỗi tiêu chí cần có bằng chứng quan sát được: mã đối tượng, trạng thái trước/sau, bản nền đã dùng, bản có hiệu lực sau xử lý và quyết định hoặc lý do chưa được chấp nhận. Đối với nhánh bị từ chối, bằng chứng phải cho thấy dữ liệu đang có hiệu lực không bị đổi, không chỉ có một thông báo trên màn hình.

## 9. Từ chối có ích và xử lý ngoại lệ

### 9.1. Thông báo giúp người dùng tiếp tục công việc

Thông báo “có lỗi, thử lại” dễ dẫn đến thao tác lặp mà không hiểu xung đột. Với B ở E4, thông báo hành chính có thể là:

> Đề nghị đang dựa trên R03; bản có hiệu lực hiện tại là R04. Nội dung đề xuất chưa được duyệt. Hãy đối chiếu thay đổi trước khi trình lại. R04 được giữ nguyên.

Chỉ hiển thị mã bản và nội dung mà người dùng có quyền biết. Cung cấp đường quay lại yêu cầu, người được giao đối chiếu và tình trạng phần đang nhập. Không hứa đã lưu đề xuất nếu việc lưu riêng chưa được xác nhận.

### 9.2. Người dùng không còn quyền đối chiếu

Giữ bản có hiệu lực; chuyển yêu cầu về hàng đợi có người chịu trách nhiệm. Không yêu cầu người dùng chép nội dung nhạy cảm sang công cụ cá nhân để “không mất công”. Nếu chỉ có quyền theo dõi tiến độ, người đó nhận mã yêu cầu và trạng thái xử lý, không nhận toàn bộ khác biệt.

### 9.3. Cần lấy lại nội dung của một bản cũ

Nếu nội dung ở R03 được xác định là phù hợp trở lại, vẫn tạo đề nghị mới dựa trên bản hiện hành và giải thích phần muốn phục hồi. Bản kế tiếp có quyết định riêng, giữ được sự thật rằng R04 hoặc R05 đã từng được dùng. Không xóa lịch sử trung gian hoặc đặt lại con trỏ về R03 như thể các quyết định trước chưa từng tồn tại.

### 9.4. Giao nhận đã diễn ra trước khi có bản mới

Nếu R04 đã được giao trước lúc R05 có hiệu lực, hồ sơ giao nhận R04 vẫn là sự kiện đã xảy ra. Cần đánh dấu quan hệ thay thế, lập công việc thông báo/cấp lại đúng phạm vi người nhận và theo dõi trạng thái thực tế. Không sửa nhật ký thành “đã giao R05” khi chưa giao; không coi thông báo đã gửi là người nhận đã xác nhận.

Nếu công việc giao R04 còn đang chờ khi R05 có hiệu lực, cần tái kiểm tra tại điểm giao. Trong chính sách của bài, công việc cũ phải được đối chiếu, đóng hoặc thay bằng công việc gắn R05; không chỉ đổi tệp đính kèm mà vẫn giữ mã bản R04.

## 10. Nhật ký quyết định và nguồn gốc phiên bản

Có hai câu hỏi cần trả lời riêng:

- **Nguồn gốc nội dung:** Bản R05 hình thành từ bản nào, qua đề nghị nào, ảnh chụp nào và quyết định của ai?
- **Sự kiện thao tác:** Ai đã xem, lưu, trình, rút, đề nghị duyệt hoặc chuyển giao; sự kiện đó thành công, không đủ điều kiện hay đang chờ xác minh?

HL7 FHIR R4 mô tả Provenance để ghi nhận bối cảnh hoạt động tạo hoặc sửa một phiên bản cùng các chủ thể liên quan; tham chiếu có phiên bản giúp định danh đúng đối tượng khi cần. Đây là cơ sở tham khảo cho việc tách nguồn gốc nội dung khỏi một dòng ghi chung “đã sửa phiếu”. [HL7 FHIR R4, Provenance](https://hl7.org/fhir/R4/provenance.html)

AuditEvent tập trung vào ghi nhận các sự kiện phục vụ kiểm toán. Tài liệu cũng phân biệt vai trò này với thông tin nguồn gốc của Provenance. Trong bài, cả hành động thành công và hành động không được chấp nhận đều cần có kết quả và người thực hiện trong phạm vi nhật ký được phân quyền. [HL7 FHIR R4, AuditEvent](https://hl7.org/fhir/R4/auditevent.html)

Một bộ bằng chứng hành chính tối thiểu cho từng quyết định gồm:

| Nhóm | Dữ liệu cần ghi |
|---|---|
| Định danh | Kết quả logic, chỉ định, lượt khám, yêu cầu điều chỉnh, mã hành động |
| Căn cứ phiên bản | Bản nền được gửi kèm, bản hiện tại tại thời điểm xử lý, lần sửa nháp hoặc ảnh chụp được trình |
| Trách nhiệm | Người lập, người đề nghị hành động, người duyệt và vai trò có hiệu lực |
| Quyết định | Chấp nhận/từ chối/chờ xác minh, lý do và mã quyết định nếu đã có |
| Kết quả | Bản mới nếu thành công; bản có hiệu lực được giữ lại nếu không chấp nhận |
| Truy nguyên | Quan hệ thay thế, liên hệ tới phương án đối chiếu và nguồn xác nhận hành chính |
| Chuyển giao | Bản đã gửi, người nhận được phép, trạng thái gửi/nhận/xác nhận được ghi riêng |

Không sao chép toàn bộ nội dung kết quả vào mọi dòng nhật ký. Nhật ký chỉ chứa dữ liệu cần thiết và liên kết đến bằng chứng được kiểm soát. Thời hạn lưu và quyền truy xuất phải được cơ sở xác nhận. Không cho người dùng sửa ngược nhật ký để che một thao tác nhầm; nếu cần bổ sung giải thích, tạo sự kiện bổ sung có liên kết.

## 11. Những quyết định BA cần chốt với cơ sở

Trước khi chốt yêu cầu, cần có câu trả lời bằng chính sách cụ thể cho các điểm sau:

- **Đơn vị bảo vệ:** Một kết quả logic, một bộ kết quả hay một phiếu tổng hợp? Nếu một phiếu gồm nhiều thành phần, bản được duyệt phải chỉ rõ phiên bản từng thành phần; không dùng nhãn “mới nhất” mơ hồ.
- **Quyền chỉnh sửa song song:** Có cho nhiều người cùng sửa một nháp không, hay mỗi yêu cầu chỉ có một người phụ trách? Dù có thông báo người đang sửa, vẫn cần đối chiếu tại lúc lưu và duyệt.
- **Cổng kiểm soát:** Hành động nào chỉ giữ đề xuất, hành động nào tạo ảnh chụp chờ duyệt, hành động nào làm bản có hiệu lực thay đổi?
- **Tách vai trò:** Những nhóm nào được lập, đối chiếu, duyệt và giao? Quy tắc ủy quyền hoặc thay ca có giữ nguyên điều kiện độc lập không?
- **Sửa sau khi trình:** Ai được rút và trong trạng thái nào? Người duyệt đã mở màn hình cũ nhận trạng thái mới ra sao?
- **Hợp nhất:** Trường nào có thể cùng thay đổi, ai xác nhận ý nghĩa cuối cùng? Trong ví dụ này không có hợp nhất tự động.
- **Thời điểm giao:** Kiểm tra bản có hiệu lực khi tạo công việc hay cả tại lúc giao? Tình huống bản mới xuất hiện trong lúc chờ được xử lý thế nào?
- **Không rõ kết quả xử lý:** Ai đối soát một hành động chưa nhận được xác nhận, tra bằng mã gì và khi nào mới được kết luận thất bại?
- **Ranh giới liên thông:** Nếu bên nhận không quản lý phiên bản, bằng chứng nào chứng minh họ đã nhận bản thay thế? Không coi việc phía gửi đã đổi bản là phía nhận đã cập nhật.
- **Liên quan tài chính:** Sự kiện nào thực sự mở hồ sơ điều chỉnh phí hoặc hoàn tiền? Ai xác nhận phần người bệnh, bảo hiểm và cơ sở chịu, độc lập với trạng thái bản kết quả?

Không để cụm “quản trị viên xử lý thủ công” thay thế các quyết định này. Xử lý thủ công vẫn cần người có quyền, căn cứ, ảnh chụp nội dung cuối và lịch sử đầy đủ.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chọn nội dung có thời điểm lưu muộn nhất làm bản đúng | Thời gian không chứng minh người lưu đã thấy R04; ghi chú Q1 cũ có thể thay Q2 | Sai: “lưu sau thắng”. Đúng: so bản nền và lần sửa nháp tại điểm ghi nhận; không khớp thì giữ bản hiện tại và đối chiếu |
| Chỉ bảo vệ R03 nhưng không phân biệt DC-A/d1 với d2 | Hai người vẫn có thể làm mất nội dung của nhau trong cùng nháp dù bản kết quả chưa đổi | Ghi riêng mã bản nền và mã lần sửa nháp; đề nghị từ d1 không được ghi đè d2 |
| Sửa nội dung đang chờ duyệt nhưng giữ ảnh chụp và dấu duyệt cũ | Người duyệt có thể quyết định trên nội dung chưa xem | Rút/trả lại theo quyền, lưu ảnh chụp cũ và tạo lần sửa mới; trình lại để được xem, duyệt đúng nội dung |
| Tự ghép vì hai người sửa hai trường khác nhau | Hai trường có thể liên quan về nghĩa, dẫn đến bộ thông tin giao nhận không nhất quán | So bản nền, bản hiện tại và đề xuất; người có quyền xác nhận phương án cuối rồi trình lại trên nền hiện hành |
| Cho phép duyệt vì người dùng còn quyền lúc mở màn hình | Phân công có thể đã bị thu hồi trước khi quyết định được ghi nhận | Kiểm tra quyền tại hành động; từ chối ngoài quyền, giao người xử lý và chỉ hiển thị trạng thái được phép biết |
| Chưa thấy xác nhận nên tạo yêu cầu hoặc bản mới để làm lại | Quyết định đầu có thể đã thành công, dẫn đến tạo trùng và sai lịch sử | Ghi “đang xác minh kết quả xử lý”, tra mã hành động và quyết định đã có; chỉ tiếp tục theo kết quả đối soát, không tự suy thất bại |
| Đổi nhật ký “đã giao R04” thành “đã giao R05”, hoặc coi R05 là lần thu mới | Làm mất sự kiện giao thật, báo đã nhận giả hoặc nhân phí theo số phiên bản | Giữ sự kiện R04, lập công việc cấp lại R05 đúng người nhận; giữ tài chính theo CD-271, chỉ đổi khi có quyết định tài chính riêng |

## Bài thực hành

Các bài độc lập, chỉ dùng dữ kiện giả lập bên dưới để lập quyết định và bằng chứng nghiệp vụ. Không cần thao tác hệ thống thật hoặc mô tả cách tái hiện lỗi kỹ thuật; không cộng số tiền hay phiên bản giữa các bài.

### Bài 1. Nhận diện xung đột trong cùng nháp

**Đầu vào:** KQ-311/R06 đang có hiệu lực. Yêu cầu DC-11 vẫn là nháp trên nền R06. Nhân sự M đã lưu thành DC-11/d4 với ghi chú “nhận tại quầy C2”. N còn đề xuất từ d3 ghi “nhận tại quầy C1; có mã nhận”. Cả hai còn quyền làm việc, chưa có lần trình duyệt nào.

**Yêu cầu đầu ra:** Xác định loại xung đột và bản nào được giữ; lập một dòng quyết định gồm bản nền, lần sửa nháp được nhận diện và bước tiếp theo. Nêu ít nhất ba bằng chứng cần lưu, không tự chọn nội dung ghép cuối.

### Bài 2. Ảnh chụp đã bị rút trước khi duyệt

**Đầu vào:** KQ-322/R09 có hiệu lực. DC-22/d2 trên nền R09 đã trình cho Q. Người có quyền rút d2, tạo DC-22/d3 và vẫn đang sửa nháp. Q còn quyền duyệt, nhưng đang xem d2 từ trước lúc rút; chưa có bản kết quả mới.

**Yêu cầu đầu ra:** Viết hai tiêu chí Cho trước–Khi–Thì: xử lý đề nghị duyệt d2 và điều kiện để d3 có thể được duyệt sau này. Ghi rõ bản có hiệu lực, ảnh chụp cần giữ và vì sao quyền của Q chưa đủ để chấp nhận d2.

### Bài 3. Có bản mới sau khi đã giao bản cũ

**Đầu vào:** KQ-333/R11 đã giao cho người nhận hợp lệ X. Điều chỉnh hành chính được duyệt tạo R12; việc thông báo và cấp lại R12 chưa hoàn tất. CD-333 có giá 750.000 đồng: người bệnh chịu 300.000, bảo hiểm chịu 450.000. Đã nhận 300.000 từ người bệnh và 150.000 từ bảo hiểm. Không có quyết định đổi giá, hủy dịch vụ hoặc hoàn tiền.

**Yêu cầu đầu ra:** Lập báo cáo ngắn gồm bản có hiệu lực, bằng chứng giao nhận phải giữ, công việc còn mở với người phụ trách theo vai trò và trạng thái gửi/nhận/xác nhận. Tính tổng đã nhận, khoản bảo hiểm còn phải trả và số tiền hoàn phát sinh từ dữ kiện; giải thích vì sao không được ghi đã giao R12.

### Bài 4. Tổng hợp quyết định xen vào và giới hạn quyền

**Đầu vào:** KQ-344/R20 có hai yêu cầu DC-41/d2 và DC-42/d1 cùng chờ duyệt trên nền R20. Q duyệt DC-41/d2 bằng mã hành động HD-81, quyết định QD-881 đã tạo R21 nhưng Q chưa nhận xác nhận. Q đề nghị tra lại HD-81 với đúng nội dung cũ. Nhân sự P từng có quyền xử lý DC-42 nhưng đã bị thu hồi quyền trước lúc đề nghị trình lại; người điều phối V hiện được quyền đối chiếu. Không có quyết định tài chính riêng.

**Yêu cầu đầu ra:** Lập năm tiêu chí Cho trước–Khi–Thì phủ: duyệt yêu cầu thứ hai còn nền R20, tra lại HD-81, quyền hiện tại của P, giao V đối chiếu và tài chính. Mỗi tiêu chí phải nêu dữ liệu giữ nguyên hoặc kết quả được truy nguyên, không chỉ ghi “báo lỗi”. Không giả định đã có R22 hoặc P được xem mọi khác biệt.

<details>
<summary>Đáp án gợi ý bài thực hành</summary>

1. **Bài 1:** Đây là xung đột lần sửa của cùng nháp: N còn d3 trong khi hiện hành là d4; bản nền R06 chưa lỗi thời. Giữ R06 có hiệu lực và d4 là nháp đã lưu, không tạo R07. Dòng quyết định: `nền R06; đề nghị từ d3; nháp hiện hành d4; chưa chấp nhận lưu, chuyển đối chiếu`. Bằng chứng gồm DC-11 và người đề nghị, d3/d4 cùng trạng thái, phần đề xuất của N nếu đã được giữ theo quyền, lý do không chấp nhận và người được giao. Cần so ba phía trước khi có nội dung cuối vì không thể suy C1 hay C2 từ thời điểm lưu.
2. **Bài 2:** Tiêu chí thứ nhất: **Cho trước** d2 đã bị rút và Q còn màn hình d2, **Khi** Q đề nghị duyệt, **Thì** không chấp nhận d2, giữ R09 và lịch sử rút, không tạo R10. Tiêu chí thứ hai: **Cho trước** d3 còn là nháp trên R09, **Khi** người có quyền hoàn tất và trình d3, **Thì** chỉ đưa đúng ảnh chụp d3 vào chờ duyệt nếu các điều kiện còn đúng; quyết định sau đó phải kiểm tra lại quyền, trạng thái, bản nền và nội dung đã xem. Quyền của Q không làm d2 đã rút trở lại hợp lệ; d3 cũng chưa tự được duyệt chỉ vì được tạo sau.
3. **Bài 3:** R12 có hiệu lực; sự kiện đã giao R11 cho X vẫn được giữ, kèm quan hệ thay thế. Bộ phận trả kết quả được giao công việc thông báo/cấp lại R12 cho X theo quyền hiện tại; trạng thái là chưa hoàn tất, các mốc gửi/nhận/xác nhận nào chưa có bằng chứng phải ghi chưa xác nhận, không tự đánh dấu đã gửi. Đã nhận 300.000 + 150.000 = **450.000 đồng**; bảo hiểm còn phải trả 450.000 − 150.000 = **300.000 đồng**; không phát sinh hoàn tiền từ ca này (**0 đồng**). Có bản R12 không chứng minh đã giao R12 hoặc có nghĩa vụ hoàn; đây là ba luồng bằng chứng khác nhau.
4. **Bài 4:** Năm tiêu chí mẫu:
   - **Cho trước** R21 đã có hiệu lực từ QD-881, **Khi** đề nghị duyệt DC-42/d1 trên R20, **Thì** không tạo bản mới; giữ R21 và đưa DC-42 vào đối chiếu vì nền đã đổi.
   - **Cho trước** HD-81 đã tạo QD-881, **Khi** Q tra lại đúng hành động và nội dung, **Thì** trả lại QD-881/R21 theo quyền; không thêm quyết định hoặc phiên bản. Việc Q chưa nhận thông báo không phủ định quyết định đã có.
   - **Cho trước** P đã mất quyền, **Khi** P đề nghị trình lại, **Thì** không chấp nhận theo quyền cũ; giữ R21 và trạng thái chưa trình lại, chỉ thông báo trong phạm vi P còn được biết.
   - **Cho trước** V có quyền đối chiếu, **Khi** V nhận DC-42, **Thì** xem phần được phép của R20, R21 và đề xuất, ghi phương án có trách nhiệm. Nếu còn cần sửa, tạo lần trình mới trên R21 và duyệt độc lập; không chỉ đổi nhãn nền hoặc tự sinh R22.
   - **Cho trước** không có quyết định tài chính riêng, **Khi** đối soát sau QD-881, **Thì** giữ nguyên nghĩa vụ và khoản đã nhận theo dịch vụ liên quan; lịch sử kết quả không tạo khoản thu/hoàn. Đề bài không có số tiền nên không tự gán giá trị.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một kết quả logic có nhiều phiên bản nhưng không được đếm thành nhiều lần dịch vụ?
2. Bản nền còn đúng có đủ chứng minh nháp đang được lưu là mới nhất không?
3. Vì sao người duyệt đã xem nội dung trước đó vẫn phải kiểm tra điều kiện khi ghi nhận quyết định?
4. Hai người sửa hai trường khác nhau có bảo đảm được hợp nhất mà không cần xác nhận không? Vì sao?
5. Nguồn gốc phiên bản và nhật ký thao tác trả lời hai nhóm câu hỏi nào?
6. Khi bản có hiệu lực mới xuất hiện, có được xóa bằng chứng bản cũ đã giao hoặc coi người nhận đã nhận bản mới không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Phiên bản là các lần biểu diễn của cùng kết quả gắn với cùng chỉ định, không tự là một dịch vụ thực hiện mới. Chỉ thay đổi nghĩa vụ phí khi có căn cứ và quyết định tài chính riêng, nên không nhân phí theo số phiên bản.
2. Không. Bản nền kiểm soát thay đổi của kết quả có hiệu lực; lần sửa nháp kiểm soát thay đổi trong yêu cầu đang làm việc. Người khác có thể đã lưu d2 trong khi bản nền vẫn R03, vì vậy phải nhận diện cả hai.
3. Bản nền, trạng thái chờ duyệt, ảnh chụp hoặc quyền có thể đã thay đổi sau lần xem. Kiểm tra tại điểm ghi nhận giúp quyết định chỉ gắn với nội dung còn hợp lệ, không lấy màn hình cũ làm bằng chứng duy nhất.
4. Không. Các trường có thể phụ thuộc về nghĩa, như ghi chú giao nhận và kênh trả. Cần đối chiếu ba phía và người có quyền xác nhận nội dung cuối trong chính sách của bài.
5. Nguồn gốc cho biết bản được hình thành từ căn cứ, hoạt động và chủ thể nào; nhật ký cho biết ai đã thực hiện hành động gì, khi nào, với kết quả nào. Hai nhóm có thể giao nhau nhưng một dòng “đã sửa” không đủ cho cả hai mục đích.
6. Không. Sự kiện đã giao bản cũ là sự thật lịch sử phải giữ; bản mới cần công việc thay thế và bằng chứng giao nhận riêng. Trạng thái đã duyệt hoặc đã gửi không tự chứng minh đã nhận hay xác nhận.

</details>

## Checklist nghiệm thu

- [ ] Xác định duy nhất kết quả logic và liên kết hồ sơ người bệnh, lượt khám, chỉ định; không dùng lịch hẹn làm mã kết quả.
- [ ] Phân biệt mã bản nền, bản có hiệu lực, lần sửa nháp và ảnh chụp được trình trong bằng chứng của từng hành động.
- [ ] Mô tả được kết quả lưu từ nháp cũ: nháp đã được chấp nhận không bị ghi đè và có người chịu trách nhiệm đối chiếu.
- [ ] Quy định bản đã duyệt không sửa tại chỗ; bản kế tiếp có quan hệ thay thế và quyết định riêng.
- [ ] Với hai đề nghị cùng bản nền, chỉ tối đa một quyết định thay thế nền đó; yêu cầu còn lại không được duyệt thẳng trên nền cũ.
- [ ] Kiểm tra quyền, trạng thái, bản nền và ảnh chụp tại điểm ghi nhận, kể cả khi người duyệt đã mở màn hình từ trước.
- [ ] Nội dung thay đổi sau trình có bước rút/trả lại, ảnh chụp mới và lần trình lại; không kéo quyết định cũ sang nội dung mới.
- [ ] Đối chiếu ba phía và thông báo xung đột chỉ chứa nội dung người nhận hiện được phép xem; có vai trò tiếp nhận khi quyền thiếu.
- [ ] Hành động chưa rõ kết quả được tra theo mã; xác nhận lại quyết định cũ không tạo thêm bản hoặc quyết định trùng.
- [ ] Nhật ký giữ cả hành động không được chấp nhận, lý do và bản có hiệu lực được bảo toàn; không chỉ có thông báo trên màn hình.
- [ ] Giao nhận ghi đúng bản thực tế; bản mới có công việc thay thế nếu cần, tách trạng thái gửi/nhận/xác nhận.
- [ ] Đối soát nghĩa vụ từng bên, tiền đã nhận và còn phải trả theo dịch vụ; không sinh thu/hoàn hoặc gộp định danh chỉ do đổi bản kết quả.

## 12. Kết luận

Ngăn bản cũ ghi đè bản đã duyệt là một cam kết nghiệp vụ có thể quan sát: người dùng biết mình đang dựa trên bản nào; bản đã duyệt không bị sửa tại chỗ; thay đổi xen vào được đưa sang đối chiếu; quyết định mới gắn với đúng nội dung được xem; việc chuyển giao và tài chính không bị suy diễn theo số lần sửa.

Với ca KQ-204, kết quả đúng không chỉ là thấy R05 trên màn hình. Cần truy nguyên R03 → R04 → R05, thấy hai quyết định độc lập, biết đề nghị cũ của B đã được đối chiếu và xác nhận trách nhiệm 200.000 đồng của người bệnh cùng 400.000 đồng của bảo hiểm vẫn giữ nguyên. Tất cả diễn biến đều giới hạn ở quản trị quy trình và dữ liệu giả lập.

## Tài liệu tham khảo

Các trang dưới đây thuộc bản xuất bản HL7 FHIR R4, dùng để tham khảo khái niệm phiên bản, nguồn gốc và nhật ký; không tự động quy định chính sách duyệt, phân quyền hoặc tài chính của một cơ sở:

1. [HL7 FHIR R4: Managing Resource Contention](https://hl7.org/fhir/R4/http.html#concurrency) — Tra cứu nguyên tắc cập nhật có nhận biết phiên bản và ngăn mất thay đổi; không dùng thay chính sách duyệt của cơ sở.
2. [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html) — Tra cứu quan hệ giữa phiên bản được tạo, hoạt động nguồn và chủ thể liên quan; tham chiếu phiên bản khi cần định danh chính xác.
3. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html) — Tra cứu ghi nhận sự kiện, kết quả thao tác và ranh giới với Provenance để thiết kế bằng chứng kiểm toán có phân quyền.
