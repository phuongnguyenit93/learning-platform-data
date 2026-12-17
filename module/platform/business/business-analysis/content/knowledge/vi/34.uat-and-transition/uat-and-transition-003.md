# Chuyển yêu cầu và tiêu chí chấp nhận thành kịch bản UAT

Một tiêu chí chấp nhận có thể viết rất rõ: phiếu đủ điều kiện từ 20 triệu đồng phải được chọn cấp giám đốc. Tuy nhiên, nếu kịch bản UAT chỉ yêu cầu người dùng nhìn một nhãn “giám đốc”, nhóm chưa biết họ có gửi đúng phiếu, nhận biết kết quả, tìm được phiếu thuộc trách nhiệm hoặc hiểu bước tiếp theo hay không.

Chuyển yêu cầu thành kịch bản UAT là đặt các nghĩa vụ đã xác nhận vào **một công việc có vai trò, bối cảnh, dữ liệu, hành động và kết quả có ý nghĩa**. Kịch bản cần đủ cụ thể để thực hiện và thu bằng chứng, đồng thời giữ rõ phần chưa có căn cứ, các biến thể và giới hạn kết luận.

Bài học thuộc chương **Nghiệm thu và chuyển đổi** của BUSINESS_ANALYSIS. Nội dung kết nối khảo sát nhu cầu, mô hình quy trình/quy tắc, đặc tả và nghiệm thu. Các mã, dữ liệu, tên trạng thái, vai trò và mốc thời gian bổ sung đều là **giả lập phục vụ học tập**, không ghi nhận một đợt UAT, phê duyệt hoặc triển khai thực tế.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Tách mục tiêu công việc, yêu cầu, tiêu chí chấp nhận, kịch bản UAT và ca dữ liệu.
- Chọn điểm bắt đầu/kết thúc có ý nghĩa, gồm bàn giao giữa các vai trò.
- Đưa điều kiện nghiệp vụ và trường hợp biên vào các biến thể mà không làm mất hành trình.
- Viết tiền điều kiện, thao tác, kết quả mong đợi và phương pháp thu bằng chứng.
- Giữ liên kết từ yêu cầu đến tiêu chí, kịch bản, dữ liệu và phát hiện.
- Ghi kết quả đúng phạm vi, tách đạt, chưa đạt, chưa đủ bằng chứng và bị chặn.

## 2. Phân biệt các lớp trước khi viết kịch bản

| Lớp | Câu hỏi chính | Ví dụ |
|---|---|---|
| Mục tiêu sử dụng | Ai cần hoàn thành công việc gì và nhận kết quả nào? | Người lập gửi phiếu theo đúng điều kiện và biết bước tiếp theo |
| Yêu cầu | Hệ thống phải có hành vi/thông tin gì trong điều kiện nào? | Phiếu tiền hợp lệ nhưng thiếu chứng từ được trả bổ sung trước chọn cấp |
| Tiêu chí chấp nhận | Điều gì phải đúng để chấp nhận phần yêu cầu đang xét? | Không chọn/tạo cấp hoặc phân công khi chứng từ còn thiếu |
| Kịch bản UAT | Người dùng thực hiện công việc đó trong bối cảnh nào, từ đầu đến kết quả nào? | Gửi phiếu thiếu chứng từ, nhận biết nhu cầu bổ sung, bổ sung đúng rồi gửi lại |
| Ca/biến thể | Dữ liệu và điều kiện cụ thể nào sẽ được thực hiện? | Tiền 19.999.999 đồng, chứng từ ban đầu thiếu, sau bổ sung đủ |
| Bằng chứng và kết luận | Đã quan sát gì trên bản nào, đáp ứng tiêu chí đến đâu? | Phản hồi, lịch sử, cấp thực; kết quả từng ca và phạm vi đã kiểm chứng |

Một tiêu chí có thể được kiểm tra ở nhiều kịch bản. Một kịch bản có thể bao phủ nhiều tiêu chí nếu chúng cùng một công việc có ý nghĩa. Không cần ép quan hệ một–một để bảng gọn.

Mỗi giá trị tiền không nhất thiết là một kịch bản nghiệp vụ riêng. Có thể dùng một kịch bản gửi phiếu đủ điều kiện với các biến thể dưới/đúng/trên ngưỡng. Ngược lại, không gộp mọi việc vào một ca quá dài có nhiều mục tiêu và khó xác định phần nào chưa đạt.

UAT sử dụng tiêu chí và dữ liệu có căn cứ; nó không tự đặt lại quy tắc trong lúc chạy. Người dùng có thể phát hiện nhu cầu chưa được mô tả, nhưng cần ghi câu hỏi/đề nghị và quyết định thích hợp trước khi biến thành kỳ vọng mới có hiệu lực.

## 3. Cơ sở nghiệp vụ của tình huống

### 3.1. Dữ kiện bắt buộc

Quy trình dùng đồng Việt Nam, theo thứ tự:

1. Kiểm tra số tiền là **số nguyên dương**. Không tự làm tròn số thập phân để trở thành dữ liệu hợp lệ.
2. Nếu tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Chỉ với phiếu có tiền hợp lệ và đủ chứng từ: dưới 20.000.000 đồng chọn trưởng bộ phận; từ 20.000.000 đồng chọn giám đốc.
4. Cần đo thời gian chờ và tỷ lệ sai cấp.

Chọn cấp không đồng nghĩa phiếu đã được duyệt. Cấp đúng cũng chưa chứng minh một cá nhân cụ thể được quyền duyệt. Danh tính, phạm vi đơn vị và ủy quyền cần có quy tắc được người có thẩm quyền xác nhận nếu thuộc phạm vi thực hiện.

### 3.2. Giả định bổ sung để viết kịch bản

- Kịch bản dùng môi trường thử riêng và dữ liệu giả, không tạo quyết định tài chính hoặc tác động nghiệp vụ thật.
- Tiền trong tập dữ liệu là số đã chuẩn hóa. 1,5 là số thập phân; dấu chấm trong 20.000.000 là dấu tách hàng nghìn. Định dạng chuỗi nhập, giới hạn giá trị và dữ liệu rỗng cần được đặc tả riêng khi áp dụng thực tế.
- “Đủ/thiếu chứng từ” là kết quả kiểm tra có thẩm quyền được giả định cho ca. Danh sách chứng từ thật và cách xác định đủ cần được chủ quy trình xác nhận trước khi chạy phần liên quan.
- Với các ca gửi mới, phiếu có mã riêng, chưa có cấp/phân công. Không có thay đổi đồng thời hoặc gửi lại ngoài những gì kịch bản nêu.
- Trong mô hình bài học, phiếu đủ điều kiện được chọn cấp và ghi nhận phân công ban đầu vào hàng đợi. Nếu thiết kế thực tách hai bước, cần xác định kết quả thành công và mốc của từng bước.
- Tên “không hợp lệ về tiền”, “cần bổ sung”, “đã vào hàng đợi” là khái niệm để mô tả; không tự là mã trạng thái hoặc câu chữ giao diện đã được chấp thuận.

Giả định giúp người học tự giải, nhưng không thay một quyết định dự án. Nếu đầu vào bắt buộc của kịch bản chưa có, ghi cần làm rõ/bị chặn; không điền một kỳ vọng như thể đã có người xác nhận.

Các ca hoàn tiền, Fit-Gap CRM, lựa chọn nhà cung cấp và sự kiện giao hàng là những tình huống độc lập. Ở mục riêng, bài dùng ví dụ để minh họa cách chuyển đổi; không ghép chúng vào hành trình duyệt phiếu hoặc cộng dữ liệu thành một nhóm nghiệm thu.

