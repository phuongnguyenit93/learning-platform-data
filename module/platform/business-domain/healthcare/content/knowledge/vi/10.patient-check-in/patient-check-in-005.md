# Ngăn mở hai lượt khám do hai quầy cùng tiếp nhận một lịch

> **Trọng tâm bài học:** Phân xử hai yêu cầu tiếp nhận cùng lịch bằng bằng chứng chung, thay vì coi mỗi màn hình là một quyền mở lượt độc lập. **Nguyên tắc cốt lõi:** Trong phạm vi ca đã chốt, mất phản hồi hoặc đổi quầy phải nối lại cùng kết quả được công nhận, đồng thời giữ đúng quyền truy cập, trách nhiệm bàn giao và đối soát tài chính.

## Mục tiêu học tập

- Phân biệt hồ sơ người bệnh, lịch hẹn, lượt, yêu cầu tiếp nhận, chỉ định và kết quả trong hồ sơ hai quầy.
- Xác định phạm vi bất biến bằng cơ sở và lịch ổn định, đồng thời chỉ ra ít nhất hai trường hợp không thuộc chính sách một lượt của ca.
- Phân loại bằng chứng thành đã có kết quả, chắc chắn chưa có hiệu lực hoặc chưa xác định để chọn đúng bước nối lại.
- Lập tiêu chí chấp nhận cho phân xử, bàn giao và truy cập tối thiểu mà không tạo thêm lượt hoặc mở rộng quyền.
- Đối soát số lượt, phần phí từng bên chịu và tiền thực nhận từ hồ sơ giả lập, không đánh đồng khoản phải thu với giao dịch thu.

## 1. Vấn đề cần giải quyết

Một người bệnh đưa cùng mã lịch hẹn cho quầy A, trong khi người nhà đang hỏi tiếp nhận ở quầy B. Cả hai nhân viên đều nhìn thấy lịch còn chờ tiếp nhận. Nếu mỗi quầy tự coi thông tin đang hiển thị là quyền mở lượt khám, cơ sở có thể ghi nhận hai lượt cho cùng một lần đến đã hẹn. Hệ quả không chỉ là hai số thứ tự: chỉ định có thể đi theo hai lượt, khoản thu bị ghi hai lần, và bộ phận sau không biết đâu là lượt phải tiếp tục sử dụng.

Một tình huống khác có cùng rủi ro là quầy đã hoàn tất tiếp nhận nhưng không nhận được phản hồi. Nhân viên không biết thao tác đã thành công hay chưa. Mở lượt khác để “cho chắc” làm biến một sự cố phản hồi thành sai lệch nghiệp vụ.

Bài học này thuộc chương **Tiếp nhận** của BUSINESS_DOMAIN_HEALTHCARE. Trọng tâm là xác định bất biến nghiệp vụ, nguồn phân xử quyền tiếp nhận và cách nối lại công việc sau khi mất phản hồi. Không trình bày kỹ thuật tái hiện lỗi đồng thời, truy cập hệ thống thật hay triển khai phần mềm.

> **Phạm vi và giả định:** Toàn bộ mã, nhân vật, quyết định và khoản tiền trong bài là giả lập. Quy tắc “một lịch có tối đa một lượt tiếp nhận được công nhận” chỉ áp dụng cho ca ngoại trú đơn giản được định nghĩa bên dưới. Đây là chính sách của tình huống học tập, không phải yêu cầu chung của mọi cơ sở hoặc của HL7 FHIR. Nội dung chỉ phân tích vận hành, không hướng dẫn chẩn đoán hay điều trị.

Sau bài này, người học cần diễn đạt được điều kiện nào khiến một lượt được công nhận, ai có quyền quyết định khi hai quầy cùng xử lý, và bằng chứng nào cho phép tiếp tục sau một phản hồi không rõ kết quả. Các khái niệm BA nền tảng như tác nhân, yêu cầu và tiêu chí chấp nhận được giả định đã học ở BUSINESS_ANALYSIS.

## 2. Phân biệt đúng đối tượng trước khi đặt quy tắc chống trùng

| Đối tượng nghiệp vụ | Đại diện cho điều gì? | Điều không được suy ra chỉ từ đối tượng này |
|---|---|---|
| Hồ sơ người bệnh | Nhận diện người được phục vụ trong phạm vi cơ sở | Cùng người bệnh không có nghĩa là chỉ được có một lượt trong ngày |
| Lịch hẹn | Cam kết hoặc kế hoạch cho một lần đến theo phạm vi đã thống nhất | Có lịch không có nghĩa là đã đến, đã tiếp nhận hoặc đã được phục vụ |
| Lượt khám/lượt phục vụ | Bối cảnh thực hiện và theo dõi một lần phục vụ theo cách tổ chức của cơ sở | Có lượt không có nghĩa là đã có chỉ định, kết quả hay đã thanh toán |
| Chỉ định dịch vụ | Yêu cầu thực hiện một dịch vụ trong luồng có thẩm quyền | Không tự phát sinh chỉ vì quầy mở màn hình tiếp nhận |
| Kết quả | Thông tin đầu ra của dịch vụ, có trạng thái và lịch sử riêng | Không được gắn lại sang lượt khác chỉ để che sai lệch tiếp nhận |
| Khoản phải thu và giao dịch thu | Nghĩa vụ tài chính và việc nhận tiền thực tế | Một yêu cầu tiếp nhận được gửi lại không phải một nghĩa vụ thu mới |
| Yêu cầu tiếp nhận | Đề nghị xử lý một lịch bởi một tác nhân | Có hai yêu cầu không có nghĩa là phải tạo hai lượt |
| Quyền xử lý tại quầy | Phân công hiện hành để tiếp tục công việc tiếp nhận | Quyền đang giữ không đồng nghĩa với quyền xem mọi dữ liệu của người bệnh |

