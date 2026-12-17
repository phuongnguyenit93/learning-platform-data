# Phân tích một lần chốt đơn tạo một hay nhiều đơn nghiệp vụ

> **Trọng tâm bài học:** Xác định ranh giới cam kết của từng đơn trong một lần chốt, rồi nối đúng phần hàng, quyền dùng chung và nghĩa vụ tiền đến từng đơn vị. **Nguyên tắc cốt lõi:** Nhiều đơn không tự cho phép nhận một phần, còn nhiều kiện hoặc thông báo gửi lại không được nhân đơn, tiền, lượt mã hay quyền hoàn.

## Mục tiêu học tập

- Phân biệt ý định chốt, hồ sơ lần mua, đơn nghiệp vụ, phần giao và khoản thu bằng trách nhiệm mà mỗi đối tượng ghi nhận.
- Thiết kế quy tắc chia và chính sách nhận toàn bộ hoặc một phần, bao gồm kết quả chưa rõ của một bên.
- Tính phân bổ mã, phí, hỗ trợ và tiền theo đơn vị; đối chiếu tổng từng đơn với tổng lần mua mà không cộng trùng.
- Đặc tả kết quả của yêu cầu gửi lại, cạnh tranh hàng cuối và thu tiền muộn trên đúng tập cam kết đã xác nhận.
- Kiểm chứng hai hồ sơ hoàn thuộc hai đơn nhưng dùng chung một khoản thu, kể cả khi một khoản còn chờ kết quả.

## 1. Một nút xác nhận không quyết định có bao nhiêu đơn

Khách chọn hàng của hai nhà bán, thấy một tổng tiền và bấm “Đặt hàng” một lần. Sau đó, họ có thể nhận hai mã đơn, ba kiện hàng và chỉ một lần yêu cầu thanh toán. Đây chưa phải là lỗi tách đơn. Cần biết mỗi mã đang đại diện cho điều gì: một đề nghị mua của khách, một cam kết bán của từng bên, một yêu cầu lấy hàng hay một khoản thu.

Ngược lại, một mã hiển thị duy nhất không chứng minh toàn bộ giao dịch là một đơn nghiệp vụ. Nếu từng nhà bán tự quyết định nhận hay từ chối phần hàng của mình, có nghĩa vụ giao và hủy khác nhau, bên dưới mã tra cứu chung vẫn có thể tồn tại nhiều cam kết. Nếu không đặc tả ranh giới này, nhóm triển khai dễ chọn số lượng bản ghi thuận tiện rồi buộc tiền, tồn và quyền lợi chạy theo cấu trúc đó.

Trong bài này, **đơn nghiệp vụ** là đối tượng ghi nhận một cam kết mua bán được chấp nhận với phạm vi hàng, bên chịu trách nhiệm, tiền và vòng đời có thể xác định. Đó không phải tên bắt buộc của một bảng dữ liệu. **Một lần chốt** là một ý định mua trên một bản nội dung đã được khách xác nhận; nó không phải số lần nút bấm được gửi tới hệ thống.

Bài toán cần trả lời gồm bốn quyết định liên kết:

1. Phần hàng nào thuộc cùng một cam kết và phần nào cần cam kết riêng?
2. Khách chấp nhận tất cả các phần cùng thành công hay cho phép nhận một phần?
3. Tiền, mã, quà, hỗ trợ giao và lượng giữ được chia hoặc dùng chung ra sao?
4. Nếu một phần chưa rõ kết quả, một phần bị hủy hoặc một món được trả, toàn bộ lần mua phải thể hiện và đối soát thế nào?

Không có một số lượng đơn đúng cho mọi nền tảng. Phân tích đúng là chọn mô hình phù hợp với lời hứa bán hàng, rồi chứng minh mô hình đó bằng kết quả khách và vận hành quan sát được.

## 2. Tách các đối tượng trước khi quyết định ranh giới

### 2.1. Sáu đối tượng không được nhập làm một

| Đối tượng | Câu hỏi mà đối tượng trả lời | Không tự suy ra |
|---|---|---|
| Ý định chốt | Khách đang đề nghị mua tập hàng và điều kiện nào? | Mọi lần gửi cùng đề nghị đều là lần mua mới |
| Hồ sơ lần mua chung | Các kết quả nào thuộc cùng trải nghiệm xác nhận của khách? | Nó nhất thiết là một đơn có nghĩa vụ giao độc lập |
| Đơn nghiệp vụ | Ai chấp nhận thực hiện phần cam kết nào, với tiền và điều kiện nào? | Mỗi đơn chỉ có một kiện hoặc một khoản thu |
| Phần thực hiện | Lượng hàng nào được lấy từ nguồn nào để phục vụ cam kết? | Mỗi kho là một bên bán mới |
| Kiện hoặc đợt giao | Hàng nào đi cùng nhau và được giao ở mốc nào? | Tách kiện cho phép tính thêm phí hoặc dùng lại mã |
| Khoản thu hoặc hoàn | Tiền thực sự được nhận hoặc trả theo nghĩa vụ nào? | Một khoản thu chỉ phục vụ được một đơn, hoặc tạo đơn là đã thu tiền |

Một dòng thương mại còn có thể được chia thành nhiều phần lượng. Ví dụ dòng A số lượng hai được lấy một chiếc ở W1 và một chiếc ở W2. Hai phần nguồn vẫn phải quy về đúng hai đơn vị A của cùng cam kết, không biến thành bốn chiếc vì xuất hiện trên cả đơn và phiếu lấy hàng.

### 2.2. Mã tra cứu chung không phải tổng thứ hai

Có thể cung cấp một mã “Lần mua X17” để khách xem chung. Nếu X17 chỉ là hồ sơ tập hợp, tổng tiền của X17 phải được tạo từ các nghĩa vụ thuộc nó; không cộng thêm tổng X17 vào hai tổng đơn con. Tương tự, dòng cha của combo có thể phục vụ cách đọc, còn tiền và hàng được thể hiện ở các dòng thành phần theo mô hình đã chọn. Phải xác định nơi nào được cộng tiền và nơi nào chỉ dùng để điều hướng.

Cách đặt nhãn nên phản ánh đúng chức năng. “Đã nhận yêu cầu” khác “Hai đơn đã được chấp nhận”. “Mã lần mua” khác “Mã vận đơn”. Khi cho phép nhiều đơn, khách phải tìm được toàn bộ tập mã liên quan từ kết quả của một lần chốt, kể cả khi một phản hồi mạng trước đó bị mất.

### 2.3. Ba quan hệ cần giữ được đến lúc trả hàng

- Ý định chốt liên kết với đúng bản tập mua và tập đơn kết quả.
- Mỗi đơn liên kết với từng dòng, từng phần lượng và căn cứ phân bổ tiền của nó.
- Mỗi lần giữ, thu, nhận trả và hoàn liên kết với phần nghĩa vụ đã tác động, không chỉ với mã tra cứu chung.

Nếu chỉ lưu liên kết X17 → đơn An/đơn Bình mà không biết một A đã đi vào đơn nào, sẽ khó xác định khách đang yêu cầu hoàn một chiếc hay cả nhóm A. Nếu chỉ lưu mã thanh toán chung, cũng chưa đủ để biết phần tiền nào còn được hoàn khi hai nhân viên xử lý hai đơn khác nhau.

## 3. Khi nào nên có một đơn, khi nào cần nhiều đơn nghiệp vụ?

### 3.1. Dùng nghĩa vụ để phân chia, không dùng màn hình

Bắt đầu bằng các câu hỏi về trách nhiệm và quyền quyết định. Phần hàng có cùng bên nhận bán không? Có cùng mốc chấp nhận không? Có thể được hủy, thực hiện hoặc từ chối độc lập không? Có chính sách thương mại không thể biểu diễn chung mà vẫn giải thích được không?

| Khác biệt quan sát được | Hướng phân tích | Điều cần tránh |
|---|---|---|
| Cùng bên bán, lấy từ hai kho | Thường là chia phần thực hiện của một cam kết; chỉ tách đơn nếu có lý do nghiệp vụ khác | Cứ thêm kho là nhân đơn và phí |
| Hai bên bán có quyền nhận bán độc lập | Cần xem xét hai đơn nghiệp vụ và một hồ sơ lần mua chung | Gọi một mã chung là đã có một bên chịu mọi nghĩa vụ |
| Cùng đơn giao thành ba đợt | Quản lý lượng và trạng thái từng đợt; chưa đủ lý do tạo ba đơn mua mới | Cấp ba lượt ưu đãi vì giao ba lần |
| Một phần phải đặt trước, phần khác giao ngay | Xác định mốc chấp nhận, tiền phải trả và quyền hủy; có thể một đơn nhiều phần hoặc nhiều đơn | Chọn theo khả năng hiển thị rồi để hạn chờ thu lẫn nhau |
| Hai địa chỉ giao khác nhau | Có thể cần nhiều nhóm giao; số đơn phụ thuộc cam kết và chính sách | Mặc định mỗi địa chỉ là một đơn hoặc một lần mua |
| Một khách trả bằng hai nguồn | Tách nghĩa vụ và phân bổ nguồn thu; không nhất thiết tách đơn | Đồng nhất số khoản thu với số đơn |
| Một nhà bán phát hành nhiều chứng từ theo đợt | Chứng từ bám phần đã thực hiện và quy tắc áp dụng | Dùng số chứng từ để đếm số ý định mua |

Đây là các hướng phân tích, không phải quy định bắt buộc cho mọi hệ thống. Một doanh nghiệp có thể chọn tách đơn theo loại hàng để phục vụ những hợp đồng thực hiện khác nhau. Khi đó phải nêu được khác biệt mà việc tách giải quyết, tác động đến khách và cách bảo toàn các khoản dùng chung.

### 3.2. Viết một quy tắc chia có thể kiểm chứng

Thay cho “hệ thống tự tách đơn”, cần mô tả:

- Tập đầu vào: chỉ các dòng và lượng được chọn, hay cả hàng lưu mua sau?
- Tiêu chí chia: bên bán, loại cam kết, hoặc một tổ hợp đã được chốt.
- Cách xử lý dòng phụ thuộc: bộ bắt buộc, dịch vụ kèm món, quà phát sinh từ tập hàng.
- Định danh từng phần và quan hệ với dòng nguồn.
- Mốc áp dụng quy tắc và điều kiện phải xin khách xác nhận lại.
- Những khác biệt không làm tách: ví dụ đổi kho nội bộ trong cùng phạm vi cam kết.