## 4. Chuẩn bị yêu cầu và tiêu chí làm nguồn

Giả định hồ sơ học tập **RQ-PH 1.0** có các mục dưới đây. Mã/phiên bản là dữ liệu minh họa để truy vết, không phải khẳng định một tài liệu dự án thật đã tồn tại.

| Yêu cầu | Tiêu chí tóm tắt | Kết quả người dùng cần hiểu |
|---|---|---|
| R1 — kiểm tra tiền | AC1: tiền không nguyên dương dừng trước chọn/tạo cấp/phân công; không tự làm tròn | Vì sao chưa đi tiếp và cần sửa gì |
| R2 — kiểm tra chứng từ | AC2: tiền hợp lệ, chứng từ thiếu thì bổ sung trước chọn cấp | Phiếu cần bổ sung và đường đi tiếp |
| R3 — chọn cấp | AC3: đủ điều kiện, dưới ngưỡng chọn trưởng bộ phận; AC4: từ ngưỡng chọn giám đốc | Phiếu vào đúng cấp cần xử lý, chưa phải đã duyệt |
| R4 — phản hồi/tác vụ | AC5: người lập phân biệt kết quả kiểm tra và bước tiếp; người duyệt tiếp cận đúng phạm vi được xác nhận | Hoàn thành công việc mà không suy sai trạng thái/quyền |
| R5 — lịch sử | AC6: sửa cấp giữ phân công ban đầu và lịch sử; không xóa lỗi/mốc đầu | Có thể giải thích quá trình phân công |
| R6 — đo lường | AC7: báo chờ đúng mốc/nhóm; AC8: sai cấp theo lần đầu, mẫu số phiếu đủ điều kiện | Hiểu số đo và phần chưa đủ dữ liệu |

R1–R3 thể hiện quy tắc được cung cấp. R4–R6 làm rõ nhu cầu sử dụng/đo lường trong mô hình giả lập của bài, cần được xác nhận theo cơ chế thực tế nếu dùng triển khai.

### Công thức cần giữ trong kịch bản báo cáo

    Thời gian chờ = thời điểm thực sự bắt đầu xem xét
                     − thời điểm phân công ban đầu vào hàng đợi

    Tỷ lệ sai cấp ban đầu = số phiếu đủ điều kiện bị chọn sai cấp lần đầu
                            / số phiếu đủ điều kiện đã phân công lần đầu

Sửa phân công không đặt lại mốc chờ và không xóa lỗi ban đầu. Đếm theo mã phiếu duy nhất trong cùng nhóm/cửa sổ. Phiếu tiền không hợp lệ hoặc thiếu chứng từ vẫn được phân công là lỗi đầu vào, báo riêng, không làm loãng mẫu số.

Phiếu chưa bắt đầu được báo số lượng và tuổi chờ ở thời điểm chốt. Phiếu đã bắt đầu nhưng thiếu mốc là dữ liệu thiếu, không phải chưa bắt đầu hoặc không phút. Không lấy thời điểm hoàn tất làm bắt đầu. Nếu mẫu số bằng không, tỷ lệ chưa xác định. Thời gian bổ sung trước đủ điều kiện vào hàng đợi được đo riêng nếu cần đánh giá cả hành trình.

### Kiểm tra độ sẵn sàng của tiêu chí

Trước khi viết ca chi tiết, hỏi nguồn tiêu chí có đủ điều kiện, dữ liệu, phạm vi quyền và phương pháp quan sát không. Một câu “chỉ người có quyền được duyệt” chưa đủ để thử nếu chưa có ma trận quyền. Một câu “bắt đầu xem xét” chưa có nguồn sự kiện đáng tin sẽ làm kịch bản đo lường thiếu cơ sở.

Có thể tiếp tục soạn khung kịch bản và tập tiền đã rõ, đồng thời giao làm rõ điểm mở. Đừng đợi mọi chi tiết hoàn hảo mới làm bất kỳ việc gì; cũng đừng coi phần khung đã đủ để nghiệm thu toàn bộ.

## 5. Quy trình chuyển đổi trong bảy bước

### Bước 1 — Chọn mục tiêu công việc

Nêu vai trò muốn làm gì, vì sao và kết quả cuối có ý nghĩa. Ví dụ: người lập có phiếu thiếu chứng từ cần biết điều còn thiếu, bổ sung đúng và gửi được phiếu đủ điều kiện vào đúng cấp.

### Bước 2 — Chọn các tiêu chí đi cùng hành trình

Hành trình đó liên quan AC2, AC3 hoặc AC4 tùy tiền, và AC5. Chỉ lấy những tiêu chí có liên quan; không gắn mọi mã để tạo cảm giác bao phủ.

### Bước 3 — Chốt điểm đầu, điểm cuối và bàn giao

Điểm đầu có thể là phiếu mới chưa phân công. Điểm cuối là phiếu đủ điều kiện vào hàng đợi đúng cấp, người lập nhận biết kết quả và, nếu thuộc phạm vi, người duyệt được phép nhìn đúng phiếu. Không dừng ở nút gửi nếu tác động cần chấp nhận nằm sau đó.

### Bước 4 — Chọn dữ liệu/biến thể có ý nghĩa

Bao gồm hợp lệ, không hợp lệ, biên, thiếu và những trạng thái khác theo rủi ro. Không chỉ chọn một số tiền phổ biến rồi suy cả dấu ngưỡng đúng. Biến thể chưa có quy tắc cần được ghi cần làm rõ, không tự đặt kỳ vọng.

### Bước 5 — Viết hành động và kỳ vọng song song

Với từng bước, ghi người nào làm gì và điều gì phải quan sát được. Kỳ vọng gồm phản hồi, trạng thái, đối tượng, quyền và tác động không được xảy ra khi cần; không chỉ “thành công”.

### Bước 6 — Xác định bằng chứng và trách nhiệm hỗ trợ

Người dùng quan sát tác vụ/phản hồi; kiểm thử hoặc kỹ thuật hỗ trợ nguồn lịch sử/tác động phía xử lý. Cần mã phiếu và phiên bản để nối bằng chứng. Không bắt người dùng tự đọc mọi log mới có thể tham gia UAT; cũng không coi chỉ nhìn màn hình là đủ cho mọi tiêu chí.

### Bước 7 — Rà soát bao phủ, điểm mở và cách ghi kết quả

Kiểm tra từ yêu cầu đến ca và chiều ngược, điều kiện thực hiện, lỗi còn mở và người có quyền. Ca dự kiến được ghi chưa chạy; sau khi thực hiện mới có trạng thái theo bằng chứng. Nếu có sửa/đổi yêu cầu, quản lý phiên bản và ảnh hưởng trước khi dùng kết quả.

## 6. Cấu trúc một kịch bản có thể bàn giao

