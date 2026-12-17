# Duyệt điểm theo trách nhiệm giảng viên và đơn vị quản lý

> **Trọng tâm bài học:** Thiết kế chuỗi duyệt điểm để từng quyết định truy được về đúng cá nhân, phạm vi phân công và phiên bản bảng điểm. **Nguyên tắc cốt lõi:** Không dùng quyền kỹ thuật, đổi vai trò đăng nhập hoặc một lần chấp thuận cũ để vượt thẩm quyền học vụ; mọi quyết định phải dựa trên chính sách của cơ sở và chương trình áp dụng cho người học.

## Mục tiêu học tập

- Phân biệt trách nhiệm chấm, gửi, kiểm tra chuyên môn, phê duyệt và công bố điểm của một lớp học phần.
- Thiết kế điều kiện chuyển trạng thái gắn với cá nhân, phạm vi phân công, phiên bản dữ liệu và chính sách có hiệu lực.
- Kiểm chứng điểm của từng lần đăng ký và lần thi, kể cả học lại, hoãn thi hoặc người học chưa được xác nhận đăng ký.
- Xử lý việc trả về, thay người duyệt, thao tác đồng thời và điều chỉnh sau phúc khảo mà không mất lịch sử.
- Lập bộ tiêu chí nghiệm thu cho hồ sơ duyệt và đối soát kết quả phát hành với bảng điểm tích lũy.

## 1. Duyệt điểm là quyết định gì?

Một bảng điểm được nhập đủ chưa có nghĩa là được phép dùng để tính kết quả học tập. Giảng viên có thể đã hoàn thành chấm bài nhưng vẫn còn sai danh sách người học, thiếu biên bản vắng thi, dùng sai công thức hoặc chưa có người đủ thẩm quyền xác nhận.

Trong quản lý đào tạo, **duyệt điểm** là chuỗi quyết định xác nhận một phiên bản kết quả học tập đã đáp ứng các điều kiện được cơ sở đào tạo quy định. Chuỗi này phải trả lời được:

- Ai chịu trách nhiệm về điểm thành phần và bằng chứng chấm?
- Ai kiểm tra tính đúng đắn chuyên môn, danh sách và hồ sơ?
- Đơn vị nào được phê duyệt kết quả chính thức cho lớp học phần?
- Phiên bản nào được phép công bố, chuyển sang bảng điểm và sử dụng ở nghiệp vụ tiếp theo?
- Nếu điểm thay đổi, ai phải duyệt lại và quyết định cũ còn giá trị đến đâu?

Bài học thuộc phạm vi **BUSINESS_DOMAIN_EDUCATION**, tập trung vào nghiệp vụ quản lý điểm trong hành trình đào tạo từ nhập học, theo học đến xét tốt nghiệp. Nội dung không trình bày lại kỹ thuật BA cơ bản. Trọng tâm là thiết kế trách nhiệm, điều kiện chuyển trạng thái và bằng chứng để kết quả điểm được sử dụng đúng trong đăng ký học phần, học lại, công nhận tín chỉ và xét hoàn thành chương trình.

> Không có một chuỗi duyệt điểm, thời hạn hoặc chức danh phê duyệt áp dụng mặc nhiên cho mọi cơ sở đào tạo. Các quy tắc dưới đây là mô hình phân tích; mọi quy định cụ thể trong tình huống đều là giả định học tập, không phải quy chế chung hay tư vấn áp dụng pháp luật.

## 2. Xác định đúng đối tượng trước khi phân công trách nhiệm

### 2.1. Sáu đối tượng thường bị nhầm

| Đối tượng | Ý nghĩa trong duyệt điểm | Ví dụ |
|---|---|---|
| Học phần | Đơn vị kiến thức trong danh mục/chương trình; có thể có nhiều phiên bản đề cương | Cơ sở dữ liệu, mã CSDL201 |
| Lớp học phần | Một lần tổ chức giảng dạy học phần trong một kỳ, gắn danh sách người học và phân công giảng dạy | CSDL201-261-03 |
| Kỳ học | Bối cảnh kế hoạch và thời gian tổ chức học, xét kết quả | Học kỳ 1, năm học 2026–2027 |
| Lần đăng ký | Một lần người học tham gia học phần qua lớp học phần cụ thể; học lại tạo lần đăng ký khác | ĐK-02 của sinh viên SV052 |
| Lần thi | Một lần dự thi/đánh giá thi thuộc lần đăng ký theo quy chế; không tự tạo lần đăng ký mới | THI-01, THI-02 thuộc ĐK-02 |
| Phiên bản bảng điểm | Ảnh chụp danh sách và kết quả được gửi qua một vòng duyệt | BĐ-03, phiên bản 2 |

Điểm được duyệt phải truy về đúng **người học + lần đăng ký + thành phần đánh giá hoặc lần thi**. Chỉ lưu người học và mã học phần sẽ không đủ để phân biệt học lại, thi lại và các lần điều chỉnh.

Một lớp học phần có thể tiếp nhận người học thuộc nhiều khóa, mỗi khóa dùng chương trình và chính sách khác nhau. Không được lấy một quy tắc duy nhất từ thông tin lớp rồi áp cho mọi người học.

### 2.2. Hai câu hỏi khác nhau

**Bảng điểm của lần đăng ký này có hợp lệ không?**  
Đây là câu hỏi của quy trình duyệt điểm: người có thẩm quyền xác nhận dữ liệu, cách tính, trạng thái và hồ sơ cho đúng lần học.

**Kết quả nào được dùng trên bảng điểm tích lũy?**  
Đây là câu hỏi của quy tắc tổng hợp kết quả: lấy điểm cao nhất, điểm lần gần nhất hay cách khác theo chính sách áp dụng. Không được sửa điểm của lần học cũ chỉ để kết quả tích lũy trông đúng.

Công nhận tín chỉ cũng là một quyết định riêng, có căn cứ và người phê duyệt riêng. Không tạo điểm thi giả để biểu diễn kết quả đã được công nhận.

## 3. Tình huống xuyên suốt và ranh giới chính sách

Toàn bộ ví dụ sử dụng **Cơ sở đào tạo Minh An**, một đơn vị giả định. Hồ sơ áp dụng gồm:

| Hồ sơ | Giá trị trong ví dụ |
|---|---|
| Chính sách duyệt điểm | QD-DIEM-2026.2 của Minh An |
| Phạm vi áp dụng đã được xác nhận | Học kỳ 1 năm học 2026–2027; các lần đăng ký thuộc khóa tuyển sinh 2025 trong tình huống |
| Chương trình áp dụng | CT-CNTT-K2025, phiên bản 1.3 |
| Học phần và đề cương | CSDL201, 3 tín chỉ; đề cương DC-CSDL201-2026.1 |
| Lớp học phần | CSDL201-261-03 |
| Thành phần điểm | Quá trình 30%, thực hành 20%, cuối kỳ 50% |
| Cách tính của ví dụ | Điểm thành phần theo thang 0–10; kiểm tra tính hợp lệ, tính tổng có trọng số; làm tròn một lần ở cuối tới một chữ số thập phân, chữ số kế tiếp từ 5 trở lên thì tăng chữ số giữ lại một đơn vị |
| Điều kiện đạt trong ví dụ | Tổng từ 5,0 và điểm cuối kỳ từ 3,0; còn phải có trạng thái học vụ hợp lệ |
| Tuyến duyệt | Giảng viên phụ trách gửi → trưởng bộ môn kiểm tra chuyên môn → đơn vị đào tạo quản lý lớp phê duyệt → phòng đào tạo khóa và công bố |
| Nguyên tắc độc lập | Người gửi và người phê duyệt cuối không được là cùng một cá nhân |
| Phạm vi công bố của ví dụ | Công bố toàn bộ phiên bản bảng điểm; trạng thái chưa hoàn tất được phép tồn tại nếu có hồ sơ hợp lệ |