Quy tắc mẫu: “Trong lần mua X17, mỗi bên bán tạo một đơn nghiệp vụ. Một đơn có thể có nhiều phần lấy hàng. Không tự tách một bộ bắt buộc sang các cam kết độc lập. Toàn bộ đơn và phần lượng phải liên kết về cùng ý định chốt I17.” Quy tắc này cho biết cách chia và giới hạn của nó, thay vì chỉ nói có quan hệ cha–con.

### 3.3. Kiểm tra tác động khi sửa một đầu vào

Giữ nguyên tập mua rồi thay một biến để thử quy tắc: cùng hàng nhưng chuyển nguồn; cùng nhà bán nhưng chuyển từ mua sẵn sang đặt trước; đổi một dòng sang nhà bán khác; giảm một đơn vị của combo. Nếu kết quả số đơn đổi, cần giải thích được vì sao nghĩa vụ đổi. Nếu tiền hoặc điều kiện mua đổi, không được coi đó chỉ là thay cách nhóm và giữ nguyên một chấp thuận đã lỗi thời.

## 4. Chốt chính sách nhận toàn bộ hay nhận một phần

### 4.1. Ba mô hình không được trộn ngầm

**Nhận toàn bộ hoặc không tiếp tục:** khách chỉ đồng ý tập mua đầy đủ. Khi không thể thực hiện một phần, phải giải quyết phần đã chuẩn bị hoặc đã có kết quả theo quy trình đã định, không tự bán phần còn lại. Chỉ được báo thành công toàn bộ khi có đủ bằng chứng cho mọi cam kết cần thiết.

**Cho phép một phần có giới hạn:** khách đã đồng ý trước phạm vi thiếu được chấp nhận, cách chọn phần được nhận và giới hạn tiền/quyền. “Cho phép thiếu một món phụ” không đồng nghĩa cho phép bỏ cả bộ chính hoặc bỏ dòng khiến đơn mất ngưỡng mã.

**Đề xuất phần mua mới rồi xin xác nhận:** thất bại ở một phần dẫn tới báo giá thay thế. Khách có thể chọn phần còn mua được, nhưng quyết định ấy tạo một bản tập mua mới có phân bổ và điều kiện rõ. Không gọi lựa chọn này là gửi lại nguyên vẹn yêu cầu cũ.

Một thông báo “một số món không đặt được” kèm tự tạo đơn phần còn lại chưa chứng minh khách đã chấp thuận nhận một phần. Phải biết lựa chọn được ghi lúc nào, bao phủ những thay đổi gì và có còn hợp lệ tại mốc nhận đơn không.

### 4.2. Có nhiều đơn không mặc nhiên có quyền thành công một phần

Một lần chốt có thể tạo hai đơn nhưng khách vẫn yêu cầu cả hai cùng được nhận. Ngược lại, một đơn có thể cho phép thực hiện một phần lượng theo điều kiện rõ ràng. Số đối tượng và chính sách chấp nhận là hai trục khác nhau.

Đặc biệt, “tất cả hoặc không” là **kết quả nghiệp vụ phải bảo đảm**, không phải một lời khẳng định rằng các bên độc lập luôn có thể thay đổi tức thời cùng nhau. Nếu một bên đã nhận còn bên kia chưa rõ, trạng thái phù hợp là đang đối chiếu hoặc cần giải quyết, không phải tự gắn nhãn thất bại sạch. Nếu khả năng phối hợp thực tế không đáp ứng chính sách, phải điều chỉnh thiết kế cam kết hoặc cách chấp thuận trước khi công bố lời hứa đó.

### 4.3. Kết quả chưa rõ là một trường hợp riêng

| Trạng thái một phần | Cách xử lý ở cấp lần mua | Không được làm |
|---|---|---|
| Chưa gửi nhận phần đó | Có thể hủy chuẩn bị theo chính sách và lượng giữ thực tế | Ghi một đơn đã được chấp nhận |
| Chắc chắn bị từ chối trước cam kết | Áp chính sách thất bại hoặc lập phương án mới | Giữ nguyên ưu đãi liên phần mà không có căn cứ |
| Đã chấp nhận | Ghi đúng đơn và nghĩa vụ; nếu cần dừng phải có kết quả hủy hợp lệ | Xóa dấu vết và coi chưa có cam kết |
| Chưa rõ có chấp nhận hay chưa | Đối chiếu chính yêu cầu và kết quả đã có; hạn chế hành động gây trùng | Tạo lại toàn bộ các đơn hoặc giải phóng hàng vô điều kiện |
| Đã giải quyết dừng toàn bộ | Chỉ kết thúc khi các cam kết và giữ liên quan đã được giải quyết đầy đủ | Báo không có đơn trong khi vẫn còn một phần đang thực hiện |

Các bước nội bộ có thể khác nhau giữa hệ thống. Sản phẩm phân tích cần nêu rõ kết quả nào đã được xác minh, kết quả nào còn chờ và hành động nào đang bị khóa để tránh nhân đôi cam kết.

## 5. Ví dụ hoàn chỉnh: một lần mua, hai đơn, ba phần giao

### 5.1. Tập mua và chính sách thương mại

Khách K17 chọn tất cả các dòng dưới đây, dùng chuyển khoản trả trước. Số tiền dùng trong bài là đồng, không có cấu phần thuế tách riêng; không suy ra cách lập chứng từ theo một quốc gia. Bản xác nhận là Q17 và ý định chốt là I17.

| Dòng nguồn | Bên bán | Hàng được chọn | Giá mỗi đơn vị | Thành tiền trước giảm |
|---|---|---|---:|---:|
| L-A | An | A, 2 chiếc | 300.000đ | 600.000đ |
| L-B | An | B, 1 chiếc | 400.000đ | 400.000đ |
| L-C | Bình | C, 2 chiếc | 250.000đ | 500.000đ |

Chính sách cố định cho ca chính:

- An có A60: giảm 60.000đ cho dòng A, không giảm B hoặc phí giao.
- M144 của nền tảng giảm 144.000đ khi giá trị hàng được chọn **sau giảm của nhà bán, trước M144** từ 1.400.000đ. M144 nhận trên cả A, B và C theo tỷ trọng nền còn lại. Mỗi lần mua dùng một lượt, không phải một lượt cho mỗi đơn nghiệp vụ.
- An tặng một G giá 0đ nếu hàng của An sau A60, trước M144 đạt 900.000đ. G được giữ như một đơn vị hàng thật, không tính vào nền nhận giảm.
- Phí giao thương mại của An là 30.000đ cho toàn bộ phần hàng An; Bình là 40.000đ. Nhiều kiện của cùng phần này không tự tạo thêm phí.
- Hỗ trợ giao cấp lần mua tối đa 50.000đ. Theo quy tắc công bố của ví dụ, phân trước cho An tối đa 30.000đ, phần còn lại cho Bình. Đây là thứ tự nghiệp vụ cố định, không thay theo thứ tự hiển thị.
- Mỗi nhà bán có một đơn nghiệp vụ. Khách chỉ chấp nhận nhận đủ cả hai đơn theo Q17. Không tiếp tục phần còn lại nếu không thể nhận đủ mà chưa có lựa chọn mới của khách.
- Khi trả hàng trong ca chính, bảo lưu giá các món khách giữ, không thu hồi khoản giảm hoặc hỗ trợ giao đã hưởng và không hoàn phí giao khách đã trả; miễn điều chỉnh quà đã giao được ghi rõ. Nhận trả không tự làm hàng trở lại khả dụng bán.

Hạn báo giá Q17, hạn giữ hàng và hạn chờ thu được quản lý riêng. Trong ca thành công, I17 được chấp nhận khi Q17 còn hiệu lực, đủ nguồn và đủ quyền; toàn bộ tiền được xác nhận trong hạn chờ thu. Các nhánh thiếu hàng và thu muộn ở mục 9 là ca độc lập, không cộng tiền hoặc tồn của chúng vào ca chính.

### 5.2. Nguồn thực hiện không đổi số đơn nghiệp vụ

| Phần thực hiện | Đơn nghiệp vụ | Lượng vật lý phải lấy | Ý nghĩa |
|---|---|---|---|
| F-An1 tại W1 | O-An17 | A-1, B-1, G-1 | Một phần giao của An |
| F-An2 tại W2 | O-An17 | A-2 | Phần giao còn lại của An |
| F-Bình1 tại W3 | O-Bình17 | C-1, C-2 | Phần giao của Bình |

Kết quả mong đợi: **một hồ sơ lần mua X17, hai đơn nghiệp vụ và ba phần giao**. Nếu mỗi phần được đóng thành một kiện thì có ba kiện; số kiện có thể đổi khi vận hành đóng gói, nhưng không tự tạo một lần mua hay một lượt M144 mới.

A-1/A-2 và C-1/C-2 là định danh đối chiếu từng đơn vị trong bài, không yêu cầu mọi mặt hàng trên thực tế đều có số sê-ri. Điều cần bảo đảm là có cách phân biệt lượng đã giao, đã nhận trả và còn quyền hoàn.

## 6. Tính và phân bổ tiền trước khi dựng kết quả hai đơn

### 6.1. Tính quyền trên tập được mua, không trên từng đơn đã tách

Sau A60, nền của An là 540.000 + 400.000 = 940.000đ; nền của Bình là 500.000đ. Tổng nền M144 là 1.440.000đ, đủ ngưỡng 1.400.000đ.

M144 tương đương 10% nền ở dữ kiện này, nên phân bổ:

| Phạm vi | Trước A60 | A60 | Nền M144 | Phần M144 | Tiền hàng ròng |
|---|---:|---:|---:|---:|---:|
| A × 2 của An | 600.000đ | 60.000đ | 540.000đ | 54.000đ | 486.000đ |
| B × 1 của An | 400.000đ | 0đ | 400.000đ | 40.000đ | 360.000đ |
| C × 2 của Bình | 500.000đ | 0đ | 500.000đ | 50.000đ | 450.000đ |
| Tổng | 1.500.000đ | 60.000đ | 1.440.000đ | 144.000đ | 1.296.000đ |

Mỗi A có 30.000đ A60 và 27.000đ M144, trả 243.000đ. Mỗi C nhận 25.000đ M144, trả 225.000đ. G là dòng 0đ, không được nhận thêm phân bổ giảm làm thành số âm.

Nếu tách O-An17 và O-Bình17 trước rồi xét ngưỡng M144 riêng, cả 940.000đ và 500.000đ đều không đạt 1.400.000đ. Kết quả ấy trái chính sách xét trên toàn bộ phần mua. Ngược lại, cấp 144.000đ cho mỗi đơn sẽ giảm 288.000đ và dùng hai lượt. Cần tính trên đúng phạm vi rồi ghi phần trách nhiệm tiền xuống từng đơn.