| Trường | Nội dung cần ghi | Điều dễ thiếu |
|---|---|---|
| Mã/tên/mục tiêu | Công việc và kết quả cần kiểm chứng | Chỉ ghi tên màn hình |
| Nguồn và phiên bản | Yêu cầu, tiêu chí, quy tắc liên quan | “Theo tài liệu mới nhất” không có phiên bản |
| Vai trò/người tham gia | Ai làm từng phần, quyền nào đã được xác nhận | Chỉ ghi “user” hoặc tự suy quyền từ chức danh |
| Tiền điều kiện | Dữ liệu, trạng thái, quyền, cấu hình, môi trường | Dùng phiếu đã có phân công khi ca yêu cầu chưa có |
| Dữ liệu/biến thể | Mã phiếu riêng, giá trị, chứng từ và nguồn xác nhận | Chọn dữ liệu tùy ý làm mất biên hoặc điều kiện |
| Điểm đầu/cuối | Phạm vi công việc được xem xét | Dừng khi bấm nút, chưa nhìn kết quả ở người nhận |
| Bước/kỳ vọng | Hành động và kết quả có thể quan sát cho từng bước | Mọi bước đều chỉ ghi “đúng” |
| Bằng chứng | Nguồn giao diện/lịch sử/đích, khóa và thời điểm | Không thể nối ảnh với phiếu hoặc phiên bản |
| Điểm mở/phụ thuộc | Điều chưa xác nhận, người xử lý, phần bị chặn | Giả định im lặng thay cho quy tắc |
| Cách ghi kết quả | Thực tế, trạng thái, phát hiện và kiểm chứng lại | Điền đạt khi mới soạn |

Không nhất thiết kịch bản phải lặp nguyên văn mọi tài liệu. Có thể dẫn một bộ dữ liệu hoặc ma trận quyền có phiên bản ổn định. Người thực hiện vẫn phải biết chính xác dùng gì, với quyền gì và phải thấy kết quả nào.

Nếu giao diện chưa chốt, viết hành động nghiệp vụ như “gửi phiếu để kiểm tra điều kiện” thay vì buộc một vị trí nút tạm. Khi bản thực thi đã sẵn sàng, có thể bổ sung chỉ dẫn đủ để thực hiện nhưng không làm mất mục tiêu công việc.

## 7. Kịch bản UAT-01: nhận biết và sửa số tiền không hợp lệ

**Mục tiêu:** người lập hiểu phiếu chưa được đi tiếp vì tiền không hợp lệ và có thể sửa đúng, không tạo cấp/phân công từ dữ liệu sai.

**Nguồn:** R1/R4, AC1/AC5, RQ-PH 1.0. **Điểm đầu:** phiếu mới chưa có cấp/phân công. **Điểm cuối:** người lập nhận biết vấn đề và sửa được giá trị; phần gửi đủ điều kiện tiếp theo có thể liên kết UAT-03.

**Tiền điều kiện:** môi trường thử có bản xây dựng/cấu hình ghi nhận; tài khoản người lập được phép thao tác phiếu thử theo quyền đã xác nhận; mỗi biến thể dùng mã riêng. Chứng từ trong các biến thể được chuẩn bị rõ đủ/thiếu.

| Bước | Người thực hiện/hành động | Kỳ vọng |
|---:|---|---|
| 1 | Người lập mở phiếu thử, nhập giá trị không hợp lệ theo biến thể | Giá trị đang được kiểm tra nhận diện đúng; không tự thay bằng số khác |
| 2 | Thực hiện hành động gửi/kiểm tra theo kênh đã chốt | Kết quả chỉ ra vấn đề về tiền; chưa đi tiếp sang chọn cấp/phân công |
| 3 | Người lập diễn giải điều cần sửa, tìm cách sửa giá trị | Có thông tin đủ phân biệt lỗi tiền với thiếu chứng từ; việc trợ giúp nếu có được ghi riêng |
| 4 | Nhóm hỗ trợ đối chiếu dữ liệu/lịch sử theo mã phiếu | Không có chọn/tạo cấp hoặc phân công phát sinh từ lần gửi không hợp lệ |
| 5 | Người lập sửa thành giá trị nguyên dương được chỉ định trong ca | Giá trị được giữ đúng; bước tiếp theo còn phụ thuộc chứng từ và được kiểm chứng ở nhánh tương ứng |

**Biến thể tối thiểu:** 0, -10, 1,5; có chứng từ đủ và thiếu để bảo đảm nhánh chứng từ không làm dữ liệu tiền sai đi tiếp. Không tự làm tròn 1,5 thành 2. Mỗi biến thể cần dữ liệu/phiếu riêng hoặc cách đặt lại đã xác nhận, tránh nhầm trạng thái do ca trước để lại.

**Bằng chứng:** mã phiếu, dữ liệu trước/sau, phản hồi, ghi nhận tác vụ người dùng và nguồn tác động/lịch sử phù hợp. Ảnh có thông báo chỉ chứng minh phần phản hồi, chưa đủ cho điều kiện không tạo tác động ở phía xử lý.

**Giới hạn:** chưa bao phủ mọi định dạng chuỗi, giá trị rỗng, giới hạn độ lớn hoặc kênh gửi trực tiếp; đưa chúng vào phạm vi cần bổ sung theo đầu vào thực tế. Không gọi ba giá trị đã thử là mọi giá trị không hợp lệ.

## 8. Kịch bản UAT-02: bổ sung chứng từ rồi gửi đúng cấp

### 8.1. Bối cảnh và dữ liệu

**Mục tiêu:** người lập nhận biết nhu cầu bổ sung, bổ sung đúng phiếu và gửi lại để phiếu đủ điều kiện đi vào đúng cấp.

**Nguồn:** R2/R3/R4, AC2/AC3/AC5. **Mã phiếu học tập:** PH-U02-A. **Số tiền:** 19.999.999 đồng. **Chứng từ ban đầu:** thiếu theo dữ liệu thử. **Cấp/phân công ban đầu:** chưa có.

Kịch bản cần chủ quy trình xác nhận danh mục/chất lượng chứng từ và cách xác định đủ. Bộ tài liệu dùng để bổ sung phải được chỉ định trong dữ liệu thử; không ghi chung “tải một tệp bất kỳ” rồi coi là đủ. Khi phần này chưa có, kịch bản là dự kiến/cần làm rõ trước thực hiện tương ứng.

### 8.2. Bước và kết quả mong đợi

| Bước | Vai trò/hành động | Kết quả mong đợi | Bằng chứng/đầu mối hỗ trợ |
|---:|---|---|---|
| 1 | Người lập kiểm tra phiếu đúng mã, tiền và chứng từ đang thiếu | Trạng thái đầu đúng, chưa có cấp/phân công | Dữ liệu tiền điều kiện, mã phiếu |
| 2 | Gửi phiếu | Nhận yêu cầu bổ sung; chưa chọn/tạo cấp hoặc phân công | Phản hồi; kiểm thử/kỹ thuật hỗ trợ đối chiếu tác động |
| 3 | Người lập đọc phản hồi và đến bước bổ sung | Nhận biết đúng việc cần làm, không hiểu nhầm đã duyệt hoặc đã phân công | Quan sát tác vụ, ghi có/không có trợ giúp |
| 4 | Bổ sung đúng chứng từ vào đúng phiếu | Dữ liệu/tài liệu gắn đúng; trạng thái đủ được xác nhận theo quy tắc thử | Mã phiếu, danh mục/tài liệu thử, kết quả kiểm tra |
| 5 | Gửi lại sau bổ sung | Tiền hợp lệ, chứng từ đủ; chọn trưởng bộ phận, ghi nhận phân công đầu theo mô hình | Cấp thực, phân công, mốc, phản hồi |
| 6 | Người lập kiểm tra kết quả gửi | Biết đã vào hàng đợi đúng cấp, chưa hiểu là quyết định đã duyệt | Phản hồi và diễn giải của người dùng |
| 7 | Người duyệt đại diện đã được xác nhận quyền tìm/mở phiếu, nếu thuộc phạm vi ca | Tiếp cận đúng phiếu thuộc trách nhiệm; không suy quyền từ chức danh | Ma trận quyền, dữ liệu tài khoản, kết quả thực |

