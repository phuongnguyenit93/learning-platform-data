# Đối chiếu trách nhiệm trả kết quả khi người bệnh đã chuyển cơ sở

> **Trọng tâm bài học:** Đối chiếu riêng trách nhiệm phát hành, gửi, theo dõi và xác nhận nhận thông báo của đúng phiên bản sau khi người bệnh đã chuyển cơ sở. **Nguyên tắc cốt lõi:** Xác nhận tiếp nhận người bệnh, biên nhận kỹ thuật và xác nhận của đầu mối là các bằng chứng khác nhau; chỉ đóng đúng phạm vi khi đủ bằng chứng, không để mất chủ việc còn mở.

## Mục tiêu học tập

- Tách sổ kết quả nguồn, sổ nghĩa vụ thông báo và sổ bàn giao theo từng chỉ định.
- Chỉ ra người sở hữu công việc còn mở ở mỗi điểm bàn giao và điều kiện để đổi người sở hữu.
- Đối chiếu xác nhận theo người nhận, phiên bản và phạm vi quyền, không chỉ theo mã người bệnh.
- Xử lý kết quả cập nhật, quyền hết hạn, thông báo trùng và xác nhận đến muộn mà vẫn giữ lịch sử.
- Nêu điều kiện đóng luồng trả kết quả độc lập với đóng lượt phục vụ, chuyển cơ sở và đối soát viện phí.

## 1. Phạm vi: người bệnh đã chuyển, nghĩa vụ trả kết quả còn ở đâu?

Một người bệnh có thể đã được tiếp nhận tại cơ sở B trong khi một số chỉ định thực hiện tại cơ sở A chưa có kết quả được phép phát hành. Nếu hệ thống đóng toàn bộ công việc tại A chỉ vì lượt phục vụ đã kết thúc hoặc phiếu chuyển tiếp đã được xác nhận, kết quả phát hành sau đó dễ rơi vào khoảng trống: A cho rằng B theo dõi, B cho rằng A đã thông báo, còn hàng đợi không có người chịu trách nhiệm.

Bài học tập trung vào việc đối chiếu **ai phát hành, ai chuyển thông báo, ai theo dõi, ai xác nhận nhận thông báo của phiên bản nào**, và bằng chứng nào cho phép kết thúc nghĩa vụ. Không phân tích nội dung kết quả, không hướng dẫn chẩn đoán hay điều trị. Toàn bộ tên cơ sở, mã hồ sơ, thời điểm, quyền và số tiền trong bài là dữ liệu giả lập; không có thao tác liên hệ hoặc chia sẻ thông tin thật.

Các nguyên lý BA cơ bản đã thuộc BUSINESS_ANALYSIS. Ở đây, người học vận dụng chúng vào các đối tượng nghiệp vụ y tế và các điểm giao trách nhiệm giữa cơ sở, thay vì học lại kỹ thuật lập yêu cầu chung.

Các quy tắc phân công và thời hạn dưới đây là **mô hình vận hành đề xuất cho tình huống học tập**. Khi áp dụng thực tế, cơ sở phải xác nhận chính sách, thỏa thuận liên cơ sở và căn cứ xử lý dữ liệu phù hợp. Các chuẩn dữ liệu ở cuối bài hỗ trợ mô hình hóa, không tự quyết định trách nhiệm pháp lý giữa A và B.

## 2. Nhận diện đúng các đối tượng cần đối chiếu

| Đối tượng | Vai trò trong bài toán | Điều không được suy diễn |
| --- | --- | --- |
| Hồ sơ người bệnh | Định danh tại từng cơ sở và liên kết định danh đã xác minh | Hai hồ sơ của A và B không tự động trở thành một hồ sơ vật lý |
| Lịch hẹn | Kế hoạch phục vụ tại một cơ sở | Hẹn tại B không chứng minh B đã tiếp nhận hoặc đã nhận kết quả |
| Lượt phục vụ/lượt khám | Bối cảnh phát sinh công việc tại A hoặc B | Đóng lượt tại A không đóng chỉ định hoặc nghĩa vụ thông báo còn mở |
| Chỉ định | Yêu cầu thực hiện dịch vụ có nguồn, mã và trạng thái riêng | Chuyển cơ sở không tự hủy chỉ định và không tạo lại chỉ định tại B |
| Kết quả | Đối tượng được phát hành từ nguồn có thẩm quyền, có thể có nhiều phiên bản | Có dữ liệu nháp không đồng nghĩa được phép cung cấp cho người nhận |
| Phiếu chuyển tiếp | Ghi nhận nguồn, đích, thời điểm, danh sách việc bàn giao và việc còn chờ | Xác nhận nhận phiếu không đồng nghĩa nhận mọi kết quả phát hành sau phiếu |
| Nghĩa vụ thông báo | Một việc phải thực hiện cho một nhóm người nhận theo quy tắc đã duyệt | Một người nhận xác nhận không thay thế người nhận khác |
| Lần gửi và xác nhận | Bằng chứng gửi, đến đích, nhận thông báo, từ chối hoặc lỗi | Gửi lại thành công không được xóa lần gửi thất bại |
| Khoản phải thu/thanh toán | Trách nhiệm tài chính theo dịch vụ và thỏa thuận đã xác lập | B nhận thông báo không mặc nhiên nhận công nợ của A |

Đối chiếu định danh cần giữ cả mã tại A, mã tại B, mã liên kết và trạng thái xác minh. Không dùng riêng họ tên, số điện thoại hoặc số phòng làm khóa nối. Khi liên kết còn nghi ngờ, dừng cung cấp nội dung cho đích đó và giao người có thẩm quyền kiểm tra; không tự gộp hồ sơ để “gửi cho kịp”.

Một chỉ định có thể sinh nhiều đối tượng kết quả. Một đối tượng kết quả có thể có nhiều phiên bản. Danh mục cần đối chiếu phải thể hiện quan hệ này, tránh lấy số chỉ định làm số kết quả bắt buộc trong mọi trường hợp. Trong ca giả lập ở mục 8, mỗi chỉ định chỉ có một đối tượng kết quả để việc kiểm đếm rõ ràng.

## 3. Phân tách năm lớp trách nhiệm

### 3.1. Phát hành từ nguồn

Đơn vị nguồn xác nhận trạng thái được phép phát hành, mã kết quả, phiên bản và người phê duyệt theo quy trình của mình. Đầu mối theo dõi không được biến một bản nháp thành bản phát hành hoặc tự sửa nội dung để đáp ứng hạn thông báo.

Trong mô hình của bài, A giữ quyền phát hành và cập nhật đối với kết quả do A tạo. B lưu tham chiếu hoặc bản nhận có ghi nguồn; B không ghi đè kết quả nguồn bằng một bản được chỉnh sửa tại chỗ.

### 3.2. Chuyển thông báo hoặc cung cấp bản kết quả

Đầu mối phát hành và bộ phận chuyển thông báo có thể là hai vai trò khác nhau. Mỗi đích cần ghi rõ:

- Nhận thông báo có phiên bản mới, nhận liên kết được bảo vệ hay nhận bản kết quả theo kênh được duyệt.
- Phạm vi thông tin được nhận và căn cứ cho phạm vi đó.
- Người/nhóm nhận được chỉ định; cơ chế định danh, xác thực và xác nhận.
- Trường hợp cần một đầu mối thay thế và người có quyền phê duyệt thay đổi đó.

Thông báo bên ngoài vùng truy cập được bảo vệ chỉ nên có thông tin tối thiểu theo chính sách đã duyệt. Liên kết nhận kết quả không phải liên kết công khai và không tự tạo quyền truy cập cho bất kỳ người nào giữ liên kết.

### 3.3. Theo dõi đến khi đạt điều kiện kết thúc

Mỗi nghĩa vụ còn mở có một người hoặc một nhóm sở hữu, đầu mối dự phòng, hạn xử lý, trạng thái hiện tại và hành động tiếp theo. “Cơ sở A” quá rộng nếu không biết hàng đợi hoặc vai trò cụ thể nào đang nhận việc.

Trong tình huống mẫu, tổ điều phối A theo dõi các nghĩa vụ xuất phát từ A cho đến khi đủ bằng chứng kết thúc. Nếu hai bên thống nhất giao B theo dõi một phần công việc, cần ghi nhận:

1. Phạm vi việc được giao, bao gồm chỉ định và kết quả còn chờ.
2. Đầu mối B chấp nhận, thời điểm có hiệu lực và bằng chứng chấp nhận.
3. Hạn, tuyến báo cáo khi quá hạn và công việc A vẫn giữ.
4. Quyền cần có để B thực hiện phạm vi đã nhận.

Trong khi chờ B chấp nhận, A chưa được bỏ người sở hữu. Chuyển người sở hữu công việc theo dõi cũng không chuyển quyền phê duyệt kết quả nguồn.

### 3.4. Xác nhận nhận thông báo của đúng phiên bản

Cần định nghĩa chính xác mức bằng chứng được yêu cầu:

| Mức bằng chứng | Chứng minh được | Chưa chứng minh được |
| --- | --- | --- |
| Đã lập thông báo | Hệ thống đã tạo bản ghi công việc gửi | Thông báo đã ra khỏi hệ thống |
| Đã gửi | Đã thực hiện lần chuyển theo kênh | Hệ thống đích hoặc người nhận đã nhận |
| Hệ thống đích nhận | Có biên nhận kỹ thuật được đối chiếu với lần gửi | Đầu mối có thẩm quyền đã xác nhận |
| Đầu mối xác nhận | Chủ thể được xác thực xác nhận nhận thông báo gắn với kết quả và phiên bản cụ thể | Đã hiểu hoặc đánh giá nội dung chuyên môn |
| Đã hoàn thành việc tiếp theo | Có bằng chứng cho công việc tiếp theo theo quy trình riêng | Mọi bên nhận khác cũng đã hoàn thành |

Bài này dùng mức **đầu mối có thẩm quyền xác nhận nhận thông báo đúng phiên bản** cho luồng B. Nếu tổ chức yêu cầu xác nhận mở bản kết quả, cần đặc tả thêm hành vi và bằng chứng đó. Không đổi nhãn “đã nhận thông báo” thành “đã đọc, đã hiểu kết quả”.

### 3.5. Thông báo cho người bệnh hoặc người đại diện

Luồng cho B và luồng cho người bệnh có thể cùng tồn tại nhưng phải được xác định riêng. Phiếu bàn giao cần ghi rõ A hay B phụ trách thông báo cho người bệnh, qua kênh nào, trong phạm vi nào và cần loại xác nhận gì. Không mặc định B đã nhận thì người bệnh đã được thông báo, hoặc ngược lại.

Trường hợp người bệnh không thuộc danh sách đích trực tiếp của A trong thỏa thuận mẫu, hệ thống ghi rõ phạm vi loại trừ và việc liên quan do ai nhận, không tự tạo một dấu “người bệnh đã nhận”. Nếu thông báo cho người bệnh là nghĩa vụ bắt buộc, không được xóa nghĩa vụ chỉ để hồ sơ bàn giao đủ điều kiện đóng.

## 4. Ma trận trách nhiệm cho mô hình A chuyển sang B

Trong bảng dưới đây, “chủ trì” là chủ sở hữu của công việc cụ thể, không phải kết luận về trách nhiệm pháp lý chung. Các tên vai trò đều là vai trò giả lập.

| Công việc | Chủ trì | Bên phối hợp | Bằng chứng hoàn tất |
| --- | --- | --- | --- |
| Kiểm kê chỉ định/kết quả còn chờ lúc chuyển | Điều phối A | Đơn vị thực hiện A, đầu mối B | Danh sách đối chiếu có phiên bản và thời điểm chốt |
| Phê duyệt phát hành/cập nhật | Vai trò phê duyệt nguồn A | Đơn vị tạo kết quả A | Kết quả nguồn, phiên bản, thời điểm và chủ thể phê duyệt |
| Xác minh quyền và đích nhận | Đầu mối quản lý chia sẻ A | Đầu mối B, quản trị quyền theo phạm vi | Quyết định cho phép/từ chối, phạm vi và thời hạn |
| Gửi thông báo đến B | Tổ trả kết quả A | Hệ thống/kênh đã duyệt | Lần gửi gắn với phiên bản và đích |
| Theo dõi chưa có xác nhận | Điều phối A | Tổ trả kết quả A, đầu mối B | Xác nhận phù hợp hoặc quyết định ngoại lệ được duyệt |
| Xác nhận B nhận thông báo | Vai trò nhận kết quả B | Hệ thống tiếp nhận B | Chủ thể, vai trò, mã lần gửi và phiên bản đã nhận |
| Thực hiện luồng thông báo người bệnh | Bên được ghi trong thỏa thuận | Bên bàn giao | Hồ sơ công việc riêng theo phạm vi đã nhận |
| Đối chiếu khoản thu tại A | Bộ phận viện phí A | Bộ phận liên quan nếu có thỏa thuận | Sổ công nợ/thanh toán và chứng từ riêng |
| Đóng luồng trả kết quả liên cơ sở | Điều phối A theo mô hình mẫu | Đầu mối B và các chủ việc còn lại | Tập bằng chứng đối chiếu đủ, không còn việc treo bị che giấu |

Một người có thể đảm nhiệm nhiều vai trò nếu chính sách cho phép, nhưng hệ thống vẫn ghi nhận từng hành động theo vai trò tương ứng. Một tài khoản kỹ thuật nhận thông điệp không tự trở thành người xác nhận nghiệp vụ.

## 5. Dữ liệu tối thiểu để kiểm chứng được trách nhiệm

### 5.1. Sổ bàn giao

Một bản bàn giao cần giữ:

- Mã bàn giao, phiên bản bản kê, cơ sở nguồn/đích và thời điểm chốt.
- Tham chiếu hồ sơ A, hồ sơ B và bằng chứng liên kết định danh đã xác minh.
- Lượt nguồn, lượt đích nếu đã có; lịch hẹn đích nếu mới chỉ là kế hoạch.
- Các chỉ định nguồn; kết quả đã phát hành, chưa phát hành, bị hủy hoặc đang có ngoại lệ.
- Người sở hữu từng việc còn mở và đầu mối dự phòng.
- Phạm vi bàn giao cho B đã chấp nhận, phạm vi A giữ và luồng dành cho người bệnh.
- Tham chiếu chính sách/thỏa thuận áp dụng, quyết định quyền và thời hạn.

Bản kê tại thời điểm chuyển là ảnh chụp lịch sử. Kết quả phát hành sau đó phải được bổ sung bằng bản cập nhật hoặc sự kiện có lưu vết, không âm thầm sửa lại ảnh chụp để thể hiện như kết quả đã tồn tại từ lúc chuyển.

### 5.2. Sổ kết quả và phiên bản

| Nhóm thông tin | Trường nghiệp vụ ví dụ | Ý nghĩa đối chiếu |
| --- | --- | --- |
| Nguồn gốc | `source_facility`, `order_id`, `result_id` | Truy ngược về chỉ định và đơn vị nguồn |
| Phiên bản | `release_version`, `supersedes_version` | Biết đang thông báo bản nào, bản nào thay bản nào |
| Phát hành | `release_state`, `released_at`, `authorized_by` | Phân biệt chờ phát hành với đã được phép phát hành |
| Hiệu lực | `current_release`, `withdrawal_event` | Không hiển thị bản đã bị thay hoặc thu hồi như bản hiện hành |
| Toàn vẹn | `artifact_ref`, dấu kiểm tra toàn vẹn nếu có | Đối chiếu bản được cung cấp với bản nguồn được phê duyệt |

Phiên bản phát hành nghiệp vụ không nhất thiết trùng số phiên bản kỹ thuật của một tài nguyên. Một lần sửa metadata nội bộ không được tự suy thành lần phát hành lại; ngược lại, lần phát hành sửa đổi được phê duyệt không được mất nghĩa vụ thông báo chỉ vì mã kết quả không đổi.

### 5.3. Sổ nghĩa vụ thông báo và bằng chứng

Đơn vị theo dõi trong mô hình mẫu là:

```text
mã nghĩa vụ
+ mã bàn giao
+ mã kết quả
+ phiên bản phát hành
+ nhóm người nhận bắt buộc
```

Mỗi nghĩa vụ chứa chủ sở hữu, hạn, loại xác nhận cần có, trạng thái, lý do ngoại lệ và liên kết tới các lần gửi. Đích nhận cụ thể và phiên bản quyết định quyền được ghi tại từng lần gửi. Việc đổi đầu mối trong cùng nhóm nhận phải có lịch sử, không sửa mất người nhận cũ.

Một lần gửi cần ít nhất: mã lần gửi, mã nghĩa vụ, người/đích nhận cụ thể, kênh, phiên bản, thời điểm gửi, kết quả chuyển, mã thông điệp đối chiếu và lý do lỗi nếu có.

Một xác nhận cần ít nhất: mã xác nhận, mã lần gửi hoặc khóa đối chiếu tương đương, chủ thể xác nhận, vai trò, mã kết quả, phiên bản, loại xác nhận, thời điểm hành vi, thời điểm hệ thống ghi nhận và nguồn bằng chứng. Bằng chứng nhận qua quy trình thủ công được duyệt phải có người ghi nhận và tài liệu đối chiếu; không chỉ ghi một ghi chú “đã gọi rồi”.

Cần lưu riêng thời điểm hành vi và thời điểm ghi nhận vì xác nhận có thể đồng bộ muộn. Mọi so sánh phải thống nhất múi giờ và quy tắc đối chiếu, không dựa vào thứ tự hiển thị trên màn hình.

## 6. Vòng đời công việc và điều kiện đóng

### 6.1. Không gộp trạng thái vào một cột “đã trả”

Tối thiểu cần phân biệt các trục:

- **Kết quả nguồn:** chờ phát hành, đã phát hành, có bản cập nhật hoặc có sự kiện thu hồi theo quy trình nguồn.
- **Lần chuyển:** chờ gửi, đã gửi, đích kỹ thuật đã nhận, lỗi hoặc ngừng lần gửi.
- **Nghĩa vụ thông báo:** chờ kết quả, chờ xác minh quyền, chờ gửi, chờ xác nhận, đã đủ xác nhận hoặc kết thúc ngoại lệ có phê duyệt.
- **Bàn giao:** chờ chấp nhận, đã chấp nhận phạm vi, còn việc trả kết quả, đã đối chiếu xong phạm vi.