### 6.2. Lập sổ hai đơn và đối chiếu về một tổng

| Khoản | O-An17 | O-Bình17 | X17 |
|---|---:|---:|---:|
| Tiền hàng ròng | 846.000đ | 450.000đ | 1.296.000đ |
| Phí giao gốc | 30.000đ | 40.000đ | 70.000đ |
| Hỗ trợ giao phân bổ | 30.000đ | 20.000đ | 50.000đ |
| Phí giao khách trả | 0đ | 20.000đ | 20.000đ |
| Nghĩa vụ khách phải trả | **846.000đ** | **470.000đ** | **1.316.000đ** |

Hai đẳng thức cơ bản phải giữ:

```text
Tổng tiền X17 = tổng nghĩa vụ của các đơn thuộc X17
1.316.000 = 846.000 + 470.000

Tiền hàng ròng = giá trước giảm − giảm nhà bán − giảm cấp lần mua
1.296.000 = 1.500.000 − 60.000 − 144.000
```

Sổ phân bổ này giải thích nghĩa vụ với khách. Nó **không tự khẳng định** tiền thực tế đã chuyển cho nhà bán nào, hoa hồng bao nhiêu hoặc bên nào tài trợ mã. Nếu cần đối soát nội bộ, phải có quy tắc tài trợ và thanh toán cho nhà bán riêng, liên kết được với sổ khách nhưng không thay thế sổ khách.

### 6.3. Làm tròn phải ổn định qua lần chia tiếp theo

Ca chính không có phần lẻ. Với giỏ khác, phân bổ ưu đãi cấp lần mua qua đơn, rồi qua dòng và đơn vị có thể tạo phần dư. Phải chốt cách làm tròn ở từng lớp và thứ tự định danh dùng khi bằng phần lẻ; không cấp phần dư cho “đơn đầu tiên trên màn hình”.

Có thể chọn cách tính thẳng xuống các đơn vị đủ điều kiện rồi cộng lên đơn, hoặc phân tầng theo quy tắc được xác định. Hai cách không được trộn tùy từng màn hình vì có thể lệch một đồng khi hoàn. Dữ liệu cần giữ là kết quả đã chốt ở mức cần hoàn và vết liên kết lên khoản giảm gốc. Bài tập 3 dùng một trường hợp phần dư để tự kiểm tra.

### 6.4. Sản phẩm bàn giao TD-X17: quyết định tách và sổ đầu-cuối

Để biến bộ dữ kiện mục 5 thành đầu ra bàn giao, chốt **TD-X17 phiên bản 1** gồm các quyết định dưới đây. Đây là sản phẩm phân tích của ca mẫu, không phải một định dạng kỹ thuật mà mọi nền tảng phải dùng.

| Quyết định | Nội dung đã chốt của TD-X17 | Bằng chứng cần đọc lại |
|---|---|---|
| Phạm vi chấp thuận | K17 đồng ý toàn bộ Q17 gồm A:2/B:1/C:2/G:1, nhận đủ cả An và Bình | Bản Q17 cùng lựa chọn nhận toàn bộ, không chỉ dấu bấm nút |
| Ranh giới cam kết | An chịu O-An17; Bình chịu O-Bình17; X17 chỉ tập hợp và giải thích hai đơn | Tập kết quả I17 và liên kết nhà bán–dòng–đơn vị |
| Phạm vi thực hiện | Ba phần F-An1/F-An2/F-Bình1 như mục 5.2, không tạo lần mua thứ hai | Mỗi phần nguồn chỉ đóng góp lượng đã được giao cho nó |
| Quyền dùng chung | Một M144, một hỗ trợ giao 50.000đ; G một đơn vị thuộc cam kết An | Quyền gốc, phần phân bổ và kết quả giữ/thực hiện |
| Tiền và thu | An 846.000đ, Bình 470.000đ; một T17 thực thu 1.316.000đ | Tổng phân bổ T17 bằng số thực nhận, không bằng hai lần T17 |
| Hậu mãi | B-1 hoàn 360.000đ; C-1 hoàn 225.000đ; bảo lưu phần giữ, không hoàn phí 20.000đ | Hồ sơ trả theo đơn vị và nghĩa vụ hoàn riêng từng hồ sơ |
| Trường hợp chưa rõ | Giữ nguyên phần đã biết, đối chiếu chính phần chưa rõ; chưa công bố đủ tập | Trạng thái từng phần, hành động đang bị hạn chế và kết quả giải quyết |

**Mốc của lần chạy thành công:** Q17 có hiệu lực từ 09:00 đến trước 09:10. I17 hoàn tất chấp nhận lúc 09:04 khi đủ toàn bộ quyền và hàng; hạn chờ thu/giữ của ca này là 09:19. T17 thực thu đủ lúc 09:06, trước hạn. Từ đó hàng chuyển sang phục vụ cam kết, không còn bị giải phóng bằng tác vụ hết chờ thu cũ. Các thời điểm này làm rõ một lần chạy của cùng dữ kiện, không thay chính sách giá hoặc cách tách đơn ở mục 5.

Sổ dưới đây tiếp tục đến hai lần trả. “Đang hoàn” chiếm quyền nhưng chưa làm giảm tiền thực giữ. Quyền hàng trả được đối chiếu riêng với kết quả chất lượng; B và C nhận về khu kiểm tra chưa tự trở lại khả dụng bán.

| Mốc | Tập đơn và phần lượng | Tiền đã hoàn / đang hoàn | Tiền thực giữ sau mốc |
|---|---|---|---:|
| CS00 — khách đọc Q17 | Chưa có hai cam kết được công bố, không lấy số lượng hiển thị làm giữ chắc chắn | Đã thu 0đ, chưa có hoàn | 0đ |
| CS01 — chấp nhận I17 lúc 09:04 | Một X17, đúng O-An17/O-Bình17; W1 A:1/B:1/G:1, W2 A:1, W3 C:2 | Nghĩa vụ 846.000/470.000đ; chưa thu | 0đ |
| CS02 — gửi lại cùng I17 lúc 09:05 | Đọc đúng hai đơn và phần giữ cũ; không thêm một G hoặc lượt M144 | Không tạo khoản thu mới chỉ vì gửi lại | 0đ |
| CS03 — thu đủ 09:06 rồi xuất/giao đủ | T17 phân 846.000/470.000đ; lượng đã xuất không còn đếm là giữ chưa thực hiện | Hoàn xong 0đ, đang hoàn 0đ | 1.316.000đ |
| CS04 — chấp nhận trả B-1 | B thuộc O-An17; A/C/G giữ nguyên theo chính sách | RF-B17 chờ 360.000đ; đã xong 0đ | 1.316.000đ |
| CS05 — tiếp tục nhận trả C-1 khi B còn chờ | C thuộc O-Bình17; chỉ cấp thêm phần C-1 | RF-B17 360.000đ và RF-C17 225.000đ cùng chờ; tổng chiếm quyền 585.000đ | 1.316.000đ |
| CS06 — RF-B17 thành công, thông báo tới lại | An ròng 486.000đ; Bình vẫn giữ thực 470.000đ với nghĩa vụ hoàn mở | Đã xong 360.000đ, đang hoàn 225.000đ | 956.000đ |
| CS07 — RF-C17 thành công | An ròng 486.000đ; Bình ròng 245.000đ, gồm C-2 225.000đ và phí 20.000đ | Đã xong 585.000đ, đang hoàn 0đ | 731.000đ |

CS04–CS07 thể hiện biến thể được cho phép ở mục 10.2: C được nhận trả khi B còn chờ, thay vì phải chờ B thành công mới mở C. Số thực giữ ở CS06 còn cao hơn nghĩa vụ hàng còn giữ vì RF-C17 chưa xong; không che khoản chờ bằng cách ghi toàn bộ 585.000đ đã hoàn. Sau CS07, **486.000 + 245.000 = 731.000đ**, đúng hai A, một C và phí không hoàn. Một thông báo lặp ở bất kỳ khoản nào không thay đổi sổ này.

**Bốn lý do thiết kế cần bảo vệ khi bàn giao:**

1. **Chia theo bên nhận nghĩa vụ, không theo nguồn xuất.** An có hai phần kho nhưng vẫn một chủ thể cam kết, nên không mất liên kết trả B hoặc nhân phí vì W2 xuất A-2 riêng.
2. **Tính quyền chung trước, ghi phần trách nhiệm sau.** M144 đạt ngưỡng 1.440.000đ trên tập mua; lưu 94.000/50.000đ theo đơn giúp giải thích tiền mà không tạo hai lượt giảm.
3. **Trả tập kết quả thay vì một mã đầu tiên.** Khách mất phản hồi vẫn truy đủ O-An17/O-Bình17; trường hợp Bình chưa rõ không bị biến thành lần mua mới hoặc thành công giả.
4. **Tách quyền hoàn theo đơn vị khỏi tiền ra thực tế.** Hai đơn cùng dùng T17 nên RF-B17 và RF-C17 vừa phải không trùng lượng, vừa phải nằm trong hạn mức nguồn thực thu còn lại; “chờ” của một khoản không được xem là quyền chưa dùng.

### 6.5. Given–When–Then cho sản phẩm mẫu và nhánh biên

| Mã | Given — điều kiện đầu vào | When — sự kiện | Then — kết quả và bằng chứng phải có |
|---|---|---|---|
| TD-G1 | Q17 còn hạn, K17 đã đồng ý nhận đủ; đủ tất cả nguồn và quyền | I17 được chấp nhận | Đúng hai đơn, ba phần giao; A:2/B:1/C:2/G:1; tổng 1.316.000đ và một M144 |
| TD-G2 | I17 đã có tập kết quả nhưng trình duyệt mất phản hồi | Gửi cùng I17 và cùng nội dung | Trả cùng tập O-An17/O-Bình17 và trạng thái thật; không thêm giữ hoặc lượt; đổi nội dung cùng khóa phải bị nhận diện xung đột |
| TD-G3 | Nhánh độc lập: An đã nhận, Bình chưa rõ kết quả | Khách yêu cầu xem lại hoặc gửi lại | X17 đang đối chiếu, không công bố nhận đủ/thất bại sạch; không tạo lại An hoặc tự giải phóng phần đã cam kết |
| TD-G4 | Nhánh độc lập trước chấp nhận: C cuối đã thuộc khách khác; K17 chỉ đồng ý nhận đủ | Thử chấp nhận toàn Q17 | Không tự bán An 846.000đ; chỉ đề xuất phương án mới An 940.000đ và chờ đồng ý, đồng thời giải quyết phần chuẩn bị cũ |
| TD-G5 | Hai đơn đã nhận, T17 thu đủ trước 09:19 | T17 được thông báo hai lần rồi tác vụ hạn cũ chạy | Thực thu 1.316.000đ, phân bổ 846.000/470.000đ một lần; không thả hàng phục vụ hoặc thu lại cả tổng |
| TD-G6 | CS04 đã chiếm quyền B, RF-B17 chưa rõ kết quả | Hồ sơ trùng xin B hoặc C-1 hợp lệ được nhận trả | Hồ sơ trùng không thêm 360.000đ; hồ sơ C chỉ tạo 225.000đ tăng thêm, tổng đang thực hiện tối đa 585.000đ cho hai đơn vị này |
| TD-G7 | Hai nghĩa vụ CS05 đang mở | RF-C17 thành công trước RF-B17 hoặc ngược lại, mỗi thông báo tới lặp | Mỗi khoản thành công một lần; cuối đã hoàn 585.000đ, ròng 731.000đ; mỗi bên đọc đúng phần đơn của mình |
| TD-G8 | Nhánh độc lập: chưa thu, hết giữ hợp lệ, đã giải quyết dừng toàn bộ; hàng đã thuộc người khác | Thực nhận muộn 1.316.000đ và thông báo lặp | Không phục hồi tập đơn/giữ hoặc lấy hàng người khác; một thực nhận, một nghĩa vụ hoàn toàn bộ, không cộng thêm ca trả B/C |