HL7 FHIR R4 phân biệt Appointment với Encounter và nêu rằng một Appointment có thể dẫn đến một hoặc nhiều Encounter. Vì vậy không dùng câu “FHIR bắt buộc một lịch chỉ có một lượt” để bảo vệ thiết kế. Bài này lựa chọn một phạm vi nghiệp vụ hẹp hơn để phân tích việc tiếp nhận trùng. [HL7 FHIR R4: Appointment](https://hl7.org/fhir/R4/appointment.html)

FHIR R4 cũng mô tả mức độ gom nhóm và thời điểm hình thành Encounter có thể khác giữa các tổ chức. Khi dùng thuật ngữ “lượt” trong bài, cần hiểu đó là lượt tiếp nhận ngoại trú chính mà cơ sở giả lập đã thống nhất, không phải mọi loại Encounter hoặc mọi bước phục vụ. [HL7 FHIR R4: Encounter](https://hl7.org/fhir/R4/encounter.html)

### 2.1. Biên của ca đang học

Cơ sở giả lập MP-01 sử dụng một sổ quyết định tiếp nhận có thẩm quyền chung cho các quầy. “Sổ” là cách gọi nghiệp vụ cho nơi xác định kết quả chính thức; bài không quy định công nghệ lưu trữ.

Đối với ca này:

- Một lịch hẹn đã xác nhận thuộc một cơ sở, một hồ sơ người bệnh đã đối chiếu và một lần đến ngoại trú chính.
- Hai quầy được phép tiếp nhận cùng loại lịch, nhưng phải tuân theo cùng một nguồn phân xử.
- Nếu đã có lượt dự kiến được gắn đúng lịch từ trước, việc tiếp nhận tiếp tục trên lượt đó theo quy trình được phê duyệt, không mặc nhiên tạo lượt mới.
- Khi một lượt tiếp nhận đã được công nhận, lịch không trở lại trạng thái “chưa từng tiếp nhận” chỉ vì đổi quầy, thay nhân viên, in lại phiếu hoặc mất phản hồi.
- Không xét ca cấp cứu, tiếp nhận không có lịch, lịch cho nhóm người, lịch gói nhiều lượt hoặc các lượt con theo từng đơn vị. Những ca đó cần chính sách riêng, không được ép vào bất biến của bài.
- Khi không thể tiếp cận nguồn có thẩm quyền, quầy có thể ghi nhận yêu cầu chờ đối soát theo quy trình gián đoạn của cơ sở. Phiếu chờ không được coi là một lượt khám chính thức thứ hai. Nếu việc gián đoạn ảnh hưởng phục vụ, chuyển người phụ trách theo chính sách của cơ sở, không tự quyết định vấn đề chuyên môn.

Phạm vi chống trùng dùng **định danh cơ sở và định danh lịch ổn định**. Đổi giờ hẹn hoặc sửa một thông tin hành chính không tự biến cùng lịch thành một phạm vi chống trùng mới. Không dùng tên người bệnh, số điện thoại, số thứ tự chờ hay ngày đến làm định danh thay thế.

## 3. Bất biến nghiệp vụ: điều phải luôn đúng

Bất biến là điều kiện phải được bảo toàn qua mọi đường đi nghiệp vụ, kể cả mất phản hồi và chuyển quầy. Với ca này, cần chốt các quy tắc sau trước khi thiết kế màn hình.

### BT-01. Một kết quả tiếp nhận được công nhận

Với một cặp **cơ sở MP-01 + lịch hẹn xác định**, số lượt tiếp nhận chính được công nhận không vượt quá một trong phạm vi ca. Nhiều yêu cầu hoặc nhiều phiếu in lại phải quy về kết quả đó.

Quy tắc không chỉ đếm các lượt đang mở. Lượt đã kết thúc cũng không cho phép quầy tự tạo thêm lượt từ cùng lịch. Nếu quy trình cho phép thay thế một lượt bị lập sai, đó phải là một hồ sơ điều chỉnh riêng có quyết định, quan hệ thay thế và lưu vết; không phải cách đi vòng trong tiếp nhận thông thường.

### BT-02. Có nguồn phân xử chung

Quầy không tự cấp cho mình quyền tạo lượt chỉ vì màn hình của quầy chưa thấy lượt tồn tại. Quyền xử lý phải được nguồn có thẩm quyền chấp nhận theo một quyết định có thể tra lại. Hai màn hình cùng hiển thị “chờ tiếp nhận” chỉ là hai quan sát; chúng chưa phải hai quyền độc lập.

Một giải pháp chỉ “tìm chưa thấy lượt rồi cho tạo” chưa chứng minh được BT-01. BA cần nêu kết quả phải đạt khi nhiều yêu cầu cùng cạnh tranh, còn cách bảo đảm ở tầng phần mềm thuộc thiết kế kỹ thuật.

### BT-03. Gửi lại cùng ý định không làm tăng số lượt

Một yêu cầu chưa rõ kết quả phải có mã tham chiếu để nối lại. Khi tra cứu hoặc gửi lại đúng ý định đó theo quy trình được duyệt, kết quả phải trở về cùng quyết định hoặc cùng lượt đã được công nhận, thay vì phát sinh lượt khác.

Đổi quầy có thể làm xuất hiện mã yêu cầu khác. Vì vậy chỉ đối chiếu mã yêu cầu là chưa đủ: nguồn phân xử vẫn phải nhận biết hai yêu cầu cùng thuộc một lịch trong cùng phạm vi nghiệp vụ.

### BT-04. Không biết kết quả không đồng nghĩa với thất bại

Mất phản hồi là trạng thái hiểu biết của quầy. Nó không khẳng định nguồn có thẩm quyền đã từ chối hay chưa tạo lượt. Khi chưa xác định được kết quả, phải thể hiện rõ “chưa xác định, cần tra cứu” và giữ đường nối lại. Không thông báo chắc chắn “chưa có lượt” chỉ vì hết thời gian chờ.

### BT-05. Chuyển quyền không tạo lại lượt

Khi quầy A ngừng xử lý và quầy B được nhận bàn giao, định danh lịch, quyết định đã có và lượt được công nhận vẫn được giữ nguyên. Quyền cũ phải được đánh dấu không còn hiệu lực cho các bước tiếp theo. Một thông tin cũ xuất hiện muộn không được làm mất quyết định bàn giao mới hơn.

### BT-06. Không nhân đôi hiệu lực tài chính và phục vụ

Việc trả lại kết quả tiếp nhận cũ, bàn giao quầy hay in lại phiếu không tự phát sinh một khoản thu, một chỉ định hoặc một vị trí hàng đợi độc lập mới. Nếu hoạt động phía sau đã có tham chiếu đến lượt được công nhận, phải kiểm tra và tiếp tục đúng đối tượng đó.

### BT-07. Điều chỉnh phải giữ được lịch sử

Nếu phát hiện dữ liệu cũ đã có hai lượt, không xóa lượt “thừa” tùy tiện, không tự gộp hồ sơ người bệnh và không chuyển kết quả hay tiền sang lượt khác mà thiếu thẩm quyền. Đưa vào luồng xử lý sai lệch, giữ liên kết, lý do, người duyệt và tác động đến các bộ phận liên quan.

## 4. Tách ba loại trạng thái để tránh quyết định sai

Các nhãn dưới đây là nhãn nghiệp vụ do bài học quy ước, không phải bộ mã trạng thái FHIR.

### 4.1. Trạng thái lịch, lượt và yêu cầu là ba chuyện khác nhau

| Lớp trạng thái | Ví dụ trong ca | Ý nghĩa khi hai quầy cùng xử lý |
|---|---|---|
| Lịch hẹn | Đã xác nhận, đã đến, đã tiếp nhận, đã hủy | Nói về kế hoạch và việc thực hiện lịch; phải có liên kết bằng chứng để biết lượt nào được công nhận |
| Lượt tiếp nhận | Chưa có, dự kiến, đã tiếp nhận, kết thúc, bị đánh dấu lập sai | Nói về đối tượng phục vụ cụ thể; đổi quầy không đổi lượt |
| Yêu cầu/quyền xử lý | Đang đề nghị, được phân công, đã có kết quả, chưa xác định, từ chối, đã bàn giao | Nói về đề nghị của quầy và quyền tiếp tục xử lý |

Quầy có thể thấy yêu cầu “chưa xác định” trong khi nguồn có thẩm quyền đã ghi lượt “đã tiếp nhận”. Ngược lại, quầy có quyền xử lý nhưng vẫn chưa hoàn tất đối chiếu danh tính, nên chưa đủ điều kiện công nhận tiếp nhận.

### 4.2. Chuyển trạng thái quyền xử lý

| Từ trạng thái | Bằng chứng/điều kiện cần | Kết quả được phép |
|---|---|---|
| Chưa được phân công | Nguồn có thẩm quyền chấp nhận đề nghị cho đúng lịch, đúng người và đúng phạm vi quyền | Một bên được tiếp tục xử lý; bên còn lại nhận hướng dẫn chờ hoặc bàn giao |
| Đã được phân công | Hoàn tất các điều kiện tiếp nhận đã thống nhất | Nguồn ghi quyết định và một lượt được công nhận, hoặc ghi rõ dùng lại lượt dự kiến phù hợp |
| Đã được phân công nhưng mất phản hồi | Chưa có đủ bằng chứng về kết quả cuối | Quầy chuyển sang chưa xác định và tra cứu, không tự tạo lượt khác |
| Đã có kết quả | Tra lại được lịch, quyết định và lượt tương ứng | Trả lại kết quả hiện hữu cho người đủ quyền; không tạo mới |
| Đang xử lý cần đổi quầy | Có quyết định bàn giao, chủ thể nhận có đủ quyền; kết quả cũ đã được đối soát | Chuyển quyền trên cùng phạm vi; giữ nguyên lượt nếu đã có |
| Quyền không còn hiệu lực | Có bằng chứng đã bàn giao hoặc thu hồi | Không cho tác nhân cũ tiếp tục thay đổi bằng quyền cũ |

Nếu cơ sở áp dụng thời hạn giữ quyền xử lý, hết thời hạn chỉ có nghĩa là cần phân xử lại quyền. Nó không chứng minh yêu cầu trước đã thất bại và cũng không chứng minh chưa tồn tại lượt. Trước khi cấp lại quyền, phải đối soát kết quả cuối và bảo đảm quyền trước không tiếp tục tạo hiệu lực song song.

## 5. Phân xử giữa hai quầy

### 5.1. Ai là bên được đi tiếp?

Chính sách của ca giả lập là: **bên được nguồn có thẩm quyền chấp nhận quyền xử lý trước được tiếp tục**, miễn là các điều kiện tiếp nhận còn hợp lệ. “Trước” ở đây là thứ tự quyết định chính thức trong sổ, không phải giờ trên máy quầy hoặc lời nhân viên nói mình bấm trước.

Không dùng các cách phân xử sau:

- Quầy có đồng hồ hiển thị sớm hơn được thắng.
- Yêu cầu đến muộn hơn ghi đè để “cập nhật mới nhất”.
- Quầy ở gần phòng phục vụ hơn được tạo lượt khác.
- Quản lý cho phép bỏ qua bất biến mà không có quy trình điều chỉnh riêng.
- Một quầy đóng trình duyệt thì mặc định mọi việc trước đó chưa từng xảy ra.

### 5.2. Kết quả phải rõ với bên còn lại

| Kết quả từ nguồn có thẩm quyền | Thông điệp nghiệp vụ phù hợp | Việc quầy nhận thông điệp được làm |
|---|---|---|
| Chưa có bên xử lý và đề nghị được chấp nhận | “Quầy này được tiếp tục tiếp nhận lịch.” | Hoàn tất bước được giao trong phạm vi quyền |
| Quầy khác đang xử lý, chưa có kết quả cuối | “Lịch đang được xử lý. Chờ hoặc yêu cầu bàn giao theo quy trình.” | Không mở lượt song song; tra trạng thái hoặc xin bàn giao |
| Đã có lượt được công nhận | “Lịch đã được tiếp nhận. Tiếp tục trên kết quả hiện có nếu bạn đủ quyền.” | Dùng lại tham chiếu được phép xem; không tạo thêm lượt |
| Chưa xác định được kết quả | “Chưa xác định kết quả tiếp nhận. Đã giữ mã theo dõi để đối soát.” | Giữ yêu cầu theo dõi và chuyển người phụ trách khi cần |
| Thiếu quyền hoặc sai phạm vi | “Bạn không được thực hiện thao tác này. Liên hệ đầu mối tiếp nhận được phân công.” | Không tìm cách mở lịch khác hoặc dùng tài khoản khác để đi tiếp |
| Danh tính/lịch không khớp | “Cần đối chiếu lại lịch và hồ sơ trước khi tiếp tục.” | Tạm dừng; xử lý nhầm lịch hoặc hồ sơ theo luồng riêng |

Thông điệp cho quầy không có quyền xem hồ sơ phải hạn chế chi tiết theo chính sách truy cập. Có thể thông báo không được thực hiện và cung cấp mã hỗ trợ, thay vì để lộ tên, dịch vụ, người chi trả hoặc dữ liệu của lượt hiện có.

```mermaid
flowchart TD
    A[Quầy A đề nghị tiếp nhận] --> C[Nguồn phân xử chung]
    B[Quầy B đề nghị tiếp nhận cùng lịch] --> C
    C --> D{Kết quả chính thức của lịch}
    D -->|Chưa có, đủ điều kiện| E[Phân công một bên xử lý]
    D -->|Bên khác đang xử lý| F[Chờ hoặc bàn giao có kiểm soát]
    D -->|Đã tiếp nhận| G[Trả lại kết quả hiện có theo quyền]
    D -->|Chưa xác định| H[Giữ mã theo dõi và đối soát]
    E --> I[Hoàn tất điều kiện tiếp nhận]
    I --> J[Ghi một lượt được công nhận và quyết định]
    J --> G
    H --> C
    F --> C
```

Sơ đồ mô tả nghĩa vụ nghiệp vụ, không khẳng định một công nghệ cụ thể tự bảo đảm tính duy nhất. Không cho hai quầy tự thương lượng miệng rồi mỗi bên sửa một phần mà không ghi lại quyết định chung.

## 6. Nối lại khi không nhận được phản hồi

### 6.1. Hồ sơ nối lại tối thiểu

Một yêu cầu cần giữ đủ thông tin để người có thẩm quyền tra lại đúng ý định:

| Thông tin | Mục đích |
|---|---|
| Mã yêu cầu tiếp nhận | Nối lần xử lý ban đầu với lần tra cứu hoặc gửi lại |
| Mã cơ sở và mã lịch ổn định | Nhận ra cùng phạm vi ngay cả khi quầy khác gửi yêu cầu khác |
| Tham chiếu hồ sơ người bệnh đã đối chiếu | Tránh nhận kết quả của lịch hoặc người khác |
| Người thực hiện, quầy, vai trò và phạm vi được cấp | Đối soát trách nhiệm và quyền thao tác tại thời điểm tương ứng |
| Nội dung ý định được chấp nhận | Phát hiện việc gửi lại cùng mã nhưng đã thay đổi lịch, người hoặc mục đích |
| Mã quyết định và tham chiếu lượt nếu đã có | Xác nhận kết quả chính thức, không phụ thuộc quầy có nhận được thông báo hay không |
| Kết quả tra cứu gần nhất và chủ thể đang xử lý | Biết đang chờ, đã có kết quả hay đã bàn giao; không dựa vào ảnh chụp màn hình cũ |

Đây là tập thông tin phân tích nghiệp vụ, không phải đặc tả trường dữ liệu chuẩn hay chỉ dẫn lưu dữ liệu nhạy cảm vào nhật ký. Chỉ lưu và hiển thị phần cần cho mục đích được phép.

### 6.2. Ba kết luận phải phân biệt

**Kết luận A: Đã tiếp nhận thành công, chỉ mất phản hồi.** Nguồn có thẩm quyền trả lại mã quyết định và lượt đã có. Quầy tiếp tục trên lượt đó sau khi kiểm tra quyền hiện tại. Nếu phải in lại phiếu, phiếu giữ cùng tham chiếu nghiệp vụ và thể hiện là bản in lại theo quy định của cơ sở.

**Kết luận B: Chắc chắn chưa có hiệu lực và yêu cầu cũ đã kết thúc.** Chỉ áp dụng khi nguồn có thẩm quyền xác nhận yêu cầu trước không tạo lượt, không còn quyền cũ đang có thể tiếp tục phát sinh hiệu lực và không có lượt liên quan cần đối soát. Quầy đủ quyền có thể tiếp tục quy trình tiếp nhận cho chính lịch đó. Đây không phải kết luận rút ra từ một màn hình tìm kiếm không thấy dữ liệu.

**Kết luận C: Chưa thể xác định.** Giữ trạng thái chưa xác định, mã theo dõi và đầu mối chịu trách nhiệm. Không tạo lượt tạm được coi là chính thức ở một quầy khác. Không mặc định thành công, không mặc định thất bại. Nếu phải tổ chức phục vụ trong thời gian gián đoạn, áp dụng quy trình dự phòng đã được cơ sở phê duyệt và đối soát trước khi công nhận lượt trong hệ thống chung.

### 6.3. Những thay đổi không phải “gửi lại cùng yêu cầu”

Nếu nhân viên sửa sang một lịch khác, hồ sơ khác hoặc loại tiếp nhận ngoài phạm vi đã chấp nhận, không trả lại kết quả cũ như thể hai ý định giống nhau. Phải chỉ rõ sự khác biệt, đối soát yêu cầu đang dở và xử lý thay đổi theo thẩm quyền. Tuy nhiên, tạo mã yêu cầu mới cũng không được dùng để né quy tắc một kết quả cho cùng lịch.

Quyền truy cập phải được kiểm tra lại khi nối lại. Một người từng được phép xử lý nhưng đã chuyển vị trí hoặc bị thu hồi quyền không đương nhiên được nhận lại toàn bộ dữ liệu của lượt cũ.

## 7. Phân quyền, bàn giao và lưu vết

### 7.1. Phân công trách nhiệm trong cơ sở giả lập

| Vai trò | Được phép trong phạm vi được cấp | Không được tự quyết |
|---|---|---|
| Nhân viên tiếp nhận | Đối chiếu lịch và hồ sơ; đề nghị xử lý; tra yêu cầu của công việc được giao; tiếp tục trên lượt đúng | Gộp hồ sơ người bệnh; cấp quyền cho mình; xóa lượt sai; thay đổi kết quả dịch vụ |
| Trưởng quầy/người điều phối tiếp nhận | Phân xử hoặc duyệt bàn giao theo phân công; xác nhận đầu mối xử lý trạng thái chưa rõ; ghi nhận sai lệch | Bỏ qua đối chiếu danh tính; xóa lịch sử; tự xác nhận quyền lợi bảo hiểm ngoài thẩm quyền |
| Thu ngân/bộ phận tài chính | Kiểm tra khoản phải thu và giao dịch đã có theo lượt được công nhận; xử lý điều chỉnh theo quy trình được duyệt | Thu lại chỉ vì quầy tiếp nhận gửi yêu cầu lại; coi thao tác bàn giao là một dịch vụ mới |
| Bộ phận quản trị hồ sơ | Xử lý hồ sơ trùng hoặc sai nhận diện theo quy trình riêng và phạm vi được cấp | Coi hai yêu cầu cùng lịch là hai người bệnh rồi lập hồ sơ mới để đi tiếp |
| Người kiểm tra nhật ký được phân công | Xem bằng chứng cần thiết về quyền, quyết định và lịch sử điều chỉnh | Chia sẻ toàn bộ hồ sơ cho các quầy không có nhu cầu công việc |

### 7.2. Bàn giao phải giữ được chuỗi trách nhiệm

Hồ sơ bàn giao cần trả lời: quầy nào đang xử lý, vì sao chuyển, ai duyệt, ai nhận, từ quyết định nào quyền cũ không còn hiệu lực, và đã có lượt chính thức hay chưa. Nếu đã có lượt, bàn giao phải dẫn đến đúng lượt đó. Nếu chưa rõ kết quả, người nhận tiếp nhận trách nhiệm đối soát, không tiếp nhận quyền mở thêm lượt tùy ý.

Thông tin cập nhật từ một quyền cũ không được tự động lật lại bàn giao đã được công nhận. Người tiếp nhận hiện tại phải thấy bằng chứng đủ để biết nguồn gốc quyết định, nhưng không vì bàn giao mà được mở thêm quyền xem dữ liệu chuyên môn.

### 7.3. Ghi gì để có thể kiểm tra lại?

Nhật ký cần liên hệ được các sự kiện đề nghị, phân quyền, chấp nhận hoặc từ chối, tra kết quả, bàn giao, thu hồi quyền và điều chỉnh. Cần nhận ra đối tượng bị tác động, tác nhân, thời điểm ghi nhận, kết quả và lý do theo phạm vi được duyệt. Thứ tự quyết định chính thức phải được phân biệt với thời điểm quầy nhận thông báo.

HL7 FHIR R4 AuditEvent là tài liệu tham khảo cho ghi nhận sự kiện kiểm toán, bao gồm các quyết định quyền truy cập. Nó không thay thế chính sách phân xử nghiệp vụ và không tự ngăn lượt trùng. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html)

Khi phải điều chỉnh đối tượng đã lập sai, cần phân biệt nhật ký thao tác với bằng chứng nguồn gốc và hoạt động tạo/sửa phiên bản của bản ghi. FHIR R4 Provenance mô tả nhóm thông tin về nguồn gốc này; bài chỉ tham khảo ý nghĩa, không yêu cầu mọi cơ sở phải triển khai một resource cụ thể. [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html)

## 8. Sản phẩm mẫu: hai quầy, một kết quả và một lần nối lại

### 8.1. Dữ kiện giả lập

Các mã dưới đây chỉ dùng cho worksheet, không trỏ đến dữ liệu hoặc dịch vụ thật.

| Thành phần | Giá trị và giả định |
|---|---|
| Cơ sở | MP-01 |
| Hồ sơ đã được đối chiếu | NB-GD-040 |
| Lịch | LH-GD-071, đã xác nhận cho một lần đến ngoại trú chính tại MP-01 |
| Tình trạng đầu ca | Chưa có lượt dự kiến và chưa có lượt tiếp nhận cho lịch này |
| Quầy A | QA-01, nhân viên NV-GD-A, đủ quyền tiếp nhận loại lịch này |
| Quầy B | QB-02, nhân viên NV-GD-B, đủ quyền tiếp nhận loại lịch này |
| Yêu cầu tại A | TN-GD-A5, đúng lịch và đúng hồ sơ |
| Yêu cầu tại B | TN-GD-B8, cùng lịch và cùng hồ sơ; khác mã yêu cầu với A |
| Nguồn phân xử | Sổ quyết định tiếp nhận chung của MP-01 |
| Phí giả định cho một lần phục vụ | 300.000 đồng; theo giả định bài tập, phần người bệnh chịu 120.000 đồng và phần bên chi trả bảo hiểm chịu 180.000 đồng sau xác nhận quyền lợi |
| Trạng thái tiền, chỉ định và kết quả lúc đầu | Chưa thu tiền; chưa có chỉ định; chưa có kết quả |

Các khoản tiền chỉ minh họa việc không nhân đôi nghĩa vụ tài chính. Chưa xác nhận quyền lợi thì phần 180.000 đồng chỉ là dự kiến, không phải cam kết thanh toán của tổ chức bảo hiểm. Cách tính quyền lợi thực tế không nằm trong bài.

### 8.2. Các thẻ bằng chứng đã cho

Đây là hồ sơ quyết định được cung cấp sẵn để phân tích trên giấy. Người học không thực hiện thao tác đồng thời lên phần mềm.

| Thẻ | Bằng chứng có thẩm quyền | Điều quầy quan sát được |
|---|---|---|
| E1 | Sổ chấp nhận quyền xử lý TN-GD-A5 cho QA-01 | A biết mình được tiếp tục; màn hình B vẫn đang hiển thị dữ liệu cũ |
| E2 | Sổ ghi quyết định QD-GD-301: lịch LH-GD-071 được tiếp nhận thành lượt LK-GD-091 | Phản hồi hoàn tất không đến A; A chỉ biết chưa nhận được kết quả |
| E3 | Sổ đối chiếu TN-GD-B8 với cùng lịch và trả về kết quả đã có LK-GD-091 | B nhận thông báo lịch đã được tiếp nhận, không được cấp một lượt mới |
| E4 | A tra TN-GD-A5, sổ trả lại QD-GD-301 và LK-GD-091 | A xác định đây là thành công đã ghi nhận, không còn coi là thất bại |
| E5 | Điều phối duyệt bàn giao BG-GD-012 từ A sang B trên LK-GD-091 do A kết thúc ca; quyền xử lý tiếp theo của A được thu hồi | B nhận bàn giao cùng lượt, A được thông báo quyền hiện tại đã đổi |
| E6 | Một thông báo cũ của A xuất hiện sau bàn giao, vẫn mang tham chiếu quyền trước BG-GD-012 | Nó không cấp lại quyền cho A và không tạo thêm lượt |

### 8.3. Kết quả nghiệp vụ phải thu được

1. MP-01 có đúng một lượt được công nhận cho LH-GD-071: **LK-GD-091**. Hai mã TN không làm tăng số lượt.
2. A được ghi nhận là người thực hiện lần tiếp nhận đã được chấp nhận. B là người tiếp tục công việc sau bàn giao BG-GD-012. Hai trách nhiệm không bị ghi đè thành một.
3. A không nhận phản hồi ở E2 nhưng lượt vẫn tồn tại. E4 là tra lại kết quả, không phải mở lượt khác.
4. B không được tạo một khoản phải thu 300.000 đồng mới vì E3 hoặc E5. Nếu quyền lợi được xác nhận đúng phân bổ giả định, tổng trách nhiệm cho một lần phục vụ vẫn là **120.000 + 180.000 = 300.000 đồng**, không phải 600.000 đồng. Chưa có xác nhận thì giữ phân bổ dự kiến, không ghi bên bảo hiểm đã chấp nhận nợ. Vì chưa thu, số tiền thực nhận trong các thẻ bằng chứng vẫn là **0 đồng**.
5. Không tự tạo chỉ định hoặc kết quả khi trả lại thông tin tiếp nhận cũ. Các bước đó cần quy trình và vai trò có thẩm quyền riêng.
6. Phiếu in lại, nếu có, dẫn đến LK-GD-091 và không đặt người bệnh vào hai luồng chờ độc lập.

### 8.4. Nhánh ngoại lệ cần phân tích

**Nhầm hồ sơ:** Nếu TN-GD-B8 mang NB-GD-041 thay vì NB-GD-040, B phải tạm dừng và đối chiếu danh tính/lịch. Không trả toàn bộ chi tiết của LK-GD-091 cho B chỉ vì mã lịch trùng; không tự gộp hai hồ sơ.

**Lịch bị hủy trước khi có quyết định tiếp nhận:** Đề nghị tiếp nhận cần được đánh giá theo tình trạng có thẩm quyền của lịch. Không dùng ảnh chụp trạng thái “đã xác nhận” cũ để vượt quyết định hủy. Nếu đã tiếp nhận rồi mới có yêu cầu hủy, xử lý trong luồng hủy/điều chỉnh, không xóa dấu tiếp nhận để tạo lại tùy ý.

**Đã có tiền hoặc dữ liệu phía sau:** Nếu phát hiện một lượt lập sai đã có khoản thu, phải đối soát giao dịch, phần từng bên chịu và yêu cầu hoàn/điều chỉnh theo thẩm quyền. Không đánh dấu “đã hoàn” chỉ vì lượt bị hủy. Nếu có kết quả cần điều chỉnh, giữ phiên bản, lý do và nguồn gốc điều chỉnh theo quy trình kết quả; không chuyển hoặc sửa âm thầm để làm hai lượt trông như một.

**Không tra được sổ:** Cả A lẫn B giữ tham chiếu theo dõi, chuyển đầu mối điều phối và thực hiện quy trình gián đoạn đã phê duyệt. Không có kết luận nào cho phép khẳng định “chắc chắn chưa có lượt” trong lúc bằng chứng còn thiếu.

### 8.5. Phiếu kết luận và tiêu chí chấp nhận hoàn chỉnh

Phiếu dưới đây là sản phẩm BA đã điền sau E6, để đối chiếu trên tài liệu, không phải chỉ dẫn thao tác ứng dụng:

| Nội dung cần chốt | Kết luận theo bằng chứng | Căn cứ/giới hạn |
|---|---|---|
| Phạm vi bảo vệ | MP-01 + LH-GD-071, hồ sơ đã đối chiếu NB-GD-040 | Chỉ ca ngoại trú chính tại mục 2.1 |
| Kết quả chính thức | QD-GD-301, đúng một lượt LK-GD-091 | E2 và E4; thiếu phản hồi tại A không hủy quyết định |
| Hai yêu cầu | TN-GD-A5 và TN-GD-B8 cùng quy về kết quả này | E3; khác mã yêu cầu không làm khác lịch |
| Trách nhiệm ban đầu | NV-GD-A tại QA-01 thực hiện lần tiếp nhận được chấp nhận | E1–E2, giữ lịch sử thay vì ghi đè bằng người nhận bàn giao |
| Trách nhiệm hiện hành | NV-GD-B tại QB-02 tiếp tục phần công việc được giao trên LK-GD-091 | BG-GD-012 tại E5; thông báo E6 không khôi phục quyền cũ của A |
| Phạm vi thông tin | Chỉ trả tham chiếu và nội dung cần thiết cho quyền hiện tại | Quyền tiếp nhận không đồng nghĩa quyền xem toàn bộ kết quả |
| Tài chính | Một lần phục vụ 300.000 đồng; phân bổ dự kiến 120.000/180.000 đồng, chỉ công nhận phân bổ khi có xác nhận quyền lợi; tiền thực nhận 0 đồng | E1–E6 không chứa giao dịch thu hay bằng chứng xác nhận quyền lợi; không suy diễn đã thu hoặc bảo hiểm đã nhận nợ |
| Dữ liệu phục vụ | Chưa có chỉ định, chưa có kết quả; nếu in lại thì dùng LK-GD-091 | Không có thẻ nào cho phép tạo các đối tượng này hoặc thêm luồng chờ độc lập |

Bộ tiêu chí chấp nhận sau mô tả kết quả cần kiểm chứng bằng thẻ bằng chứng giả lập; không yêu cầu người học tạo tình trạng đồng thời trên hệ thống:

| Mã | Given — Bối cảnh | When — Sự kiện trên hồ sơ | Then — Kết quả phải đạt |
|---|---|---|---|
| AC-01 | Hai yêu cầu đúng người, cùng MP-01 + LH-GD-071; sổ chấp nhận A tại E1 | Xét yêu cầu B trong cùng phạm vi | B không được quyền mở lượt song song; nếu chưa có kết quả cuối thì chờ/đề nghị bàn giao, không tự lấy quyền của A |
| AC-02 | QD-GD-301 đã công nhận LK-GD-091 tại E2, A chưa nhận phản hồi | Đối chiếu TN-GD-A5 tại E4 hoặc TN-GD-B8 tại E3 | Cùng trở về LK-GD-091 theo quyền; số lượt được công nhận vẫn là 1, không phải 2 |
| AC-03 | BG-GD-012 đã bàn giao cho B và thu hồi quyền xử lý tiếp của A | Thông tin theo quyền cũ của A xuất hiện tại E6 | Giữ B là đầu mối hiện hành, không đổi lượt và không xóa lịch sử thực hiện của A |
| AC-04 | Lượt cũ đã có, chưa thu tiền và chưa có chỉ định/kết quả như đề bài | B nhận bàn giao hoặc A tra lại kết quả | Không phát sinh thêm khoản phải thu 300.000 đồng, giao dịch thu, chỉ định, kết quả hay luồng chờ độc lập; tiền thực nhận vẫn 0 đồng |
| AC-05 | Nhánh ngoại lệ: yêu cầu B ghi NB-GD-041 trong khi lịch gắn NB-GD-040 | Người phân tích đối chiếu lịch với hồ sơ | Tạm dừng đối chiếu danh tính, không tự gộp hồ sơ và không tiết lộ toàn bộ lượt của người khác |
| AC-06 | Nhánh ngoại lệ: chưa có đủ bằng chứng vì không tra được sổ | Người phân tích đánh giá yêu cầu nối lại | Ghi “chưa xác định”, giữ mã theo dõi và đầu mối đối soát; không khẳng định 0 lượt hoặc cấp thêm lượt chính thức |

### 8.6. Vì sao chọn cách thiết kế này?

1. **Phạm vi ổn định thay cho mã từng quầy:** MP-01 + LH-GD-071 giữ được cùng một ý định phục vụ khi hai quầy dùng mã TN khác nhau. Chỉ dựa vào mã TN sẽ bỏ sót việc hai yêu cầu thực chất là cùng lịch; chỉ dựa vào người và ngày lại chặn nhầm lịch độc lập.
2. **Tách kết quả chính thức khỏi việc nhận thông báo:** QD-GD-301 tồn tại độc lập với phản hồi A quan sát. Nhờ đó mất phản hồi dẫn đến đối soát cùng lượt, không dẫn đến nghĩa vụ phục vụ hoặc tài chính thứ hai.
3. **Tách người thực hiện khỏi người đang có quyền:** Lịch sử ghi A thực hiện, còn BG-GD-012 giao B xử lý tiếp. Cách tách này giải thích được trách nhiệm và chặn việc thông tin cũ tự khôi phục quyền, mà không cần xóa dấu người cũ.
4. **Đối soát tài chính và dữ liệu phía sau riêng:** Giữ một lượt chưa đủ chứng minh đã thu đúng hoặc đã hoàn tiền. Phiếu nêu riêng khoản dự kiến, bằng chứng quyền lợi và tiền thực nhận; nếu có sai lệch kèm kết quả thì dùng luồng điều chỉnh có phê duyệt và giữ phiên bản như mục 8.4.

## Bài thực hành

### Cách làm và sản phẩm cần nộp

Dùng bảng giấy hoặc một bản tài liệu rời không kết nối hệ thống thật. Không dùng thông tin bệnh nhân thật, không tạo yêu cầu trên ứng dụng vận hành và không thử tạo tình trạng cạnh tranh giữa các máy.

Với mỗi ca độc lập bên dưới, điền sáu mục:

1. Phạm vi lịch cần bảo vệ.
2. Những gì đã biết chắc và những gì còn chưa rõ.
3. Số lượt được công nhận có thể kết luận từ bằng chứng.
4. Ai được làm bước tiếp theo, trên đối tượng nào.
5. Bằng chứng còn thiếu hoặc điều kiện để công việc được tiếp tục.
6. Tác động được phép lên khoản phải thu, giao dịch thu và dữ liệu phục vụ.

Các ca đều xét tại MP-01 theo phạm vi mục 2.1. Không cộng số lượt hoặc tiền của các ca độc lập với nhau; dữ kiện không nêu phải ghi là chưa đủ bằng chứng, không tự suy từ ca khác.

### Đề bài

Bảy ca độc lập đi từ nhận diện kết quả đã có (W1), phân loại bằng chứng còn thiếu hoặc đã kết thúc (W2–W3), đến quyền hiện hành (W4), biên phạm vi (W5–W6) và hồ sơ sai lệch liên bộ phận (W7). Mỗi ca nộp một phiếu đủ sáu mục trên cùng kết luận có lý do; không cần thực hiện thao tác phần mềm.

| Ca | Hồ sơ giả lập được cung cấp | Quyết định người học cần giải thích |
|---|---|---|
| W1 | LH-GD-071 có quyết định QD-GD-301 dẫn đến LK-GD-091. A mất phản hồi. B có mã yêu cầu khác nhưng cùng lịch, đủ quyền tra cứu | A và B có được mở thêm lượt không? B được dẫn đến đâu? |
| W2 | LH-GD-072 có yêu cầu TN-GD-C2 chưa nhận phản hồi. Không truy cập được nguồn có thẩm quyền; màn hình quầy không hiện lượt | Có được kết luận số lượt bằng 0 không? Cần ghi trạng thái nào? |
| W3 | Với LH-GD-073, nguồn có thẩm quyền xác nhận yêu cầu trước kết thúc không có hiệu lực, không có lượt, không còn quyền cũ có thể tiếp tục; nhân viên hiện tại đủ quyền | Điều kiện tiếp tục khác W2 ở đâu? |
| W4 | LH-GD-074 đã có LK-GD-094, đã bàn giao cho B bằng quyết định hiện hành. A nhận thông tin cũ rồi đề nghị sửa dựa trên quyền trước bàn giao | Ai có quyền xử lý tiếp và phải giữ bằng chứng gì? |
| W5 | NB-GD-040 có LH-GD-075 và LH-GD-076 là hai lần đến độc lập đã được duyệt theo chính sách riêng; cùng ngày. Đề bài không có dấu hiệu hai lịch lập trùng | Có được chặn lịch thứ hai chỉ vì cùng người và cùng ngày không? |
| W6 | LH-GD-077 đã có lượt dự kiến LK-GD-097 được đối chiếu đúng phạm vi. Chưa tiếp nhận, chưa thu tiền. Quầy đủ quyền đề nghị tiếp nhận | Vì sao không mặc nhiên tạo lượt mới? Cần đối soát điều gì trước khi dùng lại? |
| W7 | LH-GD-078 có lượt bị báo lập trùng; một giao dịch thu và một kết quả giả lập đã được gắn vào các lượt liên quan. Chưa có quyết định điều chỉnh | Có được xóa một lượt để đạt con số một ngay lập tức không? |

<details>
<summary>Đáp án gợi ý bài thực hành W1–W7</summary>

Các số (1)–(6) dưới đây khớp sáu mục của phiếu cần nộp. Dữ kiện không cho về tiền hoặc tình trạng phục vụ phải ghi “chưa đủ bằng chứng”, không tự điền 0.

- **W1:** (1) MP-01 + LH-GD-071. (2) Đã biết QD-GD-301 và LK-GD-091; mất phản hồi chỉ là điều A quan sát. (3) Một lượt được công nhận. (4) A tra lại cùng yêu cầu trong quyền hiện hành; B tra kết quả LK-GD-091 theo quyền, chỉ xử lý tiếp khi được phân công/bàn giao. (5) Cần kiểm tra quyền hiện tại và quyết định bàn giao nếu đổi bên xử lý. (6) Không phát sinh nghĩa vụ thu, chỉ định hay kết quả mới từ việc tra lại; W1 không cung cấp chứng từ để suy ra thực thu. Không mở thêm lượt vì đã có quyết định chính thức, dù mã yêu cầu hai quầy khác nhau.
- **W2:** (1) MP-01 + LH-GD-072. (2) Biết TN-GD-C2 chưa nhận phản hồi; chưa biết kết quả có thẩm quyền. (3) Chưa xác định, không thể kết luận 0. (4) Người được phân công giữ mã theo dõi, chuyển điều phối để đối soát yêu cầu trên cùng lịch. (5) Thiếu kết quả chính thức, lượt liên quan và tình trạng quyền cũ. (6) Không cấp thêm hiệu lực tiếp nhận hoặc nghĩa vụ thu để thay thông tin thiếu; chưa đủ chứng từ kết luận tiền/chỉ định/kết quả. Màn hình không hiện lượt không chứng minh yêu cầu chưa có hiệu lực.
- **W3:** (1) MP-01 + LH-GD-073. (2) Biết yêu cầu trước đã kết thúc không có hiệu lực, không có lượt và không còn quyền cũ. (3) Hiện có 0 lượt theo xác nhận, có thể công nhận 1 lượt sau khi hoàn tất quy trình hợp lệ. (4) Nhân viên hiện tại đủ quyền tiếp tục trên cùng lịch. (5) Kiểm tra danh tính, tình trạng lịch và các điều kiện tiếp nhận còn lại trước quyết định mới. (6) Chỉ ghi khoản phải thu/dữ liệu phục vụ theo bước có thẩm quyền thực sự phát sinh; không tự suy ra đã thu tiền. Khác W2, W3 có đủ bằng chứng về kết quả cuối và quyền cũ, không chỉ là không thấy dữ liệu.
- **W4:** (1) MP-01 + LH-GD-074. (2) Biết LK-GD-094 đã bàn giao cho B; thông tin A mang quyền cũ. (3) Giữ một lượt LK-GD-094, không thêm lượt vì đổi quầy. (4) B là đầu mối hiện hành; A không dùng quyền đã hết hiệu lực để sửa tiếp. (5) Giữ quyết định bàn giao, lịch sử quyền A/B, tham chiếu lượt và đề nghị cũ để kiểm tra. (6) Bàn giao không tạo nghĩa vụ thu hoặc dữ liệu phục vụ mới; số tiền thực nhận và dữ liệu đã có cần tra chứng từ vì W4 không nêu. Thông tin đến muộn không làm sống lại quyền A.
- **W5:** (1) Hai phạm vi MP-01 + LH-GD-075 và MP-01 + LH-GD-076. (2) Biết hai lần đến độc lập, không có dấu hiệu lịch trùng; chưa biết tình trạng tiếp nhận từng lịch. (3) Chưa đủ bằng chứng đếm lượt đã có; mỗi phạm vi của ca chỉ tối đa 1 lượt, không gộp chúng để chặn toàn bộ người bệnh trong ngày. (4) Nhân viên đúng phân công đánh giá từng lịch riêng. (5) Cần kết quả hiện hành, đối chiếu hồ sơ và quyền từng lịch; nếu có bằng chứng lịch lập trùng thì chuyển luồng xử lý lịch trùng. (6) Đối soát tiền và dữ liệu phục vụ riêng từng lần đến, không tự nhân đôi hay triệt tiêu khoản nào. Cùng người, cùng ngày không thay thế định danh lịch và không chứng minh hai lịch là một.
- **W6:** (1) MP-01 + LH-GD-077. (2) Biết đã có lượt dự kiến LK-GD-097, chưa tiếp nhận và chưa thu tiền. (3) Một đối tượng lượt dự kiến nhưng 0 lượt đã được công nhận tiếp nhận tại đầu ca; nếu hợp lệ thì công nhận trên chính LK-GD-097. (4) Quầy đủ quyền đề nghị tiếp tục trên lượt đó, không mặc nhiên mở lượt mới. (5) Kiểm tra đúng người, lịch, phạm vi, tình trạng lượt và điều kiện chuyển sang tiếp nhận. (6) Tiền thực nhận ban đầu là 0; khoản phải thu, chỉ định và kết quả cần bằng chứng riêng, không phát sinh thêm chỉ vì dùng lại lượt. Chưa thu tiền không cho phép bỏ qua liên kết lượt và làm tách lịch sử phục vụ.
- **W7:** (1) MP-01 + LH-GD-078. (2) Biết có báo cáo lượt trùng, một giao dịch thu và một kết quả gắn vào các lượt liên quan; chưa có quyết định điều chỉnh. (3) Chưa thể chốt lượt nào được công nhận chỉ từ báo cáo; không xóa để ép con số 1. (4) Chuyển người có thẩm quyền điều phối cùng tài chính và đầu mối quản lý kết quả để lập phương án. (5) Cần danh tính/lịch, các lượt liên quan, trạng thái giao dịch, phần từng bên chịu, phiên bản kết quả và phê duyệt điều chỉnh. (6) Đối soát tiền và lịch sử kết quả, giữ quan hệ điều chỉnh; chưa đủ dữ kiện để tính số hoàn hoặc tự chuyển kết quả. Một lượt được công nhận sau xử lý không có nghĩa là được xóa sạch dấu vết các lượt lập sai.

</details>

## Lỗi thường gặp và cách sửa

| Lựa chọn dễ gặp | Vì sao không đáp ứng nghiệp vụ? | Hướng sửa yêu cầu |
|---|---|---|
| Chỉ vô hiệu hóa nút sau khi bấm | Chỉ tác động một màn hình, không phân xử được quầy khác hoặc phiên khác | Nêu nghĩa vụ một kết quả chung cho cùng lịch tại nguồn có thẩm quyền |
| Chỉ kiểm tra màn hình chưa có lượt | Thông tin có thể cũ hoặc chưa đủ quyền xem | Phân biệt quan sát của quầy với quyết định được công nhận |
| Chống trùng bằng mã yêu cầu riêng từng quầy | Hai quầy có thể có hai mã cho cùng lịch | Bảo vệ cả ý định gửi lại lẫn phạm vi lịch ổn định |
| Chặn mọi lượt cùng người trong ngày | Có thể ngăn một lần đến độc lập hợp lệ | Giữ phạm vi theo chính sách của loại lịch; không mở rộng quy tắc tùy tiện |
| Mất phản hồi thì tạo lượt mới | Không biết yêu cầu cũ đã có hiệu lực hay chưa | Tra kết quả; giữ trạng thái chưa xác định khi thiếu bằng chứng |
| Hết thời hạn giữ quyền là cho tạo lại ngay | Quyền cũ hoặc lượt đã tạo có thể vẫn tồn tại | Đối soát kết quả, kết thúc hiệu lực quyền cũ rồi mới phân công lại |
| Chuyển quầy thì sao chép lượt | Chia đôi lịch sử, hàng đợi và tài chính | Bàn giao quyền xử lý trên cùng lượt được công nhận |
| Gắn thêm quyền xem hồ sơ cho người yêu cầu thứ hai | Việc tránh trùng không phải căn cứ mở rộng truy cập | Trả thông tin tối thiểu và kiểm tra quyền ở từng bước |
| Xóa lượt trùng để số liệu đẹp | Mất dấu vết tiền, kết quả và trách nhiệm | Điều chỉnh có phê duyệt, quan hệ nguồn gốc và đối soát tác động |

## 9. Chốt yêu cầu với các bên nghiệp vụ

Trước khi chấp nhận một thiết kế cho ca này, BA cần lấy được câu trả lời thống nhất từ tiếp nhận, điều phối, quản trị hồ sơ và tài chính về các điểm sau:

- Loại lịch nào thực sự thuộc chính sách một lượt tiếp nhận chính? Những trường hợp nào bị loại khỏi phạm vi?
- Nguồn nào quyết định một yêu cầu đã được chấp nhận, và ai xử lý khi nguồn đó chưa thể trả kết quả?
- Dữ liệu nào cho phép nhận biết cùng lịch sau đổi giờ, đổi quầy hoặc sửa thông tin hành chính?
- Quầy thứ hai nhìn thấy gì khi một quầy khác đang xử lý hoặc đã tiếp nhận? Thông tin đó có phù hợp quyền của quầy không?
- Ai được bàn giao, thu hồi hoặc cấp lại quyền xử lý? Quyết định nào làm quyền cũ hết hiệu lực?
- Khi đã có lượt dự kiến, quy trình công nhận tiếp nhận tiếp tục trên đối tượng nào?
- In lại phiếu, nối lại tiếp nhận hoặc bàn giao có giữ một vị trí hàng đợi và một phạm vi tài chính được công nhận không?
- Nếu đã tồn tại lượt lập sai kèm khoản thu hoặc kết quả, ai duyệt phương án điều chỉnh, ai đối soát và bằng chứng nào phải được giữ?

Một yêu cầu chỉ ghi “không cho tạo trùng” còn quá mơ hồ. Yêu cầu sử dụng được phải chỉ ra **trùng theo phạm vi nào, ai phân xử, bằng chứng kết quả ở đâu, người thiếu quyền nhận thông tin gì và công việc nối lại thế nào khi chưa biết kết quả**.

## Câu hỏi tự kiểm tra

1. Vì sao chính sách một lịch có tối đa một lượt của ca không thể được phát biểu thành “FHIR cấm một lịch có nhiều Encounter”?
2. Quyền được phân công xử lý có tự chứng minh rằng tiếp nhận đã hoàn tất không? Cần phân biệt hai bằng chứng nào?
3. Nếu đổi giờ của cùng lịch, vì sao không mặc nhiên coi đó là một phạm vi chống trùng mới?
4. Tại sao cần giữ cả người tiếp nhận ban đầu và người đang xử lý sau bàn giao, thay vì chỉ lưu người sửa cuối?
5. Câu “người bệnh chịu 120.000 đồng” có chứng minh đã nhận đủ khoản đó không? Còn thiếu bằng chứng gì?
6. Quyền xem lại kết quả của yêu cầu cũ có được suy ra chỉ từ việc nhân viên từng được phép tiếp nhận không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Không thể: đây là chính sách của ca ngoại trú hẹp, còn FHIR R4 mô tả một Appointment có thể dẫn đến nhiều Encounter. Chính sách nghiệp vụ phải được phê duyệt cho đúng phạm vi, không mượn chuẩn để áp đặt toàn cơ sở.
2. Không. Bằng chứng phân công xác định ai được tiếp tục; quyết định công nhận tiếp nhận liên kết lịch với lượt xác định kết quả cuối. Người có quyền vẫn có thể chưa hoàn tất điều kiện nhận diện hoặc điều kiện lịch.
3. Phạm vi dùng định danh cơ sở và định danh lịch ổn định. Đổi giờ không tự tạo một lần đến độc lập; coi đó là phạm vi mới có thể bỏ qua kết quả đã được công nhận của chính lịch ấy.
4. Hai người mang hai trách nhiệm khác nhau: ai thực hiện quyết định ban đầu và ai được làm bước tiếp theo. Chỉ giữ người sửa cuối làm mất căn cứ kiểm tra trách nhiệm và hiệu lực quyền tại từng quyết định.
5. Không. Đó là phần nghĩa vụ theo giả định phân bổ, không phải chứng từ nhận tiền. Cần giao dịch thu đã được đối soát, gắn đúng lượt, số tiền và trạng thái thực nhận; trong E1–E6 tiền thực nhận là 0 đồng.
6. Không. Phải kiểm tra quyền hiện hành và mục đích tra cứu vì quyền cũ có thể đã bị thu hồi hoặc bàn giao. Chỉ trả dữ liệu tối thiểu được phép, không trả toàn bộ hồ sơ để chứng minh không có lượt trùng.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ ca áp dụng, ca loại trừ và chủ thể phê duyệt chính sách một lượt; không áp đặt thành quy tắc FHIR chung.
- [ ] Phạm vi chống trùng dùng cơ sở và lịch ổn định; có đối chiếu hồ sơ, không thay bằng người và ngày.
- [ ] Phân biệt lịch, lượt, yêu cầu/quyền xử lý với chỉ định, kết quả và giao dịch thu trong từng kết luận.
- [ ] Xác định nguồn phân xử chung, thứ tự quyết định chính thức và mã để tra lại kết quả.
- [ ] Kết luận mất phản hồi thuộc một trong ba nhóm mục 6.2, không suy ra thất bại chỉ từ màn hình không thấy lượt.
- [ ] Yêu cầu thứ hai cùng lịch và lần in lại chỉ quy về kết quả hiện hữu theo quyền, không mở lượt hoặc luồng chờ độc lập mới.
- [ ] Bàn giao giữ nguyên tham chiếu lượt, người thực hiện ban đầu, người nhận hiện hành và bằng chứng quyền cũ hết hiệu lực.
- [ ] Nhánh sai hồ sơ hoặc thiếu quyền dừng đúng bước và không tiết lộ chi tiết ngoài mục đích được phép.
- [ ] Đối soát một khoản 300.000 đồng trong ca; chỉ công nhận phân bổ 120.000/180.000 đồng khi có xác nhận quyền lợi, không ghi đã thu khi thiếu giao dịch.
- [ ] Hồ sơ sai lệch có tiền/kết quả phải đi qua người có thẩm quyền, lưu quan hệ điều chỉnh và phiên bản, không xóa để làm đẹp số lượt.
- [ ] Toàn bộ bài thực hành chỉ dùng thẻ bằng chứng giả lập trên tài liệu, không hướng dẫn thao tác hệ thống thật hay chẩn đoán/điều trị.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu chính thức phiên bản FHIR R4 4.0.1, được dùng để làm rõ khái niệm, không phải để suy ra chính sách phân xử hai quầy của cơ sở giả lập:

1. [HL7 FHIR R4: Appointment](https://hl7.org/fhir/R4/appointment.html): phân biệt lịch hẹn với lần phục vụ và nêu khả năng một lịch dẫn đến nhiều Encounter.
2. [HL7 FHIR R4: Encounter](https://hl7.org/fhir/R4/encounter.html): phạm vi lượt và sự khác nhau về tổ chức lượt giữa các cơ sở.
3. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tham khảo ý nghĩa ghi nhận sự kiện và quyết định truy cập.
4. [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html): tham khảo thông tin nguồn gốc và hoạt động tạo, sửa phiên bản dữ liệu.

Các mã yêu cầu, nhãn trạng thái, quy tắc phân công, bước bàn giao và số tiền trong bài là lựa chọn minh họa của worksheet. Không áp dụng trực tiếp chúng như quy định pháp lý, hợp đồng bảo hiểm, chuẩn liên thông hoặc quy trình chuyên môn của một cơ sở thật.