Nếu bước 2 đã chọn cấp rồi xóa/ẩn khi trả bổ sung, AC2 chưa đạt. Nếu bước 5 đúng cấp nhưng bước 3 người lập không biết phải làm gì, phần hành trình sử dụng vẫn có vấn đề. Ghi các phát hiện riêng, không lấy kết quả cuối để bù phần sai trước đó.

Bước 7 chỉ được đánh giá khi quyền và phạm vi cá nhân có căn cứ. Nếu chưa có ma trận quyền, giữ phần này cần làm rõ/bị chặn hoặc tách sang kịch bản quyền có liên kết. Không tự điền người duyệt bất kỳ thuộc cấp là hợp lệ.

### 8.3. Biến thể tại ngưỡng

Dùng phiếu khác PH-U02-B, số tiền **20.000.000 đồng**, chứng từ ban đầu thiếu. Bước 2 vẫn bổ sung trước chọn cấp; sau khi đủ chứng từ ở bước 5 thì chọn **giám đốc**. Không dùng khả năng suy cấp từ tiền để chọn trước khi đủ điều kiện.

PH-U02-A/B là hai ca dữ liệu của một hành trình. Kỳ vọng khác ở cấp sau khi bổ sung, không khác quy tắc trình tự. Chưa chạy thì cả hai vẫn là ca dự kiến; tên phiếu không chứng minh đã có dữ liệu thực tế trên một môi trường.

### 8.4. Điểm kết thúc và phạm vi phép đo

Điểm cuối chính là phiếu đủ điều kiện đã vào hàng đợi đúng cấp, với người lập nhận biết kết quả. Nếu đo thời gian chờ duyệt, mốc bắt đầu là phân công ban đầu vào hàng đợi, không phải lúc tạo phiếu thiếu chứng từ ở bước 1. Thời gian người lập bổ sung là đoạn hành trình khác có thể đo riêng nếu cần.

Một kịch bản muốn đi đến quyết định duyệt phải có thêm quy tắc quyền/quyết định và kết quả tương ứng. Không tự mở rộng ca này thành một quyết định tài chính chỉ vì tên quy trình có chữ duyệt.

## 9. Kịch bản UAT-03: gửi phiếu đủ điều kiện tại các giá trị biên

**Mục tiêu:** người lập gửi phiếu hợp lệ và biết đúng cấp đang chịu trách nhiệm; người duyệt được phép tiếp cận nếu phần đó đã đủ cơ sở.

**Nguồn:** R3/R4, AC3/AC4/AC5. **Tiền điều kiện chung:** phiếu riêng, tiền nguyên dương, chứng từ đủ được xác nhận, chưa có phân công, tài khoản/môi trường đúng phạm vi. **Điểm cuối:** chọn đúng cấp, phân công ban đầu được ghi và phản hồi đúng nghĩa.

| Biến thể | Số tiền, đồng | Cấp kỳ vọng | Lý do chọn |
|---|---:|---|---|
| U03-01 | 1 | Trưởng bộ phận | Giá trị nguyên dương nhỏ trong tập thử |
| U03-02 | 19.999.999 | Trưởng bộ phận | Ngay dưới ngưỡng |
| U03-03 | 20.000.000 | Giám đốc | Đúng ngưỡng, kiểm tra dấu bao gồm |
| U03-04 | 20.000.001 | Giám đốc | Ngay trên ngưỡng |

Các bước chung: xác nhận tiền điều kiện; gửi; kiểm tra kết quả/cấp thực và phân công đầu; người lập diễn giải trạng thái; kiểm tra phần người nhận trong phạm vi quyền đã xác nhận. Nếu đo bắt đầu xem xét, cần một sự kiện nghiệp vụ đáng tin, không lấy tải nền danh sách làm con người đã bắt đầu xử lý.

### Tập dữ liệu lõi kết hợp ba kịch bản

Bảy giá trị 0, -10, 1,5, 1, 19.999.999, 20.000.000, 20.000.001 × hai trạng thái chứng từ đủ/thiếu tạo **14 ca đầu vào dự kiến**:

| Nhóm ca | Số ca | Kịch bản/liên kết | Kỳ vọng |
|---|---:|---|---|
| Ba giá trị không hợp lệ × hai chứng từ | 6 | UAT-01, AC1/AC5 | Dừng ở tiền, không tạo cấp/phân công |
| Bốn giá trị nguyên dương × thiếu chứng từ | 4 | Nhánh đầu UAT-02, AC2/AC5 | Trả bổ sung trước chọn cấp |
| Bốn giá trị nguyên dương × đủ chứng từ | 4 | UAT-03, AC3/AC4/AC5 | Hai trưởng bộ phận, hai giám đốc |

14 ca kiểm tra nhánh đầu vào, không thay toàn bộ hành trình UAT-02. Hai ca PH-U02-A/B có thêm bước bổ sung/gửi lại. Khi quản lý dữ liệu, liên kết đúng bước/ca dùng chung, không đếm chúng hai lần chỉ để tăng số ca.

Số lượng ca không tự là mức bao phủ. Một bảng 14 hàng đều có ảnh phản hồi nhưng thiếu quan sát tác động có thể chưa đủ cho AC1/AC2. Một ca đúng biên chưa thực hiện không được xem đã bao phủ vì có nhiều ca tiền khác đạt.

## 10. Kịch bản UAT-04/05: giải thích lịch sử và báo cáo đúng nghĩa

### 10.1. Chuẩn bị dữ liệu REPORT-UAT-01

Bộ này độc lập với 14 ca và PH-U02-A/B, được chuẩn bị có chủ đích để kiểm tra lịch sử/báo cáo. Không cộng dữ liệu của các bộ vào một mẫu số. Các lỗi trong dữ liệu mẫu không phải hành vi được cho phép trong luồng thật và không phải bằng chứng sản phẩm đang có lỗi.

Mọi thời điểm cùng ngày, cùng múi giờ; chốt **09:00**, tính phút lịch. R1–R6 có tiền nguyên dương, đủ chứng từ; X1 không hợp lệ về tiền, X2 có tiền hợp lệ nhưng thiếu chứng từ trong toàn cửa sổ. Mỗi dòng là mã phiếu duy nhất; không có thay đổi đầu vào ngoài sửa cấp R2 đã nêu.

| Mã | Số tiền, đồng | Phân công ban đầu | Thay đổi | Tình trạng lúc 09:00 |
|---|---:|---|---|---|
| R1 | 10.000.000 | Trưởng bộ phận, 08:00 | Không | Bắt đầu 08:08 |
| R2 | 20.000.000 | Trưởng bộ phận, 08:05 | Sửa sang giám đốc 08:10 | Bắt đầu 08:17 |
| R3 | 25.000.000 | Giám đốc, 08:10 | Không | Bắt đầu 08:30 |
| R4 | 9.000.000 | Trưởng bộ phận, 08:15 | Không | Bắt đầu 08:40 |
| R5 | 30.000.000 | Giám đốc, 08:20 | Không | Chưa bắt đầu |
| R6 | 3.000.000 | Trưởng bộ phận, 08:35 | Không | Đã bắt đầu nhưng thiếu mốc; trạng thái xác nhận từ nguồn riêng |
| X1 | 0, chứng từ đủ | Trưởng bộ phận, 08:25 | Không | Chưa bắt đầu |
| X2 | 7.000.000, chứng từ thiếu | Trưởng bộ phận, 08:30 | Không | Chưa bắt đầu |