Nhánh TD-G3 chỉ kết thúc khi phần Bình và phần đã nhận được giải quyết có bằng chứng. Không đặt một thời hạn kỹ thuật rồi tự suy “chưa có phản hồi nghĩa là từ chối”. Nhánh TD-G8 chỉ áp sau khi việc dừng và giải phóng thật sự đã hợp lệ, không dùng để biện minh thả hàng trong lúc TD-G3 vẫn chưa rõ. Đây là hai ngoại lệ khác nhau dù cả hai màn hình đều có thể từng hiện chữ “đang xử lý”.

## 7. Từ một ý định sang tập đơn được chấp nhận

### 7.1. Đầu ra của một lần chốt cần là một tập kết quả

Một phản hồi thành công của I17 phải cho biết:

- X17 là mã tra cứu chung; O-An17 và O-Bình17 là tập đơn nghiệp vụ đầy đủ.
- Mỗi đơn chứa đúng dòng và lượng đã nhận; G thuộc cam kết của An.
- Tổng phải trả 1.316.000đ và phần từng đơn 846.000/470.000đ.
- Phương thức thu, trạng thái thu và phạm vi một lần thanh toán chung nếu áp dụng.
- Các phần giao dự kiến, không lẫn với số đơn hoặc số lần tính phí.
- Quyền nào đã chuyển từ dự kiến sang được chấp nhận, quyền nào vẫn cần điều kiện tiếp theo.

Nếu giao diện chỉ kịp nhận một mã trước khi mất kết nối, việc mở lại kết quả phải trả được đầy đủ tập đơn của I17, không xem mã chưa hiện là một phần chưa từng được nhận.

### 7.2. Giữ đủ tập hàng nhưng không giữ lặp

Với ca chính, lượng cần phục vụ là A:2, B:1, C:2, G:1. Tập giữ phải được đối chiếu theo nguồn: W1 giữ A:1/B:1/G:1, W2 giữ A:1, W3 giữ C:2. O-An17 được chia hai phần nguồn nhưng tổng giữ của An vẫn A:2/B:1/G:1.

Khi một phần không giữ được, không được lấy tổng tồn ở kho không phục vụ để chứng minh “toàn bộ vẫn đủ”. Nếu đề xuất đổi nguồn làm thay thời gian hoặc điều kiện đã xác nhận, phải theo quy tắc thay thế và chấp thuận liên quan. Thông báo thành công phải phản ánh kết quả giữ hoặc cam kết thực tế, không chỉ phép tính khả dụng trước đó.

Giữ hàng cũng không thay việc giữ lượt M144 hoặc G. Một đơn vị quà cuối và một lượt ưu đãi cuối là các nguồn hữu hạn cần được phân xử theo đúng phạm vi. Tuy vậy, không được tạo hai lượt mã chỉ vì I17 có hai đơn nghiệp vụ.

### 7.3. Mô tả vòng đi mà không giả định mọi phần đổi tức thời

```mermaid
flowchart TD
    A["Nhận ý định chốt và bản khách đã đồng ý"] --> B{"Ý định đã có kết quả hoặc đang đối chiếu?"}
    B -->|Có| C["Đọc đúng tập kết quả, không tạo thêm đơn"]
    B -->|Không| D["Kiểm tra tập mua, quy tắc chia và quyền dùng chung"]
    D --> E{"Nội dung, hạn và nguồn còn phù hợp?"}
    E -->|Không| F["Giải thích thay đổi, chờ lựa chọn mới"]
    E -->|Có| G["Giữ và xác nhận các phần theo chính sách đã chọn"]
    G --> H{"Đủ kết quả chấp nhận cần thiết?"}
    H -->|Đủ| I["Công bố một tập đơn và sổ tiền đã chốt"]
    H -->|Chắc chắn không đủ| J["Giải quyết dừng hoặc đề xuất phần mua mới"]
    H -->|Chưa rõ| K["Đối chiếu phần chưa rõ, không tạo lại toàn tập"]
    K --> H
    I --> L["Theo dõi thu, giao, hủy và hoàn theo từng nghĩa vụ"]
```

Ở nút đầu, việc đọc kết quả còn phải kiểm tra cùng ý định có cùng nội dung hay không. Gửi cùng I17 nhưng đổi sang tập mua khác là xung đột, không được trả một thành công cũ như thể nội dung mới đã được chấp nhận. Lựa chọn mới cần nhận diện được quan hệ với đề nghị trước và bảo đảm không tồn tại hai cam kết ngoài ý muốn của khách.

## 8. Thu tiền, COD và trạng thái tổng hợp không được chạy theo số mã

### 8.1. Một lần thu có thể trang trải hai nghĩa vụ

Giả sử hệ thống thu một khoản T17 là 1.316.000đ cho X17. Sổ phải phân bổ T17 cho O-An17 846.000đ và O-Bình17 470.000đ. Không ghi T17 đầy đủ vào mỗi đơn rồi cộng lên thành 2.632.000đ. Nếu nhận hai thông báo cho cùng T17, tổng thực thu vẫn 1.316.000đ.

Nếu chính sách cho phép thu tách, phải định nghĩa phần nào đang được thu, phần nào còn thiếu và liệu đơn nào được bắt đầu thực hiện trước. “Thanh toán một phần X17” không đủ rõ nếu không biết O-An17 đã thu đủ còn O-Bình17 chưa thu, hay mỗi đơn mới thu một tỷ lệ.

Không áp ca thu tách vào ca thu chung bằng cách tự chia trạng thái. Trạng thái “đã thanh toán” của một mã cha chỉ nên được suy từ tiêu chí đã định và số thực thu phân bổ. Một giao dịch bị trừ ở phía khách nhưng chưa đối chiếu xong không được vừa ghi chưa thu vừa đề nghị họ trả lại toàn bộ mà không xem xét nguy cơ thu trùng.

### 8.2. COD là nhánh độc lập có lịch thu riêng

Nếu thay duy nhất phương thức của ca chính bằng COD và giữ các chính sách thương mại khác, có thể quy định thu theo ba phần giao như sau:

| Phần giao | Tiền hàng thuộc phần | Phí khách trả phân vào phần | COD phải thu |
|---|---:|---:|---:|
| F-An1: A-1, B-1, G-1 | 243.000 + 360.000 + 0đ | 0đ | 603.000đ |
| F-An2: A-2 | 243.000đ | 0đ | 243.000đ |
| F-Bình1: C-1, C-2 | 450.000đ | 20.000đ | 470.000đ |
| Tổng | 1.296.000đ | 20.000đ | 1.316.000đ |

Bảng này là quy tắc COD giả định của nhánh, không phải hệ quả bắt buộc của việc có ba kiện. Khách chỉ trả 603.000đ ở F-An1 thì chưa thể gắn toàn bộ X17 đã thu đủ. Nếu B bị hủy trước khi thu và chính sách giữ nguyên quyền còn lại của nhánh được phê duyệt, giảm nghĩa vụ COD tương ứng; không ghi đã hoàn 360.000đ khi chưa thu khoản đó.

Một phần COD bị từ chối nhận phải được xử lý theo lượng chưa giao, quyền liên quan và số tiền thực sự đã thu. Không dùng trạng thái “đã giao” của một kiện khác làm bằng chứng thu đủ cho mọi đơn.

### 8.3. Tổng hợp theo nhiều trục

Cấp X17 có thể cần ít nhất các trục: kết quả chấp nhận, thực hiện hàng, thu tiền và xử lý hậu mãi. Sau khi cả hai đơn đã được nhận, O-An17 giao xong còn O-Bình17 đang giao thì X17 có thể hiển thị “đang giao một phần”. Không được biến điều đó thành “chỉ nhận một phần” của lần chốt.

Tương tự, “hoàn một phần” có thể nghĩa một trong hai khoản hoàn của cùng hồ sơ đã thành công, hoặc chỉ một phần hàng của X17 được trả. Nhãn hiển thị nên có số tiền và phạm vi đi cùng. Người vận hành cần thấy chi tiết đủ để không gửi lại toàn bộ một lệnh đã thành công ở một nguồn.

## 9. Hàng cuối, thất bại một phần và yêu cầu gửi lại

### 9.1. Hai khách cùng muốn quà hoặc hàng cuối

Giả sử G chỉ còn một đơn vị tại nguồn phục vụ. I17 và ý định của khách khác đều có vẻ đạt ngưỡng quà. Việc tính đúng hai giỏ không cấp hai quyền chắc chắn nhận G. Cần một kết quả phân xử rõ về người giữ được đơn vị cuối và phương án cho người còn lại.

Trong chính sách ca chính, khách chỉ đồng ý có đủ G cùng toàn bộ tập mua. Nếu G không giữ được, không tự tạo O-An17 không quà rồi giữ nguyên nhãn “đủ cả hai đơn”. Có thể đề xuất mua không G hoặc quà thay thế nếu chính sách cho phép, nhưng phải xác nhận đúng phương án trước cam kết liên quan. Nếu G đã được cam kết rồi xảy ra thiếu khi thực hiện, đó là vấn đề thực hiện cam kết, không được sửa lịch sử thành “chưa bao giờ được tặng”.