Các ngưỡng, trọng số, chức danh và tuyến duyệt trên **chỉ thuộc tình huống Minh An**. Cơ sở khác có thể phân công khoa phê duyệt, phòng đào tạo phê duyệt, hoặc dùng quy trình khác.

Quyết định duyệt phải gắn với mã và phiên bản chính sách đã được xác định hợp lệ cho hồ sơ. Không đơn giản chọn “bản mới nhất” vào ngày bấm duyệt. Nếu có chính sách sửa đổi giữa kỳ, cần quyết định chuyển tiếp nêu rõ đối tượng, thời điểm và cách xử lý bảng điểm đã gửi. Nếu chưa xác định được phiên bản áp dụng, hồ sơ phải được giữ lại để làm rõ, không tự suy diễn.

Chương trình áp dụng của từng khóa giúp kiểm chứng học phần thuộc kế hoạch nào, điều kiện tiên quyết và kết quả được dùng ra sao. Công thức chấm điểm lại lấy từ đề cương/chính sách đánh giá được phép áp dụng. Hai căn cứ này liên quan nhưng không thay thế nhau.

## 4. Phân trách nhiệm theo công việc, không chỉ theo chức danh

### 4.1. Trách nhiệm trong tình huống Minh An

| Vai trò trong phạm vi lớp | Công việc chính | Điều được quyết định | Điều không được mặc nhiên làm |
|---|---|---|---|
| Giảng viên chấm thành phần | Nhập điểm được phân công, đính kèm căn cứ chấm, xác nhận hoàn thành phần việc | Xác nhận điểm nguồn của thành phần mình phụ trách | Sửa điểm thành phần của người khác hoặc tự công bố kết quả |
| Giảng viên phụ trách lớp học phần | Đối chiếu danh sách, tập hợp thành phần, kiểm tra ngoại lệ, gửi bảng điểm | Chịu trách nhiệm nội dung phiên bản gửi và giải trình sai khác | Duyệt cuối hồ sơ do chính mình gửi |
| Trưởng bộ môn/người kiểm tra chuyên môn được giao | Kiểm tra đề cương áp dụng, trọng số, ngưỡng thành phần, cách tính và căn cứ chuyên môn | Chấp thuận qua bước kiểm tra hoặc trả về với yêu cầu cụ thể | Thay trực tiếp điểm gốc rồi coi đó là xác nhận của giảng viên |
| Đơn vị đào tạo quản lý lớp | Kiểm tra trách nhiệm phân công, tình trạng hồ sơ, ngoại lệ và kết quả kiểm tra chuyên môn | Phê duyệt hoặc không phê duyệt phiên bản theo thẩm quyền | Phê duyệt lớp ngoài phạm vi được giao hoặc bỏ qua điều kiện chặn |
| Phòng đào tạo | Kiểm tra tính đầy đủ của chuỗi duyệt; khóa, công bố và chuyển kết quả sang nghiệp vụ tiếp theo | Cho phép phát hành đúng phiên bản đã được phê duyệt | Dùng bước công bố để sửa công thức hoặc thay điểm chuyên môn |
| Người học | Xem kết quả đã công bố, gửi yêu cầu xem lại/phúc khảo theo quy trình | Đề nghị xem xét, cung cấp thông tin liên quan | Tự thay điểm hoặc coi đơn yêu cầu là quyết định thay đổi điểm |
| Quản trị hệ thống | Vận hành tài khoản, phân quyền kỹ thuật và khả năng truy vết | Khắc phục lỗi kỹ thuật theo quy trình | Có thẩm quyền học vụ chỉ vì có quyền quản trị |

Đơn vị quản lý có thể kiểm tra và yêu cầu sửa nhưng không vì thế trở thành tác giả của điểm chấm. Khi cần sửa theo kết luận của hội đồng hoặc người có thẩm quyền, hệ thống ghi rõ **ai quyết định sửa**, **ai thực hiện cập nhật**, **căn cứ nào**, thay vì làm cho lịch sử trông như giảng viên đã nhập đúng ngay từ đầu.

### 4.2. Quyền phải có phạm vi và thời hạn

Vai trò “giảng viên” chưa đủ để gửi bảng điểm. Một lần gửi chỉ hợp lệ khi người gửi đang được phân công cho đúng lớp, đúng thành phần hoặc đúng nhiệm vụ phụ trách tại thời điểm thao tác.

Tương tự, quyền phê duyệt phải được xác định bởi ít nhất:

- Cơ sở đào tạo, đơn vị và phạm vi lớp học phần.
- Nhiệm vụ được giao: kiểm tra chuyên môn, phê duyệt, khóa hay công bố.
- Khoảng thời gian có hiệu lực và trạng thái ủy quyền, nếu có.
- Phiên bản chính sách xác định thẩm quyền.
- Điều kiện độc lập giữa các cá nhân tham gia cùng một hồ sơ.

Nếu một người đồng thời là giảng viên phụ trách gửi điểm và người được giao phê duyệt cuối, hệ thống không được dùng việc đổi vai trò đăng nhập để vượt nguyên tắc độc lập. Theo chính sách giả định, hồ sơ được chuyển cho người thay thế có thẩm quyền; nếu chưa có người thay thế thì chờ phân công, không tự duyệt.

Ủy quyền cần lưu người giao, người nhận, căn cứ, phạm vi, thời hạn và giới hạn nhiệm vụ. Một thông báo trao đổi không tự động là căn cứ ủy quyền học vụ.

## 5. Một vòng duyệt vận hành như thế nào?

### 5.1. Chuỗi trạng thái tham khảo

```mermaid
flowchart TD
    A["Đang soạn"] -->|"Giảng viên phụ trách gửi phiên bản"| B["Chờ kiểm tra chuyên môn"]
    B -->|"Chấp thuận đúng phiên bản"| C["Chờ đơn vị phê duyệt"]
    C -->|"Đủ thẩm quyền và không còn lỗi chặn"| D["Đã phê duyệt"]
    D -->|"Phòng đào tạo kiểm tra điều kiện phát hành"| E["Đã khóa"]
    E -->|"Công bố đúng bản khóa"| F["Đã công bố"]
    B -->|"Có yêu cầu sửa cụ thể"| G["Trả về và giữ lịch sử"]
    C -->|"Có lỗi chặn"| G
    G -->|"Giảng viên tạo bản mới"| A
    F -->|"Có hồ sơ sửa sai hoặc phúc khảo hợp lệ"| H["Hồ sơ điều chỉnh liên kết bản công bố"]
    H -->|"Có kết luận và tạo phiên bản thay thế"| B
```

Từ bước kiểm tra hoặc phê duyệt, hồ sơ có thể được **TRẢ VỀ**. Giảng viên sửa và gửi lại một phiên bản mới. Hồ sơ bị hủy phải giữ lịch sử và lý do, không bị xóa như chưa từng tồn tại.

Sau công bố, yêu cầu phúc khảo hay sửa sai mở một **hồ sơ điều chỉnh** liên kết phiên bản đang có hiệu lực. Không chuyển bản đã công bố về trạng thái “đang soạn” rồi cho sửa trực tiếp.