### 10.2. UAT-04 — Truy lại một lần sửa cấp

**Vai trò:** người được phép xem lịch sử/kiểm soát theo chính sách xác nhận. **Mục tiêu:** giải thích R2 đã được phân công ban đầu ra sao, sửa gì và ảnh hưởng số đo thế nào. **Nguồn:** R5/R6, AC6/AC8.

| Bước | Hành động | Kỳ vọng |
|---:|---|---|
| 1 | Tìm đúng phiếu R2 bằng khóa được phép | Không nhầm với phiếu khác; thấy đúng dữ liệu tiền/điều kiện |
| 2 | Mở lịch sử phân công | Thấy lần đầu trưởng bộ phận lúc 08:05, sửa giám đốc lúc 08:10 và thông tin liên quan theo quy tắc đã chốt |
| 3 | Giải thích cấp tại đúng ngưỡng | Biết lần đầu sai; trạng thái hiện tại đúng không xóa lỗi |
| 4 | Nối lịch sử với báo cáo | R2 vẫn là một phiếu sai cấp ban đầu; chờ từ 08:05 đến 08:17, không từ lúc sửa |

Kỳ vọng chờ của R2 là **12 phút**, không phải bảy phút. Việc biết số tiền/cấp không tự xác định ai được quyền sửa; phần tác nhân/quyền phải có nguồn chính sách. Nếu lịch sử không đủ, ghi chưa đủ bằng chứng hoặc không đáp ứng tiêu chí theo quan sát, không tự khôi phục bằng suy đoán.

### 10.3. UAT-05 — Sử dụng báo cáo để nhận biết hàng đợi

**Vai trò:** người xem báo cáo được phép. **Mục tiêu:** hiểu chỉ số và tìm được nhóm chưa xử lý/thiếu dữ liệu. **Nguồn:** R6, AC7/AC8.

Các bước: chọn đúng cửa sổ và thời điểm chốt; kiểm tra nhóm đủ điều kiện; xem sai cấp ban đầu; xem chờ tính được và các nhóm riêng; truy về mã phiếu để giải thích; người dùng diễn giải phạm vi con số với dữ kiện.

Kỳ vọng:

- Nhóm đủ điều kiện R1–R6 có **sáu phiếu**; một phiếu sai cấp ban đầu R2, tỷ lệ **1/6 ≈ 16,67%**.
- Chờ R1 = **8**, R2 = **12**, R3 = **20**, R4 = **25 phút**; tổng **65**, trung bình của **bốn phiếu đủ điều kiện đã bắt đầu và đủ mốc** là **16,25 phút**.
- R5 chưa bắt đầu: **một phiếu, tuổi chờ 40 phút** tại 09:00.
- R6 đã bắt đầu nhưng thiếu mốc: **một trường hợp thiếu dữ liệu**, không gán không phút hoặc giả làm chưa bắt đầu.
- X1/X2 là **hai lỗi đầu vào** báo riêng, không tăng mẫu số thành tám.

Bằng chứng gồm nguồn dữ liệu, công thức/phiên bản, cửa sổ, đầu ra báo cáo và quan sát người dùng diễn giải/tìm phiếu. Một ảnh chỉ có số 16,25 chưa chứng minh người dùng hiểu nó hoặc nhìn thấy pending/thiếu dữ liệu.

Chưa có mục tiêu giảm chờ, số liệu trước hoặc dữ liệu công sức/chi phí; không dùng bộ này để kết luận đã cải thiện quy trình hoặc tiết kiệm tiền. Thời gian chờ cũng không tự là thời gian lao động được giảm.

## 11. Ghi bằng chứng và kết quả của kịch bản

Một kịch bản UAT chỉ trở thành bằng chứng khi thực hiện trên bản, dữ liệu và điều kiện đã được nhận diện. Mẫu kết quả có thể gồm:

| Trường | Nội dung cần lưu |
|---|---|
| Mã kịch bản/ca | Liên kết UAT, yêu cầu, AC và biến thể dữ liệu |
| Phiên bản/bối cảnh | Bản xây dựng, cấu hình/quy tắc, môi trường, quyền và thời điểm |
| Người thực hiện/quan sát | Vai trò, người dùng đại diện, người hỗ trợ và quyền được xác nhận |
| Tiền điều kiện thực tế | Dữ liệu, trạng thái, chứng từ, phân công, nguồn kiểm tra |
| Hành động và kết quả thực tế | Điều người dùng làm, phản hồi, trạng thái, cấp, lịch sử và tác động |
| Bằng chứng | Ảnh/ghi chép, log/lịch sử, truy vấn, mã phiếu, thời điểm và nơi lưu |
| So với kỳ vọng | Đạt, chưa đạt, chưa đủ bằng chứng, bị chặn hoặc không thực hiện |
| Phát hiện/ảnh hưởng | Sai lệch, mục tiêu bị ảnh hưởng, rủi ro liên quan và giả thuyết tách riêng |
| Kiểm chứng lại/đóng | Phiên bản sửa, ca chạy lại, bằng chứng và người xác nhận |

Đừng ghi “UAT đạt” trong trường kết quả ngay khi tạo kịch bản. Đó là trạng thái sau thực hiện và đối chiếu tiêu chí.

### 11.1. Bằng chứng người dùng và bằng chứng phía xử lý

Người dùng có thể cung cấp quan sát về hiểu thông báo, tìm bước bổ sung, hoàn tất tác vụ và diễn giải kết quả. Một số tiêu chí cần bằng chứng phía xử lý: chưa tạo cấp/phân công, lịch sử sửa, mốc bắt đầu và mã nguồn. Hai loại bằng chứng bổ sung nhau.

Nếu người dùng không nhìn thấy một cấp tạm, điều đó không đủ chứng minh cấp chưa được tạo. Nếu log không có bản ghi, cần biết nguồn đó bao phủ nơi nào, thời gian nào và có bị mất dữ liệu không. Kết luận chỉ được phép trong phạm vi độ tin cậy của nguồn.

### 11.2. Bốn trạng thái kết quả

- **Đạt trong phạm vi ca:** quan sát đáp ứng tiêu chí với phiên bản/điều kiện đã ghi.
- **Chưa đạt:** có quan sát mâu thuẫn tiêu chí, như chọn trưởng bộ phận tại đúng ngưỡng hoặc tạo phân công trước chứng từ.
- **Chưa đủ bằng chứng:** thiếu nguồn/mốc/phạm vi để xác nhận, như phản hồi bổ sung đúng nhưng lịch sử tác động bị mất.
- **Bị chặn/chưa chạy:** không thể thực hiện do thiếu dữ liệu, quyền, môi trường hoặc người tham gia; ghi đầu vào cần có.

“Không phát hiện lỗi” trong một lượt quan sát khác với “đã chứng minh không có lỗi”. Kịch bản chỉ bao phủ điều kiện đã chọn. “Không thực hiện” không phải đạt và không phải tự động thất bại về nghiệp vụ; nó là thông tin ảnh hưởng quyết định.

### 11.3. Không bù tiêu chí bắt buộc bằng tỷ lệ ca đạt

Nếu 13 trong 14 ca quy tắc đạt nhưng đúng ngưỡng bị chọn sai cấp, không dùng 92,86% để chấp nhận R3. Một lỗi trình tự trước chọn cấp cũng không được bù bằng các phản hồi cuối đúng. Báo cáo cần nêu từng tiêu chí, số ca, trạng thái và phạm vi.