Tương tự, một C cuối thuộc khách khác khiến phần Bình không đáp ứng Q17. Với chính sách nhận toàn bộ, không được tự chốt phần An 846.000đ như một giao dịch riêng mà bỏ qua M144 xét trên toàn tập.

### 9.2. Đề xuất chỉ mua phần An phải tính lại thật

Đây là nhánh độc lập, xảy ra **trước khi** chấp nhận ca chính. Phần Bình không thể mua. Khách được đề xuất chỉ lấy A:2/B:1/G:1 của An:

- Sau A60, nền còn 940.000đ, không đạt 1.400.000đ của M144.
- An vẫn đủ ngưỡng G 900.000đ vì nền xét G là 940.000đ, trước M144.
- Phí An 30.000đ và hỗ trợ còn đủ để bù 30.000đ theo quy tắc của phương án mới.
- Tiền phải trả mới là **940.000đ**, không phải phần 846.000đ được phân vào O-An17 trong Q17.

Khách có thể không muốn mua nếu phần còn lại đắt hơn kỳ vọng. Việc tổng mới thấp hơn 1.316.000đ không thay thế sự đồng ý với thay đổi phạm vi và quyền. Nếu doanh nghiệp muốn bảo lưu mức 846.000đ để bù lỗi thiếu hàng, phải ghi một chính sách bảo lưu hoặc điều chỉnh riêng có thẩm quyền; không mô tả sai rằng M144 vẫn tự đạt điều kiện.

### 9.3. Một phần đã rõ, phần khác chưa rõ

Sau khi gửi I17, trình duyệt mất phản hồi. Khi mở lại, vận hành thấy O-An17 đã có kết quả nhận, còn phần Bình đang chờ xác định. Cần làm rõ:

1. I17 vẫn là cùng đề nghị Q17; khách không được hướng dẫn tạo một bộ hai đơn mới chỉ vì chưa thấy đủ mã.
2. O-An17 đã biết không được tạo lại; phần Bình phải được đối chiếu bằng quan hệ với chính ý định đó.
3. Chưa được công bố toàn bộ thành công, cũng chưa được khẳng định không có đơn.
4. Thực hiện hàng và thu tiền trong lúc chờ phải theo hàng rào nghiệp vụ đã định; không thả một phần đi không thể thu hồi nếu chính sách yêu cầu toàn bộ cùng được nhận.
5. Nếu kết quả cuối là không thể đáp ứng toàn bộ, phần đã nhận phải được giải quyết bằng kết quả hủy hoặc phương án được phép, không chỉ xóa mã khỏi màn hình.

Việc đối chiếu không phải một ngoại lệ có thể bỏ qua vì “hiếm khi mất mạng”. Đây là ca kiểm tra trực tiếp xem một lần chốt có thực sự tương ứng với một tập kết quả ổn định hay không.

### 9.4. Tiền đến sau hết hạn phải vào đúng hồ sơ

Nhánh độc lập: chưa thu tiền, hết cửa sổ chờ thu hợp lệ, toàn bộ giữ của X17 đã được giải quyết và hàng cuối đã cam kết cho giao dịch khác. Sau đó thực nhận T17 muộn 1.316.000đ. Theo chính sách nhánh này, không tiếp tục X17 khi thiếu hàng và không có lựa chọn mới của khách.

Kết quả cần có là một khoản thực nhận muộn và một nghĩa vụ hoàn toàn bộ 1.316.000đ gắn với chính T17. Không khôi phục ba phần giữ cũ, không lấy hàng của người khác, không tạo hai đơn mới theo giá hiện tại. Chỉ khi hoàn thành công mới ghi tiền đã hoàn; trong thời gian chờ, khoản này vẫn là nghĩa vụ chưa giải quyết.

Không cộng nhánh này với khoản hoàn B 360.000đ của ca đã giao đủ ở mục 10. Hai nhánh bắt đầu từ những lịch sử khác nhau: một nhánh không thực hiện đơn vì tiền muộn, một nhánh đã giao rồi nhận trả một món.

## 10. Hủy hoặc trả một phần phải bám đúng đơn và đơn vị đã chốt

### 10.1. Trả B sau khi thu và giao đủ

Trở lại ca chính X17: đã thu T17 1.316.000đ và giao đủ A:2/B:1/C:2/G:1. Khách được chấp nhận trả B-1 của An. Áp chính sách bảo lưu giá các món giữ và miễn điều chỉnh quà đã công bố trong bộ dữ kiện.

| Chỉ tiêu | Trước trả | Sau hoàn B thành công |
|---|---:|---:|
| Thực thu X17 | 1.316.000đ | 1.316.000đ |
| Hoàn thành công lũy kế | 0đ | 360.000đ |
| Tiền ròng X17 | 1.316.000đ | 956.000đ |
| Tiền ròng phần An | 846.000đ | 486.000đ |
| Tiền ròng phần Bình | 470.000đ | 470.000đ |

486.000đ của An là hai A × 243.000đ. Bình vẫn 450.000đ tiền C cộng 20.000đ phí khách trả. G không phát sinh khoản hoàn riêng và không tự bị chuyển thành hàng thu tiền. Việc An chỉ còn 486.000đ sau trả không cho phép xét lại M144 trên giá danh mục hiện tại rồi thu thêm ở Bình.

Quyền hoàn B là 360.000đ, không phải giá niêm yết 400.000đ, cũng không phải 1/5 tổng tiền vì có năm đơn vị hàng mua. Tiền hoàn phí giao, nếu có, phải là một quyết định riêng có căn cứ; ví dụ này không hoàn phí.

### 10.2. Trả thêm một C không làm lại hồ sơ B

Sau khi khoản hoàn B đã thành công, khách được nhận trả C-1 của Bình. C-1 có phần tiền ròng 225.000đ. Hoàn thêm 225.000đ cho nghĩa vụ mới:

```text
Hoàn X17 lũy kế = 360.000 + 225.000 = 585.000đ
Tiền ròng X17 = 1.316.000 − 585.000 = 731.000đ
Đối chiếu hàng giữ = A 486.000 + C-2 225.000 + phí giao 20.000 = 731.000đ
```

An vẫn 486.000đ; Bình còn 245.000đ. Không tạo lại một hồ sơ hoàn chung 585.000đ vì hệ thống thấy tổng quyền hoàn đã tăng. Khoản tăng thêm chỉ 225.000đ. Nếu khoản B còn chờ khi nhận trả C, tổng quyền có thể đã là 585.000đ nhưng các nghĩa vụ 360.000/225.000đ phải được theo dõi độc lập để không chi hai lần phần B.

### 10.3. Hủy trước thu khác hoàn sau thu

Nếu một phần chưa thu, thay đổi có thể làm giảm số còn phải thu chứ không tạo tiền đã hoàn. Nếu đã thu một phần, phải đối chiếu số thực thu phân bổ, khoản hoàn đã xong và khoản hoàn đang xử lý. Không lấy mức giảm tổng nghĩa vụ làm khoản hoàn ngay mà bỏ qua tiền chưa từng nhận.

Với mã hoặc hỗ trợ có điều kiện xuyên đơn, phải định nghĩa chính sách theo nguyên nhân và thời điểm. Thiếu hàng do bên bán có thể được bảo lưu quyền khác với khách chủ động bỏ một phần. Đây là quy tắc thương mại cần làm rõ, không được để phép chia tổng quyết định ngầm. Khi phải điều chỉnh, lưu phần chênh lệch và căn cứ thay vì sửa đè phân bổ gốc đến mức không giải thích được các lần thu/hoàn trước đó.

### 10.4. Hoàn không đồng nghĩa nhập lại tồn bán được

B-1 được nhận vào khu kiểm tra chưa phải B có thể hứa bán. Hồ sơ nhận trả, quyết định chất lượng, thay đổi khả dụng và khoản hoàn phải có quan hệ nhưng không phải một trạng thái duy nhất. Cùng thông báo hoàn tới lại không được nhập B thêm lần nữa. Ngược lại, kiểm tra B đạt điều kiện bán không tự chứng minh tiền hoàn đã về khách.

## 11. Hồ sơ bàn giao và 24 tiêu chí nghiệm thu

### 11.1. Những dữ kiện cần giải thích được

| Nhóm dữ kiện | Nội dung tối thiểu trong phạm vi bài | Mục đích đối chiếu |
|---|---|---|
| Ý định và bản xác nhận | I17, khách/chủ thể được phép, Q17, tập dòng và lượng, lựa chọn nhận toàn bộ | Biết đề nghị nào đã được chấp thuận |
| Quy tắc chia | Phiên bản quy tắc, lý do chia theo bên bán, các phụ thuộc không được phá | Giải thích vì sao có hai đơn chứ không ba |
| Tập đơn kết quả | X17 → O-An17/O-Bình17, kết quả mỗi phần và phần chưa rõ | Không nhân hoặc bỏ sót cam kết |
| Dòng và đơn vị | Liên kết L-A/L-B/L-C/G tới dòng đơn, lượng và phần nguồn | Truy lượng qua chia giao và trả |
| Giá và quyền | Nền xét, A60, M144 một lượt, G, hỗ trợ giao và phân bổ đã chốt | Tái giải thích tổng và quyền từng phần |
| Cam kết hàng | Nguồn, lượng, mốc giữ/chuyển nghĩa vụ/giải phóng và kết quả | Không nhận vượt món cuối hoặc giữ hai lần |
| Thu và hoàn | Khoản thực nhận, phân bổ nghĩa vụ, hồ sơ trả, lệnh hoàn, đã xong/đang chờ | Không dùng số phải trả thay số thực thu |
| Giải thích thay đổi | Nguyên nhân, bản phương án mới, lựa chọn của khách, kết quả giải quyết phần cũ | Không tự bán phần còn lại |

Chỉ thu thập dữ liệu cá nhân cần cho giao dịch và việc liên hệ được phép. Khi hai nhà bán có hồ sơ riêng, mỗi bên chỉ cần thấy thông tin phục vụ nghĩa vụ của mình. Việc gộp X17 không tự cho bên An quyền xem toàn bộ dữ liệu của phần Bình. Bài này không quy định một cơ chế phân quyền cụ thể, nhưng yêu cầu bàn giao phải chỉ rõ phạm vi người xem nếu cấu trúc đa đơn làm thay đổi người có thể truy cập.

### 11.2. Ma trận nghiệm thu

Các ca dưới đây dùng bộ dữ kiện mục 5, trừ ca ghi rõ là nhánh độc lập. Mỗi ca cần lưu bằng chứng đầu vào và kết quả, không chỉ ảnh một tổng tiền.