Tên trạng thái không quan trọng bằng ý nghĩa nghiệp vụ. Nếu một cơ sở gộp “khóa” với “phê duyệt”, vẫn phải làm rõ thời điểm dữ liệu không còn được sửa tự do và thời điểm người học nhìn thấy kết quả.

### 5.2. Điều kiện của từng hành động

| Hành động | Điều kiện trước khi thực hiện | Kết quả cần lưu |
|---|---|---|
| Gửi duyệt | Đúng phân công; đủ danh sách; thành phần và ngoại lệ hợp lệ; tính điểm theo căn cứ đã chốt | Phiên bản bất biến, người gửi, thời điểm, căn cứ áp dụng |
| Chấp thuận chuyên môn | Được giao kiểm tra; đang chờ đúng bước; đã xem đúng phiên bản | Quyết định, người kiểm tra, nhận xét, phiên bản được kiểm tra |
| Trả về | Người trả có quyền ở bước hiện tại; nêu rõ dòng/thành phần hoặc vấn đề hồ sơ | Lý do có thể thực hiện được, người chịu trách nhiệm xử lý |
| Phê duyệt | Đủ kiểm tra bắt buộc; không còn lỗi chặn; người duyệt độc lập theo chính sách | Quyết định phê duyệt gắn chính xác phiên bản |
| Khóa | Chuỗi duyệt còn hiệu lực; dữ liệu hiện tại trùng bản được duyệt | Phiên bản khóa và phạm vi kết quả được phép phát hành |
| Công bố | Đúng bản khóa; đến thời điểm được phép; quyền xem đã xác định | Mốc công bố, nội dung phát hành, trạng thái chuyển kết quả |
| Điều chỉnh sau công bố | Có hồ sơ hợp lệ, căn cứ và thẩm quyền xử lý | Phiên bản điều chỉnh, quan hệ thay thế, ảnh hưởng cần tính lại |

Một thông báo “đã gửi” không thay thế trạng thái lưu thành công của hồ sơ. Nếu người gửi bấm lại do mất kết nối, hệ thống trả lại kết quả của cùng yêu cầu đã xử lý, không tạo hai vòng duyệt giống nhau.

## 6. Người duyệt cần nhìn thấy gì?

### 6.1. Bộ hồ sơ tối thiểu

Một bảng chỉ có cột “mã sinh viên” và “điểm tổng” chưa đủ cho người duyệt chịu trách nhiệm. Hồ sơ nên cung cấp:

1. **Bối cảnh tổ chức:** cơ sở, đơn vị quản lý, kỳ học, học phần, lớp học phần và phân công giảng dạy.
2. **Căn cứ áp dụng:** chương trình theo khóa, đề cương đánh giá, chính sách điểm, tuyến duyệt và quyết định chuyển tiếp nếu có.
3. **Danh sách đã chốt:** người học, lần đăng ký, trạng thái học, căn cứ bổ sung/rút/hủy đăng ký và phạm vi danh sách tại thời điểm gửi.
4. **Kết quả nguồn:** điểm thành phần, lần thi tương ứng, trạng thái vắng/chưa hoàn tất/không đủ điều kiện và hồ sơ liên quan.
5. **Kết quả tính:** trọng số, ngưỡng thành phần, giá trị trước và sau làm tròn, kết luận đạt/chưa đạt theo quy tắc.
6. **Bằng chứng:** biên bản, xác nhận người chấm, tài liệu giải trình; chỉ người có trách nhiệm phù hợp được xem.
7. **Lịch sử vòng duyệt:** bản đã gửi, vấn đề trả về, thay đổi so với bản trước và xác nhận lại của người chịu trách nhiệm.

Không phải mọi tài liệu chấm đều cần sao chép vào một hồ sơ mới. Có thể dùng tham chiếu tới nơi lưu bằng chứng, miễn là người kiểm tra có quyền truy cập và tài liệu không bị thay đổi âm thầm sau khi gửi.

### 6.2. Kiểm tra tính đầy đủ không đồng nghĩa kiểm tra chuyên môn

Hệ thống có thể chặn điểm vượt thang, thiếu thành phần hoặc sai tổng trọng số. Tuy nhiên, hệ thống không thể chỉ từ con số xác nhận bài chấm có đúng đáp án hoặc việc xử lý vắng thi có công bằng hay không.

Cần phân loại kết quả kiểm tra:

| Loại | Ví dụ | Cách xử lý |
|---|---|---|
| Lỗi chặn | Tổng trọng số không bằng 100%; thiếu căn cứ của điểm sửa; người gửi ngoài phân công | Không cho qua bước liên quan |
| Ngoại lệ hợp lệ | Chưa hoàn tất vì hoãn thi đã được chấp thuận | Cho tiếp tục nếu chính sách cho phép, hiển thị rõ trạng thái |
| Cảnh báo cần xem xét | Phân bố điểm khác thường; nhiều dòng được sửa sát lúc gửi | Người có trách nhiệm xem xét, ghi kết luận khi chính sách yêu cầu |
| Vấn đề cần quyết định học vụ | Không xác định được đề cương áp dụng cho người học chuyển chương trình | Giữ hồ sơ và chuyển đúng đơn vị quyết định |

Phân bố điểm là tín hiệu hỗ trợ, không phải căn cứ tự động tăng, giảm hoặc bác bỏ điểm của cả lớp.

## 7. Sản phẩm mẫu: Hồ sơ duyệt điểm Minh An đầu-cuối

Hồ sơ mẫu BĐ-03 áp dụng đúng lớp, khóa, đề cương và QD-DIEM-2026.2 ở mục 3. Giảng viên GV-Lan phụ trách gửi; TBM-Hải kiểm tra chuyên môn; CB-Thu thuộc đơn vị quản lý lớp có phân công phê duyệt còn hiệu lực ở vòng gửi lại; CB-Phúc thực hiện khóa và công bố tại phòng đào tạo. Đây là các cá nhân giả định, không phải tên tài khoản dùng chung. Sản phẩm cần bàn giao là một hồ sơ đã được duyệt và phát hành, kèm phạm vi kết quả và lịch sử xử lý ngoại lệ.

### 7.1. Bốn hồ sơ trong cùng lớp học phần

Theo chính sách giả định ở mục 3:

| Người học | Lần đăng ký | Lần thi cuối kỳ | Quá trình | Thực hành | Cuối kỳ | Tình trạng hồ sơ |
|---|---|---|---:|---:|---:|---|
| SV041 | ĐK-01 | THI-01 | 8,0 | 7,0 | 6,0 | Đủ dữ liệu |
| SV052 | ĐK-02, học lại | THI-01 | 7,0 | 8,0 | 2,5 | Đủ dữ liệu |
| SV063 | ĐK-01 | Chưa phát sinh | 8,0 | 8,0 | Chưa có | Hoãn thi có quyết định hợp lệ |
| SV074 | ĐK-01 | THI-01 | 6,0 | 7,0 | 7,0 | Điểm thực hành vừa thay đổi từ 6,0 sang 7,0 |

**SV041:** Tổng bằng 8,0 × 30% + 7,0 × 20% + 6,0 × 50% = 6,8. Đủ ngưỡng tổng và cuối kỳ; nếu các điều kiện học vụ khác hợp lệ thì lần đăng ký được kết luận đạt.

**SV052:** Tổng bằng 7,0 × 30% + 8,0 × 20% + 2,5 × 50% = 4,95, được làm tròn thành 5,0 theo quy tắc giả định. Tuy nhiên cuối kỳ 2,5 thấp hơn ngưỡng 3,0, nên chưa đạt. Người duyệt không thể chỉ nhìn điểm tổng đã làm tròn. Điểm của lần đăng ký ĐK-01 trước đó vẫn được bảo toàn; quy tắc chọn kết quả tích lũy xử lý ở bước riêng.