Ngược lại, 14 ca đầu vào đạt cũng chưa chứng minh R5/R6, quyền, kênh/nhóm người dùng hoặc xử lý ngoại lệ. Không gắn một tỷ lệ tổng với “UAT toàn bộ” nếu mẫu số không bao phủ các mục tiêu đã nêu.

## 12. Quản lý điểm mở và phụ thuộc trước khi chạy

Kịch bản có thể được soạn trước khi mọi điểm mở đóng, nhưng cần ghi phần nào được phép tiếp tục và phần nào bị chặn.

| Điểm mở/đầu vào | Ảnh hưởng | Vai trò cần tham gia | Trạng thái khi chưa rõ |
|---|---|---|---|
| Danh mục/nguồn xác định đủ chứng từ | Không xác định được điều kiện AC2 trong ca thực | Chủ quy trình, chủ dữ liệu chứng từ, kiểm thử | Cần làm rõ; phần ca phụ thuộc bị chặn |
| Ma trận quyền và người có hiệu lực | Không đủ cơ sở thử người ngoài/trong phạm vi | Chủ quy trình, quản lý quyền/danh mục, kỹ thuật | Cần xác nhận; không suy quyền từ chức danh |
| Sự kiện bắt đầu xem xét | Không tính chờ đúng nghĩa | Người duyệt, chủ quy trình, dữ liệu/kỹ thuật | Chưa đủ bằng chứng đo; có thể chuẩn bị khung báo cáo |
| Phiếu đang xử lý qua chuyển đổi | Chưa biết trạng thái/trách nhiệm sau thay đổi | Chủ dữ liệu, vận hành, chủ quy trình | Chờ xác định phạm vi/danh mục |
| Kênh/thiết bị/nhóm người dùng | Không biết tác vụ có hoàn thành trong nhóm cần dùng | Chủ sản phẩm, đại diện người dùng, tiếp cận/kiểm thử | Chưa đủ đại diện; không gắn đạt toàn nhóm |
| Cách quan sát tác động ẩn | Chỉ ảnh cuối không chứng minh trình tự | Kỹ thuật/kiểm thử/dữ liệu | Ca chưa đủ phương pháp, không tự đánh dấu đạt |

Không phải điểm mở nào cũng chặn toàn bộ UAT. Có thể thực hiện UAT-03 với các quyền/dữ liệu đã xác nhận trong phạm vi, đồng thời giữ UAT-02 phần chứng từ ở trạng thái chờ danh mục. Phải ghi rõ kết quả từng phần, không gọi cả chương trình đã hoàn tất.

### 12.1. Câu hỏi làm rõ trước khi chạy

- Phiếu nào là dữ liệu sạch/đủ điều kiện và ai xác nhận?
- Tài khoản nào được dùng, quyền nào được phép, ngoài phạm vi thử bằng dữ liệu gì?
- Khi ca kết thúc, trạng thái và lịch sử nào phải được khôi phục để ca tiếp theo độc lập?
- Nếu thao tác gửi bất đồng bộ hoặc phản hồi chậm, quan sát hoàn tất và thời điểm chốt là gì?
- Người dùng cần tự hoàn thành hay được trợ giúp; cách ghi hai trường hợp khác nhau?
- Nếu phát hiện lỗi, ai có quyền dừng, tiếp tục hoặc quyết định chạy lại?

Câu hỏi không phải danh sách để trì hoãn vô hạn. Mỗi câu cần đầu ra, vai trò và ảnh hưởng. Nếu chưa có câu trả lời ở thời điểm chạy, ghi phạm vi bị chặn/chưa đủ bằng chứng và chuyển đúng người.

## 13. Cách xử lý phát hiện trong UAT

Một phát hiện nên tách rõ:

1. Kịch bản/ca, phiên bản và điều kiện thực tế.
2. Tiêu chí hoặc mục tiêu bị ảnh hưởng.
3. Quan sát thực tế, bằng chứng và thời điểm.
4. Kết luận trạng thái trong phạm vi.
5. Ảnh hưởng/rủi ro; nguyên nhân chỉ là giả thuyết nếu chưa chứng minh.
6. Người xử lý, kiểm chứng lại, người có quyền quyết định và điều kiện đóng.

### Ví dụ F-UAT-02

> **Ca:** PH-U02-A, tiền 19.999.999 đồng, chứng từ thiếu, bản BUILD-X. **Tiêu chí:** AC2 yêu cầu bổ sung trước chọn cấp. **Quan sát:** phản hồi cuối yêu cầu bổ sung; lịch sử cho thấy đã tạo cấp trưởng bộ phận và bản ghi phân công trước đó. **Kết luận:** chưa đạt AC2 trong phạm vi ca, dù trạng thái cuối đúng. **Ảnh hưởng:** có thể làm phiếu chưa đủ điều kiện đi vào hàng đợi/cấp; cần sửa và kiểm chứng trình tự/tác động. **Chưa khẳng định:** nguyên nhân kỹ thuật cụ thể. **Đầu ra cần có:** bản sửa, kết quả ca lại/hồi quy và người xác nhận đóng.

### Ví dụ F-UAT-03

> **Ca:** PH-U03-C, 20.000.000 đồng, chứng từ đủ, BUILD-X. **Tiêu chí:** AC4 chọn giám đốc. **Quan sát:** cấp thực được chọn là trưởng bộ phận. **Kết luận:** chưa đạt AC4; sai ở đúng biên. **Ảnh hưởng:** vi phạm quy tắc cấp và có thể ảnh hưởng quyền/đường xử lý. **Đầu ra:** sửa nơi thực thi quy tắc, kiểm tra dưới/đúng/trên biên và phiên bản liên quan; không sửa AC4 để hợp hành vi.

### Ví dụ F-UAT-12 — chưa đủ bằng chứng

> **Ca:** tiền hợp lệ, chứng từ thiếu; phản hồi yêu cầu bổ sung đúng. **Quan sát:** công cụ lịch sử/tác động lỗi trong khoảng thực hiện. **Kết luận:** chưa đủ bằng chứng để xác nhận điều kiện “chưa tạo cấp/phân công”; không tự gắn đạt hoặc chắc chắn đã tạo. **Đầu ra:** khôi phục nguồn/ca lại trong phương pháp quan sát phù hợp, giữ lý do thiếu bằng chứng cũ.

Không sử dụng trạng thái “đã sửa” thay cho “đã kiểm chứng đạt”. Sau khi sửa, nhận đúng phiên bản, xem ảnh hưởng, chạy lại phần liên quan và giữ kết quả cũ/lịch sử.

## 14. Bàn giao kịch bản cho người thực hiện

Gói bàn giao nên cho người thực hiện biết:

- Kịch bản phục vụ mục tiêu nào, mã nào và tại sao được chọn.
- Phiên bản, môi trường, dữ liệu và quyền cần có.
- Bước hành động/kỳ vọng, tiêu chí đánh giá và phần không thuộc phạm vi.
- Cách lấy bằng chứng, mã phiếu/sự kiện, thời điểm và nơi lưu.
- Kênh hỏi khi bị chặn, gặp kết quả chưa rõ hoặc phát hiện sai lệch.
- Cách khôi phục dữ liệu/độc lập ca mà không tạo tác động thật.
- Người xử lý, kiểm chứng và quyết định trong từng trạng thái.

Không gửi một biểu mẫu trống rồi yêu cầu người dùng “test mọi thứ”. Cũng không khóa cách làm bằng hướng dẫn kỹ thuật không cần thiết nếu mục tiêu là thao tác nghiệp vụ. Có thể tách hướng dẫn người dùng và hướng dẫn thu bằng chứng cho vai trò hỗ trợ.

