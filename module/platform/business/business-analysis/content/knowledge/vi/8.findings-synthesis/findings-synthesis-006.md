# Xây dựng persona dựa trên bằng chứng khảo sát

Một persona hữu ích giúp nhóm hiểu một kiểu mục tiêu, hành vi và bối cảnh sử dụng có ảnh hưởng đến giải pháp. Nó không phải hồ sơ tưởng tượng với ảnh chân dung, tuổi, sở thích và một câu nói hấp dẫn được thêm vào cho đủ mẫu. Nếu các đặc điểm không có nguồn, persona có thể làm giả định trông giống hiểu biết về người dùng và dẫn nhóm đến lựa chọn sai.

Bài học thuộc chương **Tổng hợp phát hiện** của module **BUSINESS_ANALYSIS**. Persona giúp nối phát hiện khảo sát với các tình huống cần xem trong BPMN, quy tắc DMN, Fit–Gap, đặc tả và nghiệm thu. Nó cũng hỗ trợ chọn người dùng thử, làm rõ nhu cầu dữ liệu và đánh giá giá trị sau thay đổi. Quy tắc nghiệp vụ và quyền quyết định vẫn phải được xác nhận riêng; persona không thay thế chúng.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Phân biệt persona với vai trò, cá nhân tham gia khảo sát và phân khúc khách hàng.
- Nhóm bằng chứng theo mục tiêu, hành vi, công việc và điều kiện sử dụng.
- Viết đặc điểm persona có nguồn, giới hạn và mức chắc chắn rõ.
- Giữ những trường hợp khác biệt thay vì ép mọi người vào một hình mẫu.
- Sử dụng persona để đặt câu hỏi và kiểm chứng phương án, không dùng nó như quyền phê duyệt hoặc số liệu thị trường.

## 2. Persona biểu diễn điều gì?

Trong bài, persona là bản mô tả tổng hợp về một kiểu người dùng trong bối cảnh cụ thể, dựa trên những mẫu hành vi và nhu cầu đã tìm hiểu. Tên hoặc mã persona giúp trao đổi dễ hơn; nội dung quan trọng là mục tiêu, tác vụ, điều kiện, khó khăn và nguồn hỗ trợ các nhận định.