**SV063:** Không thay “chưa có điểm do hoãn thi” bằng 0. Nếu hồ sơ hoãn thi được xác nhận và chính sách cho phép công bố với trạng thái chưa hoàn tất, bảng điểm có thể đi tiếp nhưng chưa phát sinh kết luận đạt hay tín chỉ tích lũy từ lần đăng ký này. Lần thi bổ sung khi được tổ chức sẽ gắn về đúng ĐK-01.

**SV074:** Tổng dự kiến là 6,7, nhưng con số đúng không đủ để duyệt. Người kiểm tra phải thấy căn cứ sửa điểm thực hành, người có trách nhiệm xác nhận và phiên bản chứa thay đổi. Nếu thiếu căn cứ bắt buộc, đây là lỗi chặn của bảng điểm trong tình huống Minh An.

### 7.2. Điểm hợp lệ nhưng danh sách không hợp lệ

Giả sử SV085 chỉ nằm trong **danh sách chờ**, chưa có lần đăng ký được xác nhận. Một tệp nhập điểm vẫn có dòng SV085 và điểm cuối kỳ 7,0.

Không được dùng phê duyệt điểm để “hợp thức hóa” việc học chính thức. Đơn vị quản lý phải kiểm tra:

- Có quyết định xác nhận đăng ký hợp lệ hay chỉ là danh sách chờ?
- Việc cấp suất cuối đã được xác nhận cho ai?
- Có đăng ký trùng lịch chưa được giải quyết không?
- Điều kiện tiên quyết theo CT-CNTT-K2025 phiên bản 1.3 đã được đáp ứng, hoặc có miễn trừ hợp lệ không?

Người duyệt điểm không cần thực hiện lại toàn bộ nghiệp vụ tranh suất, xếp lịch hay đăng ký. Họ cần bằng chứng rằng kết quả của các nghiệp vụ đó cho phép tạo và sử dụng dòng điểm. Nếu phát hiện sai lệch, chuyển đúng đơn vị xử lý đăng ký; không tự thêm người học vào lớp bằng nút “duyệt điểm”.

Nếu quyết định điều chỉnh đăng ký có hiệu lực sau khi bảng điểm được gửi, cần tạo lại phạm vi danh sách và phiên bản để duyệt. Không gắn một dòng mới vào phiên bản cũ đã được chấp thuận.

### 7.3. Bộ quyết định và kết quả bàn giao hoàn chỉnh

Trong nhánh hoàn tất này, phiên bản 2 có bốn người học ở mục 7.1 và dòng SV085 bị nhập nhầm ở mục 7.2. Căn cứ sửa thực hành của SV074 còn thiếu, SV063 bị xuất thành 0. GV-Lan được gán thêm vai trò phê duyệt cuối nhưng không được dùng vai trò đó để duyệt bản mình gửi. Đơn vị quản lý lập phân công CB-Thu thay thế; đây là thay đổi thẩm quyền được ghi nhận, không phải thay nội dung điểm.

| Bước | Cá nhân có trách nhiệm và bằng chứng | Quyết định/đầu ra của hồ sơ BĐ-03 |
|---|---|---|
| 1. Gửi phiên bản 2 | GV-Lan xác nhận phạm vi gửi; TBM-Hải xem dữ liệu và căn cứ | Trả về phiên bản 2: thiếu căn cứ SV074, sai trạng thái SV063 và chưa có đăng ký SV085; chưa được phê duyệt/công bố |
| 2. Khắc phục | Người chấm bổ sung biên bản hợp lệ xác nhận thực hành SV074 là 7,0; đơn vị học vụ xác nhận quyết định hoãn thi SV063; đơn vị đăng ký xác nhận SV085 vẫn chờ, không được suất cuối | GV-Lan tạo phiên bản 3: bốn dòng hợp lệ ở mục 7.1; bỏ dòng SV085 khỏi phạm vi kết quả phát hành nhưng giữ dấu vết nhập nhầm và kết luận xử lý |
| 3. Kiểm tra chuyên môn | TBM-Hải xem phiên bản 3, DC-CSDL201-2026.1, bằng chứng chấm và các thay đổi | Chấp thuận chuyên môn phiên bản 3; tổng SV052 là 5,0 nhưng chưa đạt vì cuối kỳ 2,5; SV063 chưa hoàn tất |
| 4. Phê duyệt | CB-Thu kiểm tra phân công, nguyên tắc độc lập và toàn bộ ngoại lệ đã xử lý | Phê duyệt đúng phiên bản 3 theo QD-DIEM-2026.2; không có quyết định nào bao phủ phiên bản chưa xem |
| 5. Khóa và công bố | CB-Phúc đối chiếu bản hiện hành, bản được duyệt và quyền xem của người học | Khóa và công bố phiên bản 3; SV041 đạt 6,8; SV052 chưa đạt 5,0; SV063 chưa hoàn tất, chưa có tổng; SV074 đạt 6,7 |
| 6. Chuyển và đối soát | Phòng đào tạo đối soát từng dòng theo mã BĐ-03, phiên bản 3 và lần đăng ký | Xác nhận nhận đủ bốn dòng; chỉ kết quả đủ điều kiện được đưa vào xử lý tích lũy. SV052 giữ cả ĐK-01 và ĐK-02; SV063 chưa phát sinh tín chỉ tích lũy; SV085 không nhận kết quả |

Các điều kiện nghiệm thu cụ thể của sản phẩm:

- **AC-01:** Given CB-Thu có phân công hợp lệ và phiên bản 3 đang chờ phê duyệt, When CB-Thu chấp thuận, Then lưu quyết định gắn BĐ-03/3 cùng cá nhân, phạm vi và QD-DIEM-2026.2; không sửa điểm nguồn.
- **AC-02:** Given GV-Lan là người gửi, When GV-Lan dùng vai trò phê duyệt cuối, Then từ chối theo nguyên tắc độc lập; không tạo quyết định thay cho CB-Thu.
- **AC-03:** Given màn hình người duyệt còn hiển thị phiên bản 2, When phiên bản hiện hành đã là 3, Then từ chối quyết định từ màn hình cũ và yêu cầu đọc bản 3.
- **AC-04:** Given SV063 có hoãn thi hợp lệ, When công bố bản 3, Then hiển thị chưa hoàn tất; không biến giá trị còn thiếu thành 0 hoặc tự tạo một lần thi.
- **AC-05:** Given nơi nhận đã ghi dòng kết quả của BĐ-03/3, When gửi lại do mất thông báo nhận, Then đối soát cùng khóa định danh và không tạo dòng tích lũy trùng.

Bốn lựa chọn thiết kế cần bảo vệ khi bàn giao:

1. **Quyết định gắn phiên bản bất biến:** Có thể giải thích chính xác người duyệt đã xem gì; sửa lỗi danh sách cũng tạo bản mới dù tổng của những dòng còn lại không đổi.
2. **Thẩm quyền gắn cá nhân và thời điểm:** Hai tên vai trò của GV-Lan không tạo ra hai người độc lập; quyết định phân công CB-Thu là căn cứ cho bước phê duyệt, không xóa lịch sử của GV-Lan.
3. **Trạng thái học vụ tách khỏi số điểm:** Điểm tổng 5,0 của SV052 và dữ liệu thiếu hợp lệ của SV063 có ý nghĩa khác nhau; không suy ra cả hai đều đạt hoặc đều bị điểm 0.
4. **Duyệt điểm không thay thế đăng ký:** SV085 chỉ được xét dòng điểm nếu có quyết định đăng ký hợp lệ, đã kiểm chứng tiên quyết theo CT-CNTT-K2025/1.3, lịch học và quyền nhận suất; một dòng nhập điểm không phải căn cứ cấp suất.