### Phiên bàn giao mẫu

BA đề nghị người thực hiện diễn giải lại:

1. Với 20.000.000 đồng thiếu chứng từ, cấp nào được chọn trước?
2. Sau khi bổ sung đủ, cấp nào được chọn?
3. Nếu phản hồi yêu cầu bổ sung nhưng không có cách xem lịch sử, phần nào chưa thể kết luận?
4. Nếu sửa cấp sau khi phân công, mốc chờ tính từ đâu?
5. Một thông báo “đã gửi” có phải đã duyệt không?

Câu trả lời cần nhất quán với AC và phạm vi. Nếu người nhận hiểu khác, cập nhật kịch bản/tiêu chí hoặc ghi điểm cần làm rõ trước khi thực hiện; không đợi đến báo cáo cuối mới phát hiện mọi người dùng nghĩa khác nhau.

## 15. Bài tập thực hành

Phần này chỉ nêu đề bài; phần tự đối chiếu nằm ở mục 16. Không tự thêm kết quả chạy hoặc xác nhận chưa được cung cấp.

### A. Chuyển AC thành một hành trình

Từ AC2: tiền hợp lệ nhưng chứng từ thiếu phải bổ sung trước chọn cấp, viết kịch bản UAT có:

1. Mục tiêu người dùng, vai trò, điểm đầu/cuối.
2. Tiền điều kiện và dữ liệu cho phiếu 19.999.999 đồng thiếu chứng từ.
3. Ít nhất sáu bước với hành động/kỳ vọng, gồm phản hồi, bổ sung, gửi lại và kết quả cấp.
4. Bằng chứng phía người dùng và phía xử lý cần thu.
5. Hai điểm mở trước khi áp dụng vào một hệ thống thật.
6. Liên kết yêu cầu/AC và cách ghi trạng thái chưa chạy.

Không chọn cấp trước vì số tiền đã gần ngưỡng. Không coi “đã trả bổ sung” ở cuối là đủ nếu tiêu chí yêu cầu thứ tự không tạo cấp/phân công trước đó.

### B. Tập 14 ca và biến thể hành trình

Dùng bảy giá trị 0; -10; 1,5; 1; 19.999.999; 20.000.000; 20.000.001 × chứng từ đủ/thiếu.

1. Tính số ca từng nhóm và liên kết UAT-01/02/03.
2. Nêu ca nào dừng ở tiền, ca nào trả bổ sung và ca nào chọn cấp.
3. Giải thích vì sao 14 ca không thay ba hành trình UAT hoặc các mục tiêu lịch sử/báo cáo.
4. Chọn hai biến thể để viết lại cùng một hành trình, không tạo kịch bản trùng lặp không cần thiết.
5. Nêu cách ghi khi tập ca mới thiết kế/chưa thực hiện.

### C. Kịch bản báo cáo và diễn giải dữ liệu

Dùng REPORT-UAT-01.

1. Viết các bước UAT-05 để người xem báo cáo tìm R2, phiếu chưa bắt đầu R5 và trường hợp thiếu mốc R6, không chỉ nhìn số trung bình.
2. Tính tỷ lệ sai cấp ban đầu, chờ trung bình của nhóm có đủ mốc và tuổi chờ nhóm chưa bắt đầu.
3. Nêu vì sao không dùng thời điểm sửa hoặc gán 0 cho thiếu mốc.
4. Xác định bằng chứng người dùng và nguồn dữ liệu cần để kết luận UAT-05 đạt trong phạm vi.
5. Có thể nói đã giảm chờ/tiết kiệm tiền không? Cần dữ liệu nào?

### D. Đọc kết quả UAT giả lập

Giả định 14 ca đầu vào đã chạy trên BUILD-Y:

- 11 ca có đầy đủ bằng chứng đạt kỳ vọng từng ca.
- Một ca tiền hợp lệ thiếu chứng từ đã tạo phân công trước khi trả bổ sung.
- Ca đúng 20.000.000 đồng, đủ chứng từ, chọn trưởng bộ phận.
- Một ca phản hồi đúng nhưng công cụ lịch sử không có dữ liệu; chưa đủ bằng chứng về tác động.
- Chưa chạy UAT-04/05, quyền, ngoại lệ và nhóm người dùng khác.

Hãy phân loại trạng thái từng nhóm, viết phát hiện cho hai ca chưa đạt và một ca chưa đủ bằng chứng, rồi kết luận phạm vi. Có thể dùng tỷ lệ 11/14 để mở toàn tổ chức không? Ai cần quyết định phần còn lại? Không tự bịa người đã xác nhận.

### E. Điều kiện bàn giao và điểm mở

Chọn ba điểm: danh mục chứng từ, ma trận quyền, sự kiện bắt đầu xem xét, dữ liệu chuyển đổi, nhóm thiết bị/người dùng hoặc cách quan sát tác động ẩn.

Với mỗi điểm, ghi tình huống làm lộ thiếu, ảnh hưởng kịch bản/AC, vai trò cần trả lời, đầu ra và trạng thái khi chưa có. Nêu phần UAT nào có thể chuẩn bị độc lập và phần nào bị chặn. Không ghi “đã sẵn sàng” chỉ vì kế hoạch đã gửi.

### F. Ca độc lập về hoàn tiền và giao hàng

Dùng riêng các dữ kiện:

- Hoàn tiền: đơn hàng 900.000 đồng, hai ý định 300.000/200.000 đồng, yêu cầu thứ hai gửi trùng, hai ý định hoàn tất đúng một lần theo giả định.
- Giao hàng: sự kiện API đến sai thứ tự, gửi trùng hoặc thất lạc theo mã vận đơn và mã sự kiện.

Hãy nêu rủi ro UAT, mục tiêu, khóa/đối tượng cần theo dấu và tiêu chí kết quả/đầy đủ. Không đưa các ca này vào mẫu số UAT phiếu và không suy rằng một ca đạt cho một hệ thống chứng minh hệ thống kia đạt.

## 16. Gợi ý tự đối chiếu

### A. Hành trình thiếu chứng từ

Mục tiêu là người lập hiểu yêu cầu bổ sung, thao tác trên đúng phiếu và sau khi đủ chứng từ, phiếu vào đúng cấp. Điểm đầu: phiếu tiền 19.999.999 đồng, chứng từ thiếu, chưa phân công. Điểm cuối: bổ sung được xác nhận, phiếu gửi lại, chọn trưởng bộ phận và người lập biết kết quả; quyết định duyệt chưa thuộc phạm vi nếu chưa có tiêu chí/quyền.

Bước mẫu: mở/kiểm tra phiếu; gửi; nhận yêu cầu bổ sung; đọc/diễn giải; bổ sung tài liệu theo nguồn xác nhận; gửi lại; kiểm tra cấp/thông báo; hỗ trợ đối chiếu lịch sử/tác động. Bằng chứng giao diện và quan sát người dùng phải đi cùng nguồn phía xử lý để chứng minh chưa tạo cấp/phân công trước.

Liên kết R2/R3/R4, AC2/AC3/AC5 và UAT-02; biến thể tại ngưỡng còn liên kết AC4. Điểm mở gồm danh mục đủ chứng từ, quyền/ma trận người nhận và cách quan sát tác động. Trạng thái dự kiến/chưa chạy nếu chỉ soạn; bị chặn nếu thiếu dữ liệu/nguồn bắt buộc để thực hiện hoặc kết luận.

### B. Tập ca 14