GOV.UK Service Manual gợi ý dùng hồ sơ hoặc persona để chia sẻ hiểu biết về những nhóm có hành vi và nhu cầu tương tự; nhu cầu cần xuất phát từ nghiên cứu và được tiếp tục kiểm tra khi giải pháp phát triển. [Nguồn: GOV.UK – Learning about users and their needs](https://www.gov.uk/service-manual/user-research/start-by-learning-user-needs).

### 2.1. Phân biệt những đối tượng dễ bị gộp

| Đối tượng | Mô tả | Khác với persona ở đâu? |
|---|---|---|
| Người tham gia khảo sát | Một cá nhân với trải nghiệm và phát biểu cụ thể. | Một người cung cấp bằng chứng, chưa tự đại diện cho một nhóm. |
| Vai trò nghiệp vụ | Trách nhiệm trong quy trình, như người lập phiếu hoặc người duyệt. | Cùng vai trò có thể có bối cảnh, hành vi và nhu cầu khác nhau. |
| Persona | Kiểu mục tiêu, hành vi và nhu cầu được tổng hợp trong phạm vi sử dụng. | Phải có căn cứ và giới hạn; không phải chức danh hoặc người thật được đổi tên. |
| Phân khúc khách hàng | Cách chia thị trường hoặc khách hàng phục vụ quyết định kinh doanh. | Có thể dựa vào cách mua, giá trị giao dịch hoặc nhu cầu; không tự trùng với kiểu sử dụng. |
| Danh sách bên liên quan | Những bên cung cấp thông tin, dùng, vận hành, chịu tác động hoặc quyết định. | Cần cả những bên không thuộc persona người dùng hiện đang xây. |

Một người có thể biểu hiện những kiểu hành vi khác nhau tùy nhiệm vụ. Nhân viên chỉ gửi phiếu cá nhân đôi lúc nhưng được giao tổng hợp hồ sơ cho cả nhóm trong một đợt có thể thay đổi nhu cầu truy vết. Vì vậy, nên mô tả điều kiện áp dụng của persona thay vì gắn con người vào một nhãn cố định.

### 2.2. Không đồng nhất nhân khẩu học với nhu cầu

Tuổi, giới tính, địa điểm hoặc nghề nghiệp chỉ nên được đưa vào khi có bằng chứng và liên quan đến quyết định đang phân tích. Không suy “lớn tuổi nên ngại công nghệ” hoặc “trẻ nên thích ứng dụng”. Nhu cầu hỗ trợ, khả năng tiếp cận thiết bị, thời gian, quyền thao tác và môi trường làm việc cần được khảo sát trực tiếp.

Không có thông tin về một nhóm trong mẫu không chứng minh nhóm đó không tồn tại. Khi còn thiếu người có điều kiện sử dụng khác, ghi khoảng trống và lập kế hoạch tìm hiểu. Hướng dẫn GOV.UK cũng nhấn mạnh cần nghiên cứu các kiểu người sử dụng, bao gồm người cần hỗ trợ hoặc dùng công nghệ hỗ trợ. [Nguồn: GOV.UK – User research for government services](https://www.gov.uk/service-manual/user-research/how-user-research-improves-service-design).

## 3. Chuẩn bị bằng chứng trước khi tạo chân dung

Mỗi nhận định nên truy lại được dữ liệu đã thu. Có thể dùng phỏng vấn, quan sát, phản hồi hỗ trợ, khảo sát hoặc dữ liệu sử dụng theo phạm vi được phép. Mỗi nguồn có giới hạn riêng.

| Nguồn | Có thể cho biết | Điều chưa tự chứng minh |
|---|---|---|
| Phỏng vấn | Mục tiêu, cách hiểu, trải nghiệm được kể và lý do người tham gia nêu. | Mọi hành vi thực tế, tần suất toàn hệ thống hoặc nguyên nhân khách quan. |
| Quan sát nhiệm vụ | Người tham gia làm gì trong một tình huống và mắc ở đâu. | Họ luôn làm như vậy hoặc mọi người đều gặp cùng vấn đề. |
| Khảo sát | Phản hồi có cấu trúc của người trả lời trong phạm vi thiết kế. | Tỷ trọng nhóm trong tổng thể nếu chưa có căn cứ suy rộng. |
| Nhật ký | Hành động hoặc sự kiện được ghi, tần suất theo định nghĩa dữ liệu. | Động cơ, cảm xúc hoặc công việc ngoài hệ thống. |
| Hỗ trợ/vận hành | Những ca cần trợ giúp, cách xử lý và điểm bàn giao. | Trải nghiệm của người không liên hệ hỗ trợ. |

### 3.1. Tách quan sát khỏi diễn giải

Có thể tổ chức ghi nhận thành ba lớp:

```text
Bằng chứng: Người tham gia mở lại ba email để tìm phần được yêu cầu bổ sung.
Diễn giải: Thông tin cần cho tác vụ đang phân tán qua nhiều lần trao đổi.
Nhu cầu dự thảo: Xác định được phần cần bổ sung và phiên bản hồ sơ liên quan.
```

Diễn giải cần được kiểm tra với ngữ cảnh và các nguồn. Không tự thêm “người dùng thiếu cẩn thận” hoặc “họ cần một ứng dụng mới” từ hành vi tìm email. Một quan sát có thể có nhiều cách giải thích.

### 3.2. Bảng bằng chứng tối thiểu

| Trường | Mục đích |
|---|---|
| Mã bằng chứng | Liên kết từ persona đến nguồn mà không đưa toàn bộ thông tin cá nhân vào thẻ. |
| Vai trò và bối cảnh | Biết tác vụ, kênh, loại giao dịch và điều kiện liên quan. |
| Phương pháp và thời điểm | Phỏng vấn, quan sát hay nhật ký; diễn ra khi nào? |
| Nội dung | Điều thực sự được kể hoặc quan sát. |
| Giới hạn | Mẫu, nguồn, phần chưa kiểm tra hoặc cách thu có thể ảnh hưởng. |
| Diễn giải dự thảo | Điều nhóm cho rằng bằng chứng gợi ra, tách với nguyên văn. |
| Câu hỏi tiếp | Điều cần kiểm tra trước khi dùng cho quyết định. |

Giữ nguồn chi tiết trong nơi quản lý phù hợp. Thẻ persona có thể dùng mã tham chiếu và phần tóm tắt cần thiết; nó không cần lộ danh tính hoặc toàn bộ bản ghi khảo sát.

## 4. Nhóm người dùng theo khác biệt có ý nghĩa với công việc

### Bước 1: Chọn phạm vi persona

Ghi rõ đang mô tả người dùng của sản phẩm, quy trình hoặc tác vụ nào. Ví dụ: người lập và gửi lại phiếu trong khâu tiếp nhận–định tuyến. Persona cho phạm vi này chưa tự bao phủ mọi nhiệm vụ tài chính, bán hàng hoặc phê duyệt.

### Bước 2: Chọn chiều phân tích có bằng chứng

Có thể xem mục tiêu, tần suất công việc, số đối tượng phải theo dõi, cách tiếp cận thông tin, sự phối hợp, mức quen quy tắc, điều kiện thiết bị hoặc nhu cầu hỗ trợ. Chỉ dùng các chiều liên quan và đã có nguồn; không cần chấm điểm mọi thuộc tính.

Tần suất là một dấu hiệu, chưa đủ để chia nhóm. Hai người gửi ít phiếu có thể khác nhau về khả năng chuẩn bị chứng từ. Hai người gửi nhiều phiếu có thể khác nhau về việc tự làm hay phối hợp nhiều đơn vị. Cần xem những chiều đó có dẫn đến nhu cầu hoặc tình huống khác không.

### Bước 3: Tìm mẫu và phản ví dụ

Nhóm các quan sát tương đồng, ghi rõ nguồn hỗ trợ. Đồng thời tìm người không phù hợp với diễn giải sơ bộ. Nếu một người gửi ít nhưng làm được tác vụ dễ dàng nhờ bảng kiểm, giữ trường hợp đó để hỏi điều gì giúp họ thành công.

Không chọn chỉ những nguồn ủng hộ câu chuyện muốn kể. Một khác biệt có thể là lý do tách persona, bổ sung điều kiện hoặc đơn giản là biến thiên cần ghi. Nếu chỉ một cá nhân có một đặc điểm quan trọng, có thể giữ thành nhu cầu riêng cần kiểm tra mà chưa gắn nhãn nhóm ổn định.

### Bước 4: Viết nhóm tạm thời và xem nó có ích không

Hỏi: nếu nhóm này khác nhóm kia, đội dự án phải thay đổi câu hỏi khảo sát, tình huống dùng thử hoặc cách hỗ trợ nào? Nếu hai persona có cùng mọi nhu cầu và chỉ khác tuổi hay tên, có thể chưa cần tách.

Ngược lại, không gộp những nhu cầu quan trọng chỉ để giảm số thẻ. Không có số persona mặc định đúng cho mọi dự án. Dùng đủ để phản ánh khác biệt phục vụ quyết định, cùng danh sách những điều chưa bao phủ.

### Bước 5: Rà soát với bằng chứng và người phù hợp

BA cùng các thành viên hiểu nguồn kiểm tra từng nhận định, phân biệt mức chắc chắn và cách sử dụng. Khi phù hợp, dùng phỏng vấn hoặc nhiệm vụ tiếp theo để kiểm tra nhóm có phản ánh đúng bối cảnh. Không hỏi một người “anh/chị có giống persona này không?” rồi coi sự đồng ý là xác nhận toàn bộ nhóm.

## 5. Thẻ persona đủ dùng cho phân tích

| Thành phần | Nội dung nên ghi |
|---|---|
| Mã, tên mô tả và phiên bản | Tên trung tính theo công việc, như “người phối hợp nhiều hồ sơ”; không gán nhãn chê bai. |
| Phạm vi áp dụng | Tác vụ, giai đoạn và điều kiện sử dụng. |
| Mục tiêu | Người dùng muốn hoàn thành điều gì và vì sao. |
| Hành vi, bối cảnh | Cách làm, kênh, phụ thuộc và điều kiện có nguồn. |
| Khó khăn và nhu cầu | Tách điều quan sát với diễn giải đã tổng hợp. |
| Bằng chứng | Mã nguồn, loại nguồn và mức bao phủ. |
| Biến thiên, phản ví dụ | Trường hợp không theo mẫu và điều cần phân biệt. |
| Hàm ý phân tích | Câu hỏi, tình huống hoặc phương án cần kiểm chứng. |
| Điều chưa biết | Nội dung chưa đủ bằng chứng, không điền bằng tiểu sử tưởng tượng. |
| Mốc rà soát | Khi thay đổi quy trình, nhóm người hoặc bằng chứng mới làm mẫu cần xem lại. |

Ảnh, tên cá nhân giả và câu nói không bắt buộc. Nếu dùng câu trích, phải có nguồn được phép dùng và đúng nghĩa. Không ghép nhiều ý rồi đặt trong dấu ngoặc kép như một người đã nói nguyên văn. Có thể ghi “diễn đạt tổng hợp của nhóm phân tích” khi cần một câu tóm tắt.

## 6. Bài thực hành: persona người lập phiếu dựa trên bộ khảo sát giả lập

### 6.1. Phạm vi và quy tắc

Phạm vi là người lập và gửi lại phiếu ở khâu tiếp nhận–chọn cấp duyệt. Toàn bộ dữ liệu sau được tạo cho bài học, không phải khảo sát một doanh nghiệp thật. Mã U chỉ người tham gia giả lập, E chỉ bằng chứng giả lập. Không có dữ liệu tuổi, giới tính, thu nhập hoặc tình trạng khuyết tật; không được tự thêm chúng vào persona.

Quy tắc bắt buộc:

1. **Trước tiên kiểm tra số tiền là số nguyên dương**, theo đơn vị đồng.
2. Nếu số tiền hợp lệ nhưng thiếu chứng từ, **trả lại bổ sung trước khi chọn cấp duyệt**.
3. Hợp lệ và đủ chứng từ: **trưởng bộ phận** duyệt dưới 20.000.000 đồng; **giám đốc** duyệt từ 20.000.000 đồng.
4. Đo **thời gian chờ** và **tỷ lệ sai cấp**.

Chưa có tiêu chí chứng từ chi tiết hoặc quyền ban hành chúng. Các mẫu nhiệm vụ chỉ cung cấp tình trạng đủ/thiếu để phân tích; không ngầm cho phép người gửi tự xác nhận hồ sơ đã đủ.

### 6.2. Sáu người gửi và hai nguồn bổ sung

Tần suất trong bảng là lời người tham gia ước lượng cho một tháng gần nhất; chưa đối chiếu nhật ký. Các quan sát là kết quả mô phỏng nhiệm vụ cụ thể trong bài. Cách chọn sáu người gửi là có chủ đích để tìm khác biệt, chưa dùng để ước lượng tỷ trọng kiểu người trong tổ chức.

| Nguồn | Vai trò và bối cảnh được kể | Bằng chứng chi tiết |
|---|---|---|
| E01 – U01 | Lập khoảng 1 phiếu/tháng cho công việc của mình; thường rời ứng dụng sau gửi. | Phỏng vấn: muốn biết khi cần hành động. Quan sát: thấy nhãn “trả lại” nhưng chưa xác định phải bổ sung gì; mở email để tìm hướng dẫn. |
| E02 – U02 | Lập khoảng 2 phiếu/tháng, tự chuẩn bị hồ sơ. | Phỏng vấn: ít nhớ danh mục giữa hai lần gửi. Quan sát: tìm email cũ để xem thiếu phần nào; muốn kiểm tra điều cần có trước khi gửi lại. |
| E03 – U03 | Lập khoảng 2 phiếu/tháng, dùng bảng kiểm do đơn vị cung cấp. | Quan sát: giải thích đúng trạng thái cần bổ sung và tìm được hướng dẫn; không cần hỏi hỗ trợ trong nhiệm vụ. Chưa xác minh bảng kiểm phù hợp mọi loại phiếu. |
| E04 – U04 | Ước lượng 18 phiếu/tháng, phối hợp hồ sơ của nhiều người. | Quan sát: mở bốn phiếu ở nhiều cửa sổ và dùng bảng theo dõi riêng để ghép yêu cầu bổ sung với tệp. Phỏng vấn: cần biết tệp mới thuộc phiếu và lần bổ sung nào. |
| E05 – U05 | Ước lượng 22 phiếu/tháng, nhận tài liệu từ nhiều đơn vị. | Quan sát: phải lần lại chuỗi email để phân biệt tệp cũ và mới của một phiếu gửi lại. Phỏng vấn: cần nhìn lịch sử cùng phiên bản đang chờ kiểm tra. |
| E06 – U06 | Ước lượng 20 phiếu/tháng, xem danh sách công việc mỗi ngày. | Phỏng vấn: không muốn thêm email cho mọi thay đổi. Quan sát: dùng mã phiếu để tìm nhanh nhưng chưa phân biệt được tệp của hai lần bổ sung trong mẫu. |
| E07 – C01 | Người kiểm tra chứng từ, được phỏng vấn bổ sung. | Mô tả việc kiểm tra lại sau bổ sung. Nêu chưa có người tham gia phiên được xác minh đủ quyền ban hành tiêu chí đầy đủ; người gửi tải tệp lên chưa đồng nghĩa đã được xác nhận đủ. |
| E08 – A01 | Người duyệt, được phỏng vấn bổ sung. | Cần phân biệt phiếu đủ điều kiện chờ mình xử lý với phiếu đang chờ người gửi bổ sung. Chưa có nhật ký hoặc số liệu đo chờ trong bộ khảo sát. |

U03 là trường hợp quan trọng, không phải bản ghi sai chỉ vì khác U01–U02. E07–E08 cung cấp bối cảnh liên vai trò, không được tính như hai người gửi bổ sung để làm nhóm persona có vẻ lớn hơn.

### 6.3. Ca nghiệp vụ kiểm tra hàm ý persona

| Phiếu | Số tiền (đồng) | Chứng từ |
|---|---:|---|
| P01 | 0 | Đủ |
| P02 | 25.000.000 | Thiếu |
| P03 | 19.999.999 | Đủ |
| P04 | 20.000.000 | Đủ |

Đây là đầu vào cho tình huống thử, chưa có cấp thực tế hoặc dấu thời gian. Không gán sẵn người nào luôn tạo loại phiếu nào chỉ vì họ thuộc nhóm tần suất thấp hay cao.

### 6.4. Yêu cầu thực hành

Trước khi xem tự đối chiếu:

1. Chọn ít nhất bốn chiều để phân tích E01–E06, có ghi nguồn cho từng đặc điểm.
2. Đề xuất tối đa hai persona ban đầu, hoặc giải thích vì sao cần giữ dạng nhóm tạm thời thay vì persona hoàn chỉnh.
3. Với mỗi persona, viết mục tiêu, bối cảnh, hành vi, nhu cầu dự thảo, nguồn và giới hạn. Không thêm nhân khẩu học không có dữ liệu.
4. Xử lý E03 và khác biệt về email ở E06 mà không loại dữ liệu trái mẫu.
5. Viết hai hàm ý cho prototype hoặc yêu cầu, cùng cách kiểm chứng; tách chúng khỏi quyết định đã phê duyệt.
6. Xác định kết quả P01–P04 và giải thích persona không làm thay đổi quy tắc đó.
7. Nêu ba điều chưa thể kết luận và ba việc khảo sát tiếp theo.

## 7. Tự đối chiếu bài thực hành

### 7.1. Những chiều có căn cứ

Có thể chọn: tần suất tự báo cáo; tự chuẩn bị hay phối hợp nhiều người; cách kiểm tra việc cần làm; nhu cầu nhớ quy tắc giữa các lần; cách liên kết tài liệu và lượt bổ sung; công cụ hỗ trợ hiện có. Các chiều này liên quan đến nhiệm vụ và có nguồn cụ thể.

Không nên dùng “trẻ–già”, “giỏi–kém công nghệ” hoặc “cẩn thận–cẩu thả” vì dữ kiện không đo những đặc điểm đó. Việc dùng bảng theo dõi riêng có thể là cách bù cho thiếu liên kết trong công việc, chưa chứng minh khả năng công nghệ thấp.

### 7.2. Persona dự thảo PS-01: người tự gửi không thường xuyên

| Thành phần | Mô tả dự thảo và nguồn |
|---|---|
| Phạm vi | Tự chuẩn bị, gửi và bổ sung phiếu cho công việc của mình; tần suất ít trong mẫu. E01–E03. |
| Mục tiêu | Hoàn thiện hồ sơ đúng và biết khi nào cần làm tiếp. Nguồn E01–E02; cách diễn đạt cần tiếp tục xác nhận. |
| Bối cảnh | Khoảng cách giữa các lần gửi có thể làm khó nhớ hướng dẫn; có người dùng bảng kiểm để hỗ trợ. E02–E03. |
| Hành vi | U01 rời ứng dụng sau gửi; U01–U02 tìm email để hiểu việc bổ sung. Không gán hai hành vi này cho U03 khi chưa quan sát. |
| Khó khăn quan sát | U01–U02 chưa tìm được thông tin cần bổ sung trực tiếp từ trạng thái trong nhiệm vụ. |
| Nhu cầu dự thảo | Biết điều kiện chuẩn bị theo loại phiếu, phần cần bổ sung và hành động tiếp theo trong bối cảnh gửi. |
| Biến thiên | U03 tìm được hướng dẫn và hiểu trạng thái nhờ bảng kiểm; không kết luận mọi người gửi ít đều gặp khó. |
| Hàm ý cần kiểm chứng | Thử cách hiển thị điều kiện và phần thiếu; tìm cách nhận biết cần hành động phù hợp các bối cảnh, chưa chốt email là kênh duy nhất. |
| Giới hạn | Ba người được chọn có chủ đích; tần suất chưa đối chiếu; chưa bao phủ thiết bị, đơn vị và điều kiện tiếp cận khác. |

Tên persona mô tả cách làm trong phạm vi, không khẳng định họ ít thành thạo. Nếu các vòng sau cho thấy bảng kiểm và việc tiếp cận hướng dẫn mới là khác biệt quan trọng hơn tần suất, cần cập nhật ranh giới hoặc cách gọi.

### 7.3. Persona dự thảo PS-02: người phối hợp nhiều hồ sơ

| Thành phần | Mô tả dự thảo và nguồn |
|---|---|
| Phạm vi | Chuẩn bị, theo dõi và bổ sung nhiều phiếu có đầu vào từ nhiều người hoặc đơn vị. E04–E06; phạm vi phối hợp của U06 còn cần hỏi rõ. |
| Mục tiêu | Gắn đúng thông tin với phiếu và lượt để tiếp tục xử lý, tránh nhầm tài liệu cũ/mới. Căn cứ E04–E06. |
| Bối cảnh | Tần suất tự báo cáo cao hơn nhóm đầu; có nhiều đối tượng hoặc nhiều lượt phải phân biệt. |
| Hành vi | Dùng mã, nhiều cửa sổ, chuỗi email hoặc bảng theo dõi riêng; từng cách gắn với nguồn, không mô tả mọi người đều dùng tất cả. |
| Khó khăn quan sát | Liên kết yêu cầu bổ sung với tệp và phân biệt tài liệu giữa các lần gửi lại. E04–E06. |
| Nhu cầu dự thảo | Nhận diện phiếu, lượt, tài liệu liên quan và trạng thái đang chờ kiểm tra một cách truy lại được. |
| Biến thiên | U06 theo dõi danh sách hằng ngày và không muốn email cho mọi thay đổi; chưa có căn cứ nhu cầu kênh giống U01. |
| Hàm ý cần kiểm chứng | Thử lịch sử liên kết phiếu–lượt–tài liệu và cách nhận biết việc cần làm; xác minh mã và dữ liệu trước đặc tả. |
| Giới hạn | Chưa có nhật ký để xác minh khối lượng hoặc đo giảm nhầm; chưa khẳng định phạm vi phối hợp giống nhau ở cả ba người. |

Hai persona là bản tổng hợp ban đầu từ bộ học tập, không phải kết luận các kiểu người đã đầy đủ và ổn định. Có thể chọn giữ chúng là “nhóm hành vi tạm thời” và lên kế hoạch xác minh; điều đó phù hợp hơn một thẻ hoàn chỉnh chứa dữ kiện tự tạo.

### 7.4. Giữ phản ví dụ và quyền của các vai trò khác

U03 giúp đặt câu hỏi liệu bảng kiểm, khả năng tìm hướng dẫn hoặc việc hiểu trạng thái hỗ trợ hoàn thành tác vụ ra sao. Không loại U03 để viết PS-01 thành “luôn phải nhờ người khác”. U06 cho thấy cần phân biệt nhu cầu biết khi cần hành động với sở thích nhận email cho mọi sự kiện.

E07–E08 giữ vai trò kiểm tra điều kiện và ranh giới, chưa đủ để xây hai persona riêng có nhiều đặc điểm. Có thể bổ sung khảo sát người kiểm tra và người duyệt. Không bỏ hai vai trò này khỏi thiết kế vì bài đang tập trung persona người gửi.

Trong mọi phương án, tải thêm tệp không tự là xác nhận đủ chứng từ. Cần quyền và tiêu chí kiểm tra được chủ quy tắc xác nhận. Nhu cầu giảm công việc phối hợp không cho phép chuyển quyền đó sang persona bằng một suy luận thiết kế.

### 7.5. Hàm ý và cách kiểm chứng

| Hàm ý dự thảo | Căn cứ | Cách kiểm chứng và phần cần xác nhận |
|---|---|---|
| Hiển thị rõ phiếu đang chờ người gửi bổ sung, phần cần làm và cách tiếp tục. | E01–E03, kết hợp bối cảnh E07–E08. | Nhiệm vụ prototype với người có/không có bảng kiểm; nội dung phần thiếu phải được chủ tiêu chí xác nhận. |
| Liên kết lịch sử tài liệu với phiếu và lượt bổ sung. | E04–E06. | Quan sát nhiệm vụ phân biệt tệp cũ/mới; kiểm tra mã, nguồn, quyền và cách lưu với kỹ thuật/dữ liệu. |

Đây là những phương án hoặc yêu cầu dự thảo để phân tích, chưa phải phạm vi đã được phê duyệt. Một danh sách nhu cầu có thể có nhiều cách đáp ứng; persona không chọn sẵn kiến trúc, giao diện hay nhà cung cấp.

### 7.6. Kết quả nghiệp vụ

| Phiếu | Kết quả bắt buộc |
|---|---|
| P01 | Số tiền không hợp lệ; chưa chọn cấp duyệt. |
| P02 | Trả lại bổ sung; chưa chọn cấp duyệt. |
| P03 | Chuyển trưởng bộ phận. |
| P04 | Chuyển giám đốc. |

Persona có thể ảnh hưởng cách hỗ trợ chuẩn bị hoặc trình bày thông tin. Nó không làm phiếu của người gửi nhiều được bỏ kiểm tra, không làm thiếu chứng từ vẫn vào hàng chờ và không đổi ngưỡng 20 triệu đồng.

### 7.7. Giới hạn và việc tiếp theo

Chưa thể kết luận hai persona chiếm mỗi loại 50% tổng người dùng: ba trong sáu người của một bộ chọn có chủ đích chỉ mô tả cấu trúc bộ đó. Chưa thể kết luận khác biệt do tuổi, kỹ năng hoặc tính cách. Cũng chưa có dữ liệu chứng minh giải pháp theo persona sẽ giảm chờ hoặc sai cấp một mức cụ thể.

Việc tiếp theo có thể gồm: khảo sát thêm bối cảnh tương tự và khác biệt để kiểm tra ranh giới nhóm; dùng thử bảng kiểm/thông tin bổ sung với các kiểu thực hiện; theo một giao dịch gửi lại với người kiểm tra cùng kỹ thuật để làm rõ mã, quyền và dữ liệu. Cần tìm hiểu các điều kiện tiếp cận hoặc hỗ trợ chưa được bao phủ, thay vì ghi “không có nhu cầu đặc biệt” từ sự vắng mặt thông tin.

## 8. Dùng persona trong các sản phẩm BA

### 8.1. Khảo sát và lựa chọn người dùng thử

Dùng persona để đặt tiêu chí hành vi và bối cảnh, chẳng hạn tự gửi không thường xuyên, phối hợp nhiều hồ sơ, có bảng kiểm hoặc dùng nguồn khác để theo dõi. Không tuyển chỉ người khớp thẻ hoàn toàn; cần cả trường hợp khác biệt để kiểm tra giả thuyết của thẻ.

Persona không thay danh sách bên liên quan. Vẫn cần chủ quy trình, người xác nhận quy tắc, vận hành, kỹ thuật, dữ liệu và người có quyền nghiệm thu theo nội dung. Một persona hư cấu không thể ký xác nhận hoặc đại diện quyền quyết định của một nhóm thật.

### 8.2. BPMN, DMN và đặc tả

Persona gợi ra tình huống cần đi sâu: gửi lại, theo dõi nhiều phiếu, nhận thông tin bổ sung. BPMN mô tả hoạt động và trách nhiệm thật; tên persona không tự trở thành chức danh hoặc lane có quyền nghiệp vụ. DMN giữ logic quyết định đã xác nhận, không thêm ngoại lệ vì một persona muốn nhanh hơn.

Khi viết yêu cầu, nối nhu cầu với trường hợp sử dụng và bằng chứng. Ví dụ: “Người gửi cần biết phiếu nào và lượt nào đang yêu cầu bổ sung” dẫn đến câu hỏi định danh và hiển thị. Cần chốt chính xác dữ liệu, quyền, ngoại lệ cùng tiêu chí chấp nhận trước xây dựng.

### 8.3. Fit–Gap và lựa chọn nhà cung cấp

Trong Fit–Gap hai phương án CRM, persona có thể giúp chọn những công việc và bối cảnh khác nhau để kiểm tra. Không chọn phương án chỉ vì thẻ ghi người dùng “thích hệ thống hiện đại”; cần bằng chứng về khả năng đáp ứng nhu cầu, phần thiếu và tác động.

Bài lựa chọn nhà cung cấp dùng ba hồ sơ độc lập với Fit–Gap. Điều kiện bắt buộc vẫn là loại bên chưa chứng minh đủ điều kiện trước chấm điểm. Persona giúp xem giá trị sử dụng sau cổng điều kiện khi liên quan, chưa thay bằng chứng đủ điều kiện và không được dùng điểm ưa thích để bù phần bắt buộc còn thiếu.

## 9. Persona không phải chỉ số vận hành

Đối với phiếu chi, có thể đề xuất cách đo để chủ chỉ số xác nhận:

```text
Thời gian chờ duyệt của một lượt
= Thời điểm bắt đầu xử lý − Thời điểm vào hàng chờ duyệt

Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp lần đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Cần thống nhất giờ liên tục hay giờ làm việc, gửi lại, dữ liệu thiếu và phiếu còn chờ. Phiếu chưa hợp lệ hoặc thiếu chứng từ vẫn bị định tuyến là vi phạm tiếp nhận, theo dõi riêng. Nếu mẫu số bằng 0, không có tập để đánh giá chứ không tự là sai cấp 0%.

Bộ bằng chứng persona ở mục 6 không có cấp thực tế và dấu thời gian nên chưa tính được hai chỉ số này. Tần suất tự báo cáo không đủ để lập đường cơ sở. Thời gian người dùng tìm hướng dẫn trên prototype cũng khác thời gian chờ duyệt trong vận hành; thiếu mốc bắt đầu xử lý thì chưa tính chờ theo công thức trên.

Nếu muốn so kết quả theo persona, cần cách nhận diện bối cảnh hoặc nhóm có căn cứ và dữ liệu phù hợp, giữ rõ trường hợp thay đổi hành vi theo nhiệm vụ. Không tự gán mọi người vào nhóm từ chức danh, rồi kết luận persona này gây chậm hơn persona kia.

## 10. Kiểm tra tính nhất quán trong các tình huống dữ liệu khác

**Hoàn tiền:** đơn hàng 900.000 đồng có hai lần hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng. Persona người xử lý nhiều giao dịch có thể giúp làm rõ nhu cầu truy vết, nhưng không cho phép coi bản gửi lại là lần hoàn mới. Nếu hai lần hợp lệ hoàn tất và bản trùng không tạo giao dịch mới, tổng hoàn 500.000 đồng, còn 400.000 đồng. Cần đối soát yêu cầu và giao dịch, không suy độ đúng từ thẻ persona.

**API giao hàng:** sự kiện có thể đến sai thứ tự, gửi trùng hoặc thất lạc; đối soát theo mã vận đơn và mã sự kiện. Persona nhân viên hỗ trợ có thể chỉ ra nhu cầu giải thích trạng thái cho khách, nhưng cần khảo sát trực tiếp vai trò đó thay vì suy từ persona người gửi phiếu. Quy tắc trạng thái, nguồn kỳ vọng, điều kiện chờ và trách nhiệm khôi phục phải được xác nhận riêng.

Các tình huống độc lập không cung cấp bằng chứng cho nhau. Không lấy nhu cầu của người lập phiếu làm kết luận về mọi khách mua hàng hoặc mọi người dùng CRM.

## 11. Rà soát, cập nhật và bàn giao persona

Kiểm tra mỗi đặc điểm quan trọng bằng câu hỏi: nguồn nào hỗ trợ, áp dụng trong bối cảnh nào, có nguồn khác hoặc phản ví dụ không, và nó ảnh hưởng quyết định gì? Nếu không trả lời được, loại chi tiết trang trí hoặc đánh dấu giả định cùng kế hoạch kiểm tra.

Cần xem lại persona khi sản phẩm, quy trình, vai trò hoặc kênh thay đổi; khi nhóm người mới được khảo sát; khi dùng thử bác bỏ giả thuyết; hoặc khi các persona không còn giúp giải thích khác biệt có ý nghĩa. Lưu phiên bản, điều thay đổi, bằng chứng mới và những sản phẩm BA bị ảnh hưởng.

Một bộ bàn giao gọn có thể gồm thẻ persona dự thảo, ma trận bằng chứng, phản ví dụ, khoảng trống và các tình huống cần thử. Trong hồ sơ năng lực BA, nên trình bày đường nối từ quan sát đến nhóm hành vi, nhu cầu và quyết định. Giá trị nằm ở việc giúp nhóm hiểu người sử dụng với mức chắc chắn đúng bằng chứng, không ở tiểu sử hư cấu hoặc hình thức trang trí của thẻ.