| Mã | Tình huống hoặc hành động | Kết quả quan sát cần đạt |
|---|---|---|
| DO01 | Chấp nhận I17 hợp lệ, đủ toàn bộ nguồn và quyền | X17 có đúng O-An17/O-Bình17; không thiếu hoặc có thêm đơn nghiệp vụ |
| DO02 | An lấy A từ W1 và W2 | Vẫn một O-An17, hai phần thực hiện; tổng A là hai chiếc |
| DO03 | Ba phần được đóng thành ba kiện | Không tạo thêm lượt M144, G hoặc phí giao ngoài quy tắc |
| DO04 | Tính M144 trên toàn tập sau A60 | Nền 1.440.000đ; giảm đúng 144.000đ một lượt |
| DO05 | Đối chiếu phân bổ hai đơn | An 94.000đ và Bình 50.000đ M144; không cấp mỗi đơn 144.000đ |
| DO06 | Đối chiếu từng đơn vị hàng mua | A 243.000đ/chiếc, B 360.000đ, C 225.000đ/chiếc; G 0đ |
| DO07 | Tính phí và hỗ trợ giao | Phí gốc 70.000đ, hỗ trợ 50.000đ, khách trả 20.000đ; phần Bình chịu 20.000đ |
| DO08 | Đối chiếu tổng X17 | 846.000 + 470.000 = 1.316.000đ; không cộng tổng cha thêm lần nữa |
| DO09 | Gửi lại I17 cùng nội dung sau mất phản hồi | Trả đúng tập hai đơn và trạng thái hiện tại; không thêm giữ, lượt hoặc khoản thu |
| DO10 | Gửi I17 nhưng bỏ L-C hoặc đổi lượng A | Báo xung đột nội dung; không coi Q17 đã bao phủ đề nghị mới |
| DO11 | Hai thiết bị cố chấp nhận cùng phần mua nguồn | Không tạo hai tập cam kết ngoài ý định; kết quả quy về phần mua đã được nhận |
| DO12 | Một C cuối thuộc khách khác trước chấp nhận | Không công bố toàn bộ thành công; áp chính sách nhận toàn bộ và giải quyết phần chuẩn bị |
| DO13 | Nhánh chỉ mua An sau khi Bình không mua được | Báo giá mới 940.000đ; không dùng phần 846.000đ như thể M144 vẫn đủ ngưỡng |
| DO14 | G cuối không giữ được trước cam kết | Không tự bỏ quà hoặc thay quà; đưa phương án theo chính sách và xin chấp thuận cần thiết |
| DO15 | An đã rõ kết quả nhận, Bình chưa rõ | X17 đang đối chiếu; không tạo lại An, không xóa cam kết đã biết, không báo thất bại sạch |
| DO16 | Một khoản T17 và hai thông báo thành công | Thực thu 1.316.000đ đúng một lần, phân bổ 846.000/470.000đ |
| DO17 | Nhánh COD mới thu F-An1 603.000đ | X17 chưa thu đủ; còn An 243.000đ và Bình 470.000đ; không ghi tiền hoàn chưa thu |
| DO18 | Thu đủ trong hạn rồi tới hạn chờ thu cũ | Không giải phóng hàng đang phục vụ chỉ vì đồng hồ cũ tới hạn |
| DO19 | Nhánh đã hết giữ hợp lệ, thiếu hàng, nhận tiền muộn | Không tái giữ hoặc tạo tập đơn mới; ghi thực nhận và một nghĩa vụ hoàn toàn bộ 1.316.000đ |
| DO20 | Ca chính nhận trả B-1, khoản 360.000đ đang xử lý | Quyền B đã được chiếm bởi hồ sơ; gửi lại hoặc hồ sơ trùng không tạo thêm hoàn |
| DO21 | Khoản hoàn B thành công và xác nhận tới lại | Hoàn lũy kế 360.000đ, ròng X17 956.000đ; An 486.000đ, Bình 470.000đ |
| DO22 | Sau B, nhận trả và hoàn C-1 hợp lệ | Chỉ tăng hoàn 225.000đ; lũy kế 585.000đ, ròng 731.000đ |
| DO23 | B về khu kiểm tra, chưa kết luận bán lại | Không tăng B khả dụng bán chỉ vì hoàn tiền hoặc nhận hiện vật |
| DO24 | Đổi thứ tự hai đơn trên giao diện hoặc phát lại kết quả cũ | Phân bổ, lượt mã, tập dòng và quyền hoàn không đổi theo thứ tự hiển thị |

Với DO15, nghiệm thu phải nhìn cả các cam kết đã biết và hành động bị hạn chế khi chờ. Nếu chỉ nhìn nhãn “đang xử lý”, vẫn có thể bỏ lọt việc hệ thống âm thầm tạo một bộ đơn khác hoặc giải phóng nhầm hàng của phần đã nhận.

## Lỗi thường gặp và cách sửa

| Sai lầm | Biểu hiện và hệ quả | Cách sửa yêu cầu |
|---|---|---|
| Đếm đơn bằng số lần bấm nút | Gửi lại sau mất mạng thành hai lần mua | Định nghĩa ý định và tập nguồn được chấp nhận; phân biệt gửi lại với ý định mua mới |
| Đếm đơn bằng số kiện hoặc kho | Đổi kho nội bộ làm xuất hiện thêm tiền và mã đơn mua | Tách cam kết thương mại khỏi phần thực hiện; nêu lý do nghiệp vụ nếu thật sự tách |
| Chỉ trả về một mã đầu tiên | Khách tưởng phần khác thất bại rồi mua lại | Kết quả của ý định phải truy được toàn bộ tập đơn và phần chưa rõ |
| Tách trước rồi xét mọi ngưỡng trên từng đơn | M144 bị loại dù toàn tập đạt điều kiện | Ghi phạm vi xét và phạm vi nhận giảm trước khi chia kết quả |
| Nhân ưu đãi ở mỗi đơn con | Giảm 288.000đ, tặng hai G hoặc hỗ trợ giao hai lần | Quản lý một quyền gốc, lưu phần phân bổ và nghĩa vụ thực hiện |
| Cộng tổng cha với tổng con | Khách bị yêu cầu trả gấp đôi hoặc báo cáo doanh số bị nhân | Xác định đối tượng nào có tiền độc lập, đối tượng nào chỉ tổng hợp |
| Đồng nhất nhiều đơn với nhận một phần | Thiếu Bình nhưng tự bán An theo điều kiện chưa được duyệt | Đặc tả riêng lựa chọn nhận toàn bộ/một phần và mốc xin chấp thuận |
| Gọi chưa rõ là thất bại | Tạo lại cả tập khi một bên thực ra đã nhận | Giữ trạng thái đối chiếu và tiếp tục từ đúng phần chưa rõ |
| Dùng một khoản thu đầy đủ cho mỗi đơn | T17 bị tính hai lần trong số thực thu | Phân bổ khoản thu cho nghĩa vụ; tổng phân bổ phải khớp thực nhận |
| Dùng cùng nhãn cho chấp nhận, giao và thu | Một kiện giao xong khiến toàn lần mua được coi đã thu đủ | Tổng hợp theo từng trục và thể hiện phần còn thiếu |
| Hoàn theo giá niêm yết hoặc chia đều tổng | B được hoàn 400.000đ hoặc 263.200đ thay vì 360.000đ | Lưu phân bổ đã chốt theo đơn vị; phí và quà có quyết định riêng |
| Lấy tổng quyền hoàn mới làm lệnh hoàn mới | Sau B và C lại gửi hoàn 585.000đ ngoài 360.000đ đã làm | Tính chênh lệch chưa được thực hiện, kể cả phần đang xử lý |
| Sửa phân bổ quá khứ khi một đơn bị trả | Hai bên không giải thích được các lần thu/hoàn đã thành công | Bảo toàn bản gốc và ghi điều chỉnh có căn cứ theo chính sách |
| Hoàn tiền hoặc nhận hàng là tăng ngay tồn bán | Một B bị nhập khả dụng nhiều lần hoặc được bán khi chưa kiểm tra | Tách hồ sơ tiền, nhận hiện vật, kiểm tra chất lượng và quyết định khả dụng |

Các lỗi trên thường không lộ khi chỉ kiểm tra một lần mua thành công có một nhà bán. Bộ nghiệm thu cần ít nhất hai phạm vi cam kết, một quyền dùng chung và một thay đổi sau chấp nhận để kiểm tra được tính đúng của cách chia.

## Bài thực hành

### Bài 1. Đếm đúng đối tượng trước khi tính tổng

Một khách chọn ba dòng của cùng nhà bán H: P hai chiếc, Q một chiếc và R một chiếc. H chấp nhận toàn bộ dưới cùng điều kiện mua. P lấy ở hai kho khác nhau; Q giao cùng P-1; R là hàng đặt trước giao sau. Chính sách đã chốt cho phép một đơn của H chứa phần giao ngay và phần đặt trước, không cần cam kết bán riêng; khách trả một khoản chung. Mỗi đợt giao có mã theo dõi riêng.

Yêu cầu:

1. Xác định số ý định chốt, đơn nghiệp vụ và phần giao nếu P-2 đi một đợt riêng, R đi đợt cuối.
2. Nêu dữ kiện nào cần thay đổi để có cơ sở xem xét tách R thành đơn nghiệp vụ khác.
3. Nếu phản hồi chỉ hiện mã của kiện P-1/Q rồi mất mạng, có được suy ra các phần khác chưa được mua không?
4. Đề xuất ba bằng chứng cần xem khi cùng yêu cầu chốt được gửi lại.

<details>
<summary>Tự đối chiếu bài 1</summary>

1. Một ý định chốt, một đơn nghiệp vụ của H và ba phần giao: P-1/Q; P-2; R. Số kho, thời điểm giao và mã theo dõi không tự đổi ranh giới cam kết đã nêu.
2. Ví dụ R cần một quyết định nhận bán độc lập, một hợp đồng hủy riêng không thể thuộc cam kết hiện tại hoặc một bên bán khác chịu nghĩa vụ. Chỉ nói “R giao sau” chưa đủ vì chính sách đầu bài đã cho phép biểu diễn điều đó trong một đơn.
3. Không. Mã kiện chỉ chứng minh một phần thông tin đã tới màn hình. Phải đọc tập kết quả của ý định chốt và đơn H, đồng thời phân biệt phần chưa rõ với phần chắc chắn bị từ chối.
4. Có thể dùng: bản tập mua và lựa chọn của khách; kết quả chấp nhận gắn với ý định và đơn H; lượng đã giữ hoặc đã chuyển sang nghĩa vụ của từng đơn vị. Cùng nội dung thì trả lại kết quả hiện có; đổi nội dung phải được nhận diện là xung đột hoặc đề nghị mới, không thêm bốn đơn vị lần nữa.

