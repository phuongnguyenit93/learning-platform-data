# Theo dõi lần cấp lại, bản in và tài liệu đã được thay thế

> **Trọng tâm bài học:** Thiết kế sổ theo dõi phân biệt lần cấp, tác vụ in và bản giao, để biết mỗi bộ thuộc phiên bản nào và hiện do ai quản lý. **Nguyên tắc cốt lõi:** Giữ nguyên lịch sử đã giao; việc cấp bản thay thế, thông báo, nhận lại và tiêu hủy bản cũ là những sự kiện độc lập, không được suy ra từ nhau.

## Mục tiêu học tập

- Phân loại đúng ba trường hợp: thử in lại do lỗi, cấp lại sau bàn giao và cấp phiên bản thay thế.
- Thiết kế chuỗi liên kết từ quyết định cho phép đến gói phiên bản, tác vụ in, bản giao và việc theo dõi bản cũ.
- Tính riêng số lần cấp, bộ đã từng giao, trang, tờ giấy và phí theo từng bên chịu từ một sổ sự kiện giả lập.
- Xác định đúng các bản giao bị ảnh hưởng khi một phiên bản nguồn được thay thế, kể cả bản khai báo mất hoặc đã nhận lại.
- Viết tiêu chí nghiệm thu cho quyền nhận thay đổi, kết quả in chưa xác định và nguồn đổi trước bàn giao mà không sửa ngược lịch sử.

## 1. Bài toán vận hành cần giải quyết

Một tài liệu đã được cấp không kết thúc vòng đời khi người nhận rời quầy. Người nhận có thể xin cấp lại vì thất lạc; máy in có thể in dở; phiên bản nguồn có thể được điều chỉnh sau đó. Nếu hệ thống chỉ lưu một cờ “đã in”, cơ sở không biết bản nào thực sự được giao, bản nào còn nằm tại quầy và ai đang giữ phiên bản đã được thay thế.

Bài học tập trung vào sổ theo dõi cung cấp hồ sơ: nối được **yêu cầu → quyết định cho phép → phiên bản tài liệu → lần cấp → lần in → bản giao thực tế → xử lý khi có thay thế**. Không trình bày cách diễn giải kết quả, chẩn đoán, điều trị hay xác định hiệu lực pháp lý của bản sao.

Tất cả mã định danh, số tiền và sự kiện dưới đây đều giả lập. Không sử dụng hồ sơ thật, đường dẫn tải hồ sơ thật, chữ ký hay dấu xác nhận thật. Quy tắc về người được nhận, lưu giữ, thu hồi và thu phí phải được chủ quy trình có thẩm quyền xác nhận trước khi áp dụng tại một cơ sở cụ thể.

Các câu hỏi vận hành phải trả lời được:

- Người nhận đã nhận những tài liệu nào, phiên bản nào và bao nhiêu bộ?
- Đây là cấp lại cùng nội dung hay cung cấp phiên bản thay thế?
- Một thao tác in lỗi có làm phát sinh thêm một lần cấp thành công không?
- Sau điều chỉnh tài liệu, những lần cấp trước nào bị ảnh hưởng và ai phụ trách theo dõi?
- Giấy đã in nhưng chưa giao đang do ai quản lý? Một bản khai báo mất có thực sự đã được thu hồi không?
- Phí cấp hồ sơ thuộc trách nhiệm bên nào, có tách khỏi viện phí dịch vụ ban đầu không?

## 2. Phân biệt đúng các đối tượng

| Đối tượng | Ý nghĩa trong nghiệp vụ cung cấp hồ sơ | Không được đánh đồng với |
|---|---|---|
| Hồ sơ người bệnh | Đối tượng quản lý thông tin của một người trong cơ sở | Một bộ giấy được in cho người nhận |
| Lịch hẹn | Kế hoạch đến cơ sở, có thể đổi hoặc hủy | Bằng chứng đã phát sinh lượt khám |
| Lượt khám | Lần tiếp nhận/thực hiện hoạt động gắn với người bệnh | Một yêu cầu cấp tài liệu |
| Chỉ định dịch vụ | Yêu cầu thực hiện một dịch vụ trong quy trình | Kết quả đã được hoàn tất và được phép cấp |
| Kết quả | Đầu ra nghiệp vụ của dịch vụ, có vòng đời điều chỉnh riêng | Tệp PDF hoặc bản giấy đã giao |
| Tài liệu logic | Tài liệu được theo dõi xuyên suốt các lần sửa nội dung | Một phiên bản byte cụ thể của tài liệu |
| Phiên bản tài liệu | Nội dung tại một mốc đã xác định, có nguồn và trạng thái | “Nội dung mới nhất” thay đổi theo thời gian |
| Yêu cầu cung cấp | Đề nghị nhận một phạm vi tài liệu, cho mục đích và người nhận nhất định | Quyết định đã cho phép cung cấp |
| Lần cấp | Một nghiệp vụ cung cấp có mã riêng, gắn phạm vi được duyệt và các bản giao | Một lượt bấm nút in |
| Lần in | Một tác vụ tạo bản giấy từ gói đã chuẩn bị | Bằng chứng giấy đã đến tay người nhận |
| Bản giao | Một bộ hoặc một đơn vị bản sao được định danh để bàn giao | Số trang, số tờ giấy hay số bản ghi nhật ký |

Ví dụ: cùng kết quả giả lập `SYN-KQ-12` có thể tạo tài liệu `SYN-TL-41/v1`, rồi được điều chỉnh thành `SYN-TL-41/v2`. Hai lần in `v1` không tạo hai kết quả mới. Một lần cấp lại `v1` cũng không tạo một lượt khám mới. Việc cấp `v2` không được viết đè vào lịch sử nói rằng lần cấp đầu tiên đã giao `v1`.

### 2.1. Ba việc thường bị gọi chung là “in lại”

| Tình huống | Cách phân loại đề xuất trong bài | Dấu vết cần có |
|---|---|---|
| Máy in kẹt, chưa có bộ hoàn chỉnh để giao | Thử in lại trong cùng lần cấp | Tác vụ in trước, số giấy thực tế, xử lý giấy lỗi, tác vụ kế tiếp |
| Người nhận đã nhận một bộ, nay xin thêm hoặc báo mất | Lần cấp lại mới, kể cả cùng phiên bản | Liên kết lần cấp gốc, lý do, kiểm tra quyền hiện tại, bản giao mới |
| Nguồn đã có phiên bản điều chỉnh được phê duyệt | Lần cấp phiên bản thay thế | Quan hệ phiên bản, các lần cấp bị ảnh hưởng, bản giao mới và việc theo dõi bản cũ |

Nếu cơ sở cho phép một quyết định cấp bao gồm nhiều đợt giao, phải định danh riêng từng đợt và từng bản giao. Không để sự khác nhau về thuật ngữ che mất một lần chuyển giao bổ sung cho bên ngoài. Trong tình huống của bài, mỗi lần cấp thành công có đúng một bộ được giao.

## 3. Quản lý phiên bản và trạng thái thay thế

### 3.1. Giữ nguyên sự thật lịch sử

Một phiên bản được thay thế vẫn cần có dấu vết để giải thích những gì đã xảy ra. Cách quản lý trong bài gồm:

1. Lưu định danh phiên bản cũ và nội dung đã dùng để cấp, trong phạm vi lưu giữ được cơ sở phê duyệt.
2. Tạo phiên bản mới khi nội dung nguồn thay đổi; ghi người/đơn vị chịu trách nhiệm, lý do và thời điểm phê duyệt nghiệp vụ.
3. Lập quan hệ rõ chiều: **phiên bản mới thay thế phiên bản cũ**.
4. Đánh dấu phiên bản cũ không còn là lựa chọn mặc định để cấp hiện hành.
5. Tạo danh sách những lần cấp và bản giao đã dùng phiên bản cũ.
6. Mở việc theo dõi thông báo, cung cấp thay thế hoặc thu hồi theo quyết định được phép; không tự kết luận đã thu hồi.