Đây là nhãn nghiệp vụ của bài học, không phải bộ mã chuẩn FHIR. Mỗi nhãn phải có điều kiện vào/ra rõ ràng khi đặc tả hệ thống.

### 6.2. Luồng đối chiếu

```mermaid
flowchart TD
    A["Chốt danh sách công việc khi chuyển A sang B"] --> B["Gán chủ sở hữu cho từng chỉ định còn chờ"]
    B --> C{"Đã có phiên bản được phép phát hành?"}
    C -- Chưa --> D["Giữ việc chờ kết quả và mốc kiểm tra"]
    D --> C
    C -- Có --> H["Tạo nghĩa vụ theo kết quả, phiên bản, nhóm nhận"]
    H --> E["Kiểm tra định danh, phạm vi quyền và nhóm nhận"]
    E --> F{"Đủ điều kiện chia sẻ?"}
    F -- Không --> G["Giữ ngoại lệ có chủ sở hữu và lý do"]
    G --> E
    F -- Có --> I["Gửi qua kênh được duyệt và giữ bằng chứng từng lần"]
    I --> J{"Có xác nhận phù hợp?"}
    J -- Chưa --> K["Theo dõi hạn, đối chiếu lỗi hoặc gửi lại có kiểm soát"]
    K --> E
    J -- Có --> L["Ghi đủ xác nhận cho nghĩa vụ của phiên bản này"]
    L --> M{"Có bản cập nhật hoặc việc còn chờ?"}
    M -- Có bản cập nhật --> H
    M -- Còn chỉ định chờ --> D
    M -- Không --> N["Đối chiếu các nhánh bắt buộc và đóng phạm vi trả kết quả"]
```

Nghĩa vụ của phiên bản đã phát hành được tạo trước bước kiểm tra quyền để trường hợp bị chặn vẫn có việc, chủ sở hữu và hạn theo dõi. Việc chờ phát hành đã tồn tại từ bản kê; nhánh đóng cuối còn phải đối chiếu cả luồng người bệnh đã cam kết và các điều kiện ở mục 6.4.

Nếu chỉ định được hủy hợp lệ trước phát hành, dùng nhánh kết thúc có căn cứ và phê duyệt riêng, đồng thời ghi việc thông báo hủy nếu quy trình yêu cầu. Không tạo một kết quả giả hoặc một xác nhận giả để ép nhánh chờ đi đến hoàn tất.

### 6.3. Khi nào một xác nhận được dùng để hoàn tất nghĩa vụ?

Trong mô hình này, chỉ ghi đủ xác nhận khi cùng thỏa mãn:

1. Khớp đúng người bệnh đã xác minh, kết quả và phiên bản được yêu cầu.
2. Chủ thể/nhóm xác nhận thuộc nhóm nhận đã được phê duyệt, với quyền phù hợp tại thời điểm hành vi.
3. Loại bằng chứng đạt mức yêu cầu, không chỉ là biên nhận vận chuyển.
4. Xác nhận nối được tới lần gửi hoặc quy trình tiếp nhận hợp lệ.
5. Không có bản cập nhật/thu hồi làm phát sinh công việc mới mà chưa được đối chiếu.

Bản v1 đã được nhận hợp lệ vẫn giữ lịch sử đó khi v2 xuất hiện. Tuy nhiên, nó không hoàn tất nghĩa vụ v2. Xác nhận v1 đến muộn cũng không làm phiên bản hiện hành lùi về v1.

### 6.4. Khi nào đóng phạm vi trả kết quả của một bàn giao?

Mỗi chỉ định trong phạm vi phải có một kết cục giải thích được: đã có đầy đủ kết quả dự kiến và nghĩa vụ tương ứng đã hoàn tất; hoặc có quyết định kết thúc ngoại lệ/hủy được người có thẩm quyền phê duyệt theo quy trình. Chỉ định chưa có kết quả không được biến mất khỏi mẫu số.

Ngoài ra, cần không còn nghĩa vụ bắt buộc bị bỏ sót, không còn sự kiện cập nhật chưa đối chiếu, và các nhánh thông báo người bệnh phải đạt điều kiện của phạm vi đã cam kết. Kết thúc ngoại lệ phải được báo cáo riêng với hoàn tất nhận thông báo thành công.

Nếu bàn giao đã đóng mà nguồn phát hành bản cập nhật, tạo việc theo dõi mới liên kết bàn giao cũ hoặc mở lại phạm vi theo chính sách. Giữ nguyên bằng chứng lần đóng trước, kèm sự kiện phát sinh mới và người chịu trách nhiệm, thay vì xóa lịch sử đóng.

## 7. Phiên bản cập nhật, quyền truy cập và lưu vết

### 7.1. Bản cập nhật không chỉ là thay một tệp

Khi nguồn phát hành v2 thay v1, luồng nghiệp vụ cần:

1. Ghi nguồn phê duyệt, lý do và quan hệ v2 thay v1.
2. Xác định các nhóm đã nhận v1 và các nhóm đang có nghĩa vụ nhận theo phạm vi hiện tại.
3. Tạo nghĩa vụ cập nhật cho các nhóm cần được thông báo; không tái sử dụng xác nhận v1.
4. Kiểm tra quyền hiện tại trước khi gửi hoặc cung cấp lại bản kết quả.
5. Hiển thị rõ phiên bản hiện hành; bản cũ chỉ hiện theo quyền và có nhãn lịch sử/thay thế.
6. Đối chiếu bằng chứng B đã nhận thông báo v2 hoặc ngoại lệ chưa giải quyết.

Không tự phân loại mức độ thay đổi dựa trên nội dung chuyên môn. Bài toán BA nhận thông tin phát hành/cập nhật và nhãn ưu tiên từ quy trình nguồn đã được phê duyệt. Bài học không xây dựng tiêu chí chẩn đoán hay phân luồng chuyên môn.

Một đường dẫn ổn định có thể mở bản hiện hành, nhưng bản ghi lần gửi vẫn phải chốt được phiên bản đã được thông báo. Nếu không, không thể biết xác nhận lúc trước thuộc v1 hay v2.

### 7.2. Quyền thay đổi giữa hai lần phát hành

Quyền nhận v1 tại một thời điểm không chứng minh vẫn có quyền nhận v2. Kiểm tra theo định danh chủ thể, vai trò, cơ sở, mục đích, đối tượng, phạm vi dữ liệu và thời hạn áp dụng. Cần kiểm tra lại khi gửi và khi truy cập tài nguyên được bảo vệ.

Nếu quyền hết hạn hoặc bị thu hồi:

- Dừng lần chia sẻ chưa thực hiện tới đích không còn quyền; ghi quyết định và phiên bản chính sách/quyền.
- Không mở rộng quyền để tránh quá hạn. Giao đầu mối có thẩm quyền xác minh căn cứ khác hoặc phê duyệt đích thay thế nếu phù hợp.
- Giữ nghĩa vụ ở trạng thái ngoại lệ có chủ sở hữu. Việc dừng gửi không đồng nghĩa đã trả kết quả.
- Không xóa bằng chứng một lần nhận đã hợp lệ trước khi quyền bị thu hồi.
- Không tuyên bố đã thu hồi được một bản sao mà bên nhận đã tải hợp lệ. Biện pháp tiếp theo phụ thuộc chính sách và khả năng của các bên, phải có hồ sơ riêng.

Không coi “đã chuyển cơ sở” là căn cứ mở toàn bộ hồ sơ cho mọi nhân viên tại B. Một đầu mối thay thế cũng phải được xác minh, không chỉ thay địa chỉ nhận trong bản ghi cũ.

### 7.3. Ba loại lịch sử phục vụ ba câu hỏi

| Lịch sử | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Nguồn gốc phiên bản | Ai tạo/phê duyệt bản này, dựa trên bản nào? | v2 thay v1 với lý do đã được phê duyệt |
| Nhật ký công việc | Ai đang theo dõi, đã chuyển trách nhiệm khi nào? | A đề nghị B nhận việc, B chưa chấp nhận nên A vẫn giữ |
| Nhật ký truy cập/chia sẻ | Ai truy cập/gửi/bị từ chối, tới đối tượng nào? | Đích B-ROLE-01 bị chặn do quyền hết hạn |

Nhật ký cần tránh lưu bản sao nội dung kết quả vào các trường ghi chú rộng quyền xem. Người đối soát hành chính có thể chỉ cần thấy mã, phiên bản, trạng thái, hạn và chủ sở hữu; người kiểm tra quyền có quyền xem sâu hơn theo nhiệm vụ. Phân quyền cả dữ liệu chính lẫn nhật ký, và lưu giữ theo chính sách đã xác lập.

## 8. Sản phẩm mẫu: đối chiếu đầu-cuối khi A chuyển sang B

### 8.1. Dữ kiện và giả định

Ca giả lập dùng ngày D, mọi giờ theo UTC+07:00:

| Thành phần | Dữ kiện |
| --- | --- |
| Người bệnh | Hồ sơ `A-P007` và `B-P921`, liên kết `MATCH-07` đã được người có thẩm quyền xác minh |
| Lịch hẹn đích | `B-AP09`, đã hoàn tất tiếp nhận thành lượt riêng `B-ENC09` |
| Lượt nguồn | `A-ENC21`; đóng lượt không đóng việc trả kết quả |
| Bàn giao | `TR-009`, B chấp nhận tiếp nhận lúc 08:30 |
| Chỉ định tại A | `A-O101`, `A-O102`; mỗi chỉ định sinh một đối tượng kết quả |
| Kết quả tương ứng | `A-R101`, `A-R102`, cả hai chưa phát hành lúc 08:30 |
| Chủ phát hành | Vai trò được phê duyệt tại A |
| Chủ theo dõi thông báo đến B | `A-COORD-02`, có nhóm dự phòng; chưa giao việc theo dõi cho B |
| Nhóm nhận | `B-RESULT-DESK`; đầu mối cá nhân/vai trò phải có quyền hợp lệ |
| Luồng người bệnh | Theo thỏa thuận giả lập `AGR-09`, B đã chấp nhận việc thông báo riêng; A ghi tham chiếu việc `B-NB09`, không coi ACK của B là ACK của người bệnh |

Mô hình đóng toàn bộ bàn giao trong ca này yêu cầu cả các nghĩa vụ A gửi B và việc `B-NB09` có bằng chứng kết thúc theo phạm vi B đã nhận. Bài không mô phỏng nội dung thông báo cho người bệnh.

Thời hạn theo dõi giả lập là 30 phút từ lúc phát hành cho mỗi nghĩa vụ thông báo đến B. Trạng thái chờ quyền không tự đặt lại đồng hồ. Mốc chờ kết quả của `A-O102` là 12:00. Đây là tham số học tập, không phải thời hạn chuyên môn hoặc quy định pháp luật.

### 8.2. Dòng sự kiện và cách đối chiếu

| Giờ | Sự kiện | Cách ghi nhận đúng |
| --- | --- | --- |
| 08:30 | B chấp nhận bàn giao; hai kết quả còn chờ | Bản kê có hai chỉ định; A-COORD-02 vẫn sở hữu việc theo dõi |
| 09:00 | A phê duyệt `A-R101/v1` | Tạo nghĩa vụ nhận v1 của nhóm B, hạn 09:30 |
| 09:05 | Gửi lần `D-101-1` đến đầu mối `B-ROLE-01` đang có quyền | Chốt v1, đích, kênh và quyết định quyền ở lần gửi |
| 09:06 | Hệ thống B trả biên nhận kỹ thuật | Chuyển trạng thái lần gửi; nghĩa vụ vẫn chờ đầu mối xác nhận |
| 09:20 | B-ROLE-01 xác nhận nhận thông báo v1 | Đủ bằng chứng cho nghĩa vụ v1; không tự hoàn tất `A-O102` |
| 09:50 | Quyền của B-ROLE-01 hết hạn | Lịch sử ACK 09:20 vẫn hợp lệ; các hành vi mới phải xét quyền hiện tại |
| 10:00 | A phê duyệt `A-R101/v2` sửa thông tin tên đơn vị phát hành; v2 thay v1 | Giữ v1, mở nghĩa vụ v2, hạn 10:30; không diễn giải nội dung chuyên môn |
| 10:02 | Kiểm tra đích cũ trước gửi v2, phát hiện hết quyền | Ghi chặn chia sẻ, không gửi nội dung; A-COORD-02 xử lý ngoại lệ |
| 10:10 | Đầu mối quản lý quyền xác minh `B-ROLE-02` hợp lệ thuộc cùng nhóm nhận | Lưu quyết định `AUTH-02`, đích thay thế và thời điểm hiệu lực |
| 10:12 | Gửi v2 qua lần `D-101-2` tới B-ROLE-02 | Giữ lần chặn riêng; không đổi đích cũ trong lịch sử |
| 10:14 | Một xác nhận v1 đến từ hàng đợi chậm, hành vi gốc lúc 09:20 | Đối chiếu là ACK cũ/đồng bộ trùng; không hoàn tất v2, không hạ phiên bản |
| 10:20 | B-ROLE-02 xác nhận nhận thông báo v2 | Hoàn tất nghĩa vụ v2, có liên kết `D-101-2`; còn việc chờ R102 |
| 12:00 | A phê duyệt `A-R102/v1` | Đối chiếu với A-O102 và bản kê, tạo nghĩa vụ nhận v1, hạn 12:30 |
| 12:05 | Gửi R102/v1 bằng lần `D-102-1` tới B-ROLE-02 sau kiểm tra quyền | Không dùng xác nhận R101/v2 thay thế |
| 12:20 | B-ROLE-02 xác nhận nhận thông báo R102/v1 | Hai chỉ định đã có kết quả và đủ xác nhận đến B |
| 12:25 | B ghi bằng chứng hoàn tất việc B-NB09 theo quy trình đã nhận | Đối chiếu riêng, không biến ACK đến B thành ACK của người bệnh |
| 12:30 | Điều phối A chốt đối chiếu phạm vi bàn giao | Đủ điều kiện đóng theo giả định ca, giữ bằng chứng và danh sách phiên bản |

### 8.3. Ảnh chụp đối chiếu lúc 10:30

| Đối tượng | Phiên bản/việc hiện hành | Bằng chứng | Kết luận |
| --- | --- | --- | --- |
| A-R101 | v2 | B-ROLE-02 xác nhận 10:20 | Nghĩa vụ hiện hành đến B hoàn tất |
| A-R101 | v1 lịch sử | ACK hợp lệ 09:20, bản đồng bộ trùng 10:14 | Giữ lịch sử, không tính thêm một kết quả hiện hành |
| A-O102 | Chờ phát hành A-R102 | Mốc dự kiến 12:00, A-COORD-02 theo dõi | Chưa hoàn tất, không phải một lỗi gửi |
| B-NB09 | Việc B thông báo theo phạm vi đã nhận | Chưa có bằng chứng hoàn tất tại thời điểm này | Còn mở trong phạm vi đóng toàn bộ bàn giao |
| TR-009 | Đã tiếp nhận nhưng còn việc trả kết quả | B đã nhận người bệnh lúc 08:30 | Chưa đóng phạm vi trả kết quả |

Lúc 12:30 có **hai đối tượng kết quả, ba phiên bản đã phát hành**: R101/v1, R101/v2 và R102/v1. Số đối tượng kết quả hiện hành là hai. Nghĩa vụ thông báo v1 của R101 và bằng chứng của nó vẫn thuộc lịch sử, không bị xóa khi v2 hoàn tất.

### 8.4. Phân tách trách nhiệm viện phí trong cùng ca

Giả định hợp đồng học tập xác định phí hai dịch vụ tại A là 1.200.000 đồng: người bệnh chịu 400.000 đồng, bên bảo hiểm chịu 800.000 đồng. A đã nhận 400.000 đồng từ người bệnh và 300.000 đồng từ bảo hiểm, còn phải thu bảo hiểm 500.000 đồng:

```text
Nghĩa vụ:       400.000 + 800.000 = 1.200.000 đồng
Đã thu tại A:   400.000 + 300.000 =   700.000 đồng
Còn phải thu: 1.200.000 - 700.000 =   500.000 đồng
```

Trong giả định này, B không thu thêm phí chỉ vì nhận thông báo và không nhận thay công nợ A. Việc phát hành v2 chỉ sửa thông tin đơn vị phát hành đã được phê duyệt, không đổi dịch vụ, giá hoặc bên trả nên không phát sinh hóa đơn mới hay hoàn tiền. Nếu có thay đổi dịch vụ/hủy dịch vụ hoặc điều chỉnh khoản thu, phải có quy trình tài chính riêng và chứng từ liên kết, không suy từ trạng thái “đã chuyển” hoặc “đã sửa kết quả”.

Luồng trả kết quả có thể đóng trong khi công nợ bảo hiểm còn 500.000 đồng theo giả định ca. Hai sổ báo cáo phải nêu đúng phạm vi: **đã đối chiếu xong trả kết quả**, không phải **đã hoàn tất toàn bộ nghĩa vụ tài chính**. Dịch vụ độc lập phát sinh tại lượt B, nếu có, được quản lý bằng chỉ định và chứng từ riêng, không sao chép khoản thu của A.

### 8.5. Sản phẩm đầu ra: biên bản đối chiếu lúc 12:30

Bộ quy tắc ở mục 10 được dùng cùng bản kê, dòng sự kiện và bảng chốt dưới đây. Mỗi dòng nghĩa vụ đến B có khóa gồm `TR-009 + mã kết quả + phiên bản + B-RESULT-DESK`; các mã `N-` là mã công việc giả lập trong biên bản.

| Mã nghĩa vụ | Kết quả/phiên bản | Hạn | Lần gửi hợp lệ và đầu mối | Bằng chứng nhận | Kết cục |
| --- | --- | --- | --- | --- | --- |
| N-101-v1-B | A-R101/v1 | 09:30 | D-101-1; B-ROLE-01 | Hành vi ACK 09:20; đồng bộ trùng 10:14 không tính thêm | Hoàn tất đúng hạn, giữ ở lịch sử khi v2 thay thế |
| N-101-v2-B | A-R101/v2 | 10:30 | D-101-2; B-ROLE-02 theo AUTH-02 | ACK 10:20 gắn v2 và D-101-2 | Hoàn tất đúng hạn; giữ sự kiện chặn đích cũ 10:02 |
| N-102-v1-B | A-R102/v1 | 12:30 | D-102-1; B-ROLE-02 sau kiểm tra quyền | ACK 12:20 gắn R102/v1 và D-102-1 | Hoàn tất đúng hạn; kết thúc việc chờ A-O102 |