</details>

### Bài 2. Hai đơn và một ưu đãi toàn tập

Lần mua Y gồm nhà bán M bán X × 2, mỗi X 200.000đ; nhà bán N bán Y × 1 giá 600.000đ. Không có giảm nhà bán. Mã ALL100 giảm 100.000đ cho toàn tập từ 900.000đ, phân theo giá hàng từng đơn vị. Phí M 20.000đ và N 30.000đ; hỗ trợ giao cấp lần mua 40.000đ, bù M trước tối đa 20.000đ rồi bù N. Một đơn nghiệp vụ cho mỗi nhà bán, thu chung một khoản. Khách đã đồng ý nhận đủ cả hai phần.

Ca chính thu và giao đủ. Chính sách trả bảo lưu giá món giữ, không hoàn phí giao. Khách trả một X; sau đó trả Y. Hai hồ sơ hợp lệ, không trùng lượng.

Yêu cầu:

1. Tính nền mã, phân bổ giảm cho từng đơn và từng X, số phải trả của hai đơn và tổng chung.
2. Tính tiền hoàn một X và tiền ròng sau khoản hoàn đó.
3. Tính khoản hoàn tăng thêm khi trả Y, lũy kế hoàn và tiền ròng cuối.
4. Nếu hồ sơ X còn chờ lúc nhận trả Y, có được gửi một lệnh mới bằng tổng quyền hoàn không?
5. Nhánh độc lập trước chấp nhận: N hết Y, khách chọn chỉ mua hai X. Tính lại tiền và nêu việc cần làm với lựa chọn nhận đủ ban đầu.

<details>
<summary>Tự đối chiếu bài 2</summary>

1. Nền là 1.000.000đ, đủ ngưỡng. M nhận 40.000đ giảm, mỗi X 20.000đ; N nhận 60.000đ. Tiền hàng ròng M 360.000đ, N 540.000đ. Phí khách M 0đ, N 10.000đ. Hai đơn lần lượt 360.000đ và 550.000đ, tổng thu 910.000đ. ALL100 dùng một lượt, hỗ trợ giao tổng 40.000đ.
2. Một X ròng 180.000đ. Hoàn đúng 180.000đ; tiền ròng sau thành công 730.000đ = X còn giữ 180.000 + Y 540.000 + phí 10.000.
3. Y hoàn thêm 540.000đ; hoàn lũy kế 720.000đ; tiền ròng cuối 190.000đ = X còn lại 180.000 + phí không hoàn 10.000. Không hoàn 550.000đ vì phí N không được hoàn trong dữ kiện.
4. Không. Tổng quyền là 720.000đ nhưng 180.000đ của hồ sơ X đã được chiếm bởi nghĩa vụ đang chờ. Hồ sơ Y chỉ tạo phần tăng thêm 540.000đ. Cần theo dõi kết quả mỗi hồ sơ để tổng đã xong cộng đang xử lý không vượt quyền.
5. Hai X chỉ có nền 400.000đ, mất ALL100. Theo đúng quy tắc hỗ trợ của đề, phí M 20.000đ được bù 20.000đ, tiền phải trả mới 400.000đ. Khách cần xác nhận tập mua mới và điều kiện mới; không dùng phần 360.000đ của báo giá hai bên như cam kết tự có hiệu lực. Phần chuẩn bị của N phải được giải quyết đúng trước khi kết thúc ý định cũ hoặc chuyển phương án.

</details>

### Bài 3. Thiết kế một lần mua có phần dư và kết quả chưa rõ

Lần mua Z có hai bên bán. Bên U bán P × 2, mỗi P 100.000đ; bên V bán Q × 1 giá 100.000đ. Mã Z10 giảm 10.000đ khi tổng hàng từ 250.000đ. Không phí giao, không quà. Phân bổ thẳng xuống ba đơn vị theo tỷ trọng; lấy phần nguyên rồi giao phần dư theo phần lẻ giảm dần, hòa thì thứ tự ổn định P-1, P-2, Q-1. Mỗi bên một đơn, khách chỉ đồng ý nhận đủ toàn tập; thu một khoản chung.

Trong một lần thử, U có kết quả đã chấp nhận, V chưa rõ. Trong ca thành công độc lập, cả hai đã nhận, thu và giao đủ; khách được trả P-1, rồi trả Q-1. Bảo lưu giá phần giữ; hai khoản hoàn có thể cùng chưa có kết quả.

Yêu cầu:

1. Tính tiền ròng của ba đơn vị, hai đơn và toàn lần mua. Giải thích vì sao đổi thứ tự hiển thị không đổi đơn vị nhận phần dư.
2. Mô tả kết quả trả cho khách khi U đã rõ còn V chưa rõ và giới hạn của hành động gửi lại.
3. Ở ca thành công, tính khoản hoàn P-1, khoản hoàn tăng thêm Q-1, tổng quyền và tiền ròng sau cả hai thành công.
4. Nêu cách phản ứng nếu có hồ sơ thứ hai cùng yêu cầu trả P-1 trong khi khoản đầu còn chờ.
5. Viết bốn tiêu chí nghiệm thu bao phủ: kết quả chưa rõ, thu chung, hai hồ sơ hoàn và một nhánh tiền muộn sau hết giữ mà không tiếp tục.

<details>
<summary>Tự đối chiếu bài 3</summary>

1. Mỗi đơn vị có phần giảm lý tưởng 3.333,333…đ. Phần nguyên ba đơn vị tổng 9.999đ; một đồng dư gán P-1 theo thứ tự đã chốt. P-1 giảm 3.334đ, trả 96.666đ; P-2 và Q-1 mỗi đơn vị trả 96.667đ. Đơn U 193.333đ, đơn V 96.667đ; tổng 290.000đ. Thứ tự hiển thị không phải thứ tự phân phần dư, nên đảo hai đơn không viết lại bản gốc.
2. Phản hồi phải cho biết lần mua đang đối chiếu, U đã có cam kết và V chưa rõ, chưa công bố nhận đủ hoặc thất bại sạch. Gửi lại cùng ý định/nội dung đọc lại hoặc tiếp tục đối chiếu chính phần chưa rõ, không tạo lại U hay một tập hai đơn khác. Nếu V chắc chắn bị từ chối, cần quy trình giải quyết phần U theo chính sách nhận toàn bộ; không chỉ ẩn U.
3. P-1 có quyền hoàn 96.666đ. Q-1 làm tăng quyền thêm 96.667đ. Tổng quyền hai hồ sơ 193.333đ; sau cả hai thành công ròng 96.667đ, đúng P-2 còn giữ. Không lấy mỗi P là 193.333 / 2 rồi làm tròn lại ở lúc trả.
4. P-1 đã được hồ sơ đầu chiếm quyền. Hồ sơ sau phải nhận kết quả trùng hoặc bị chặn theo quy tắc hồ sơ, không cấp thêm 96.666đ vì khoản đầu chưa hiện thành công. Kết quả muộn của khoản đầu cập nhật đúng nghĩa vụ, không mở một lần nhận trả khác.
5. Ví dụ: (a) U đã nhận/V chưa rõ, khi cùng ý định gửi lại, thì chỉ có một U và V vẫn được đối chiếu đúng yêu cầu; (b) thu 290.000đ được xác nhận hai lần, thì thực thu vẫn 290.000đ và phân bổ U/V 193.333/96.667đ; (c) hai hồ sơ hợp lệ đang chờ, thì tổng quyền bị chiếm 193.333đ, không tạo thêm một lệnh tổng ngoài hai nghĩa vụ; (d) ở nhánh độc lập đã hết giữ hợp lệ, hàng được cam kết cho người khác và không tiếp tục, khi thực nhận muộn 290.000đ, thì không hồi sinh tập đơn/giữ cũ, chỉ có một khoản thực nhận và một nghĩa vụ hoàn 290.000đ, trạng thái chờ hoặc thành công theo kết quả thật.

</details>

### Bài 4. Thiết kế hai đơn, ba phần giao và hai khoản hoàn khác trạng thái

Lần mua C92 có bên D bán P × 2 giá 250.000đ/chiếc và Q × 1 giá 400.000đ; bên E bán R × 2 giá 150.000đ/chiếc. D giảm 50.000đ tổng dòng P. Mã G115 giảm 115.000đ trên hàng sau giảm nhà bán nếu nền toàn tập từ 1.100.000đ, phân theo tỷ trọng từng đơn vị. D tặng một T giá 0đ khi hàng D sau giảm nhà bán, trước G115 từ 800.000đ. T không nhận phân bổ giảm.

Phí D là 30.000đ, E là 50.000đ. Một hỗ trợ cấp lần mua 60.000đ bù D trước tối đa 30.000đ, còn lại cho E. Mỗi bên một đơn; khách chỉ đồng ý nhận đủ. D lấy P-1/Q/T từ kho D1, P-2 từ D2; E lấy R-1/R-2 từ E1. Ca chính thu chung một khoản, giao đủ. Bảo lưu phần khách giữ, không hoàn phí; miễn thu hồi T đã giao có quyết định hợp lệ.

Khách được trả P-1 và R-1 ở hai hồ sơ. Khoản P-1 còn chờ trong khi khoản R-1 thành công và báo lại hai lần. Sau đó P-1 mới được xác nhận thành công. Một hồ sơ khác trùng P-1 cũng được gửi trong thời gian chờ. Nhánh E chưa rõ kết quả trước nhận toàn bộ và nhánh E chắc chắn không còn R là các ca độc lập với ca đã giao.

Yêu cầu:

1. Lập quan hệ lần mua–hai đơn–ba phần giao, chỉ rõ nơi ghi lượt mã, quà và hỗ trợ giao.
2. Tính tiền ròng từng đơn vị, tổng hai đơn và khoản thu chung; kiểm chứng điều kiện T.
3. Lập sổ đã hoàn/đang hoàn/thực giữ ở ba mốc: cả hai hồ sơ vừa được duyệt; R-1 thành công trước; cả hai thành công. Nêu xử lý hồ sơ P-1 trùng.
4. Viết kết quả mà khách và vận hành cần thấy khi D đã có cam kết còn E chưa rõ. Nêu ít nhất hai hành động không được làm trong trạng thái đó.
5. Nhánh độc lập: E chắc chắn không mua được, khách cân nhắc chỉ mua D. Tính báo giá mới theo cùng chính sách, phân biệt nó với phần D được phân bổ trong ca hai bên và nêu điều kiện chấp thuận.
6. Viết ít nhất bốn GWT bao phủ nhận đủ, thu chung gửi lặp, hoàn liên đơn đang chờ và phương án mới khi thiếu E; nêu phạm vi thông tin mỗi nhà bán được xem.