Sáu ca tiền không hợp lệ (0, -10, 1,5 × đủ/thiếu) dừng ở tiền. Bốn ca tiền hợp lệ nhưng thiếu chứng từ trả bổ sung trước chọn cấp. Bốn ca tiền hợp lệ đủ chứng từ chọn hai trưởng bộ phận (1, 19.999.999) và hai giám đốc (20.000.000, 20.000.001). Tổng **14 ca**.

14 ca chỉ kiểm tra nhánh đầu vào và cấp, chưa thay hành trình bổ sung/gửi lại hoặc mục tiêu lịch sử, báo cáo, quyền, ngoại lệ, chuyển đổi, nhóm người dùng và chất lượng. Tập thiết kế chưa chạy ghi chưa thực hiện; không điền đạt. Có thể dùng cùng hành trình với các biến thể dữ liệu nếu tiền điều kiện/trạng thái được đặt lại rõ và không đếm trùng tác động.

### C. Báo cáo REPORT-UAT-01

Nhóm đủ điều kiện R1–R6 có sáu phiếu; R2 sai cấp ban đầu, tỷ lệ **1/6 ≈ 16,67%**. Chờ R1 = 8, R2 = 12 từ phân công đầu 08:05 đến bắt đầu 08:17, R3 = 20, R4 = 25; trung bình nhóm bốn phiếu có đủ mốc = **16,25 phút**. R5/R6 chưa bắt đầu/thiếu mốc: R5 tuổi **40 phút**, R6 một trường hợp thiếu dữ liệu. X1/X2 báo lỗi đầu vào riêng.

Bước UAT-05: chọn cửa sổ/mốc; tìm R2 và lịch sử; truy nhóm đủ mốc; xem pending R5; xem thiếu mốc R6; xác định mẫu số/định nghĩa; người dùng diễn giải vì sao 16,25 không là chờ chung. Bằng chứng gồm đầu ra báo cáo, dữ liệu nguồn/lịch sử, mã phiếu, công thức/phiên bản và quan sát tác vụ.

Không tính R2 từ 08:10 vì sửa cấp không xóa chờ ban đầu; không cho R5/R6 bằng 0 vì làm sai nghĩa; không dùng số liệu để nói giảm chờ hoặc tiết kiệm tiền khi chưa có hiện trạng/điều kiện so sánh và dữ liệu công sức/chi phí.

### D. Kết quả BUILD-Y

Có **11 ca đạt**, **hai ca chưa đạt** và **một ca chưa đủ bằng chứng** trong 14 ca. Hai ca chưa đạt là thiếu chứng từ nhưng đã phân công trước, và đúng 20.000.000 đồng chọn trưởng bộ phận. Ca phản hồi đúng nhưng lịch sử mất là chưa đủ bằng chứng về AC2/tác động, không tự đạt vì không thấy lỗi.

11/14 không chấp nhận bù hai vi phạm bắt buộc và không bao phủ UAT-04/05, quyền, ngoại lệ, nhóm khác. Kết luận chỉ giới hạn phần ca đã chạy; cần sửa/kiểm chứng lại, chạy kịch bản còn thiếu và trình người có thẩm quyền quyết định phạm vi sử dụng. Không tự ghi mở toàn tổ chức hoặc điền tên người xác nhận.

### E. Điểm mở

Mỗi điểm cần tình huống, ảnh hưởng, vai trò và đầu ra:

- Danh mục chứng từ: phiếu hợp lệ thiếu/đủ không thể kết luận AC2 nếu nguồn xác định thiếu.
- Ma trận quyền: không biết người trong/ngoài phạm vi, không được suy quyền từ cấp chức danh.
- Sự kiện bắt đầu: không tính chờ đúng nghĩa nếu nguồn mốc chưa đáng tin.
- Dữ liệu chuyển đổi: không biết phiếu cũ/trách nhiệm đi qua mốc nào, cần danh mục và kế hoạch.
- Nhóm thiết bị/người dùng: đại diện và tác vụ có thể khác, cần chủ sản phẩm/người dùng/tiếp cận xác nhận.
- Quan sát tác động ẩn: ảnh cuối không chứng minh trình tự, cần kỹ thuật/kiểm thử cung cấp nguồn.

UAT-03 có thể chuẩn bị với tiền/đủ chứng từ/quy tắc biên đã xác nhận; UAT-02 phần danh mục chứng từ hoặc UAT-04/05 phần nguồn mốc có thể bị chặn. Ghi chờ làm rõ/chưa phân công nếu chưa có đầu mối/thời hạn; không ghi sẵn sàng toàn bộ.

### F. Hai ca độc lập

Hoàn tiền: rủi ro bản gửi trùng tạo tác động hai lần; hai ý định phải theo dõi riêng bằng mã ý định/giao dịch cuối, kết quả đúng 500.000 đồng/còn 400.000 đồng theo giả định, không tính lần truyền thành khoản hoàn mới. Tiêu chí đầy đủ nối mọi ý định trong tập đến kết quả cuối; tiêu chí kết quả bảo vệ không lặp. Không đưa vào UAT phiếu.

Giao hàng: rủi ro sai/thiếu trạng thái do sự kiện đến khác thứ tự, trùng hoặc chưa nhận. Khóa cặp mã vận đơn/mã sự kiện trong namespace đã chốt; nguồn kỳ vọng độc lập; tiêu chí phân biệt nhận/áp dụng/đầy đủ và giữ lịch sử. Không dùng tổng số dòng hoặc mã eventId riêng lẻ; không suy một hệ thống đạt từ ca của hệ thống khác.

## 17. Mẫu kịch bản UAT có thể tái sử dụng

| Trường | Nội dung |
|---|---|
| Mã/tên/mục tiêu | Công việc người dùng và kết quả cần chấp nhận |
| Liên kết | Yêu cầu, AC, rủi ro, quy trình/quy tắc, phiên bản |
| Vai trò/quyền | Người thực hiện, người hỗ trợ, quyền đã xác nhận và giới hạn |
| Điểm đầu/cuối | Trạng thái/bàn giao tạo thành hành trình |
| Tiền điều kiện | Môi trường, bản, cấu hình, dữ liệu, chứng từ, phân công và nguồn xác nhận |
| Dữ liệu/biến thể | Mã riêng, giá trị, biên, đủ/thiếu, lỗi và thiết lập lại |
| Bước/hành động | Ai làm gì, các nhánh và điểm quan sát |
| Kỳ vọng | Phản hồi, trạng thái, dữ liệu, cấp/quyền, tác động phải/không được xảy ra |
| Bằng chứng | Nguồn giao diện, lịch sử, log, truy vấn, mã, thời gian và nơi lưu |
| Điểm mở/phụ thuộc | Điều chưa xác nhận, người làm rõ, phần bị chặn |
| Kết quả thực tế | Chỉ điền sau chạy; trạng thái đạt/chưa đạt/chưa đủ/bị chặn |
| Phát hiện/kiểm chứng lại | Mã vấn đề, ảnh hưởng, bản sửa, ca chạy lại và người xác nhận |
| Giới hạn/kết luận | Phạm vi đã chứng minh, ca chưa làm, rủi ro còn lại và điều không suy ra |

Trước khi gọi một kịch bản là hoàn tất, người đọc cần biết mục tiêu công việc nào được kiểm chứng, bằng chứng nào đủ cho từng tiêu chí và phần nào vẫn chưa có cơ sở. Một hành trình UAT tốt nối yêu cầu với công việc thật, giúp người dùng thực hiện đúng, kiểm thử thu đúng bằng chứng và người có thẩm quyền quyết định với phạm vi rõ ràng.