- **Bản kê:** A-O101 và A-O102 đều nối được tới kết quả nguồn. Có hai đối tượng kết quả, ba phiên bản đã phát hành; bản hiện hành là A-R101/v2 và A-R102/v1.
- **Luồng người bệnh:** tham chiếu việc B-NB09, bằng chứng kết thúc do B ghi lúc 12:25 theo AGR-09. Đây là việc riêng, không lấy ba ACK đến B làm bằng chứng thay thế.
- **Kết luận phạm vi:** A-COORD-02 chốt lúc 12:30 ngày D, UTC+07:00, “đã đối chiếu xong phạm vi trả kết quả của TR-009”, dựa vào ba dòng nghĩa vụ, bản kê và B-NB09; không có việc chờ bị loại khỏi phạm vi.
- **Ngoại lệ đã xử lý:** quyền B-ROLE-01 hết hạn được ghi riêng; AUTH-02 cho phép đích thay thế; không có nội dung nào gửi tới đích cũ sau hết quyền. ACK v1 đến muộn không làm thay đổi v2.
- **Tài chính chưa kết thúc:** viện phí A vẫn theo dõi 500.000 đồng phải thu bảo hiểm. B không nhận khoản nợ và không sinh khoản thu vì nhận thông báo; biên bản không kết luận đã tất toán.

Biên bản trên là sản phẩm mô phỏng dùng để kiểm tra đặc tả; không phát hành thông báo, xác nhận hay chứng từ thật.

### 8.6. Các điểm phân tích thiết kế và lý do chọn

1. **Khóa nghĩa vụ có phiên bản và nhóm nhận:** nếu chỉ dùng mã người bệnh hoặc kết quả, ACK v1 sẽ dễ bị dùng để đóng v2. Khóa chi tiết giữ được ba nghĩa vụ lịch sử nhưng chỉ hai bản kết quả hiện hành.
2. **Tạo việc trước kiểm tra quyền, giữ hạn ban đầu:** N-101-v2-B vẫn tồn tại từ 10:00 đến khi xác minh được đích mới. Nhờ đó sự kiện chặn 10:02 không làm mất trách nhiệm A-COORD-02 hoặc biến hạn 10:30 thành 10:42 sau lần gửi lại.
3. **Lưu riêng thời điểm hành vi và ghi nhận:** sự kiện 10:14 mang hành vi gốc 09:20. Đối chiếu theo mã sự kiện, lần gửi và phiên bản giúp chống trùng mà không xóa bằng chứng đã nhận hợp lệ.
4. **Đóng theo phạm vi, không theo một cờ chung:** lúc 10:30 còn A-O102 và B-NB09; lúc 12:30 phạm vi trả kết quả mới đóng được, còn công nợ A vẫn mở. Thiết kế này ngăn việc “đã chuyển” che các nghĩa vụ người bệnh hoặc tài chính chưa giải quyết.

## 9. Ngoại lệ dễ gây khoảng trống trách nhiệm

| Ngoại lệ | Quyết định vận hành | Dấu vết cần giữ | Không được làm |
| --- | --- | --- | --- |
| B chưa chỉ định đầu mối nhận | A giữ chủ sở hữu, giao việc xác minh đích và theo dõi hạn | Người đang xử lý, thời điểm yêu cầu, trạng thái xác minh | Đóng việc vì không biết gửi cho ai |
| Liên kết hồ sơ A-B còn nghi ngờ | Chặn chia sẻ cho đích chưa xác minh, giao kiểm tra định danh | Mã sự cố, dữ kiện tối thiểu, quyết định sau kiểm tra | Tự gộp hồ sơ hoặc gửi thử nội dung để đối chiếu |
| Kênh gửi báo lỗi | Ghi từng lần thất bại; kiểm tra lại đích và quyền trước lần thử tiếp theo | Mã lần gửi, lý do, lịch lần tiếp theo và chủ việc | Thay địa chỉ nhận rồi xóa lỗi trước |
| Đích kỹ thuật đã nhận nhưng chưa có ACK nghiệp vụ | Giữ chờ xác nhận; thực hiện tuyến nhắc/chuyển cấp đã duyệt | Biên nhận kỹ thuật riêng, hạn, hành động tiếp theo | Tự đánh dấu “B đã đọc” |
| B từ chối do ngoài phạm vi đã nhận | Ghi từ chối, lý do; A giữ điều phối đến khi có cách xử lý được duyệt | Chủ thể từ chối, phạm vi tranh chấp, quyết định phân công | Chuyển việc sang trạng thái hoàn tất thành công |
| Quyền bị thu hồi sau khi đã gửi | Chặn truy cập mới theo chính sách; xử lý ngoại lệ và đánh giá chia sẻ đã xảy ra qua vai trò được giao | Quyết định thu hồi, thời điểm, hành vi trước/sau thu hồi | Xóa log hoặc khẳng định mọi bản sao đều đã được thu hồi |
| v2 xuất hiện khi v1 chưa có ACK | Giữ v1 trong lịch sử; dừng lần gửi v1 chưa thực hiện nếu chính sách yêu cầu, tạo nghĩa vụ v2 | Quan hệ thay thế, tình trạng lần gửi cũ, danh sách đích cần cập nhật | Gửi tiếp v1 như bản hiện hành hoặc dùng ACK v1 cho v2 |
| Xác nhận trùng/đến muộn | Đối chiếu mã sự kiện và phiên bản; xử lý một lần về mặt hoàn tất | Sự kiện gốc, thời điểm ghi nhận, kết quả chống trùng | Tăng tỷ lệ hoàn tất vì nhận nhiều bản cùng ACK |
| Nguồn thông báo thu hồi kết quả | Ghi sự kiện từ nguồn được duyệt; lập việc thông báo thu hồi cho phạm vi cần biết và đối chiếu bản đã phân phối | Nguồn quyết định, bản bị ảnh hưởng, việc thông báo và bằng chứng | Xóa kết quả cũ không lưu vết hoặc xem thu hồi là đã trả thành công |
| Chỉ định bị hủy trước khi có kết quả | Đối chiếu quyết định hủy, công việc thông báo và nhánh viện phí nếu liên quan | Phê duyệt hủy, lý do, chứng từ nếu có | Tạo kết quả rỗng để đóng nghĩa vụ |
| B tiếp tục chuyển người bệnh sang C | Tạo phạm vi bàn giao mới có chấp nhận và quyền riêng; đối chiếu các việc A/B còn giữ | Mã bàn giao liên quan, người nhận việc và thời điểm hiệu lực | Tự gửi hồ sơ A sang C chỉ vì thấy điểm đến mới |

Nếu quá hạn, hệ thống phải nêu việc nào quá hạn và ai nhận việc tiếp theo. Chuyển cấp là một hành động có dấu vết, không phải trạng thái “xong”. Khi đổi chủ việc, cần tránh cả hai tình huống: không ai nhận và hai hàng đợi cùng nghĩ bên kia đã hoàn tất.

## 10. Quy tắc đặc tả và tiêu chí nghiệm thu nghiệp vụ

### 10.1. Các quy tắc giữ nhất quán

- **BR-01:** Đóng lượt A và xác nhận B tiếp nhận không tự đóng các chỉ định, nghĩa vụ thông báo hoặc khoản phải thu của A.
- **BR-02:** Mỗi việc còn mở trong phạm vi có chủ sở hữu, mốc theo dõi và lý do chờ; chỉ chuyển người sở hữu khi có chấp nhận hợp lệ.
- **BR-03:** Mỗi nghĩa vụ thông báo định danh được kết quả, phiên bản và nhóm nhận bắt buộc; có lịch sử đích thực tế và quyết định quyền của từng lần gửi.
- **BR-04:** Một kết quả mới được dùng để tạo nghĩa vụ cung cấp nội dung sau khi nguồn xác nhận đủ điều kiện phát hành. Việc theo dõi chờ kết quả được tạo trước đó và không bị mất.
- **BR-05:** Xác nhận chỉ hoàn tất đúng nghĩa vụ mà nó chứng minh, theo loại bằng chứng đã quy định. Không suy rộng giữa các phiên bản hoặc các nhóm nhận.
- **BR-06:** Bản cập nhật phát sinh đối chiếu và công việc mới phù hợp; không ghi đè lịch sử hoặc đặt lại hiện hành theo ACK cũ đến muộn.
- **BR-07:** Việc gửi lại cùng nội dung có khóa chống trùng theo nghĩa vụ và đích nhận; vẫn ghi từng lần thử. Không dùng khóa chống trùng để bỏ qua nghĩa vụ của phiên bản mới.
- **BR-08:** Ngoại lệ quyền, định danh và từ chối nhận giữ nguyên trách nhiệm theo dõi cho đến khi có phân công/quyết định hợp lệ; không được giải quyết bằng mở rộng quyền tùy tiện.
- **BR-09:** Tài chính liên kết với dịch vụ/chứng từ; việc nhận kết quả không tự chuyển bên trả tiền hoặc tạo khoản thu mới.
- **BR-10:** Mọi kết luận đóng ghi rõ phạm vi, thời điểm, người duyệt và các bằng chứng liên quan. Ngoại lệ kết thúc có phê duyệt phải phân biệt với nhận thông báo thành công.