**Nhánh biên:** Nếu biên bản SV074 vẫn chưa hợp lệ, giữ bảng điểm ở bước cần sửa vì Minh An chỉ cho công bố toàn bộ phiên bản. Nếu hồ sơ SV063 hợp lệ và biểu diễn đúng trạng thái thì đó là ngoại lệ được phép, không phải lý do tự gán 0 để hoàn tất hồ sơ. Sau công bố, kết luận phúc khảo làm đổi điểm phải mở hồ sơ điều chỉnh theo mục 9, không sửa ngược phiên bản 3.

## 8. Những tình huống dễ làm sai trách nhiệm

### 8.1. Nhiều giảng viên cùng chấm

Hai giảng viên phụ trách hai nhóm thực hành. Mỗi người xác nhận điểm nhóm mình; giảng viên phụ trách lớp tập hợp bảng điểm.

Hệ thống cần biết thành phần nào thuộc trách nhiệm ai. Việc giảng viên phụ trách gửi bảng điểm không được xóa dấu vết người chấm nguồn. Nếu một nhóm còn thiếu xác nhận bắt buộc, không được đánh dấu cả lớp “đã đủ điểm” chỉ vì các ô đều có giá trị.

### 8.2. Người duyệt trả về nhưng không nêu việc cần sửa

Nhận xét “kiểm tra lại” không giúp giảng viên biết vấn đề ở đâu. Một yêu cầu trả về hữu ích phải chỉ ra:

- Dòng, thành phần hoặc hồ sơ đang có vấn đề.
- Điểm không phù hợp với quy tắc/căn cứ nào.
- Việc cần làm: bổ sung biên bản, xác nhận người chấm, chọn lại chính sách hoặc tính lại kết quả.
- Ai có trách nhiệm xử lý.

Người kiểm tra nên yêu cầu giải trình hoặc sửa theo căn cứ, không đặt sẵn điểm mong muốn mà không có quyết định chuyên môn hợp lệ.

### 8.3. Đổi giảng viên hoặc người phê duyệt giữa quy trình

Nếu giảng viên nghỉ hoặc trưởng bộ môn hết nhiệm kỳ:

1. Bảo toàn các thao tác và chữ xác nhận đã có.
2. Xác định quyền của người cũ còn hiệu lực ở thời điểm nào.
3. Ghi quyết định phân công người thay thế.
4. Chuyển bước đang chờ cho người mới theo phạm vi được giao.
5. Yêu cầu người mới kiểm tra phần trách nhiệm được chuyển, không giả lập chữ xác nhận của người cũ.

Phân công hiện tại thay đổi không làm lịch sử cũ trở thành vô danh. Ngược lại, một xác nhận trước đây hợp lệ không tự cấp cho người cũ quyền sửa hoặc duyệt tiếp sau khi đã hết thẩm quyền.

### 8.4. Hai người cùng thao tác

Người kiểm tra đang xem phiên bản 2, trong khi một thao tác khác tạo phiên bản 3. Quyết định “chấp thuận” từ màn hình cũ không được áp cho phiên bản mới.

Điều kiện lưu quyết định phải kiểm tra đồng thời:

- Hồ sơ vẫn ở bước mà người đó được quyền xử lý.
- Phiên bản đang chờ vẫn chính là phiên bản đã xem.
- Các điều kiện về phân công, độc lập và căn cứ áp dụng còn thỏa mãn.

Nếu không thỏa, từ chối thao tác với thông báo cần mở bản hiện hành. Không âm thầm chấp thuận dữ liệu chưa được xem.

### 8.5. Duyệt hàng loạt

Duyệt nhiều lớp cùng lúc chỉ là cách thao tác nhanh, không giảm trách nhiệm. Trước xác nhận cần cho thấy phạm vi, phiên bản, lỗi chặn và ngoại lệ của từng lớp.

Nếu 9 trong 10 lớp hợp lệ, chính sách phải xác định rõ cả lô bị giữ hay 9 lớp được xử lý riêng. Kết quả phải trả theo từng hồ sơ; không hiển thị thành công cả lô khi một phần chưa được duyệt.

## 9. Điều chỉnh sau duyệt, phúc khảo và công nhận tín chỉ

### 9.1. Chưa công bố nhưng đã phê duyệt

Ví dụ giảng viên phát hiện nhập nhầm 6,0 thành 8,0 sau khi đơn vị phê duyệt nhưng trước công bố. Không được sửa trực tiếp bản đã phê duyệt.

Theo mô hình Minh An, hồ sơ được giữ phát hành; người có thẩm quyền mở yêu cầu sửa, tạo phiên bản mới và thực hiện lại các bước chịu ảnh hưởng. Mỗi chấp thuận gắn với nội dung của một phiên bản nên không tự động được chuyển sang bản mới. Chỉ khi chính sách cho phép kế thừa một xác nhận và có quy tắc rõ ràng thì mới được làm như vậy, với dấu vết đầy đủ.

### 9.2. Đã công bố và có phúc khảo

Phúc khảo là một hồ sơ có thể dẫn đến giữ nguyên hoặc thay đổi kết quả, không phải quyền sửa điểm trực tiếp của người học hay người tiếp nhận đơn.

Luồng cần thể hiện:

```text
Kết quả đã công bố
  → yêu cầu phúc khảo hợp lệ
  → phân công xử lý theo quy chế của cơ sở
  → kết luận có thẩm quyền
  → nếu đổi điểm: tạo phiên bản điều chỉnh và duyệt theo tuyến áp dụng
  → công bố kết quả điều chỉnh, cập nhật các kết quả phụ thuộc
```

Thời hạn nộp đơn, thành phần hội đồng và thẩm quyền kết luận phải lấy từ chính sách cụ thể. Không mặc định giảng viên chấm ban đầu được tự kết luận mọi yêu cầu phúc khảo.

Nếu điểm mới ảnh hưởng điều kiện tiên quyết cho kỳ sau hoặc hồ sơ xét tốt nghiệp đang xử lý, hệ thống phải nhận diện và chuyển việc rà soát cho đơn vị chịu trách nhiệm. Không tự hủy lớp đã đăng ký hay hủy quyết định tốt nghiệp nếu chưa có quy tắc và thẩm quyền tương ứng.

### 9.3. Kết quả công nhận tín chỉ

Một người học có quyết định công nhận CSDL201 từ kết quả trước đây. Cần lưu học phần/chương trình đích, số tín chỉ được công nhận, căn cứ, người phê duyệt và cách biểu diễn trên bảng điểm theo chính sách.

Quyết định đó không trở thành một lần thi của CSDL201-261-03. Nếu nhập nhầm người này vào bảng điểm lớp, phải xử lý quan hệ đăng ký và kết quả công nhận, tránh vừa tính tín chỉ công nhận vừa tính tín chỉ học cùng một yêu cầu chương trình.

## 10. Dữ liệu cần giữ để giải trình một quyết định

Một mô hình hồ sơ tối thiểu có thể gồm:

| Nhóm dữ liệu | Thuộc tính nghiệp vụ quan trọng |
|---|---|
| Bảng điểm | Mã hồ sơ, lớp học phần, kỳ học, đơn vị quản lý, trạng thái, phiên bản hiện hành |
| Dòng kết quả | Người học, khóa, chương trình áp dụng, lần đăng ký, thành phần, lần thi, trạng thái điểm |
| Căn cứ tính | Đề cương, chính sách và phiên bản; công thức; ngưỡng; quy tắc làm tròn |
| Phiên bản gửi | Danh sách cố định, kết quả nguồn, kết quả tính, bằng chứng được tham chiếu, người gửi |
| Quyết định duyệt | Loại bước, quyết định, người thực hiện, vai trò và phạm vi tại thời điểm duyệt, phiên bản được duyệt, lý do, thời điểm |
| Phân công/ủy quyền | Căn cứ giao việc, người nhận, phạm vi, thời hạn, người thay thế nếu có |
| Điều chỉnh | Bản trước, bản sau, chênh lệch, lý do, hồ sơ phúc khảo/sửa sai, quyết định có thẩm quyền |
| Phát hành và liên thông | Phiên bản công bố, thời điểm, nơi nhận kết quả, tình trạng chuyển và đối soát |

### Những điều không được mất

- Điểm nguồn không bị thay bằng điểm tổng đã làm tròn.
- Trạng thái “chưa hoàn tất” không bị biến thành điểm 0 khi xuất dữ liệu.
- Quyết định phải gắn với phiên bản thực tế, không chỉ với mã lớp.
- Danh tính cá nhân thực hiện không bị che bởi tên vai trò chung.
- Việc sửa sau công bố không xóa quyết định và kết quả đã phát hành trước đó.
- Mã chính sách phải đi cùng phiên bản và phạm vi áp dụng, không chỉ là một liên kết luôn mở tài liệu mới nhất.

Người học chỉ xem phần kết quả được công bố của mình; giảng viên, người kiểm tra và đơn vị quản lý xem theo nhiệm vụ được giao. Nhật ký và tài liệu chấm không được mở cho toàn bộ người có tài khoản. Thời hạn lưu, quyền tải, việc ký xác nhận và hình thức bằng chứng theo quy định cụ thể của cơ sở.

## 11. Bảng kiểm nghiệm thu nghiệp vụ

| Tình huống kiểm chứng | Kết quả mong đợi |
|---|---|
| Giảng viên ngoài phân công gửi bảng điểm | Bị từ chối; không tạo vòng duyệt hợp lệ |
| Một người vừa gửi vừa dùng vai trò khác để duyệt cuối | Bị chặn theo nguyên tắc độc lập của chính sách Minh An |
| Điểm tổng đủ ngưỡng nhưng điểm cuối kỳ không đủ ngưỡng | Không kết luận đạt chỉ dựa trên tổng |
| Sinh viên hoãn thi có quyết định hợp lệ | Giữ trạng thái chưa hoàn tất, không tự gán 0 hay tính tín chỉ |
| Danh sách chờ được đưa vào tệp điểm | Không dùng duyệt điểm để tạo đăng ký chính thức |
| Người kiểm tra duyệt trên phiên bản cũ | Không áp quyết định lên phiên bản mới |
| Giảng viên sửa điểm sau một lần chấp thuận | Tạo phiên bản mới, xử lý lại các bước theo chính sách |
| Điểm thay đổi sau công bố | Có hồ sơ điều chỉnh, căn cứ, duyệt và phát hành phiên bản thay thế |
| Người học học lại | Điểm gắn đúng lần đăng ký; không ghi đè lần học trước |
| Một lần thi mới thuộc lần đăng ký đang có | Không tự tạo lần đăng ký mới; chọn kết quả theo quy tắc áp dụng |
| Công nhận tín chỉ đã có hiệu lực | Không tạo điểm thi giả hoặc tính trùng tín chỉ |
| Chuyển kết quả sang bảng điểm tích lũy thất bại | Phân biệt đã công bố với chưa đồng bộ; xử lý lại và đối soát, không tạo điểm trùng |

Bảng kiểm giúp kiểm chứng chuỗi quyết định. Nó không thay thế việc đọc quy chế, quyết định phân công và các hồ sơ học vụ của cơ sở đang phân tích.

## Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Lưu chấp thuận bằng mã lớp, không có phiên bản | Xem bảng điểm như dữ liệu luôn thay đổi; chữ ký cũ có thể bị áp lên điểm mới | Sai: duyệt CSDL201-261-03. Đúng: duyệt BĐ-03/3, kiểm tra phiên bản lúc lưu; bản 2 không duyệt được bản 3 |
| Người gửi đổi vai trò đăng nhập để duyệt cuối | Kiểm tra tên vai trò mà bỏ qua cá nhân; phá nguyên tắc độc lập của Minh An | So sánh danh tính người gửi và người duyệt; chuyển hồ sơ sang cá nhân khác có phân công hợp lệ |
| Đơn vị quản lý sửa trực tiếp điểm để hồ sơ qua bước | Nhầm quyền kiểm tra với quyền quyết định chuyên môn; mất tác giả và căn cứ sửa | Trả về đúng dòng/thành phần; nếu có quyết định điều chỉnh thì lưu người quyết định, người cập nhật, căn cứ và phiên bản mới |
| Xuất điểm hoãn thi thành 0 | Gộp giá trị thiếu với điểm số; kết luận học vụ và tín chỉ bị sai | Tách trạng thái chưa hoàn tất, liên kết quyết định hoãn; chỉ tính khi có dữ liệu và quy tắc hợp lệ |
| Cho mọi tổng từ 5,0 là đạt | Chỉ đọc tổng làm tròn, bỏ ngưỡng thành phần | Đối chiếu cả tổng lẫn ngưỡng cuối kỳ; SV052 tổng 5,0 nhưng cuối kỳ 2,5 phải là chưa đạt theo chính sách mẫu |
| Duyệt điểm cho người đang chờ hoặc ghi đè lần học cũ | Không kiểm tra tư cách đăng ký và khóa định danh; có thể hợp thức hóa suất sai hoặc mất lịch sử học lại | Kiểm tra đăng ký xác nhận và chương trình theo khóa; gắn điểm với ĐK-02/THI-01, giữ ĐK-01, chuyển sai lệch danh sách cho đơn vị đăng ký |
| Phúc khảo xong sửa đè bản đã công bố | Xem phúc khảo như quyền sửa tự do; không giải thích được kết quả cũ và nghiệp vụ bị ảnh hưởng | Lưu kết luận có thẩm quyền, tạo phiên bản điều chỉnh, duyệt lại theo tuyến rồi phát hành thay thế và đối soát ảnh hưởng |

## Bài thực hành

Các bài là những nhánh độc lập tại Minh An, dùng chính sách ở mục 3; không cộng dồn quyết định giữa các bài.

### Bài 1. Xác định trách nhiệm và kết luận điểm

Phiên bản 1 của BĐ-03 chỉ có hai dòng đã đủ căn cứ: SV041 (ĐK-01/THI-01) có điểm 8,0; 7,0; 6,0 và SV052 (ĐK-02/THI-01) có điểm 7,0; 8,0; 2,5 theo thứ tự quá trình, thực hành, cuối kỳ. GV-Lan gửi; TBM-Hải kiểm tra; CB-Thu được phân công phê duyệt; CB-Phúc khóa và công bố. Các phân công hợp lệ, các cá nhân khác nhau và không có ngoại lệ khác.