<details>
<summary>Tự đối chiếu bài 4</summary>

1. Một ý định C92 gắn bản khách đồng ý; hồ sơ chung truy được đơn D và đơn E. Đơn D có hai phần D1/D2; đơn E có phần E1. Tổng lượng P:2/Q:1/R:2/T:1. G115 có một quyền cấp lần mua, T một nghĩa vụ của D, hỗ trợ giao một trần 60.000đ; các phần nguồn không tự cấp quyền mới.
2. Nền sau giảm P là 450.000đ, Q 400.000đ, R 300.000đ; tổng 1.150.000đ, đạt ngưỡng G115. Giảm mã P 45.000đ, Q 40.000đ, R 30.000đ. Mỗi P ròng 202.500đ, Q 360.000đ, mỗi R 135.000đ. D ròng hàng 765.000đ; E ròng hàng 270.000đ. D được bù hết phí, E còn phí 20.000đ. Nghĩa vụ D 765.000đ, E 290.000đ, tổng thực thu ca thành công 1.055.000đ. D có nền xét T 850.000đ, đủ 800.000đ, nên một T giá 0đ; không dùng 765.000đ sau G115 để phủ định quyền quà.
3. Tổng quyền hai hồ sơ 202.500 + 135.000 = 337.500đ. Khi vừa duyệt: đã hoàn 0đ, đang hoàn 337.500đ, thực giữ 1.055.000đ. Sau R-1 thành công: đã hoàn 135.000đ, đang hoàn 202.500đ, thực giữ 920.000đ. Thông báo R-1 lặp không đổi các số ấy. Cuối: đã hoàn 337.500đ, đang hoàn 0đ, thực giữ 717.500đ = P-2 202.500 + Q 360.000 + R-2 135.000 + phí 20.000. D cuối giữ 562.500đ; E giữ 155.000đ. P-1 trùng bị nhận diện trùng lượng hoặc trả về hồ sơ đã có, không cấp thêm quyền dù khoản đầu chưa thành công.
4. Hiển thị lần mua đang đối chiếu; D có cam kết đã biết, E chưa rõ, chưa được tuyên bố nhận đủ. Cần thấy mã yêu cầu, phần lượng và trạng thái nguồn/quyền liên quan. Không tạo lại D hoặc cả tập; không xóa D hay giải phóng phần đã nhận vô điều kiện; không để D thực hiện không thể thu hồi nếu hàng rào nhận đủ chưa cho phép. Tiếp tục đối chiếu E rồi giải quyết các cam kết cũ đúng chính sách.
5. D còn nền 850.000đ, không đạt G115; T vẫn đạt ngưỡng riêng. Phí D 30.000đ được hỗ trợ 30.000đ, nên báo giá mới 850.000đ, không phải 765.000đ. Khách phải đồng ý đúng tập D và mức giá mới; lựa chọn nhận đủ hai bên không tự bao phủ mua D riêng. Nếu muốn bảo lưu 765.000đ cần một quyết định bảo lưu có căn cứ riêng, không nói mã vẫn đủ điều kiện.
6. GWT có thể là: (a) đủ cả hai bên, khi chấp nhận bản đã đồng ý, thì đúng hai đơn/ba phần và 1.055.000đ; (b) cùng khoản thu được báo hai lần, thì thực thu một lần, phân bổ 765.000/290.000đ; (c) P-1 đã chiếm quyền và R-1 thành công, khi hồ sơ P-1 trùng hoặc kết quả R-1 tới lại, thì vẫn đã hoàn 135.000đ/chờ 202.500đ; (d) E bị từ chối, khi đề xuất mua D, thì chỉ có báo giá 850.000đ chờ đồng ý và phần chuẩn bị cũ được giải quyết. D chỉ thấy dữ liệu cần cho đơn D, E tương tự; hồ sơ chung và khoản thu không tự cấp quyền xem địa chỉ, hàng hoặc chi tiết riêng không cần thiết của bên kia.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai mã đơn thuộc hai bên bán vẫn có thể bị ràng buộc bởi lựa chọn nhận đủ của cùng một lần chốt?
2. Một đơn lấy hàng từ hai kho và đóng ba kiện có đủ căn cứ để đếm ba đơn nghiệp vụ không? Cần tìm căn cứ nào thay thế?
3. Khi một bên đã nhận và bên kia chưa rõ, tại sao cả “thành công toàn bộ” lẫn “thất bại sạch” đều có thể gây hậu quả sai?
4. Phần tiền phân bổ cho một đơn có tự là báo giá hợp lệ nếu khách chỉ mua riêng phần đó không?
5. Tổng quyền hoàn đã tăng, nhưng một khoản cũ còn chờ. Tại sao không được gửi một lệnh mới bằng tổng quyền mới?
6. Một khoản thu chung và một mã tra cứu chung có đồng nghĩa hai nhà bán được xem toàn bộ thông tin của nhau không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Số đơn mô tả ranh giới trách nhiệm; lựa chọn nhận đủ mô tả phạm vi khách đồng ý. Hai trục độc lập: bên An và Bình có thể chịu hai nghĩa vụ nhưng khách chỉ đồng ý phát sinh giao dịch khi đủ cả tập, nên không tự bán phần còn lại.
2. Không. Kho và kiện là cách thực hiện hàng. Phải tìm bên nhận bán, mốc chấp nhận và quyền hủy/thực hiện độc lập để xác định cam kết; nếu không có khác biệt nghĩa vụ, có thể chỉ là một đơn nhiều phần giao.
3. Công bố đủ có thể dẫn đến thu hoặc giao phần khách chưa đồng ý khi thiếu bên kia. Công bố không có đơn có thể dẫn tới tạo lại phần đã nhận hoặc thả hàng đã cam kết. Cần công khai phần đã biết và đối chiếu chính phần chưa rõ, kèm giới hạn hành động.
4. Không. Phần phân bổ có thể đã hưởng ngưỡng mã và hỗ trợ cấp toàn tập. Q17 phân An 846.000đ nhưng chỉ mua An theo nhánh mới là 940.000đ; phải tính lại hoặc có quyết định bảo lưu hợp lệ rồi xin chấp thuận đúng phạm vi.
5. Khoản đang chờ đã chiếm một phần quyền, dù chưa phải tiền đã ra thành công. Ở X17, sau khi có quyền B/C, tổng 585.000đ gồm hai nghĩa vụ 360.000/225.000đ; chỉ cấp phần C tăng thêm, không gửi thêm 585.000đ ngoài khoản B.
6. Không. Liên kết tài chính hoặc trải nghiệm chung không xóa ranh giới trách nhiệm và quyền xem. Mỗi bên chỉ cần thông tin phục vụ phần cam kết của mình; bên điều phối được phép mới dùng dữ liệu chung để đối chiếu toàn lần mua.

</details>

## Checklist nghiệm thu

- [ ] Định nghĩa rõ ý định chốt, hồ sơ lần mua, đơn nghiệp vụ, phần nguồn/kiện và khoản thu; không dùng chung một nhãn mơ hồ.
- [ ] Quy tắc chia nêu tập được chọn, bên nhận nghĩa vụ, phụ thuộc combo/quà và các khác biệt không làm tách đơn.
- [ ] Ghi riêng lựa chọn nhận toàn bộ/một phần và bằng chứng chấp thuận; số đơn không tự cấp quyền thành công một phần.
- [ ] Kết quả gửi lại truy được đủ tập đơn và phần chưa rõ; cùng khóa đổi nội dung bị phân biệt với cùng yêu cầu.
- [ ] Đối chiếu X17 có hai đơn, ba phần nguồn, A:2/B:1/C:2/G:1; mỗi đơn vị chỉ giữ và xuất đúng lượng một lần.
- [ ] Xét M144 trên nền 1.440.000đ rồi phân 94.000/50.000đ; một lượt mã, một G và tổng hỗ trợ giao 50.000đ.
- [ ] Tổng 1.316.000đ bằng 846.000 + 470.000đ; không cộng tổng hồ sơ chung thêm lần nữa hoặc gán toàn T17 cho cả hai đơn.
- [ ] Ca một phần chưa rõ giữ được dấu vết cam kết đã biết, hàng rào thực hiện và kết quả giải quyết cuối, không chỉ một nhãn chờ.
- [ ] Nhánh chỉ mua An tính 940.000đ hoặc có căn cứ bảo lưu riêng; không tự dùng phân bổ 846.000đ làm chấp thuận mới.
- [ ] Hai hồ sơ B/C giữ đúng 360.000/225.000đ, kể cả chờ hoặc đến đảo thứ tự; cuối hoàn 585.000đ, ròng 731.000đ.
- [ ] Phân biệt COD chưa thu, thực nhận muộn và hoàn thành công; nhánh không tiếp tục chỉ hoàn đúng khoản thực nhận, không cộng ca trả hàng đã giao.
- [ ] Phân quyền xem theo nghĩa vụ nhà bán; hoàn/nhận hàng không tự tăng tồn bán, và các phiên bản tiền/nguồn vẫn truy vết được.

## Ghi nhớ

Một bản phân tích đạt mục đích khi người đọc có thể đi từ một ý định chốt đến đúng tập cam kết, rồi theo từng đồng và từng đơn vị qua giữ, thu, giao và trả. Số lượng đơn là kết quả của ranh giới trách nhiệm đã chọn; nó không được trở thành lý do để nhân quyền, làm mất một phần mua hoặc buộc khách trả cho những điều họ chưa đồng ý.

## Tài liệu tham khảo

1. [commercetools — Carts and Orders overview](https://docs.commercetools.com/api/carts-orders-overview). Tra cứu quan hệ giỏ, bản giao dịch đơn và hồ sơ thanh toán; dùng để đối chiếu các đối tượng, không mặc định mô hình hai nhà bán của bài là hành vi sẵn có của mọi nền tảng.

2. [commercetools — Shipping and Delivery overview](https://docs.commercetools.com/api/shipping-delivery-overview). Tra cứu phân biệt phương án giao, Delivery và Parcel, cùng việc chia lượng một dòng qua nhiều lần giao; hỗ trợ kiểm tra rằng nhiều phần thực hiện không tự tạo nhiều cam kết mua.

3. [Shopify Help Center — Fulfillment order split](https://help.shopify.com/en/manual/shopify-flow/reference/triggers/fulfillment-order-split). Tra cứu nghĩa của fulfillment order và tập phần kết quả khi chia; chú ý đây là phân công thực hiện gắn với Order, không đồng nhất thuật ngữ này với đơn nghiệp vụ theo bên bán của ca X17.