### 10.2. Một số tiêu chí nghiệm thu cụ thể

| Tình huống đầu vào | Hành động/sự kiện | Kết quả cần quan sát |
| --- | --- | --- |
| TR-009 đã được B tiếp nhận, A-O102 chưa có kết quả | Người dùng đóng lượt nguồn | A-O102 vẫn ở hàng đợi chờ, có A-COORD-02 và mốc 12:00 |
| R101/v1 đã gửi, chỉ có biên nhận kỹ thuật | Bộ phận điều phối mở bảng đối chiếu | Hiển thị “đích kỹ thuật đã nhận, chờ ACK”, không hiển thị nhận nghiệp vụ hoàn tất |
| R101/v2 hiện hành, có ACK v1 đến muộn | Nhận lại sự kiện ACK cũ | Lưu/đối chiếu sự kiện cũ, không hoàn tất v2 và không đổi bản hiện hành |
| B-ROLE-01 hết quyền trước lần gửi mới | Gửi v2 tới đích cũ | Bị chặn trước chia sẻ nội dung, giữ nghĩa vụ mở và có quyết định quyền |
| B-ROLE-02 hợp lệ nhận v2 | Ghi ACK có định danh và tham chiếu D-101-2 | Hoàn tất nghĩa vụ v2; lịch sử v1 và lần chặn vẫn còn |
| Hai người nhận bắt buộc độc lập | Chỉ một người/nhóm có ACK | Chỉ hoàn tất nghĩa vụ tương ứng, toàn bộ phạm vi còn mở |
| TR-009 đã đóng rồi nguồn có bản cập nhật | Nhận sự kiện phát hành mới hợp lệ | Tạo việc mới hoặc mở lại theo chính sách, có chủ sở hữu và liên kết lần đóng cũ |
| R101 phát hành sửa metadata, giá không thay đổi | Hoàn tất nghĩa vụ v2 | Không có hóa đơn/hoàn tiền tự sinh; công nợ giả lập vẫn 500.000 đồng |

Các tiêu chí này kiểm tra luồng nghiệp vụ, quyền và bằng chứng. Chúng không kiểm tra tính đúng sai chuyên môn của nội dung kết quả.

## 11. Báo cáo đối chiếu và câu hỏi cần chốt với các bên

### 11.1. Bảng làm việc cho điều phối

Bảng đối chiếu nên xem được theo cơ sở nguồn/đích, bàn giao, lượt nguồn, chỉ định, kết quả hiện hành, phiên bản đã thông báo, phiên bản đã được xác nhận, nhóm nhận, người sở hữu, hạn và ngoại lệ. Người dùng chỉ thấy dữ liệu phù hợp với quyền; không cần đưa nội dung kết quả lên bảng theo dõi hành chính.

Không trộn các chỉ số sau:

- Số chỉ định còn chờ phát hành và tuổi chờ so với mốc nguồn đã hẹn.
- Số nghĩa vụ đã gửi nhưng chưa có xác nhận nghiệp vụ.
- Số nghĩa vụ bị chặn do quyền/định danh, kèm thời gian chờ và người xử lý.
- Số bản cập nhật chưa được xác nhận bởi đủ nhóm nhận bắt buộc.
- Số nghĩa vụ kết thúc thành công và số kết thúc ngoại lệ có phê duyệt.
- Số bàn giao đã tiếp nhận nhưng chưa hoàn tất phạm vi trả kết quả.

Khi tính tỷ lệ, công bố rõ thời điểm chốt, đơn vị đếm và mẫu số. Ví dụ, “hai đối tượng kết quả hiện hành đều được B xác nhận” không có nghĩa “mọi phiên bản từng phát hành đều được tất cả người nhận đọc”. Không tính một ACK đồng bộ trùng thành hai lần hoàn tất và không loại việc chờ quyền khỏi mẫu số chỉ để giảm tồn.

### 11.2. Các câu hỏi khai thác nghiệp vụ trọng tâm

1. Khi người bệnh rời A, danh sách nào là nguồn kiểm kê các chỉ định chưa có kết quả và ai chịu trách nhiệm đối chiếu danh sách đó?
2. B chấp nhận tiếp nhận người bệnh, nhận kết quả hay nhận cả nhiệm vụ theo dõi? Phạm vi chấp nhận nằm trong bản ghi nào?
3. Đối tượng nào phải được thông báo trực tiếp, đối tượng nào do bên khác phụ trách và điều kiện nào chứng minh việc đã được nhận?
4. Một ACK yêu cầu xác nhận đến hệ thống, đến đầu mối hay mở bản kết quả? Có bằng chứng riêng cho từng mức không?
5. Khi có bản cập nhật, nguồn cung cấp danh sách bản thay thế và nhóm cần thông báo bằng cách nào? Ai xử lý việc phát sinh sau khi bàn giao đã đóng?
6. Khi quyền hết hạn hoặc liên kết hồ sơ có nghi ngờ, ai có thẩm quyền giải quyết và ai tiếp tục giữ việc theo dõi?
7. Thời hạn được tính theo thời gian nào, trường hợp chờ có dừng đồng hồ không, và ai nhận việc khi quá hạn?
8. Khoản thu nào thuộc A, khoản thu nào thuộc B, và sự kiện nào thực sự cho phép điều chỉnh công nợ/chứng từ?

Các câu trả lời phải đi vào quy tắc, vai trò và dữ liệu kiểm chứng được. Một câu “hai bên tự phối hợp” chưa đủ để hệ thống vận hành hoặc để người kiểm tra truy ra công việc bị bỏ sót.

## Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Đóng hàng loạt chỉ định khi B xác nhận tiếp nhận người bệnh | Dùng trạng thái bàn giao thay trạng thái công việc; kết quả phát hành sau chuyển không còn người theo dõi | Giữ bản kê chỉ định chờ với chủ sở hữu/hạn; thử đóng A-ENC21 phải còn thấy A-O102 mở |
| Gán “B đã đọc” ngay khi có biên nhận kỹ thuật | Trộn bằng chứng vận chuyển với hành vi của đầu mối; báo cáo hoàn tất không có căn cứ | Lưu hai loại sự kiện riêng; chỉ hoàn tất khi ACK đạt loại bằng chứng đã thỏa thuận, nối được kết quả, phiên bản và lần gửi |
| Ghi đè v1 bằng v2 rồi dùng ACK v1 cho bản mới | Khóa đối chiếu thiếu phiên bản; mất lịch sử và báo đã cập nhật dù B chưa nhận v2 | Giữ quan hệ thay thế, tạo nghĩa vụ v2 riêng; thử ACK v1 đến muộn phải không thay trạng thái nghĩa vụ v2 |
| Gửi lại cho tài khoản từng nhận hợp lệ mà không xét quyền hiện tại | Cho rằng quyền là vĩnh viễn; có thể chia sẻ sau khi quyền đã hết hạn | Kiểm tra quyền trước lần gửi và khi truy cập; ghi sự kiện chặn, chủ xử lý và quyết định đích thay thế, không đặt lại hạn |
| Xóa tên chủ việc ngay khi đã đề nghị B theo dõi | Nhầm đề nghị với chấp nhận; hai hàng đợi đều nghĩ bên kia chịu trách nhiệm | A giữ chủ việc đến khi B chấp nhận đúng phạm vi và có quyền; ghi người nhận việc, hiệu lực và tuyến dự phòng |
| Tự chuyển công nợ cho B hoặc lập hóa đơn mới khi có v2 sửa metadata | Gộp luồng trả kết quả và sổ tài chính; gây thu trùng hoặc sai bên trả | Đối chiếu theo dịch vụ, hợp đồng và chứng từ riêng; ca TR-009 vẫn còn 500.000 đồng phải thu bảo hiểm tại A, không đổi vì ACK v2 |

## Bài thực hành

Bốn bài dưới đây là **bốn ca giả lập độc lập**, không cộng vào TR-009 hoặc cộng số tiền giữa các bài. Chỉ lập bảng/đặc tả ngoại tuyến, không liên hệ cơ sở, gửi thông báo hay thao tác hồ sơ thật. Giờ của từng ca đều theo UTC+07:00.

### Bài 1. Kiểm kê việc còn mở sau tiếp nhận

**Đầu vào:** TR-E01 được B chấp nhận tiếp nhận lúc 13:00. Bản kê nguồn có Q1, Q2, Q3. Q1 đã có R1/v1 phát hành và ACK nghiệp vụ hợp lệ của nhóm B; Q2 chưa phát hành, mốc kiểm tra 14:00. Q3 có quyết định hủy được phê duyệt, bằng chứng kết thúc ngoại lệ đầy đủ và quy tắc ca không yêu cầu thông báo hủy riêng. COORD-E1 tại A sở hữu mọi việc chưa kết thúc; B chưa chấp nhận theo dõi. Ca này chỉ đánh giá nghĩa vụ đến nhóm B; luồng người bệnh do một phạm vi đã giao riêng theo thỏa thuận, không được giả định đã hoàn tất.