**Đầu ra:** Tính tổng trước/sau làm tròn, kết luận từng dòng; lập bảng bốn hành động với đúng cá nhân chịu trách nhiệm và phiên bản phải ghi trong quyết định. Nêu có được đổi kết quả ĐK-01 cũ của SV052 hay không.

### Bài 2. Quyết định từ màn hình cũ và người hết nhiệm vụ

Trong nhánh độc lập, CB-Thu mở BĐ-03/2 khi đang chờ đơn vị phê duyệt. Trước lúc lưu, giảng viên đã được trả về và gửi BĐ-03/3, hiện đang chờ kiểm tra chuyên môn. Phân công phê duyệt của CB-Thu đồng thời đã hết hiệu lực; chưa có phân công thay thế. Các quyết định hợp lệ trên bản 2 vẫn còn trong lịch sử.

**Đầu ra:** Quyết định nhận hay từ chối thao tác “phê duyệt” trên màn hình bản 2; chỉ ra ba điều kiện không đạt; liệt kê việc cần làm trước khi bản 3 được phê duyệt và dữ liệu lịch sử phải giữ.

### Bài 3. Điều chỉnh sau phúc khảo và ảnh hưởng học vụ

Trong nhánh độc lập, BĐ-03/3 đã công bố SV052 với tổng 5,0, cuối kỳ 2,5, chưa đạt. Hồ sơ PK-052 có kết luận hợp lệ của người có thẩm quyền nâng cuối kỳ lên 4,0; điểm quá trình 7,0 và thực hành 8,0 không đổi. Hồ sơ đăng ký kỳ sau đang chờ kiểm chứng tiên quyết CSDL201 theo CT-CNTT-K2025/1.3. Một quyết định công nhận 3 tín chỉ CSDL201 cho SV052 cũng vừa có hiệu lực, nhưng chưa có quy tắc xử lý ưu tiên khi vừa có điểm học vừa có công nhận. Giả định chính sách cho phép hồ sơ điều chỉnh được gửi vào tuyến duyệt của mục 3.

**Đầu ra:** Tính kết quả điều chỉnh; lập chuỗi từ PK-052 đến công bố bản thay thế; chỉ ra hồ sơ và đơn vị cần rà soát cho tiên quyết và tích lũy tín chỉ. Nêu điều gì không được tự suy diễn khi thiếu quy tắc ưu tiên.

### Bài 4. Tổng hợp lỗi chặn và kế hoạch gửi lại

**Đầu vào:**

Tại Minh An, giảng viên phụ trách gửi bảng điểm phiên bản 2 của CSDL201-261-03. Trưởng bộ môn chấp thuận chuyên môn. Trước khi đơn vị quản lý phê duyệt, phát hiện:

1. Điểm thực hành của SV074 được sửa từ 6,0 sang 7,0 nhưng chưa có căn cứ chấm bổ sung.
2. SV063 có quyết định hoãn thi hợp lệ nhưng tệp xuất đang ghi điểm cuối kỳ bằng 0.
3. Một người học SV085 chỉ nằm trong danh sách chờ lại có dòng điểm.
4. Người được phân công phê duyệt cuối chính là giảng viên đã gửi bảng điểm.
5. SV052 đạt tổng làm tròn 5,0, điểm cuối kỳ 2,5 và đang được gắn nhãn “đạt”.

Hãy xác định:

- Những vấn đề nào là lỗi chặn, vấn đề nào cần xác nhận lại trạng thái/hồ sơ?
- Ai chịu trách nhiệm xử lý từng vấn đề?
- Phiên bản 2 có được phê duyệt và công bố không?
- Khi sửa xong, xác nhận chuyên môn cũ có tự áp dụng cho bản mới không?
- Những dữ liệu nào phải được giữ để người học có thể được giải thích kết quả sau này?

**Đầu ra:** Một bảng vấn đề – người xử lý – điều kiện đóng vấn đề và kế hoạch tạo bản mới; kèm kết luận có cho phép công bố phiên bản 2 hay không.

<details>
<summary>Đáp án gợi ý Bài 1–4</summary>

**Bài 1:** SV041: 2,4 + 1,4 + 3,0 = 6,8, làm tròn vẫn 6,8, đạt. SV052: 2,1 + 1,6 + 1,25 = 4,95, làm tròn 5,0 nhưng chưa đạt vì 2,5 thấp hơn ngưỡng cuối kỳ 3,0. GV-Lan gửi BĐ-03/1; TBM-Hải chấp thuận chuyên môn BĐ-03/1; CB-Thu phê duyệt BĐ-03/1; CB-Phúc khóa rồi công bố chính BĐ-03/1 sau kiểm tra chuỗi duyệt. Giữ kết quả ĐK-01 trước đó của SV052, vì duyệt ĐK-02 không thay thế quy tắc chọn kết quả tích lũy.

**Bài 2:** Từ chối lưu. Ba điều kiện không đạt là phiên bản 2 không còn là bản hiện hành, hồ sơ bản 3 chưa ở bước phê duyệt và CB-Thu không còn phân công có hiệu lực. Cần ghi phân công người thay thế hợp lệ, kiểm tra lại chuyên môn bản 3 và chuyển đúng bước; người mới phải xem bản 3 trước quyết định. Giữ nội dung bản 2, quyết định trả về, các chấp thuận cũ, phân công từng thời kỳ và chênh lệch bản 3, vì thay người không xóa trách nhiệm trong quá khứ.

**Bài 3:** Tổng mới = 7,0 × 30% + 8,0 × 20% + 4,0 × 50% = 5,7; đạt cả tổng và ngưỡng cuối kỳ theo chính sách mẫu. Lưu PK-052 và kết luận, tạo BĐ-03/4 liên kết bản 3, giữ điểm cũ/mới và người cập nhật; gửi kiểm tra chuyên môn, phê duyệt độc lập, khóa, công bố thay thế rồi đối soát nơi nhận. Đơn vị đăng ký rà soát quan hệ tiên quyết kỳ sau; đơn vị quản lý chương trình/công nhận tín chỉ có thẩm quyền làm rõ cách chọn kết quả cho cùng yêu cầu CSDL201. Không tạo lần thi từ quyết định công nhận, không cộng thành 6 tín chỉ và không tự xác nhận đăng ký kỳ sau chỉ từ kết quả tính chưa được phát hành; điểm đạt không tự giải quyết thiếu quy tắc ưu tiên tích lũy.

**Bài 4:**

- **SV074:** Thiếu căn cứ bắt buộc là lỗi chặn. Người chấm/giảng viên có trách nhiệm cung cấp hoặc điều chỉnh theo hồ sơ hợp lệ; người kiểm tra chuyên môn xem lại. Không suy ra 7,0 là sai chỉ từ việc thiếu tài liệu, nhưng chưa được duyệt.
- **SV063:** Cần sửa cách biểu diễn thành chưa hoàn tất và kiểm chứng liên kết quyết định hoãn thi. Đơn vị xử lý dữ liệu cùng giảng viên/phòng đào tạo theo phân công phải đối soát tệp xuất với hồ sơ.
- **SV085:** Đơn vị phụ trách đăng ký xác minh tư cách học. Chưa có căn cứ đăng ký chính thức thì không được phát hành dòng điểm như một kết quả hợp lệ.
- **Xung đột người duyệt:** Cần người phê duyệt thay thế được giao thẩm quyền hợp lệ. Đổi tên vai trò của cùng người không giải quyết được.
- **SV052:** Sửa kết luận chưa đạt do ngưỡng cuối kỳ; bảo toàn điểm nguồn, tổng trước và sau làm tròn, lần đăng ký học lại và căn cứ tính.
- **Toàn hồ sơ:** Phiên bản 2 chưa đủ điều kiện phê duyệt. Sau xử lý, tạo và gửi bản mới; xác nhận cũ vẫn là lịch sử của phiên bản 2, không tự bao phủ nội dung đã thay đổi. Lưu chênh lệch, người xử lý, bằng chứng và các quyết định của vòng mới.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “đã nhập đủ ô điểm” và “được công bố” là hai kết luận khác nhau?
2. Điểm khác biệt giữa lần đăng ký học lại và lần thi bổ sung ảnh hưởng thế nào đến khóa định danh dòng điểm?
3. Tại sao chương trình theo khóa không thể thay thế đề cương đánh giá khi kiểm tra công thức?
4. Nếu một cá nhân có hai vai trò, hệ thống phải kiểm tra gì để bảo vệ nguyên tắc độc lập của Minh An?
5. Một phân bố điểm bất thường có cho phép người kiểm tra tự giảm điểm cả lớp không? Vì sao?
6. Khi công bố đã thành công nhưng chuyển kết quả tích lũy thất bại, có cần tạo thêm một quyết định phê duyệt giống hệt không?