```mermaid
flowchart LR
    V1["SYN-TL-41/v1: phiên bản đã cấp"] --> C1["SYN-C01: đã giao lần đầu"]
    V1 --> C2["SYN-C02: đã giao khi cấp lại"]
    V2["SYN-TL-41/v2: phiên bản hiện hành"] -->|thay thế| V1
    V2 --> C3["SYN-C03: bản thay thế đã giao"]
    C1 --> F1["Theo dõi bản cũ: khai báo mất"]
    C2 --> F2["Theo dõi bản cũ: đã nhận lại tại cơ sở"]
```

Mũi tên “thay thế” không có nghĩa hệ thống đã lấy lại mọi bản giấy. Cũng không có nghĩa người nhận đã đọc thông báo. Đây là các sự kiện phải được ghi nhận riêng.

HL7 FHIR R4 phân biệt trạng thái của `DocumentReference` với trạng thái tài liệu được tham chiếu, đồng thời có quan hệ `relatesTo` mang mã `replaces`. Có thể tham khảo sự phân biệt này khi thiết kế quản lý phiên bản; đây không phải một sổ quản lý bản in hoàn chỉnh. [HL7 FHIR R4: DocumentReference](https://hl7.org/fhir/R4/documentreference.html).

### 3.2. Không dùng một trạng thái chung cho tất cả vòng đời

| Trục theo dõi | Ví dụ trạng thái nội bộ | Điều trạng thái đó không chứng minh |
|---|---|---|
| Phiên bản tài liệu | Chờ phê duyệt, được phép cấp, đã được thay thế, ghi nhận nhầm | Bản giấy bên ngoài đã được thu hồi |
| Lần cấp | Chờ xét, được duyệt, chuẩn bị, đã giao, tạm dừng, hủy | Mọi tài liệu trong yêu cầu đều đã được giao |
| Tác vụ in | Chờ in, đang in, thành công, lỗi, chưa xác định kết quả | Đã bàn giao cho người được nhận |
| Bản giấy | Đang giữ tại quầy, đã giao, đã nhận lại, đã tiêu hủy có xác nhận, chưa rõ vị trí | Nội dung nguồn hiện vẫn còn là phiên bản hiện hành |
| Theo dõi thay thế | Chưa phân công, đang xử lý, đã thông báo, đã cấp thay thế, còn việc chưa khép | Người nhận đã trả lại mọi bản cũ |

Các nhãn trong bảng là mô hình đề xuất cho bài học, không phải tập mã bắt buộc của FHIR. Có thể sử dụng trường độc lập hoặc sự kiện để biểu diễn các trục này. Không gán `superseded` của tài liệu cho mọi bản giấy rồi coi việc xử lý bản giấy đã xong.

## 4. Sổ dữ liệu cần lưu

### 4.1. Tài liệu, gói cung cấp và bản giao

Một thiết kế tối thiểu nên có những nhóm dữ liệu sau:

| Nhóm | Dữ liệu trọng yếu | Mục đích kiểm soát |
|---|---|---|
| Nguồn tài liệu | Mã người bệnh, mã lượt khám liên quan nếu có, mã chỉ định/kết quả nếu có, mã tài liệu logic | Tránh lấy nhầm hồ sơ hoặc nhầm nguồn |
| Phiên bản | Mã phiên bản, phiên bản trước, quan hệ thay thế, trạng thái, thời điểm nguồn, thời điểm phê duyệt | Khôi phục chuỗi điều chỉnh |
| Quyết định cung cấp | Mã yêu cầu, người nhận, phạm vi, mục đích, căn cứ cho phép, người duyệt, thời hạn áp dụng | Chứng minh vì sao lần cấp được phép |
| Lần cấp | Mã lần cấp, loại cấp, mã lần cấp trước, lý do, trạng thái, người thực hiện | Phân biệt lần đầu, cấp lại và cấp thay thế |
| Danh mục gói đã chốt | Từng tài liệu và phiên bản, biến thể cung cấp, số trang, số bộ, định danh tệp xuất | Biết chính xác nội dung đã chuẩn bị |
| Tác vụ in | Mã tác vụ, lần cấp, bản tạo đầu ra, thiết bị được phép, người thao tác, kết quả, số giấy thực tế | Tách lỗi in khỏi thành công cung cấp |
| Bản giao | Mã bản/bộ, lần cấp, tác vụ tạo ra, người nhận, thời điểm giao, bằng chứng bàn giao | Truy vết từng bộ đã đi ra ngoài |
| Việc theo dõi | Phiên bản bị thay thế, bản giao bị ảnh hưởng, người phụ trách, hành động, kết quả, thời hạn xử lý nội bộ | Không bỏ sót bản cũ |
| Thu phí | Mã khoản thu riêng, bên chịu, số tiền, thu/miễn/hoàn theo quyết định, tham chiếu lần cấp | Không tính phí theo số lần bấm in |

Danh mục gói đã chốt là ảnh chụp nghiệp vụ của lần cấp, không phải liên kết động luôn trỏ đến “bản mới nhất”. Nếu nguồn đổi trước khi giao, phải dừng để xét lại và chốt gói mới có lưu vết, không âm thầm thay nội dung trong gói đã duyệt.

### 4.2. Phiên bản nguồn khác với biến thể cung cấp

Cùng một phiên bản nguồn có thể được phép cung cấp dưới các phạm vi khác nhau, chẳng hạn một tập trang được duyệt hoặc bản có che thông tin theo quyết định của bộ phận có thẩm quyền. Vì vậy phải theo dõi thêm **biến thể cung cấp** và danh mục thành phần được phép, không chỉ mã phiên bản nguồn.

- Thay đổi nội dung nguồn: theo luồng điều chỉnh và phê duyệt của đơn vị sở hữu tài liệu.
- Thay đổi phạm vi cung cấp: xét lại quyết định cung cấp và tạo đầu ra tương ứng.
- Thay đổi biểu mẫu trình bày mà không đổi nội dung nguồn: ghi phiên bản biểu mẫu và đầu ra đã tạo; không giả định các tệp có cùng dấu vân tay.
- Cấp lại nguyên gói: chỉ dùng khi quyền hiện tại vẫn cho phép đúng phạm vi, đúng người nhận và đúng loại phiên bản.

Nhân viên cấp hồ sơ không sửa nội dung chuyên môn nguồn để làm cho hai bản “khớp nhau”. Mọi khác biệt cần được phân loại và chuyển đúng chủ quy trình.

### 4.3. Dấu vân tay tệp và giới hạn của nó

Có thể lưu thuật toán cùng giá trị băm của tệp nguồn và tệp đầu ra để kiểm tra toàn vẹn. Phải ghi rõ đang băm đối tượng nào. Nếu bản xuất thêm số bản sao hoặc khác biểu mẫu, giá trị băm của nó có thể khác tệp nguồn một cách hợp lệ.

Giá trị băm khớp chỉ cho biết quan hệ toàn vẹn trong cơ chế kiểm tra đã chọn. Nó không tự chứng minh người nhận có quyền, tài liệu là bản hiện hành, chữ ký hợp lệ hay bản giấy chưa bị sao chép thêm. Không dùng một chuỗi băm làm “giấy phép” tải hoặc in hồ sơ.

## 5. Quy trình cấp lại có kiểm soát

### Bước 1: Tiếp nhận đúng bản chất yêu cầu

Tạo yêu cầu có mã riêng hoặc đợt giao bổ sung theo mô hình của cơ sở. Ghi lý do cấp lại có cấu trúc: thất lạc, hư hỏng, cần thêm bộ, nhận bản thay thế, lỗi in trước bàn giao. Phân biệt thông tin do người nhận khai báo với điều cơ sở đã xác nhận.

“Người nhận nói đã mất bản cũ” là một khai báo, không phải sự kiện “cơ sở đã thu hồi bản cũ”. Không yêu cầu ghi thêm nội dung nhạy cảm không cần thiết trong lý do tự do.

### Bước 2: Kiểm tra lại quyền hiện tại

Không sao chép máy móc quyết định duyệt của lần đầu. Cần xác nhận người nhận hiện tại, phạm vi được phép, mục đích, căn cứ và điều kiện áp dụng tại thời điểm cấp lại. Quyền xem hồ sơ nội bộ không mặc nhiên bao gồm quyền xuất hoặc in cho người khác.

Nếu người nhận đổi từ người bệnh sang đại diện hoặc tổ chức, cần một quyết định phù hợp với người nhận mới. Một lần cấp trước thành công không tạo quyền nhận không thời hạn. Khi quyền hết hiệu lực, bị thu hồi hoặc chưa xác minh được, giữ yêu cầu ở trạng thái chờ/tạm dừng và chuyển bộ phận có thẩm quyền; không tìm cách bỏ qua kiểm soát.

### Bước 3: Chọn đúng phiên bản và chốt gói

Theo quy tắc giả lập của bài, luồng thông thường chọn phiên bản hiện hành đã được phép cấp. Yêu cầu lấy lại phiên bản lịch sử phải được xét riêng theo chính sách của cơ sở và được đánh dấu đúng ngữ cảnh lịch sử; không trình bày nó như phiên bản hiện hành.

Chốt mã phiên bản, biến thể, thành phần gói, số trang và số bộ. Kiểm tra lại người bệnh và phạm vi trước khi đưa vào hàng đợi in. Nếu phát hiện quan hệ hồ sơ trùng đã được gộp, dùng ánh xạ định danh đã được phê duyệt và giữ dấu vết nguồn cũ; không mở rộng phạm vi cấp sang toàn bộ hồ sơ chỉ vì hai mã đã được liên kết.

### Bước 4: In và quản lý bản giấy

Tác vụ in gắn với gói đã chốt, không tự truy vấn lại tài liệu mới nhất. Máy in, hàng đợi và vị trí nhận giấy phải nằm trong phạm vi vận hành được phép.

- Ghi số bộ dự kiến và kết quả thực tế tách biệt.
- Giấy in dở hoặc in sai được kiểm kê, giữ an toàn và xử lý theo quy trình; chưa tiêu hủy thì không ghi đã tiêu hủy.
- Một tác vụ báo lỗi có thể vẫn tạo giấy. Nếu chưa rõ đầu ra, kiểm tra và đối chiếu trước khi cho in lại.
- Bản đã in nhưng chưa giao phải có người chịu trách nhiệm và vị trí quản lý phù hợp, không để trên khay dùng chung không kiểm soát.
- Hủy tác vụ trên màn hình không chứng minh hàng đợi in đã dừng hoặc mọi giấy đã được thu lại.

Không đưa nội dung hồ sơ, thông tin xác thực hoặc đường dẫn tải nhạy cảm vào tên tác vụ và nhật ký chung. Nhật ký cũng là dữ liệu cần phân quyền.

### Bước 5: Đối chiếu tại điểm bàn giao

Ngay trước khi giao, đối chiếu người nhận, gói, số bộ và điều kiện cho phép hiện tại. Đồng thời kiểm tra sự kiện nguồn bị thay thế hoặc quyết định cung cấp bị thay đổi trong thời gian chờ. Nếu có thay đổi, tạm dừng, cách ly bộ đã in và chuyển xét lại; không giao chỉ vì “giấy đã ra máy”.

Ghi nhận bàn giao chỉ sau khi đã thực hiện, theo hình thức bằng chứng cơ sở chấp nhận. Xác nhận máy in hoàn tất không phải xác nhận người nhận đã nhận. Nếu nhận một phần, cần danh mục phần đã giao và phần còn lại, không đóng toàn bộ yêu cầu như đã giao đủ.

### Bước 6: Theo dõi sau cấp

Khi nhận thông tin một phiên bản đã bị thay thế, tìm các bản giao dựa trên mã phiên bản và danh mục gói lịch sử. Lập danh sách xử lý có chủ việc, thời hạn nội bộ và kết quả từng hành động.

Việc liên hệ chỉ được thực hiện bởi người/quy trình được cơ sở cho phép, qua kênh đã xác minh và trong phạm vi thông tin cần thiết. Bài học không thực hiện gửi thông báo hay liên hệ người thật. Trạng thái “đã thông báo”, “đã cấp bản thay thế” và “đã nhận lại bản cũ” phải được chứng minh riêng.

## 6. Phân quyền và trách nhiệm

| Vai trò giả lập | Được thực hiện trong phạm vi phân công | Không tự thực hiện |
|---|---|---|
| Nhân viên tiếp nhận yêu cầu | Ghi yêu cầu, đối chiếu thông tin cần thiết, xem tiến độ | Sửa nội dung nguồn hoặc tự nới phạm vi được nhận |
| Người xét duyệt cung cấp | Quyết định người nhận, phạm vi, loại phiên bản theo chính sách | Biến một bản in lỗi thành bằng chứng đã giao |
| Nhân viên in và bàn giao | Thực hiện gói được duyệt, kiểm kê giấy, ghi bàn giao thực tế | Chọn thêm tài liệu ngoài gói hoặc in cho người nhận khác |
| Đơn vị sở hữu tài liệu nguồn | Xử lý điều chỉnh và phê duyệt nội dung theo quy trình được giao | Xóa dấu vết các bản đã cấp trước đó |
| Đầu mối theo dõi thay thế | Quản lý danh sách ảnh hưởng, kết quả thông báo/nhận lại | Khẳng định đã thu hồi chỉ vì đã gửi thông báo |
| Thu ngân/kế toán | Ghi thu, miễn, hoàn và bên chịu phí theo quyết định | Quyết định thay cho bộ phận cung cấp về quyền nhận hồ sơ |
| Người kiểm tra nhật ký được phân quyền | Kiểm tra chuỗi sự kiện và bất thường | Xem nội dung không cần cho nhiệm vụ hoặc sửa lịch sử để cân số |

Việc đã thanh toán không tự tạo quyền nhận. Ngược lại, quyền được nhận cũng không tự xác định bên chịu phí. Hai kiểm soát phải được quyết định và đối chiếu riêng. Nếu đã thu tiền nhưng yêu cầu bị hủy, lập tham chiếu đến luồng hoàn/điều chỉnh thu có phê duyệt; không xóa khoản thu và không tự động hoàn chỉ từ cờ “hủy in”.

## 7. Sản phẩm mẫu: cấp lại rồi nhận phiên bản thay thế

### 7.1. Dữ kiện giả lập và quy tắc áp dụng

- Người bệnh `SYN-NB-0208`, lịch hẹn `SYN-HEN-078`, lượt khám `SYN-LK-021` là ba đối tượng khác nhau.
- Chỉ định `SYN-CD-12` sinh kết quả `SYN-KQ-12`. Bài chỉ dùng mã và vòng đời, không có dữ liệu kết quả chuyên môn.
- Tài liệu logic `SYN-TL-41` có `v1` dài 3 trang và `v2` dài 4 trang. Mỗi bộ chỉ gồm một tài liệu này; tất cả in một mặt nên một trang đầu ra dùng một tờ giấy.
- Người nhận `SYN-NHAN-A` là người đã được xét duyệt nhận trong từng lần cấp. Đây là mã giả, không phải danh tính thật.
- Mỗi lần cấp thành công trong tình huống giao đúng một bộ. Không có bản sao số, bản phát sinh ngoài các tác vụ đã liệt kê hay phí viện phí lâm sàng trong phép tính.
- Biểu phí học tập: lần đầu 30.000 đồng; cấp lại do khai báo mất 10.000 đồng; cấp thay thế do điều chỉnh từ nguồn được miễn phí cho người nhận. Chi phí vận hành của lần thay thế do cơ sở chịu và theo dõi riêng, không cho số trong bài. Không bên bảo hiểm nào được tính phí cung cấp hồ sơ trong tình huống này.

### 7.2. Diễn biến và cách ghi sổ

| Thứ tự sự kiện | Sự kiện giả lập | Cách ghi đúng |
|---|---|---|
| E01 | `SYN-CAP-01` được duyệt cấp `v1` cho A; tác vụ `SYN-IN-01` in đủ 3 trang | Tạo bản giao `SYN-C01`; sau đối chiếu mới ghi đã giao; thu người bệnh 30.000 đồng |
| E02 | A khai báo mất `C01` và xin cấp lại | Ghi khai báo mất cho `C01`; tạo `SYN-CAP-02` liên kết `CAP-01`; kiểm tra lại quyền của A |
| E03 | `SYN-IN-02` thuộc `CAP-02` bị kẹt sau 2 trang | Ghi 2 tờ in dở, chưa có bộ hoàn chỉnh; nhân viên thu giữ và ghi xác nhận tiêu hủy theo quy trình giả lập |
| E04 | Tác vụ mới `SYN-IN-03` in đủ 3 trang của `v1` | Tạo `SYN-C02`; ghi đã giao sau đối chiếu; thu người bệnh 10.000 đồng cho lần cấp lại, không thêm phí vì lỗi in |
| E05 | Đơn vị nguồn phê duyệt `v2` thay thế `v1` | Giữ lịch sử `v1`; mở danh sách ảnh hưởng gồm `CAP-01/C01` và `CAP-02/C02` |
| E06 | `SYN-CAP-03` được duyệt cấp `v2` cho A để thay thế các bản đã cấp | Liên kết với cả hai bản giao bị ảnh hưởng; không sửa nội dung hai lần cấp trước |
| E07 | `SYN-IN-04` in đủ 4 trang của `v2`; A nhận `SYN-C03` và trả lại `C02` | Ghi giao `C03`, miễn phí theo giả định; ghi `C02` đã nhận lại và đang giữ an toàn, chưa ghi đã tiêu hủy |
| E08 | A vẫn khai báo chưa tìm thấy `C01` | `C01` còn tình trạng vị trí chưa xác định theo khai báo mất; việc theo dõi không được đóng với kết luận đã thu hồi đủ |
| E09 | Một tổ chức giả lập B xin nhận cùng tài liệu dựa vào lần duyệt cho A | Tạo yêu cầu riêng, giữ chờ xét quyền B; không chuẩn bị/in/giao trước quyết định phù hợp |

Các sự kiện chỉ quy định thứ tự, không suy ra thời hạn lưu giữ hay thời hạn pháp lý. Không có thao tác sửa, tạo chữ ký hoặc làm lại dấu xác nhận trong tình huống.

### 7.3. Đối chiếu số lượng cuối tình huống

| Chỉ tiêu | Kết quả | Giải thích |
|---|---:|---|
| Lần cấp đã giao thành công | 3 | `CAP-01`, `CAP-02`, `CAP-03` |
| Lần cấp lại cùng phiên bản sau khi đã giao | 1 | `CAP-02` dùng lại `v1` |
| Lần cấp phiên bản thay thế | 1 | `CAP-03` dùng `v2` |
| Tác vụ in đã thực hiện | 4 | Gồm một lần lỗi; không tính yêu cầu của B |
| Bộ hoàn chỉnh đã tạo và đã từng giao | 3 | `C01`, `C02`, `C03` |
| Trang của các bộ hoàn chỉnh | 10 | 3 + 3 + 4 |
| Tờ giấy in dở đã tiêu hủy có xác nhận | 2 | Từ `IN-02` |
| Tổng giấy đã sử dụng thực tế | 12 tờ | 3 + 2 + 3 + 4; giả định một mặt |
| Bản giao `v1` bị ảnh hưởng bởi thay thế | 2 bộ | `C01`, `C02`, dù hiện trạng giữ bản khác nhau |
| Bản cũ đã nhận lại | 1 bộ | `C02`, đang do cơ sở giữ |
| Bản cũ còn chưa xác định vị trí | 1 bộ | `C01`, không được coi là đã tiêu hủy |
| Bản hiện hành đã giao | 1 bộ | `C03` thuộc `v2` |
| Phí cung cấp đã thu người bệnh | 40.000 đồng | 30.000 + 10.000 + 0; không phát sinh hoàn tiền trong dữ kiện |
| Phí cung cấp tính cho bảo hiểm | 0 đồng | Theo giả định riêng của tình huống |

Có thể cân giấy theo trạng thái cuối: 3 tờ của `C01` chưa rõ vị trí + 3 tờ của `C02` đã nhận lại + 4 tờ của `C03` đã giao + 2 tờ in dở đã tiêu hủy = 12 tờ. Đây là kiểm kê theo thông tin đã ghi nhận, không phải khẳng định cơ sở kiểm soát được bản khai báo mất hay những bản sao ngoài hệ thống mà cơ sở không biết.

Không lấy bốn tác vụ in để kết luận có bốn lần cấp. Không trừ `C02` khỏi lịch sử số bộ **đã từng giao** khi nhận lại; chỉ đổi trạng thái quản lý hiện tại và bổ sung sự kiện nhận lại. Không cộng yêu cầu đang chờ của B vào số lần cấp thành công.

### 7.4. Bộ sổ đầu ra và lý do thiết kế

Sau E09, sổ lần cấp có thể biểu diễn gọn như sau. Các mã rút gọn giữ nguyên đối tượng có tiền tố `SYN-` ở trên; bảng chỉ là mẫu kiểm chứng, không phải hồ sơ hoặc bằng chứng bàn giao thật.

| Lần cấp / liên kết | Gói đã chốt và người nhận | Tác vụ / bản giao | Kết quả và phí người bệnh |
|---|---|---|---|
| `CAP-01`, lần đầu | `TL-41/v1`, 3 trang, 1 bộ, A | `IN-01` → `C01` | Đã giao; đã thu 30.000 đồng |
| `CAP-02`, cấp lại từ `CAP-01` | `TL-41/v1`, 3 trang, 1 bộ, A | `IN-02`: lỗi 2 tờ; `IN-03` → `C02` | Đã giao; đã thu 10.000 đồng; không thu thêm cho lỗi in |
| `CAP-03`, thay thế cho bản thuộc `CAP-01` và `CAP-02` | `TL-41/v2`, 4 trang, 1 bộ, A | `IN-04` → `C03` | Đã giao; miễn phí theo quy tắc giả lập |

Yêu cầu của B nằm ở sổ yêu cầu chờ xét riêng, chưa tạo gói được phép xuất, tác vụ in hay bản giao. Không ép một yêu cầu chưa được duyệt vào bảng các lần cấp đã giao để làm tròn thống kê.

| Bản giao | Nội dung đã thực sự giao | Trạng thái quản lý hiện tại | Việc theo dõi còn lại |
|---|---|---|---|
| `C01` | `TL-41/v1`, 3 trang | Chưa rõ vị trí theo khai báo mất | Chủ việc giả lập `SYN-ROLE-TD` tiếp tục theo dõi theo quyết định được phép; không ghi đã nhận lại |
| `C02` | `TL-41/v1`, 3 trang | Đã nhận lại, giữ an toàn tại cơ sở | Chủ việc `SYN-ROLE-TD` ghi kết quả xử lý tiếp theo khi có; chưa ghi tiêu hủy |
| `C03` | `TL-41/v2`, 4 trang | Đã giao cho A | Không suy ra rằng A đã trả đủ mọi bản cũ |

Bốn điểm thiết kế làm cho bộ sổ giải thích được số liệu:

1. **Khóa riêng cho lần cấp, tác vụ và bản giao:** `IN-02` cùng `IN-03` thuộc một `CAP-02`; chỉ `IN-03` tạo bộ giao `C02`. Nhờ đó lỗi máy in không làm tăng lần cấp hay khoản thu, nhưng 2 tờ lỗi vẫn hiện trong kiểm kê.
2. **Chốt danh mục theo phiên bản, không theo liên kết “mới nhất”:** Hai lần cấp đầu vẫn chỉ đến `v1` khi `v2` xuất hiện. Nhờ vậy truy vấn ảnh hưởng tìm đúng `C01/C02`, không vô tình sửa sự thật thành cả ba lần đều đã giao `v2`.
3. **Tách việc xử lý và tình trạng bản giấy:** Một lần cấp `v2` có thể liên kết hai bản cũ nhưng chỉ nhận lại được một bản. Sổ không đóng việc “thu hồi đủ”; mỗi bản có chủ việc và kết quả riêng, kể cả trường hợp chưa có kết quả cuối cùng.
4. **Thu phí theo lý do và bên chịu, không theo thiết bị:** Sổ phí giữ 40.000 đồng đã thu người bệnh, 0 đồng tính bảo hiểm và lần thay thế được miễn phí người nhận. Chi phí nội bộ do cơ sở chịu chưa có dữ kiện để định lượng, không được gán thành 0 chỉ vì người nhận không trả.

Các tiêu chí Given–When–Then dưới đây là sản phẩm kiểm thử của bộ sổ:

| Mã | Given: trạng thái trước | When: sự kiện | Then: kết quả quan sát được |
|---|---|---|---|
| AC-01 | `CAP-02` được phép cấp 1 bộ `v1`; `IN-02` có 2 tờ lỗi đã xử lý có xác nhận | `IN-03` in đủ và bàn giao `C02` sau đối chiếu | `CAP-02` có 2 tác vụ, 1 bộ đã giao, phí 10.000 đồng; 2 tờ lỗi không thành một bản giao |
| AC-02 | `C01/C02` đều đã từng giao `v1` | Nguồn phê duyệt `v2` thay `v1` | Danh sách ảnh hưởng có đúng hai bản này; lịch sử nội dung đã giao vẫn là `v1` |
| AC-03 | `CAP-03/C03` đã giao; mới nhận lại `C02` | Người thao tác đề nghị ghi đã thu hồi toàn bộ bản cũ | Không chấp nhận kết luận đó; `C01` còn chưa rõ vị trí, `C02` chưa có sự kiện tiêu hủy |
| AC-04 | B chỉ viện dẫn lần duyệt cho A | Tiếp nhận đề nghị cấp cho B | Đề nghị chờ xét quyền riêng, chưa có đầu ra để in/giao; các tổng đã đối chiếu ở mục 7.3 không tăng |

AC-03 và AC-04 là nhánh ngoại lệ của cùng chuỗi đầu-cuối, không phải lý do tạo thêm một lần cấp thành công. Mọi minh chứng trong bài chỉ dùng mã mô phỏng, không có nội dung chuyên môn, chữ ký, con dấu hoặc đường dẫn hồ sơ.

## 8. Nhật ký và khả năng giải thích sau sự kiện

Một chuỗi truy vết đủ dùng cần trả lời được ai đã quyết định, ai đã thao tác, đối tượng nào, vào lúc nào, kết quả gì và dựa vào phạm vi nào. Mỗi sự kiện nên có:

- Mã sự kiện; mã liên kết yêu cầu, lần cấp, phiên bản và bản giao nếu áp dụng.
- Người hoặc hệ thống thực hiện, vai trò, bộ phận và căn cứ phân quyền thích hợp.
- Thời điểm hành động và thời điểm ghi nhận; phân biệt nếu ghi bổ sung muộn.
- Loại hành động: xét quyền, chốt gói, tạo đầu ra, in, giao, nhận lại, ghi nhận thay thế, điều chỉnh số lượng.
- Kết quả thành công, từ chối, lỗi hoặc chưa xác định; mã lý do vừa đủ.
- Tham chiếu bằng chứng được bảo vệ; không chép toàn bộ hồ sơ vào nhật ký.
- Sự kiện trước được bổ sung hoặc hiệu chỉnh nếu có; không sửa ngược lịch sử để che sai sót.

FHIR R4 `Provenance` mô tả hoạt động cùng tác nhân và thực thể liên quan đến việc tạo hoặc thay đổi tài nguyên. Có thể tham khảo để giải thích nguồn gốc phiên bản và quan hệ điều chỉnh. [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html).

FHIR R4 `AuditEvent` phục vụ ghi nhận sự kiện cho kiểm tra, bao gồm quyết định truy cập và sử dụng dữ liệu. Cần phân biệt nhật ký hoạt động này với nguồn gốc nội dung và với sổ bàn giao bản giấy. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

Sự kiện từ ứng dụng và thiết bị có thể cùng phản ánh một tác vụ. Khi tổng hợp báo cáo, liên kết chúng qua mã nghiệp vụ để tránh đếm đôi lần cấp, nhưng vẫn giữ các dấu vết cần thiết. Bản ghi kiểm tra của hệ thống không được dùng thay cho bằng chứng bàn giao thực tế.

## 9. Những ngoại lệ cần thiết kế rõ

| Ngoại lệ | Cách xử lý trong thiết kế nghiệp vụ | Điều cần tránh |
|---|---|---|
| Người dùng bấm yêu cầu cấp lại hai lần | Nhận diện cùng yêu cầu, kiểm tra trạng thái; nếu đã có lần giao, chuyển thành đề nghị bổ sung cần xét | Tạo hai lần thu và hai bộ giấy chỉ vì thao tác lặp |
| Máy in không trả kết quả | Ghi chưa xác định; kiểm tra hàng đợi và giấy thực tế qua người có trách nhiệm trước khi quyết định in tiếp | Đồng nhất hết thời gian chờ với “chưa in ra giấy” |
| Có phiên bản mới sau khi in, trước bàn giao | Dừng giao, giữ bộ cũ có kiểm soát, xét lại gói và lập dấu vết thay đổi | Tự thay mã `v1` thành `v2` trên sổ dù giấy vẫn là `v1` |
| Quyền nhận bị thay đổi sau khi duyệt | Kiểm tra tại điểm giao và tạm dừng nếu không còn đáp ứng | Dùng bản duyệt cũ để bỏ qua tình trạng hiện tại |
| Chỉ một tài liệu trong gói nhiều tài liệu bị thay thế | Dò đúng dòng danh mục và các bản giao chứa tài liệu đó; xác định có cần phát hành lại cả gói theo chính sách | Đánh dấu mọi tài liệu trong hồ sơ đều sai hoặc đều bị thu hồi |
| Đã nhận lại một phần bản cũ | Lưu số lượng, định danh và người nhận lại thực tế, giữ phần chưa khép riêng | Đóng toàn bộ việc theo dõi khi mới nhận một phần |
| Khai báo mất rồi tìm lại được | Thêm sự kiện mới và xử lý bản tìm thấy theo quyết định phù hợp | Xóa khai báo mất trước đó làm mất diễn biến |
| Phát hiện giao nhầm người | Giữ bằng chứng, chuyển đầu mối xử lý sự cố riêng tư và dừng các lần cấp liên quan theo thẩm quyền | Sửa tên người nhận trong lịch sử để che sự cố |
| Đã thu phí nhưng không thể cấp | Giữ liên kết khoản thu; chuyển quy trình xử lý thu/hoàn được duyệt và thông báo trạng thái phù hợp | Coi khoản thu là lý do buộc phải giao hoặc xóa khoản thu |
| Số trang hệ thống khác giấy thực tế | Ghi sai lệch, kiểm kê và điều chỉnh bằng sự kiện có lý do/người xác nhận | Sửa số lượng dự kiến để báo cáo trông khớp |

Một hệ thống không nên chỉ có nút “in lại”. Giao diện cần buộc người dùng chọn đúng bản chất: khôi phục tác vụ lỗi, cấp thêm bộ sau bàn giao, hay cấp phiên bản thay thế. Các lựa chọn có luồng duyệt, liên kết và cách đếm khác nhau.

## 10. Quy tắc kiểm soát có thể nghiệm thu

1. Mọi bản giao đều truy được đến lần cấp, quyết định cho phép và danh mục phiên bản đã chốt.
2. Lần cấp lại sau một lần giao thành công phải giữ liên kết về lần cấp trước và có kết quả xét quyền hiện tại.
3. In thử lại vì lỗi không tự tạo một lần giao; số giấy lỗi được theo dõi riêng với số bộ đủ điều kiện giao.
4. Khi bản nguồn thay thế, lịch sử các lần cấp cũ không đổi nội dung; danh sách ảnh hưởng xác định đúng phiên bản và biến thể liên quan.
5. Tại điểm bàn giao, thay đổi phiên bản hoặc điều kiện cho phép phải làm phát sinh quyết định tiếp tục/tạm dừng có lưu vết.
6. Một bản đã giao chỉ được đánh dấu nhận lại hoặc tiêu hủy khi có sự kiện tương ứng; không suy từ thông báo hoặc từ việc đã cấp bản mới.
7. Mỗi chỉ tiêu báo cáo nêu đơn vị đếm: yêu cầu, lần cấp, tác vụ in, bộ, trang hay tờ giấy. Báo cáo phân biệt lịch sử và trạng thái hiện tại.
8. Thông tin nhận tiền, miễn hoặc hoàn gắn đúng lần cấp và bên chịu; không sinh phí dịch vụ y tế mới từ thao tác in.
9. Quyền xem nội dung, xét duyệt, in, giao và xem nhật ký được phân định; sai quyền không dẫn đến xuất tệp hoặc in thử.
10. Ghi bổ sung/hiệu chỉnh nhật ký có lý do và người thực hiện, không xóa sự kiện cũ để làm biến mất sai lệch.

### Tình huống kiểm chứng tối thiểu

| Điều kiện đầu vào | Hành động cần kiểm chứng | Kết quả quan sát được |
|---|---|---|
| `CAP-02` đang chờ in, `IN-02` có hai trang lỗi | Ghi sự cố rồi in đủ qua `IN-03` | Một lần cấp lại, hai tác vụ in, một bộ được giao, hai tờ lỗi được xử lý riêng |
| `v1` đã giao hai lần, `v2` được phê duyệt thay thế | Mở danh sách ảnh hưởng | Có `C01` và `C02`; không đổi nội dung lịch sử của hai lần cấp |
| `C02` đã nhận lại nhưng `C01` còn khai báo mất | Đóng việc theo dõi với kết luận “thu hồi đủ” | Không được chấp nhận kết luận đó; còn một bản cũ chưa rõ vị trí |
| B chỉ có thông tin lần duyệt cho A | Yêu cầu in cho B | Chưa cho in/giao khi quyền của B chưa được xét phù hợp |
| Tác vụ in báo chưa xác định kết quả | Bấm thử in lại | Phải đối chiếu đầu ra trước; không tự khẳng định tác vụ trước không tạo giấy |
| `v2` xuất hiện khi bộ `v1` đang nằm tại quầy | Thực hiện bàn giao thông thường | Tạm dừng và chuyển xét lại, không âm thầm đổi tham chiếu trên sổ |

## 11. Báo cáo quản trị và câu hỏi cần chốt tại cơ sở

Báo cáo nên tách ít nhất bốn góc nhìn:

- **Cung cấp:** số yêu cầu, số lần cấp thành công, lần cấp lại, lần cấp thay thế, lần từ chối/chờ xét; không cộng lẫn các trạng thái.
- **Giấy và bản sao:** số tác vụ in, số bộ hoàn chỉnh, số đã giao, số đang giữ, giấy hỏng, giấy đã tiêu hủy được xác nhận. Nếu in hai mặt, số trang và số tờ phải được quy đổi theo từng tác vụ, không áp dụng phép chia cố định cho mọi trường hợp.
- **Thay thế:** phiên bản bị thay thế, các bản giao bị ảnh hưởng, kết quả thông báo, nhận bản mới, bản cũ đã nhận lại và phần còn chưa khép.
- **Tài chính:** khoản phải thu/đã thu/miễn/hoàn theo bên chịu và lần cấp; chi phí giấy, nhân công nội bộ ở sổ chi phí riêng. Chỉ tính tỷ lệ khi đã xác định rõ mẫu số và kỳ báo cáo.

Trước khi triển khai, người phân tích nghiệp vụ cần chốt với chủ quy trình: ai được yêu cầu cấp lại; khi nào phải duyệt lại; ai quyết định cung cấp phiên bản lịch sử; bao nhiêu bộ được duyệt; bằng chứng bàn giao nào được chấp nhận; thời điểm nào kiểm tra lại quyền; xử lý giấy chờ giao, giấy lỗi và bản đã nhận lại ra sao; trường hợp nào còn phải theo dõi sau khi cấp thay thế; bên nào chịu phí theo từng lý do. Không tự suy những chính sách này từ tên nút trên phần mềm.

Trọng tâm không phải tăng thêm một cột đếm “số lần in”. Trọng tâm là duy trì được chuỗi sự thật: **đã cho phép gì, đã tạo bản nào, đã giao cho ai, đã thay đổi điều gì và phần nào vẫn chưa được kiểm soát xong**.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Đếm mỗi tác vụ in là một lần cấp | Trộn sự kiện thiết bị với chuyển giao; một lần kẹt giấy làm tăng số lần cấp và có thể thu lặp | Sai: `IN-02` và `IN-03` thành hai lần cấp. Đúng: cả hai gắn `CAP-02`, chỉ `C02` có bàn giao thành công; giữ riêng 2 tờ lỗi |
| Mọi bản giao đều trỏ đến “phiên bản mới nhất” | Liên kết động làm biến mất phiên bản đã thực sự giao, không dò được ảnh hưởng khi điều chỉnh | Chốt `TL-41/v1` trong hai gói đầu; tạo quan hệ `v2` thay `v1`, không đổi lịch sử `CAP-01/CAP-02` |
| Cấp `v2` xong thì đánh dấu mọi bản `v1` đã thu hồi | Đồng nhất cung cấp mới với nhận lại cũ; báo cáo che mất bản khai báo mất | Ghi giao `C03` và nhận lại `C02` bằng hai sự kiện; `C01` vẫn chưa rõ vị trí, không kết luận thu hồi đủ |
| Dùng quyền của A để in cho B hoặc coi đã trả phí là đủ quyền | Không kiểm tra người nhận/phạm vi hiện tại; có nguy cơ cung cấp sai đối tượng | Đưa yêu cầu B vào chờ xét riêng; chặn chuẩn bị đầu ra khi chưa được phép, bất kể A đã nhận hay đã trả tiền |
| Tác vụ hết thời gian chờ liền cho in tiếp | Hiểu thông báo thiết bị là bằng chứng không có giấy; có thể tạo bộ không kiểm soát ngoài sổ | Ghi kết quả chưa xác định, đối chiếu hàng đợi và giấy thực tế qua người phụ trách, rồi mới quyết định thao tác tiếp có lưu vết |
| Nhận lại hoặc hủy trên màn hình là ghi đã tiêu hủy giấy | Lẫn trạng thái ứng dụng với trạng thái vật lý; báo cáo mất dấu giấy đang giữ hoặc còn trong thiết bị | Ghi vị trí quản lý và người chịu trách nhiệm; chỉ thêm sự kiện tiêu hủy khi thực tế có xác nhận theo quy trình được phê duyệt |
| Miễn phí người nhận nghĩa là chi phí cơ sở bằng 0; hủy cấp thì xóa thu | Lẫn doanh thu/thu tiền với chi phí và lịch sử; không theo dõi được nghĩa vụ hoàn | Giữ sổ thu, miễn và hoàn riêng theo lần cấp; lần thay thế miễn phí người nhận nhưng chi phí nội bộ chưa định lượng vẫn ghi là chưa có dữ kiện |

## Bài thực hành

Các bài dưới đây độc lập với nhau và với mục 7; không cộng số liệu giữa các bài. Tất cả chỉ là sổ bản sao mô phỏng, không tạo tệp hồ sơ hoặc thực hiện liên hệ, thu tiền, in hay hoàn tiền thật.

### Bài 1. Phân loại và cân giấy

**Đầu vào:** `SYN-BT1-TL/v1` dài 4 trang, in một mặt, mỗi lần cấp đúng 1 bộ. `SYN-BT1-CAP-A` đã giao qua `IN-A` đủ 4 trang. Người nhận khai báo mất bộ đó; sau khi xét lại quyền, `CAP-B` cấp lại cùng phiên bản. `IN-B` kẹt sau 2 tờ, đã thu giữ và có xác nhận tiêu hủy; `IN-C` in đủ 4 trang và bộ mới đã bàn giao. Phí giả lập đã thu: lần đầu 20.000 đồng, cấp lại 5.000 đồng; lỗi in không tính thêm phí, bảo hiểm không chịu phí. Không có bản hoặc tác vụ khác.

**Đầu ra:** Lập bảng phân loại ba tác vụ vào từng lần cấp; tính số lần cấp thành công, lần cấp lại, tác vụ in, bộ đã từng giao, trang thuộc bộ hoàn chỉnh, tổng tờ đã dùng, số tờ lỗi và tổng phí theo bên chịu. Nêu vì sao khai báo mất không làm giảm lịch sử bộ đã từng giao.

### Bài 2. Dừng đúng khi đầu ra chưa xác định

**Đầu vào:** `SYN-BT2-CAP` được duyệt một bộ `SYN-BT2-TL/v1` dài 5 trang. `SYN-BT2-IN` đã gửi đến thiết bị được phép nhưng trả kết quả chưa xác định; chưa kiểm kê giấy và chưa bàn giao. Trong khi chờ đối chiếu, nguồn thông báo `v2` dài 6 trang được phê duyệt thay `v1`. Không có dữ kiện thu phí, số giấy thực tế hay quyết định cấp lại phiên bản lịch sử. Nhân viên đề xuất: đánh dấu đã giao `v1`, ghi 0 tờ cho tác vụ cũ, tự in `v2`, đổi gói cũ thành `v2`.

**Đầu ra:** Lập bảng quyết định cho cả bốn đề xuất; xác định trạng thái hiện tại của lần cấp và tác vụ cũ, công việc cần chủ xử lý, các trường nhật ký phải có. Nêu rõ chỉ tiêu nào chưa thể tính thay vì tự điền số.

### Bài 3. Dò ảnh hưởng ở mức dòng danh mục

**Đầu vào:** Trong một sổ giả lập, `SYN-BT3-C31` từng giao `TL-A/v1` bản đầy đủ và `TL-B/v3`; `C32` từng giao biến thể chỉ trang 1 của `TL-A/v1`; `C33` đã giao `TL-A/v2` và `TL-B/v3`. Mỗi mã C là 1 bộ được định danh, không phải số tài liệu. Nguồn xác nhận `TL-A/v2` thay `TL-A/v1`; quy tắc giả lập yêu cầu rà soát mọi biến thể có nguồn `TL-A/v1`. `C31` đã được nhận lại và giữ an toàn, chưa có xác nhận tiêu hủy. `C32` đã được thông báo qua quy trình được phép nhưng chưa nhận lại; chưa có sự kiện giao bản thay thế cho `C31/C32`. Không có thay đổi với `TL-B/v3`.

**Đầu ra:** Lập ma trận ba bản giao với dòng tài liệu bị ảnh hưởng, trạng thái bản cũ và công việc còn lại; tính số bộ bị ảnh hưởng, số đã nhận lại, số đã xác nhận tiêu hủy và số bộ ảnh hưởng chưa nhận lại. Viết hai tiêu chí nghiệm thu để tránh bỏ sót biến thể và tránh coi thông báo là thu hồi; không suy tổng số trang vì đề không cho đủ.

### Bài 4. Hủy cấp sau thu phí và chống ghi hoàn lặp

**Đầu vào:** `SYN-BT4-CAP` đã thu người bệnh 18.000 đồng cho việc cung cấp một bộ; bảo hiểm chịu 0 đồng. Có đúng 3 tờ in một mặt, được kiểm kê đang giữ tại quầy, chưa có bàn giao. Sau thay đổi quyền nhận, chủ quy trình quyết định hủy cấp và duyệt hoàn toàn bộ 18.000 đồng. Sự kiện giả lập `SYN-BT4-HOAN-01` xác nhận đã hoàn 12.000 đồng, nhưng cùng sự kiện được gửi tới sổ hai lần. Phần 6.000 đồng còn lại chưa hoàn. Chưa có quyết định xử lý tiếp hoặc xác nhận tiêu hủy 3 tờ. Chi phí nội bộ không được cung cấp.

**Đầu ra:** Thiết kế ít nhất bốn quy tắc kiểm soát về bàn giao, đối chiếu sự kiện lặp, hoàn phí và bản giấy; lập bảng tiền đã thu, đã hoàn thực tế, còn phải hoàn, tiền thu ròng tạm thời và bên chịu phí theo quyết định cuối. Nêu quyền của người phụ trách cấp hồ sơ so với người phụ trách thu/hoàn. Không xóa khoản thu cũ và không đề xuất giao hồ sơ để “bù” số tiền chưa hoàn.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1:** `IN-A` thuộc `CAP-A`; `IN-B/IN-C` cùng thuộc `CAP-B`. Có 2 lần cấp thành công, trong đó 1 lần cấp lại; 3 tác vụ in; 2 bộ đã từng giao; 8 trang thuộc hai bộ hoàn chỉnh. Tổng giấy dùng là 4 + 2 + 4 = **10 tờ**, trong đó 2 tờ lỗi đã tiêu hủy có xác nhận. Sổ hiện trạng gồm bộ cũ 4 tờ chưa rõ vị trí theo khai báo mất, bộ mới 4 tờ đã giao và 2 tờ lỗi đã xử lý. Người bệnh đã trả 25.000 đồng, bảo hiểm 0 đồng; chưa có số chi phí nội bộ để tính. Khai báo mất thêm một sự kiện về vị trí bản cũ, không làm việc bàn giao trước đó chưa từng xảy ra.

**Bài 2:** Cả bốn đề xuất đều chưa được chấp nhận. Chưa có bàn giao nên không ghi đã giao; chưa kiểm kê nên không ghi 0 tờ; chưa xét lại gói và chưa đối chiếu tác vụ cũ nên không tự in tiếp; đổi nguồn không cho phép sửa gói lịch sử. Lần cấp chuyển tạm dừng/chờ xét lại có lý do; tác vụ cũ vẫn chưa xác định kết quả cho đến khi có bằng chứng đối chiếu. Nhân viên phụ trách in kiểm tra hàng đợi/giấy theo quyền, người xét duyệt quyết định gói phù hợp với nguồn mới và người quản lý giấy ghi người giữ/vị trí nếu tìm thấy đầu ra. Nhật ký cần mã lần cấp, tác vụ, gói `v1`, sự kiện nguồn `v2`, người/role, thời điểm hành động và ghi nhận, kết quả, lý do tạm dừng và tham chiếu bằng chứng nội bộ giả lập. Hiện chưa có bộ nào được ghi nhận đã giao; số giấy thực tế, số bộ hoàn chỉnh đã tạo và số tiền không thể tính từ dữ kiện này. Không coi thiếu dữ liệu là giá trị 0.

**Bài 3:** Ma trận phù hợp là:

| Bộ | Dòng bị ảnh hưởng | Bản cũ hiện tại | Công việc còn lại |
|---|---|---|---|
| `C31` | `TL-A/v1` bản đầy đủ; không gắn cờ sai cho `TL-B/v3` | Đã nhận lại cả bộ, đang giữ an toàn | Xét phạm vi cung cấp thay thế theo quyết định; ghi xử lý giấy khi thực tế có, chưa ghi tiêu hủy |
| `C32` | Biến thể trang 1 có nguồn `TL-A/v1` | Đã thông báo, chưa nhận lại | Theo dõi riêng kết quả nhận lại và việc cấp thay thế theo quyết định |
| `C33` | Không có dòng dùng `TL-A/v1` | Đã giao `v2`; đề không nêu việc nhận lại | Không đưa vào danh sách xử lý do sự kiện thay `v1` này |

Có **2 bộ bị ảnh hưởng**, 1 bộ đã nhận lại, **0 bộ có xác nhận tiêu hủy** và 1 bộ ảnh hưởng chưa nhận lại. Không có bằng chứng đã giao bản thay thế cho hai bộ ảnh hưởng. Tiêu chí 1: Given `C32` dùng biến thể trang 1 của `v1`, When rà soát quan hệ thay thế ở mức nguồn, Then `C32` xuất hiện trong danh sách ảnh hưởng dù không phải bản đầy đủ. Tiêu chí 2: Given `C32` chỉ có sự kiện thông báo, When tổng hợp thu hồi, Then không tính `C32` là đã nhận lại. Không suy số trang của các bộ nhiều tài liệu vì chưa có độ dài từng thành phần.

**Bài 4:** Bốn quy tắc tối thiểu: (1) hủy cấp sau thay đổi quyền thì chặn bàn giao và giữ lịch sử; (2) cùng `HOAN-01` chỉ ghi một kết quả 12.000 đồng, lần nhận lặp có thể có dấu vết kỹ thuật nhưng không tăng số hoàn; (3) phần hoàn còn thiếu tạo công việc đối chiếu với người phụ trách, không đánh dấu đã hoàn đủ trước bằng chứng; (4) 3 tờ vẫn do quầy quản lý, chỉ đổi sang đã tiêu hủy khi có xác nhận thực tế. Người phụ trách cấp hồ sơ quản lý gói, trạng thái giao và giấy theo phân công, không tự đổi sổ tiền; người phụ trách thu/hoàn ghi tiền theo quyết định, không nới quyền nhận.

| Chỉ tiêu tiền giả lập | Số tiền / trạng thái |
|---|---:|
| Đã thu người bệnh, giữ nguyên lịch sử | 18.000 đồng |
| Đã hoàn thực tế, không đếm lặp | 12.000 đồng |
| Còn phải hoàn theo quyết định | 6.000 đồng |
| Tiền thu ròng tạm thời còn giữ | 6.000 đồng |
| Phí cuối cùng người bệnh phải chịu theo quyết định hủy/hoàn toàn bộ | 0 đồng |
| Phí tính bảo hiểm | 0 đồng |

Tiền ròng 18.000 − 12.000 = 6.000 đồng còn giữ là phần phải hoàn, không được diễn giải thành phí cuối cùng đã được hưởng. Không có dữ kiện để định lượng chi phí nội bộ hay ghi đã tiêu hủy giấy.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một lần cấp lại tài liệu không tạo thêm lịch hẹn, lượt khám, chỉ định hay kết quả mới?
2. Một giá trị băm đầu ra khớp với giá trị đã lưu có đủ để cho người nhận mới được in tài liệu không? Còn phải kiểm tra gì?
3. Vì sao một tác vụ có nhiều bản ghi kiểm tra từ ứng dụng và thiết bị vẫn có thể chỉ tương ứng một lần cấp?
4. `v1` bị thay bằng `v2` nhưng bộ `v1` còn ở quầy: cần tách những trục trạng thái nào trước khi quyết định giao?
5. Người nhận được miễn phí bản thay thế có đồng nghĩa cơ sở không phát sinh chi phí và bảo hiểm tự chịu phần còn lại không?
6. Khi một bộ đã từng giao được nhận lại, chỉ tiêu “đã từng giao” và “đang ở ngoài cơ sở” có thay đổi giống nhau không? Cần dữ kiện nào cho chỉ tiêu thứ hai?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Cấp lại là chuyển giao một bản sao của nguồn đã tồn tại. Lịch hẹn là kế hoạch, lượt khám là lần hoạt động, chỉ định là yêu cầu dịch vụ và kết quả là đầu ra dịch vụ; thêm một bản giao không tự phát sinh lại các đối tượng đó. Cần giữ liên kết nguồn, không nhân bản nghiệp vụ y tế để đếm giấy.
2. Không. Kiểm tra toàn vẹn tệp không chứng minh quyền của người nhận, phạm vi được duyệt hay phiên bản hiện được phép cấp. Phải xét người nhận mới, điều kiện hiện tại, gói và quyết định phù hợp trước khi tạo đầu ra; mã băm không phải quyền truy cập.
3. Các bản ghi phản ánh những góc quan sát của cùng tác vụ. Tổng hợp theo mã lần cấp, tác vụ và bằng chứng bàn giao để không đếm đôi; giữ nhật ký chi tiết để đối chiếu nhưng không lấy số dòng nhật ký làm số lần giao.
4. Tách trạng thái phiên bản nguồn, gói/lần cấp, tác vụ in, vị trí bản giấy và điều kiện cho phép nhận hiện tại. Bộ đang ở quầy chưa được giao và nội dung là `v1`; phải tạm dừng/xét lại khi nguồn đổi, không gán `v2` cho giấy `v1` hoặc coi đã thu hồi chỉ vì bản chưa giao.
5. Không. Miễn phí nói về nghĩa vụ người nhận theo quyết định; chi phí nội bộ vẫn có thể có và cần sổ riêng. Bảo hiểm chỉ chịu nếu có quy tắc phù hợp được xác nhận; trong sản phẩm mẫu, phí cung cấp tính bảo hiểm là 0 đồng, chi phí thay thế do cơ sở chịu nhưng chưa có số để tính.
6. Không giống nhau. Số bộ đã từng giao không giảm vì nhận lại là sự kiện xảy ra sau bàn giao. Chỉ tiêu vị trí hiện tại cần sự kiện nhận lại thực tế và định danh từng bộ; phải phân biệt bộ đã biết người giữ với bộ khai báo mất/chưa rõ vị trí, không coi mọi bộ chưa nhận lại là đang được người nhận kiểm soát.

</details>

## Checklist trước khi xuất bản

- [ ] Phân biệt được lần cấp, tác vụ in, bản giao, trang và tờ giấy; mọi chỉ tiêu có đơn vị đếm.
- [ ] Mỗi bộ đã giao truy được đến người nhận được duyệt, quyết định cho phép và danh mục phiên bản/biến thể đã chốt.
- [ ] Cấp lại sau bàn giao có liên kết lần cấp trước và kết quả kiểm tra quyền hiện tại; người nhận mới không dùng duyệt của người cũ.
- [ ] Lỗi in hoặc kết quả chưa xác định không tự tạo giao thành công; có bước đối chiếu giấy trước khi quyết định in tiếp.
- [ ] Quan hệ phiên bản thay thế giữ đúng chiều, không đổi nội dung lịch sử hoặc tự mở rộng phạm vi từ hồ sơ đã gộp.
- [ ] Truy vấn ảnh hưởng kiểm tra từng dòng danh mục và biến thể; không bỏ sót bộ khai báo mất hoặc đã nhận lại.
- [ ] Nguồn hoặc quyền thay đổi trước bàn giao dẫn đến quyết định tiếp tục/tạm dừng có lưu vết và quản lý bộ đang giữ.
- [ ] Thông báo, cấp thay thế, nhận lại và tiêu hủy có sự kiện/bằng chứng riêng; không đóng “thu hồi đủ” khi còn bản chưa rõ vị trí.
- [ ] Sổ giấy cân được đầu ra hoàn chỉnh, giấy lỗi, giấy đang giữ và phần chưa xác định theo giả định in một/hai mặt cụ thể.
- [ ] Phí thu, miễn, hoàn và bên chịu gắn đúng lần cấp; không đếm lặp sự kiện, không xóa thu và không coi thiếu dữ liệu chi phí là 0.
- [ ] Nhật ký phân biệt thời điểm hành động với ghi nhận, phân quyền xem và không chứa nội dung hồ sơ, thông tin xác thực hoặc liên kết tải thật.
- [ ] Tất cả bài tập/đáp án dùng dữ liệu mô phỏng, khớp số lượng và không yêu cầu hướng dẫn lâm sàng, kết luận pháp lý, tạo dấu xác nhận hoặc bỏ qua kiểm soát.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây dùng để đối chiếu mô hình thông tin, không thay thế chính sách cấp hồ sơ của cơ sở. Sổ bản giấy, vai trò và biểu phí trong bài là thiết kế giả lập, không phải yêu cầu bắt buộc của FHIR.

1. [HL7 FHIR R4 — DocumentReference](https://hl7.org/fhir/R4/documentreference.html): Tra cứu metadata tài liệu, phân biệt `status` với `docStatus` và quan hệ `relatesTo`/`replaces` phục vụ đối chiếu chuỗi phiên bản.
2. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): Tra cứu hoạt động tạo/sửa phiên bản cùng tác nhân, thực thể liên quan và tham chiếu đích để giải thích nguồn gốc thay đổi.
3. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): Tra cứu nhật ký sự kiện, quyết định kiểm soát truy cập và khả năng nhiều hệ thống ghi cùng một hoạt động; không dùng số dòng nhật ký thay số bộ đã giao.