**Yêu cầu đầu ra:** Bảng ba dòng Q1–Q3 gồm kết cục, chủ việc nếu còn mở, bằng chứng/mốc tiếp theo. Viết một câu kết luận có được đóng **phạm vi trả kết quả đến B** lúc 13:00 không và lý do.

### Bài 2. Quyền hết hạn và xác nhận đến muộn

**Đầu vào:** R-E2/v2 phát hành thay v1 lúc 10:00; nhóm B là đích bắt buộc, hạn nhận bằng chứng là 30 phút từ phát hành, không dừng đồng hồ vì chờ quyền. COORD-E2 tại A là chủ việc. U1 hết quyền lúc 09:55; kiểm tra trước gửi 10:02 phát hiện điều này nên chưa gửi nội dung. U2 cùng nhóm được phê duyệt hợp lệ lúc 10:25, gửi v2 lúc 10:28, U2 thực hiện ACK hợp lệ lúc 10:36 và hệ thống ghi nhận ngay. Lúc 10:32 có bản đồng bộ của ACK v1 đã được ghi trước đó, hành vi gốc 09:30 khi U1 còn quyền.

**Yêu cầu đầu ra:** Lập bảng sự kiện/quyết định từ 10:00 đến 10:36; nêu hạn, số phút trễ, chủ việc trong khoảng chờ quyền và tác dụng của ACK v1 đến trạng thái v2. Không sửa mốc phát hành hoặc xóa lịch sử quyền.

### Bài 3. Hai nhóm nhận và ACK trùng

**Đầu vào:** TR-E03 có một kết quả R3/v1 phát hành lúc 15:00. Thỏa thuận yêu cầu A theo dõi độc lập hai nhóm nhận G-B và G-NB; không nhóm nào được đại diện xác nhận thay nhóm kia. Đích của cả hai đã được xác minh và có quyền. Hai lần gửi D-B lúc 15:02, D-N lúc 15:03 đều có biên nhận kỹ thuật. Sự kiện ACK nghiệp vụ AB1 của G-B lúc 15:10 được đồng bộ lại cùng mã AB1 lúc 15:14; G-NB chưa có ACK lúc 15:20. Chủ việc là COORD-E3, hạn mỗi nghĩa vụ là 15:30; không có kết thúc ngoại lệ được duyệt.

**Yêu cầu đầu ra:** Bảng hai nghĩa vụ gồm khóa đối chiếu, bằng chứng, trạng thái lúc 15:20 và chủ việc còn mở; tính tỷ lệ nghĩa vụ đã đủ ACK với mẫu số nêu rõ. Viết ba tiêu chí Given–When–Then cho biên nhận kỹ thuật, ACK đồng bộ trùng và ACK của nhóm chưa xác nhận.

### Bài 4. Thiết kế việc phát sinh sau khi đã đóng

**Đầu vào:** TR-E04 đã đóng phạm vi trả kết quả đến B lúc 16:00 với R40/v1 và đủ bằng chứng hợp lệ. Nguồn A phê duyệt R40/v2 lúc 16:10 chỉ sửa metadata tên đơn vị phát hành, không đổi dịch vụ, giá hay bên trả. Chính sách ca tạo một việc cập nhật mới liên kết TR-E04 thay vì xóa lần đóng cũ; nhóm B vẫn bắt buộc nhận, chỉ định đầu mối U4 có quyền, COORD-E4 sở hữu và có nhóm dự phòng. Hạn là 30 phút từ phát hành; đến 16:20 chưa có lần gửi hay ACK v2. Phí tại A là 950.000 đồng, người bệnh chịu/đã trả 250.000 đồng, bảo hiểm chịu 700.000 đồng và đã trả 450.000 đồng. B không nhận công nợ A và không thu phí vì nhận thông báo.

**Yêu cầu đầu ra:** Đề xuất luồng 5–7 bước từ tạo việc đến đối chiếu kết thúc, ghi chủ việc/hạn, kèm hai tiêu chí nghiệm thu; lập đối chiếu nghĩa vụ–đã thu–còn phải thu và kết luận trạng thái lúc 16:20. Không tạo bằng chứng gửi/ACK giả cho bước chưa xảy ra.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1**

| Chỉ định | Kết cục lúc 13:00 | Chủ việc còn mở | Căn cứ/hành động tiếp |
| --- | --- | --- | --- |
| Q1 | Đủ bằng chứng đến B cho R1/v1 | Không còn việc đến B phải theo dõi ở dòng này | Giữ phát hành và ACK nghiệp vụ đã đối chiếu |
| Q2 | Chờ phát hành, chưa hoàn tất | COORD-E1 tại A | Giữ trong bản kê, kiểm tra mốc 14:00; không tự chuyển sang B |
| Q3 | Kết thúc ngoại lệ do hủy, không tính là nhận kết quả thành công | Không còn việc trong giả định dòng này | Giữ quyết định hủy/phê duyệt và căn cứ không yêu cầu thông báo riêng |

Không đóng phạm vi trả kết quả đến B lúc 13:00 vì Q2 còn mở; xác nhận tiếp nhận người bệnh không thay bằng chứng kết thúc Q2. Không suy rộng sang luồng người bệnh đã tách phạm vi.

**Bài 2**

| Mốc | Quyết định/trạng thái đúng |
| --- | --- |
| 10:00 | Tạo nghĩa vụ R-E2/v2 cho nhóm B; COORD-E2 giữ việc, hạn 10:30 |
| 10:02 | Chặn gửi cho U1; lưu lý do hết quyền từ 09:55; nghĩa vụ chờ quyền vẫn mở |
| 10:25 | Ghi phê duyệt đích U2 và thời điểm hiệu lực, không đổi lịch sử U1 |
| 10:28 | Ghi lần gửi v2 tới U2 sau xét quyền; vẫn chờ ACK, hạn giữ 10:30 |
| 10:30 | Chưa có ACK v2 nên đánh dấu quá hạn và giao hành động tiếp theo theo tuyến đã duyệt |
| 10:32 | Đối chiếu ACK v1 là đồng bộ trùng; giữ bằng chứng gốc 09:30, không dùng để đóng v2 |
| 10:36 | ACK U2 hợp lệ hoàn tất nghĩa vụ v2, ghi trễ 6 phút; giữ lịch sử quá hạn |

COORD-E2 sở hữu trong toàn bộ giai đoạn chờ quyền và xác nhận vì không có thỏa thuận đổi chủ. Hạn là 10:30, không phải 10:58 tính lại từ lúc gửi; quyền hết hạn sau ACK gốc không làm ACK v1 hợp lệ trước đó tự biến mất.

**Bài 3**

| Khóa nghĩa vụ | Bằng chứng đến 15:20 | Trạng thái | Chủ việc còn mở |
| --- | --- | --- | --- |
| TR-E03 + R3 + v1 + G-B | D-B, biên nhận kỹ thuật, ACK AB1 lúc 15:10; bản đồng bộ 15:14 cùng AB1 | Đủ ACK đúng một lần | Không còn việc đến G-B ở dòng này |
| TR-E03 + R3 + v1 + G-NB | D-N và biên nhận kỹ thuật; chưa có ACK nghiệp vụ | Chờ ACK, chưa quá hạn 15:30 | COORD-E3 |

Tỷ lệ là **1/2 nghĩa vụ = 50%** tại 15:20, không phải tỷ lệ số thông điệp hoặc số bản đồng bộ. Phạm vi chung chưa đóng được vì nhóm G-NB còn thiếu bằng chứng.

1. **Given** D-N chỉ có biên nhận kỹ thuật, **When** cập nhật bảng đối chiếu, **Then** G-NB vẫn chờ ACK, vì bằng chứng đến hệ thống chưa chứng minh đầu mối nhận thông báo.
2. **Given** AB1 đã xử lý cho R3/v1/G-B, **When** nhận lại cùng sự kiện AB1, **Then** ghi nhận đồng bộ trùng nhưng số nghĩa vụ hoàn tất vẫn là một; đối chiếu mã sự kiện cùng khóa nghĩa vụ/lần gửi để không nhầm với ACK khác.
3. **Given** G-NB vẫn mở và đích còn quyền, **When** có ACK nghiệp vụ hợp lệ nối D-N, R3/v1 và đúng nhóm G-NB, **Then** mới hoàn tất nghĩa vụ G-NB; không suy ACK G-B sang nhóm này.

**Bài 4**

Luồng đề xuất gồm sáu bước:

1. Tiếp nhận sự kiện nguồn phê duyệt R40/v2; giữ v1 và liên kết v2 thay v1, không sửa bằng chứng lần đóng 16:00.
2. Tạo việc cập nhật mới nối TR-E04, R40/v2 và nhóm B; gán COORD-E4/nhóm dự phòng, hạn **16:40**.
3. Đối chiếu định danh và quyền hiện tại của U4 trước chia sẻ; nếu bị chặn, giữ việc cùng hạn, chuyển người có thẩm quyền xử lý.
4. Khi thực sự gửi qua kênh đã duyệt, mới ghi mã lần gửi, phiên bản và quyết định quyền; việc truy cập sau đó cũng phải được xét quyền.
5. Theo dõi biên nhận kỹ thuật và ACK nghiệp vụ tách biệt; ACK v1 không hoàn tất việc v2. Quá 16:40 chưa đủ bằng chứng thì ghi quá hạn và thực hiện tuyến chuyển cấp được duyệt.
6. Chỉ kết thúc việc cập nhật khi đủ bằng chứng của nhóm B hoặc có quyết định ngoại lệ đúng thẩm quyền; liên kết với lần đóng trước, báo cáo tài chính riêng.