<details>
<summary>Đáp án gợi ý Câu hỏi 1–6</summary>

1. Đủ ô mới phản ánh sự hiện diện dữ liệu, chưa chứng minh đúng người học, cách tính, bằng chứng và thẩm quyền. Công bố còn đòi hỏi đúng phiên bản đã khóa và chuỗi quyết định hợp lệ.
2. Học lại tạo lần đăng ký khác; thi bổ sung có thể thuộc lần đăng ký đang có theo chính sách. Vì vậy phải giữ người học, lần đăng ký và lần thi/thành phần, không chỉ mã học phần, để không ghi đè lịch sử.
3. Chương trình xác định yêu cầu theo khóa, quan hệ học phần và tiên quyết; công thức chấm lấy từ đề cương/chính sách đánh giá áp dụng. Nhầm hai căn cứ có thể làm đúng kế hoạch học nhưng sai trọng số hoặc ngưỡng điểm.
4. So sánh danh tính cá nhân người gửi với người phê duyệt cuối, cùng phạm vi và phân công đang hiệu lực. Hai vai trò không tạo ra hai người nên phải chuyển cho người khác có thẩm quyền nếu xung đột.
5. Không. Phân bố chỉ là cảnh báo cần xem xét; thay điểm cần căn cứ chuyên môn và quyết định có thẩm quyền, nếu không sẽ biến kiểm tra thành sửa điểm tùy ý.
6. Không nếu bản đã công bố và chuỗi duyệt vẫn hợp lệ, chỉ có lỗi chuyển dữ liệu. Phải gửi lại/đối soát cùng khóa phiên bản và dòng kết quả, tránh nhân đôi; chỉ duyệt lại khi có thay đổi thuộc diện cần quyết định mới.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ ghi rõ Minh An, QD-DIEM-2026.2, CT-CNTT-K2025/1.3 và đề cương áp dụng, không tự lấy bản mới nhất.
- [ ] Mỗi dòng truy được về người học, lớp học phần, kỳ học, lần đăng ký và lần thi/thành phần tương ứng.
- [ ] Người gửi, kiểm tra, phê duyệt và công bố đều có phân công còn hiệu lực đúng phạm vi tại lúc thao tác.
- [ ] Kiểm thử cùng một cá nhân đổi vai trò để duyệt cuối bản mình gửi bị chặn theo chính sách Minh An.
- [ ] Thử duyệt trên màn hình phiên bản cũ bị từ chối; bản mới phải được xem và quyết định riêng.
- [ ] SV052 tổng làm tròn 5,0 nhưng cuối kỳ 2,5 vẫn là chưa đạt; điểm nguồn và kết quả ĐK-01 được giữ.
- [ ] SV063 hoãn thi hợp lệ xuất đúng trạng thái chưa hoàn tất, không thành 0 hoặc tín chỉ đã đạt.
- [ ] Dòng danh sách chờ không được phát hành; có bằng chứng đăng ký, tiên quyết, lịch học và suất trước khi đưa vào bản mới.
- [ ] Điểm sửa có căn cứ, người quyết định, người cập nhật và bản trước/sau; hồ sơ phúc khảo không sửa đè bản đã công bố.
- [ ] Công nhận tín chỉ không tạo lần thi giả hoặc cộng trùng với cùng yêu cầu chương trình; thiếu quy tắc chọn kết quả được chuyển đúng thẩm quyền.
- [ ] Bản công bố trùng bản khóa/được duyệt; gửi lại sang tích lũy không sinh dòng trùng và có kết quả đối soát từng dòng.
- [ ] Người học chỉ xem kết quả đã công bố của mình; bằng chứng chấm và nhật ký chỉ mở cho người có nhiệm vụ phù hợp.

## Kết luận

Duyệt điểm đáng tin cậy không nằm ở số lượng nút “đồng ý”. Nó nằm ở việc mỗi quyết định gắn đúng **cá nhân có trách nhiệm, phạm vi được giao, phiên bản dữ liệu và căn cứ học vụ áp dụng**.

Giảng viên chịu trách nhiệm về kết quả chuyên môn theo phân công; đơn vị quản lý chịu trách nhiệm kiểm tra và quyết định trong thẩm quyền; bộ phận phát hành bảo đảm chỉ công bố đúng bản đã đủ điều kiện. Các trách nhiệm này liên kết nhưng không thay thế nhau.

Khi phân biệt được học phần, lớp học phần, kỳ học, lần đăng ký, lần thi và phiên bản bảng điểm, hệ thống mới có thể xử lý học lại, hoãn thi, phúc khảo và công nhận tín chỉ mà không làm mất lịch sử hoặc áp nhầm quy định giữa các khóa.

## Tài liệu tham khảo

- **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học** — Tra cứu phần đánh giá kết quả học tập và trách nhiệm xây dựng quy định của cơ sở; tìm theo số văn bản tại [cổng Bộ GDĐT](https://moet.gov.vn/). Khi áp dụng thực tế phải xác minh hiệu lực, văn bản sửa đổi và quy chế của chính cơ sở, không suy ra tuyến duyệt Minh An là tuyến bắt buộc.
- **European Commission, ECTS Users’ Guide 2015** — Tra cứu phần đánh giá, công nhận kết quả và minh bạch thông tin học tập để kiểm tra căn cứ đánh giá và cách sử dụng kết quả; tìm tên tài liệu tại [European Education Area](https://education.ec.europa.eu/). Không dùng ECTS để mặc định chức danh phê duyệt trong một cơ sở Việt Nam.
- **NIST, SP 800-53 Revision 5, Security and Privacy Controls for Information Systems and Organizations** — Tra cứu AC-5 về phân tách trách nhiệm và AU-3 về nội dung bản ghi kiểm toán, phục vụ kiểm chứng cá nhân/phạm vi và bằng chứng quyết định; tài liệu tại [NIST Computer Security Resource Center](https://csrc.nist.gov/). Đây là tham chiếu thiết kế kiểm soát, không phải quy chế học vụ.
- **1EdTech Consortium, OneRoster 1.2, Gradebook Service** — Tra cứu định danh lớp, hạng mục và kết quả khi đối soát dữ liệu điểm giữa các hệ thống tại [1EdTech](https://www.1edtech.org/). Chuẩn trao đổi không quyết định người có thẩm quyền duyệt; tuyến duyệt và chính sách phiên bản vẫn do cơ sở quy định.