Hai tiêu chí nghiệm thu:

- **Given** TR-E04 đã đóng 16:00, **When** nguồn phát hành v2 lúc 16:10, **Then** có việc mới do COORD-E4 giữ với hạn 16:40 và lịch sử đóng cũ vẫn truy ra được.
- **Given** chỉ có sửa metadata, không thay dịch vụ/giá/bên trả, **When** tạo hoặc kết thúc việc cập nhật, **Then** không tự sinh hóa đơn, hoàn tiền hoặc chuyển công nợ sang B; sổ tài chính giữ số dư theo chứng từ.

Đối chiếu: nghĩa vụ **250.000 + 700.000 = 950.000 đồng**; đã thu **250.000 + 450.000 = 700.000 đồng**; còn phải thu bảo hiểm **700.000 − 450.000 = 250.000 đồng**. Lúc 16:20, việc cập nhật v2 **còn mở, chưa gửi, chưa có ACK** và chưa quá hạn; lần đóng 16:00 là lịch sử, không chứng minh v2 đã được nhận. Tài chính A vẫn còn 250.000 đồng phải thu bảo hiểm độc lập với việc thông báo.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao B chấp nhận tiếp nhận người bệnh chưa đủ để đổi chủ việc theo dõi kết quả còn chờ?
2. Biên nhận kỹ thuật và ACK nghiệp vụ khác nhau ở bằng chứng nào, và có thể gọi ACK nghiệp vụ là “đã hiểu kết quả” không?
3. Một lần tăng phiên bản kỹ thuật của tài nguyên có nhất thiết tạo nghĩa vụ phát hành/thông báo mới không? Vì sao?
4. Tại sao phải giữ ACK hợp lệ trước thời điểm thu hồi quyền, đồng thời kiểm tra quyền cho lần gửi sau?
5. Có thể ghi “đã đối chiếu xong trả kết quả” khi vẫn còn khoản phải thu bảo hiểm không? Cần giới hạn kết luận thế nào?
6. Nhật ký nguồn gốc phiên bản, nhật ký công việc và nhật ký truy cập/chia sẻ trả lời ba câu hỏi gì khác nhau?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Tiếp nhận người bệnh và nhận việc theo dõi là hai phạm vi khác nhau. Chỉ đổi chủ sau khi có chấp nhận đúng công việc, đầu mối, thời điểm hiệu lực, hạn và quyền phù hợp; trước đó chủ cũ vẫn giữ việc để tránh khoảng trống.
2. Biên nhận kỹ thuật chứng minh thông điệp tới hệ thống đích; ACK nghiệp vụ phải chứng minh đầu mối hợp lệ nhận thông báo của kết quả/phiên bản và nối được lần gửi. Cả hai không chứng minh người đó đã hiểu hay đánh giá nội dung chuyên môn.
3. Không nhất thiết. Phiên bản kỹ thuật có thể chỉ là cập nhật nội bộ; nghĩa vụ nghiệp vụ dựa trên sự kiện phát hành/cập nhật được nguồn phê duyệt và chính sách đã duyệt. Không tự suy từ số phiên bản hoặc tự đánh giá nội dung kết quả.
4. Bằng chứng lịch sử phản ánh quyền tại thời điểm hành vi gốc nên không được xóa tùy tiện. Hành vi mới phải dựa vào quyền hiện tại; ACK v1 hợp lệ không cấp quyền nhận v2 hoặc truy cập mới.
5. Có theo phạm vi và thỏa thuận của ca, nếu đủ bằng chứng trả kết quả. Phải nêu rõ phạm vi đã đóng và khoản công nợ còn mở; không dùng câu “hoàn tất toàn bộ nghĩa vụ” vì sẽ che trách nhiệm tài chính.
6. Nguồn gốc phiên bản trả lời ai tạo/sửa/phê duyệt bản nào từ đâu; nhật ký công việc trả lời ai sở hữu và đã chấp nhận trách nhiệm khi nào; nhật ký truy cập/chia sẻ trả lời ai thực hiện hay bị từ chối hành vi gì trên dữ liệu nào. Chúng bổ sung cho nhau, không lấy một loại thay toàn bộ hai loại còn lại.

</details>

## Checklist nghiệm thu

- [ ] Đối chiếu được hồ sơ A/B với liên kết định danh đã xác minh; không nối bằng họ tên hoặc phòng.
- [ ] Phân biệt lịch hẹn, lượt, chỉ định, đối tượng kết quả và phiên bản; TR-009 đếm đúng hai kết quả, ba phiên bản phát hành.
- [ ] Mọi chỉ định chờ/nghĩa vụ còn mở có chủ việc, dự phòng, hạn và hành động tiếp theo; đề nghị đổi chủ chưa làm mất chủ cũ.
- [ ] Mỗi kết quả cung cấp ra ngoài nối được quyết định phát hành từ nguồn được phê duyệt; bản cập nhật giữ quan hệ thay thế và lịch sử.
- [ ] Lần gửi và truy cập mới được kiểm tra quyền phù hợp; thử đích hết quyền phải chặn chia sẻ, có log và việc xử lý, không đặt lại hạn.
- [ ] Danh sách nhóm nhận bắt buộc và việc thông báo người bệnh tách rõ; một nhóm ACK không tự hoàn tất nhóm khác.
- [ ] ACK có loại bằng chứng, chủ thể, phiên bản, lần gửi, thời điểm hành vi/ghi nhận; biên nhận kỹ thuật không hiển thị “đã đọc/đã hiểu”.
- [ ] Thử ACK trùng/đến muộn không tăng số nghĩa vụ hoàn tất, không hạ phiên bản hiện hành và không đóng nhầm bản cập nhật.
- [ ] Khi đóng phạm vi, không còn việc bắt buộc bị bỏ sót; hủy/thu hồi/kết thúc ngoại lệ có căn cứ và báo cáo khác thành công nhận thông báo.
- [ ] Đối chiếu riêng nghĩa vụ–đã thu–còn phải thu theo dịch vụ/chứng từ; ca TR-009 vẫn thể hiện 500.000 đồng công nợ bảo hiểm tại A, không tự chuyển sang B.
- [ ] Nội dung và sản phẩm học tập chỉ là mô phỏng nghiệp vụ, không có thông tin người bệnh thật, không diễn giải kết quả/chẩn đoán/điều trị và không thực hiện gửi thực.

## Ghi nhớ

Kết luận vận hành: người bệnh đã chuyển cơ sở chỉ làm thay đổi bối cảnh phục vụ. Để kết thúc việc trả kết quả, cần đối chiếu đầy đủ **nguồn phát hành, phiên bản hiện hành, đích có quyền, chủ việc theo dõi và bằng chứng nhận phù hợp**, đồng thời tách các nghĩa vụ người bệnh và tài chính theo đúng phạm vi đã chấp nhận.

## Tài liệu tham khảo

Các tài liệu chính thức dưới đây đã được mở để đối chiếu mô hình dữ liệu. Bài sử dụng bản HL7 FHIR R4 cố định để tránh trộn ngữ nghĩa giữa các phiên bản chuẩn; không yêu cầu mọi hệ thống phải triển khai FHIR.

- [HL7 FHIR R4 — DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html): Tham khảo cách biểu diễn báo cáo kết quả và quan hệ với yêu cầu nguồn. Trong bài, nội dung chuyên môn của báo cáo nằm ngoài phạm vi phân tích.
- [HL7 FHIR R4 — Communication, định nghĩa chi tiết](https://hl7.org/fhir/R4/communication-definitions.html): Phân biệt trạng thái truyền, thời điểm gửi/đến đích và người nhận. Tài liệu lưu ý cần bản ghi riêng theo người nhận nếu cần theo dõi biên nhận từng người. Tiêu chí ACK nghiệp vụ của ca là quy tắc bổ sung, không suy từ một trường trạng thái truyền.
- [HL7 FHIR R4 — Task](https://hl7.org/fhir/R4/task.html): Tham khảo việc biểu diễn công việc, chủ sở hữu, hàng đợi và tiến trình thực hiện. Ma trận phân công A/B trong bài là thỏa thuận giả lập, không phải phân công do FHIR bắt buộc.
- [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): Tham khảo nguồn gốc hoạt động tạo/sửa/ký tài nguyên và liên kết tới phiên bản. Trong mô hình bài học, quan hệ v2 thay v1 cần đi kèm bằng chứng nguồn phê duyệt.
- [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): Tham khảo nhật ký sự kiện bảo mật, gồm các quyết định kiểm soát truy cập. Nhật ký sự kiện và nguồn gốc phiên bản phục vụ những câu hỏi khác nhau, không thay thế nhau.
