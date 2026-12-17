# Chuyển ngành, chuyên ngành và chương trình đào tạo

> **Trọng tâm bài học:** Phân tích một quyết định chuyển lộ trình từ nguồn sang đúng phiên bản chương trình đích áp dụng cho khóa, rồi kiểm chứng việc công nhận kết quả và quyền đăng ký. **Nguyên tắc cốt lõi:** Giữ nguyên sự kiện học tập gốc, tách ngày phê duyệt khỏi ngày hiệu lực và chỉ thay đổi quyền, tín chỉ, học phí theo căn cứ của cơ sở cùng phiên bản chính sách cụ thể.

## Mục tiêu học tập

- Phân biệt chuyển ngành, đổi chuyên ngành, đổi phiên bản chương trình và sửa sai dữ liệu ngành.
- Xác định chương trình nguồn, chương trình đích, khóa áp dụng và các mốc hiệu lực của một quyết định chuyển.
- Lập bảng công nhận có truy vết tới lần đăng ký, lần thi và kết quả chính thức, không tính trùng tín chỉ.
- Kiểm chứng tiên quyết, trùng lịch, sức chứa và danh sách chờ sau chuyển bằng các kiểm tra độc lập.
- Thiết kế kết quả xử lý cho học lại, phúc khảo và chạy lại tác vụ áp dụng mà vẫn giữ được lịch sử.

## 1. Thay đổi lộ trình học, không chỉ thay đổi một nhãn

Chuyển ngành có thể làm thay đổi chuẩn đầu ra, các học phần phải tích lũy, điều kiện tiên quyết, đơn vị quản lý và thời điểm đủ điều kiện tốt nghiệp. Chuyển chuyên ngành có thể chỉ thay đổi một nhóm học phần trong cùng ngành. Đổi phiên bản chương trình lại có thể giữ nguyên tên ngành nhưng thay đổi số tín chỉ, cấu trúc khối kiến thức hoặc cách công nhận kết quả cũ.

Vì vậy, nghiệp vụ không nên được mô tả bằng một thao tác “sửa ngành hiện tại”. Đầu ra cần có là một **quyết định thay đổi lộ trình có hiệu lực theo thời gian**, đi kèm chương trình đích được chỉ rõ, cách xử lý kết quả đã học và các đăng ký đang tồn tại.

Trong phạm vi phân tích quản lý đào tạo, thay đổi này nối quản lý trạng thái học tập với xây dựng chương trình, đăng ký học phần, xếp lịch, điểm, học phí và xét tốt nghiệp. Bài học tập trung vào những quan hệ đó, không trình bày lại các kỹ thuật BA cơ bản.

> Mọi quy tắc, mã chính sách, cơ sở đào tạo và con số trong tình huống dưới đây đều là giả định học tập. Không xem đây là quy định chung của các trường hoặc hướng dẫn áp dụng pháp luật.

## 2. Phân biệt các đối tượng trước khi mô tả quy trình

| Đối tượng | Ý nghĩa nghiệp vụ | Điều không nên suy ra |
|---|---|---|
| Ngành đào tạo | Phạm vi đào tạo dẫn tới một bộ yêu cầu và văn bằng tương ứng theo cấu trúc của cơ sở | Đổi ngành không mặc nhiên xóa kết quả cũ hoặc làm sinh viên được nhận một suất lớp mới |
| Chuyên ngành hoặc hướng chuyên sâu | Nhánh chuyên môn nằm trong cấu trúc ngành mà cơ sở công bố | Không mặc định mọi trường đều có cùng cấp chuyên ngành hoặc cùng cách ghi nhận trên văn bằng |
| Chương trình đào tạo | Tập yêu cầu cần hoàn thành: học phần, khối kiến thức, chuẩn đầu ra và điều kiện liên quan | Cùng tên chương trình không có nghĩa là cùng yêu cầu |
| Phiên bản chương trình | Bộ yêu cầu được định danh, phê duyệt và áp dụng trong một phạm vi cụ thể | Phiên bản mới nhất không tự động thay thế phiên bản đang áp dụng cho mọi sinh viên |
| Khóa tuyển sinh | Nhóm gắn với đợt hoặc năm tuyển sinh theo mô hình của cơ sở | Chuyển ngành không tự động biến sinh viên khóa 2025 thành người nhập học khóa 2026 |
| Lộ trình áp dụng của sinh viên | Quan hệ giữa sinh viên, ngành/chuyên ngành, chương trình phiên bản, ngày bắt đầu và ngày kết thúc áp dụng | Không nên chỉ lưu một mã chương trình hiện tại rồi ghi đè lịch sử |
| Quyết định chuyển | Căn cứ phê duyệt thay đổi, phạm vi chuyển, thời điểm hiệu lực và điều kiện kèm theo | Hồ sơ được duyệt chưa chắc đã có hiệu lực ngay |

Hai chương trình có thể dùng chung học phần nhưng phân loại học phần khác nhau. Một học phần từng là bắt buộc ở chương trình nguồn có thể chỉ được tính vào nhóm tự chọn ở chương trình đích. Bởi vậy, “đã đạt” và “đã đáp ứng yêu cầu của chương trình đích” là hai kết luận khác nhau.

### 2.1. Các khái niệm phải giữ riêng trong mọi tình huống

- **Học phần**: đơn vị kiến thức có mã, số tín chỉ và yêu cầu học thuật.
- **Lớp học phần**: một lần tổ chức giảng dạy học phần, có kỳ học, lịch, giảng viên và sức chứa.
- **Kỳ học**: khoảng tổ chức đào tạo dùng để mở lớp, đăng ký, đánh giá và ghi nhận kết quả.
- **Lần đăng ký**: một giao dịch học tập cụ thể của sinh viên vào lớp học phần; có thể được chấp nhận, rút, hủy hoặc hoàn tất theo chính sách.
- **Lần thi**: một lần tham gia đánh giá cụ thể gắn với quá trình học tập; không được tạo lại hoặc xóa đi chỉ vì đổi ngành.

Ví dụ: học phần Cơ sở dữ liệu không phải là lớp Cơ sở dữ liệu sáng thứ Hai của học kỳ 1. Việc chuyển ngành không được sửa lần đăng ký của lớp cũ thành lần đăng ký một lớp khác, cũng không được đổi điểm của lần thi cũ để phù hợp chương trình đích.

## 3. Phân loại thay đổi để xác định đúng phạm vi

| Loại thay đổi | Câu hỏi quyết định | Tác động thường cần xem xét |
|---|---|---|
| Chuyển ngành trong cùng cơ sở | Có được chuyển sang ngành đích, theo điều kiện và chỉ tiêu nào? | Đầu vào, chương trình áp dụng, công nhận kết quả, đơn vị quản lý, học phí |
| Đổi chuyên ngành trong cùng ngành | Đã học các học phần nền và các học phần chuyên sâu nào? | Khối chuyên sâu, đồ án, thực tập, hướng dẫn và kế hoạch mở lớp |
| Đổi chương trình hoặc phiên bản | Sinh viên nào thuộc phạm vi chuyển tiếp? | Bảng chuyển đổi, học phần thay thế, số tín chỉ còn thiếu, chuẩn đầu ra |
| Chuyển cơ sở, hình thức hoặc trình độ đào tạo | Đây còn là nghiệp vụ chuyển nội bộ hay cần một quy trình tiếp nhận khác? | Thẩm quyền, hồ sơ nguồn, điều kiện tiếp nhận và chính sách riêng |

Bài này dùng chuyển nội bộ trong một cơ sở làm trục chính. Không tự gộp chuyển trường, học song ngành, học đồng thời hai chương trình hoặc điều chỉnh thông tin do nhập sai vào cùng quy trình.

Đặc biệt, **chuyển ngành** khác với **sửa sai dữ liệu ngành**. Sửa sai cần căn cứ chứng minh dữ liệu cũ được ghi nhầm; chuyển ngành tạo ra một thay đổi thật trong lịch sử học tập. Hai nghiệp vụ có lý do, thẩm quyền và cách thể hiện lịch sử khác nhau.

## 4. Neo quy tắc vào cơ sở, phiên bản chính sách và khóa

Một yêu cầu chuyển phải xác định ít nhất:

1. Cơ sở đào tạo và đơn vị có thẩm quyền.
2. Ngành, chuyên ngành và chương trình phiên bản nguồn.
3. Ngành, chuyên ngành và chương trình phiên bản đích.
4. Khóa tuyển sinh gốc và nhóm áp dụng của chương trình đích.
5. Phiên bản chính sách chuyển ngành/chương trình.
6. Phiên bản bảng công nhận, chuyển đổi hoặc thay thế học phần.
7. Ngày nộp, ngày chốt dữ liệu xét, ngày quyết định và thời điểm hiệu lực.
8. Kỳ học đầu tiên được đăng ký theo chương trình đích.
9. Phạm vi các ngoại lệ được duyệt riêng, nếu có.

Không đủ thông tin nếu hồ sơ chỉ ghi “chuyển sang ngành Khoa học dữ liệu, áp dụng quy định hiện hành”. “Hiện hành” có thể thay đổi trong khi hồ sơ đang được xét. Cần lưu mã phiên bản và căn cứ xác định phiên bản nào được áp dụng.

### 4.1. Ba nhóm thời điểm dễ bị trộn lẫn

| Thời điểm | Ý nghĩa | Ví dụ câu hỏi |
|---|---|---|
| Thời điểm dữ liệu được chốt để xét | Mốc lấy điểm, tình trạng học vụ và các điều kiện đầu vào | Điểm phúc khảo công bố sau mốc này có làm xét lại không? |
| Thời điểm ra quyết định | Khi người có thẩm quyền phê duyệt hoặc từ chối | Điều kiện nào phải kiểm tra lại trước khi ký? |
| Thời điểm hiệu lực | Khi quan hệ chương trình mới bắt đầu chi phối các nghiệp vụ được quy định | Đăng ký học phần trước ngày này được xét theo chương trình nào? |

Ngày nhập quyết định vào hệ thống có thể khác cả ba mốc. Cần lưu riêng ngày ghi nhận và người ghi nhận, thay vì lấy thời gian nhập liệu thay cho ngày hiệu lực.

Nếu quyết định có hiệu lực hồi tố, hệ thống không nên âm thầm viết lại toàn bộ các nghiệp vụ đã hoàn tất. Phải chỉ ra phạm vi cần tính lại, các quyết định bị ảnh hưởng và thẩm quyền chấp thuận. Tình huống hồi tố cần một luồng xử lý riêng có kiểm soát.

### 4.2. Không xây sẵn những “quy định chung” chưa được xác nhận

Các điều kiện sau là câu hỏi cần cơ sở cung cấp chính sách, không phải điều kiện mặc định:

- Có được chuyển trong năm đầu, năm cuối hoặc sau một số kỳ nhất định không?
- Được chuyển bao nhiêu lần, giữa những nhóm ngành nào?
- Cần ngưỡng kết quả học tập, tiêu chí đầu vào hoặc điều kiện sức khỏe nào?
- Cảnh báo học vụ, nợ học phí hoặc đang bảo lưu ảnh hưởng tới bước nào?
- Chỉ tiêu chuyển ngành là chỉ tiêu theo ngành, theo khóa hay theo chương trình?
- Thời hạn hoàn thành chương trình có giữ nguyên, tính lại hay chỉ được gia hạn khi có quyết định riêng?
- Điều kiện học bổng, tài trợ hoặc cam kết liên quan có cần xem xét riêng không?

Nếu một phiên bản chính sách không mô tả trường hợp cần xử lý, kết quả đúng là đưa hồ sơ tới bước xin quyết định hoặc làm rõ, không tự bổ sung quy tắc bằng suy đoán.

## 5. Vòng đời hồ sơ và thời điểm thay đổi lộ trình

Có thể mô hình hóa một vòng đời tham chiếu như sau:

```mermaid
flowchart TD
    A["Nháp hồ sơ chuyển"] --> B["Đã nộp hồ sơ"]
    B --> C["Kiểm tra điều kiện và khả năng tiếp nhận"]
    C -->|Thiếu hồ sơ| D["Yêu cầu bổ sung"]
    D --> B
    C -->|Đủ hồ sơ| E["Thẩm định chương trình đích và công nhận"]
    E -->|Không đạt| F["Từ chối có lý do"]
    E -->|Được phê duyệt| G["Chờ mốc hiệu lực"]
    G -->|Đến mốc hiệu lực| H["Áp dụng lộ trình và xử lý tác động"]
    H --> I["Đối soát chương trình, tín chỉ, đăng ký và phí"]
    I -->|Còn lỗi| J["Khắc phục có kiểm soát"]
    J --> I
    I -->|Đạt| K["Đã áp dụng và đối soát"]
```

“Rút hồ sơ”, “quyết định bị thu hồi” và “khắc phục áp dụng lỗi” là các nhánh khác nhau, không phải cùng một trạng thái “hủy”.

### 5.1. Các bước có ý nghĩa nghiệp vụ

**Bước 1: Tiếp nhận yêu cầu.** Sinh viên chọn đích chuyển và nhận thông tin dự kiến về điều kiện, kết quả được công nhận, học phần cần bổ sung, học phí và thời hạn. Bản dự kiến phải được ghi rõ là dự kiến, không phải quyết định cuối cùng.

**Bước 2: Kiểm tra khả năng tiếp nhận.** Phòng đào tạo kiểm tra hồ sơ, chương trình đích có áp dụng cho trường hợp này không và còn chỉ tiêu chuyển hay không. Khoa đích thẩm định yêu cầu chuyên môn theo chính sách.

**Bước 3: Lập phương án chuyển đổi.** Kết quả học tập được đối chiếu với từng yêu cầu của chương trình đích. Phương án nêu cả phần được công nhận và phần không được công nhận, thay vì chỉ đưa ra tổng số tín chỉ.

**Bước 4: Chốt và phê duyệt.** Người có thẩm quyền phê duyệt đích chuyển, phiên bản chương trình, bảng chuyển đổi, mốc hiệu lực và ngoại lệ. Nếu dữ liệu đã thay đổi sau lần thẩm định, phải xác định dữ liệu nào cần xét lại trước khi ký.

**Bước 5: Áp dụng tại mốc hiệu lực.** Kết thúc khoảng áp dụng của lộ trình nguồn, mở khoảng áp dụng của lộ trình đích và ghi nhận các quyết định công nhận tương ứng. Việc đăng ký lớp, thay đổi công nợ hay cấp quyền truy cập liên quan được xử lý bằng nghiệp vụ riêng theo phạm vi quyết định.

**Bước 6: Đối soát kết quả áp dụng.** Kiểm tra sinh viên đang gắn đúng chương trình, tiến độ tích lũy phản ánh đúng, đăng ký liên quan được phân loại và các đơn vị đã nhận được kết quả. Không báo hồ sơ “đã áp dụng” nếu một phần bắt buộc vẫn còn lỗi chưa được kiểm soát.

### 5.2. Phê duyệt không đồng nghĩa với hoàn tất mọi tác động

Hồ sơ đã duyệt nhưng chưa tới ngày hiệu lực không được làm mất quyền học ở chương trình nguồn sớm hơn quy định. Ngược lại, đến ngày hiệu lực mà xử lý thất bại thì không thể coi việc ký quyết định là bằng chứng mọi phân hệ đã đồng bộ xong.

Cần tách:

- Trạng thái pháp lý/nghiệp vụ của quyết định.
- Trạng thái lộ trình đang áp dụng.
- Trạng thái xử lý công nhận tín chỉ.
- Trạng thái điều chỉnh đăng ký, tài chính và quyền liên quan.

Một trạng thái duy nhất “đã chuyển” thường che khuất các trường hợp mới hoàn thành một phần.

## 6. Công nhận kết quả: ba lớp không được nhập làm một

### 6.1. Kết quả gốc, quyết định công nhận và phân bổ vào yêu cầu

**Kết quả gốc** mô tả điều đã xảy ra: học phần, lần đăng ký, lần thi, điểm chính thức, số tín chỉ, kỳ học, cơ sở cấp kết quả và lịch sử điều chỉnh.

**Quyết định công nhận** kết luận kết quả nào đủ điều kiện tương đương hoặc thay thế yêu cầu nào theo một phiên bản quy tắc. Kết luận có thể là công nhận đầy đủ, công nhận theo tổ hợp, cần bổ sung hoặc không công nhận.

**Phân bổ vào chương trình đích** cho biết phần được công nhận đang đáp ứng khối bắt buộc, tự chọn, chuẩn đầu ra hay điều kiện khác. Một kết quả được công nhận chưa chắc được cộng thêm vào tổng tốt nghiệp nếu đã được sử dụng để đáp ứng một yêu cầu khác bị cấm tính trùng.

Ví dụ, học phần 4 tín chỉ ở nguồn tương đương học phần 3 tín chỉ ở đích không có nghĩa sinh viên tự động được cộng thêm 1 tín chỉ tự chọn. Cần quy tắc xác định tín chỉ đạt ở nguồn, tín chỉ được công nhận ở đích và phần chênh lệch được xử lý thế nào.

### 6.2. Những cấu trúc chuyển đổi phải dự liệu

| Cấu trúc | Ví dụ | Điều cần làm rõ |
|---|---|---|
| Một học phần nguồn thay một học phần đích | Toán A thay Toán nền tảng | Điểm tối thiểu, độ mới của kết quả, cách tính điểm |
| Nhiều học phần nguồn thay một học phần đích | Lý thuyết và thực hành thay một học phần tích hợp | Phải đạt đủ tổ hợp nào, cách quy đổi kết quả |
| Một học phần nguồn đáp ứng nhiều yêu cầu | Học phần tích hợp có nhiều cấu phần | Có cho phép không, tín chỉ và khối yêu cầu có bị tính trùng không |
| Công nhận vào một nhóm tự chọn | Học phần nguồn không có mã tương đương trực tiếp | Nhóm nào nhận, tối đa bao nhiêu tín chỉ, còn giới hạn nhóm con không |
| Công nhận có điều kiện bổ sung | Đạt phần lý thuyết nhưng thiếu nội dung thực hành | Phần bổ sung có phải lần đăng ký riêng và có điểm riêng không |
| Chỉ ghi nhận hoàn thành điều kiện | Một yêu cầu không đưa vào tổng tín chỉ học thuật | Hiển thị ở đâu, có tham gia tính điểm trung bình không |

Không suy ra tính tương đương chỉ từ tên học phần. Hai học phần cùng tên có thể khác đề cương, khối lượng hoặc yêu cầu đánh giá. Quan hệ tương đương cũng không mặc định hai chiều hoặc có tính bắc cầu.

### 6.3. Học lại, cải thiện điểm và phúc khảo

Một học phần có thể có nhiều lần đăng ký và nhiều lần thi. Cần xác định chính sách chọn kết quả dùng để xét: lần gần nhất, kết quả cao nhất, một kết quả hợp lệ cụ thể hay quy tắc khác. Không được tự chọn điểm thuận lợi nhất cho sinh viên.

Khi điểm đang phúc khảo:

1. Ghi rõ kết quả đang có hiệu lực tại mốc xét.
2. Xác định có tạm dừng, công nhận có điều kiện hay xét theo điểm hiện tại.
3. Liên kết hồ sơ chuyển với kết quả có thể thay đổi.
4. Khi có quyết định sửa điểm, đánh giá lại đúng các kết luận bị ảnh hưởng.
5. Lưu quyết định điều chỉnh công nhận mới; không xóa dấu vết kết luận trước.

Nếu sinh viên được yêu cầu học lại, cần phân biệt học lại học phần nguồn, học học phần đích chưa được công nhận và học phần bổ sung. Ba lựa chọn này có thể khác về học phí, điều kiện tiên quyết và cách tính tiến độ.

## 7. Đăng ký đang tồn tại và quyền đăng ký sau khi chuyển

Mỗi lần đăng ký liên quan phải được phân loại thay vì xử lý đồng loạt.

| Tình trạng | Câu hỏi khi chuyển | Kết quả xử lý có thể có theo chính sách |
|---|---|---|
| Đã hoàn tất học phần | Kết quả có được công nhận không? | Giữ kết quả gốc; tạo kết luận công nhận riêng |
| Đang học ở nguồn | Có được học hết và công nhận sau không? | Giữ nguyên, cho rút có kiểm soát hoặc xử lý ngoại lệ |
| Đã đăng ký kỳ sau | Đăng ký còn phù hợp chương trình đích không? | Giữ nếu hợp lệ; đề nghị thay; hủy theo căn cứ và ghi nhận tác động phí |
| Đang ở danh sách chờ | Điều kiện và thứ tự chờ có còn hiệu lực không? | Giữ, xét lại hoặc chấm dứt theo quy tắc đã công bố |
| Đã có lịch thi | Chuyển có ảnh hưởng quyền dự thi không? | Giữ quyền hoặc điều chỉnh có căn cứ, không xóa lần thi để “dọn dữ liệu” |

### 7.1. Điều kiện tiên quyết phải theo chương trình áp dụng

Giả sử ngành nguồn cho đăng ký Phân tích dữ liệu sau khi đạt Lập trình cơ bản, còn chương trình đích yêu cầu thêm Cơ sở dữ liệu. Một đăng ký mới sau mốc chuyển phải được kiểm tra theo đúng chương trình đích và phiên bản quy tắc tương ứng.

Nếu Cơ sở dữ liệu ở nguồn đã đạt nhưng chưa được công nhận ở đích, cần biết chính sách có cho dùng kết quả gốc trực tiếp để thỏa tiên quyết hay phải có quyết định công nhận trước. Không tự đồng nhất hai cách này.

Trường hợp đã đăng ký hợp lệ trước ngày chuyển nhưng sau đó không đủ điều kiện theo chương trình đích cần quy tắc chuyển tiếp riêng. Hệ thống không nên tự hủy mà không có căn cứ và không thông báo tác động.

### 7.2. Trùng lịch, suất cuối và danh sách chờ là ba kiểm tra độc lập

Đủ điều kiện chuyển ngành không có nghĩa là đủ điều kiện vào một lớp học phần:

- **Trùng lịch:** kiểm tra với toàn bộ lịch còn hiệu lực, kể cả lớp nguồn được phép tiếp tục học. Học phần tương đương không tự làm biến mất lịch cũ.
- **Tranh suất cuối:** quyết định chuyển không phải là giao dịch giữ chỗ. Tại thời điểm chấp nhận đăng ký, sức chứa phải được kiểm tra và giữ suất theo một kết quả duy nhất có thể đối soát.
- **Danh sách chờ:** phải có quy tắc về ưu tiên, thời hạn phản hồi và thời điểm kiểm tra lại điều kiện. Chuyển chuyên ngành không tự động đưa sinh viên lên đầu hàng.

Nếu hai sinh viên cùng đủ điều kiện và cùng xin suất cuối, chỉ một lần đăng ký được xác nhận vào lớp; người còn lại nhận kết quả hết chỗ hoặc chờ theo chính sách. Không được đánh dấu cả hai đã có chỗ rồi mới đẩy một người ra bằng thao tác thủ công không có căn cứ.

Chỉ tiêu tiếp nhận chuyển ngành và sức chứa lớp học phần là hai nguồn lực khác nhau. Còn chỉ tiêu ngành không bảo đảm còn lớp; còn lớp cũng không chứng minh ngành được phép tiếp nhận thêm người.

## 8. Mô hình dữ liệu nghiệp vụ tối thiểu

Mô hình cần trả lời được “sinh viên chịu yêu cầu nào ở một thời điểm” và “vì sao một kết quả được dùng cho yêu cầu đó”.

| Nhóm hồ sơ | Thông tin cốt lõi |
|---|---|
| Yêu cầu chuyển | Sinh viên, nguồn, đích, lý do, ngày nộp, hồ sơ bổ sung và trạng thái xét |
| Kết quả thẩm định | Mốc dữ liệu, điều kiện đã kiểm tra, phiên bản chính sách, người thẩm định và kết luận |
| Quyết định | Số quyết định, thẩm quyền, ngày ký, ngày hiệu lực, phạm vi và ngoại lệ |
| Lịch sử áp dụng chương trình | Chương trình phiên bản, khóa/nhóm áp dụng, khoảng hiệu lực và quyết định làm căn cứ |
| Kết quả gốc | Học phần, lần đăng ký, lần thi, kết quả chính thức và lịch sử sửa điểm |
| Công nhận kết quả | Kết quả nguồn, yêu cầu đích, bảng chuyển đổi phiên bản, số tín chỉ được nhận và cách xử lý điểm |
| Xử lý tác động | Các đăng ký, khoản phí, quyền học tập cần điều chỉnh; kết quả và lỗi còn tồn tại |

### 8.1. Các bất biến cần giữ

- Trong phạm vi một lộ trình chính, không có hai chương trình cùng chi phối một khoảng thời gian nếu mô hình không cho phép học đồng thời.
- Không có khoảng trống chương trình ngoài chủ đích của quyết định.
- Mỗi bản ghi công nhận truy được tới kết quả nguồn và căn cứ được duyệt.
- Không công nhận vượt phạm vi yêu cầu đích hoặc tính tín chỉ trùng khi chính sách cấm.
- Không sửa lịch sử lần đăng ký và lần thi chỉ để khớp chương trình mới.
- Chạy lại việc áp dụng cùng một quyết định không tạo thêm một lộ trình, thêm tín chỉ hoặc thêm khoản phí.
- Quyết định bị thu hồi không làm biến mất lịch sử đã xảy ra trong thời gian quyết định có hiệu lực.

Hai hồ sơ chuyển cùng mở cho một sinh viên cần được kiểm soát theo phạm vi lộ trình. Có thể cho phép nộp nhiều nguyện vọng nếu chính sách cho phép, nhưng không được áp dụng đồng thời hai quyết định đích mâu thuẫn. Khi một hồ sơ đã áp dụng, hồ sơ còn lại phải được xét lại trên nguồn hiện tại, không tiếp tục sử dụng ảnh chụp dữ liệu cũ.

### 8.2. Sửa lỗi áp dụng khác với thu hồi quyết định

Nếu quyết định đúng nhưng hệ thống gắn nhầm phiên bản chương trình, cần khắc phục lỗi áp dụng và đối soát các tác động phát sinh.

Nếu cơ quan có thẩm quyền thu hồi quyết định, cần một quyết định mới quy định hiệu lực và cách xử lý kết quả, đăng ký, học phí đã phát sinh. Không chỉ đặt lại ngành cũ bằng cách ghi đè. Nếu sinh viên đã học một học phần của chương trình đích, kết quả đó vẫn là một sự kiện học tập thật cần được xử lý tiếp.

## 9. Các tác động ngoài học thuật

### 9.1. Học phí và công nợ

Chuyển chương trình có thể làm thay đổi đơn giá, nhóm học phí, mức hỗ trợ hoặc cách thu theo kỳ. Cần xác định rõ căn cứ phát sinh của từng khoản: thời điểm đăng ký, thời điểm học, chương trình áp dụng hay quyết định riêng.

Không mặc định:

- Được hoàn toàn bộ học phí nguồn.
- Bị tính lại mọi học kỳ đã kết thúc theo giá của chương trình đích.
- Công nhận tín chỉ đồng nghĩa với miễn mọi khoản phí.
- Nợ cũ tự biến mất hoặc được chuyển sang một người chịu trách nhiệm khác.

Các khoản đã thu, miễn giảm, hoàn hoặc điều chỉnh phải có giao dịch và căn cứ riêng. Phương án học thuật được chấp thuận không đồng nghĩa bộ phận tài chính đã hoàn tất điều chỉnh.

### 9.2. Tiến độ và tốt nghiệp

Sau chuyển, báo cáo cần hiển thị riêng:

- Kết quả học tập đã đạt ở nguồn.
- Kết quả được công nhận cho chương trình đích.
- Yêu cầu còn thiếu theo từng khối và chuẩn đầu ra.
- Các học phần dự kiến học tiếp cùng điều kiện tiên quyết.
- Thời hạn học tập đang áp dụng và căn cứ thay đổi, nếu có.

Không thể kết luận sinh viên chỉ cần học thêm 3 tín chỉ nếu tổng còn thiếu là 3 nhưng đó là học phần chỉ mở mỗi năm một lần, còn tiên quyết chưa đạt hoặc còn thiếu điều kiện thực tập. “Tín chỉ còn thiếu” và “thời gian có thể tốt nghiệp” không phải cùng một đại lượng.

## 10. Sản phẩm mẫu: từ Công nghệ thông tin sang Khoa học dữ liệu

### 10.1. Dữ kiện và chính sách giả định

Cơ sở đào tạo giả định **Học viện Minh Hải** xử lý hồ sơ của sinh viên An, khóa tuyển sinh **K2025**:

- Nguồn: ngành Công nghệ thông tin, chương trình **CNTT-K2025.v1**.
- Đích: ngành Khoa học dữ liệu, chương trình **KHDL-K2025.v2**, được phê duyệt áp dụng cho trường hợp chuyển của khóa K2025.
- Chính sách chuyển: **MH-CHUYEN-2026.2**; bảng công nhận: **MH-CN-CNTT-KHDL-2026.1**.
- Ngày nộp: 12/02/2027; dữ liệu xét chốt ngày 18/02/2027.
- Quyết định ký ngày 20/02/2027, hiệu lực từ 01/03/2027, đầu kỳ học đích trong lịch giả định của học viện.
- Chính sách dùng dữ liệu tại mốc chốt; trước khi ký phải kiểm tra lại tình trạng học tập và chỉ tiêu tiếp nhận. Kết quả phúc khảo công bố sau mốc chốt được xét bằng quyết định công nhận điều chỉnh.
- Kết quả ở bảng dưới là chính thức tại mốc chốt. Không có lần học lại khác cần chọn kết quả.
- Bảng công nhận quy định các học phần được nhận theo số tín chỉ đích như bảng, không tính trùng; Giáo dục thể chất chỉ là điều kiện hoàn thành, không cộng vào tín chỉ học thuật.
- Chuyển chương trình không tự tạo suất lớp, không xóa lịch sử và không tự kéo dài thời hạn học tập.

An giữ thông tin khóa tuyển sinh K2025. Việc áp dụng KHDL-K2025.v2 phải được lưu với căn cứ của quyết định, không suy ra chỉ từ tên khóa.

### 10.2. Bảng đối chiếu kết quả

| Học phần nguồn | Tín chỉ nguồn | Kết quả tại mốc chốt | Yêu cầu đích | Quy tắc giả định | Ghi nhận ở đích |
|---|---:|---|---|---|---:|
| MATH101 – Toán nền tảng | 3 | B | MA110, bắt buộc | Đạt từ C trở lên | 3 tín chỉ học thuật |
| PROG101 – Lập trình cơ bản | 3 | B+ | CS110, bắt buộc | Đạt từ C trở lên | 3 tín chỉ học thuật |
| DB101 – Cơ sở dữ liệu | 3 | C | DS210, bắt buộc | Cần từ B trở lên | 0 |
| EN101 – Tiếng Anh 1 | 3 | B | EN110, bắt buộc | Đạt từ C trở lên | 3 tín chỉ học thuật |
| PE101 – Giáo dục thể chất | 2 | Đạt | PE110, điều kiện hoàn thành | Được công nhận khi đạt | 2 tín chỉ điều kiện |

Đối với riêng năm học phần này:

- Ở nguồn, An đã đạt **12 tín chỉ học thuật và 2 tín chỉ điều kiện**.
- Ở đích, An được ghi nhận **9 tín chỉ học thuật và 2 tín chỉ điều kiện**.
- DS210 chưa được đáp ứng. Chênh lệch học thuật trong bảng là **3 tín chỉ**, không phải toàn bộ số tín chỉ còn thiếu để tốt nghiệp.
- DB101 vẫn là kết quả đạt ở nguồn. Không được đổi trạng thái thành “trượt” chỉ vì chưa đủ ngưỡng công nhận ở đích.
- PE110 không được cộng vào 9 tín chỉ học thuật để báo thành 11 tín chỉ học thuật. Báo cáo có thể thể hiện tổng 11 tín chỉ được ghi nhận trong phạm vi bảng, nhưng phải tách rõ hai loại.

### 10.3. Phúc khảo làm thay đổi căn cứ công nhận

Ngày 25/02/2027, kết quả phúc khảo DB101 được công bố, nâng điểm chính thức từ C lên B. Theo chính sách giả định, kết quả này không tự sửa bản thẩm định đã chốt ngày 18/02.

Cách xử lý:

1. Lưu quyết định sửa điểm và liên kết với đúng kết quả DB101, lần đăng ký và lần thi liên quan.
2. Mở xét công nhận điều chỉnh cho DS210 theo bảng MH-CN-CNTT-KHDL-2026.1.
3. Chỉ sau khi quyết định công nhận điều chỉnh có hiệu lực, DS210 mới được đánh dấu đã đáp ứng.
4. Khi đó, trong phạm vi bảng, An có **12 tín chỉ học thuật và 2 tín chỉ điều kiện** được ghi nhận ở đích.
5. Giữ dấu vết kết luận ban đầu chưa công nhận và lý do thay đổi. Không cộng thêm 3 tín chỉ lần thứ hai khi chạy lại tác vụ.

Điểm được công nhận có được đưa vào điểm trung bình chương trình đích hay chỉ ghi đạt là một quy tắc khác. Tình huống này chưa quy định cách tính điểm trung bình nên không được tự tính hoặc tự chuyển thang điểm.

### 10.4. Đăng ký lớp sau chuyển

Giả sử kỳ học mới mở lớp **ML301-A** của học phần Học máy ứng dụng:

- Tiên quyết theo KHDL-K2025.v2: CS110 và DS210 đã được đáp ứng bằng kết quả hoặc công nhận hợp lệ.
- Lớp có đúng một suất còn lại.
- Một sinh viên khác cũng đủ điều kiện và cùng đăng ký.
- An có một lớp nguồn được phép tiếp tục học, lịch sáng thứ Ba; ML301-A cũng học sáng thứ Ba cùng khung giờ.
- Chính sách giả định không cho trùng lịch và chỉ đưa vào danh sách chờ khi đủ điều kiện học thuật, không trùng lịch.

Tại lúc An chưa có công nhận điều chỉnh DS210 có hiệu lực, đăng ký không đạt tiên quyết. Sau khi có công nhận, An vẫn vướng trùng lịch. Hai kết quả này không được thay bằng thông báo chung “không đăng ký được vì chuyển ngành”.

Nếu An xử lý xong xung đột bằng một thay đổi đăng ký được phép và không còn vi phạm nào khác, hệ thống mới xét còn suất tại thời điểm chấp nhận. Việc ký quyết định chuyển trước người kia không tạo ưu tiên trong tranh suất cuối. Nếu suất đã hết, An có thể vào danh sách chờ theo chính sách; không được hứa chắc rằng An sẽ có chỗ khi một người khác rút.

### 10.5. Sản phẩm đầu ra: phiếu kết quả áp dụng và bảng quyết định

Phiếu dưới đây là đầu ra nghiệp vụ của hồ sơ An, chỉ bao phủ phần dữ liệu đã cho. Chưa có số quyết định công nhận điều chỉnh hoặc mốc hiệu lực của nó thì phải để trạng thái chờ căn cứ, không tự điền một số quyết định giả.

| Thành phần đầu ra | Kết quả hoàn chỉnh trong phạm vi tình huống |
|---|---|
| Định danh lộ trình | An; khóa gốc K2025; CNTT-K2025.v1 → KHDL-K2025.v2 tại Học viện Minh Hải |
| Căn cứ xét | MH-CHUYEN-2026.2 và MH-CN-CNTT-KHDL-2026.1; mốc chốt 18/02/2027; ký 20/02/2027 |
| Hiệu lực chương trình | Nguồn kết thúc ngay trước 01/03/2027; đích bắt đầu 01/03/2027, không chồng lấn trong cùng lộ trình chính |
| Công nhận ban đầu | MA110, CS110, EN110: tổng 9 tín chỉ học thuật; PE110: 2 tín chỉ điều kiện; DS210: chưa đáp ứng |
| Kết quả DB101 sau phúc khảo | Điểm chính thức B từ quyết định sửa điểm; giữ liên kết lần đăng ký/lần thi gốc và kết luận công nhận ban đầu |
| Công nhận điều chỉnh | Hồ sơ điều chỉnh DS210 được mở; chỉ khi quyết định điều chỉnh có hiệu lực mới ghi nhận thêm 3 tín chỉ học thuật, tổng trong bảng là 12 và riêng 2 tín chỉ điều kiện |
| Đăng ký ML301-A | Chưa có công nhận DS210 hợp lệ: từ chối do tiên quyết; sau đó còn trùng lịch: từ chối do lịch; chỉ khi cả hai đạt mới xét suất hoặc chờ |
| Tác động chưa đủ dữ kiện | Học phí, điểm trung bình và ngày tốt nghiệp chưa được tính; phải có quy tắc và dữ liệu bổ sung trước khi kết luận |
| Hoàn tất hồ sơ | Chỉ đánh dấu đã áp dụng sau khi đối soát lộ trình, công nhận ban đầu và tác động bắt buộc; hồ sơ điều chỉnh DS210 được theo dõi riêng, không giả vờ đã hoàn tất |

Bảng quyết định đăng ký dưới đây xét từ trên xuống. “DS210 hợp lệ” nghĩa là đã có công nhận được phép sử dụng và đã hiệu lực tại mốc kiểm tra, không chỉ là điểm B vừa được công bố.

| Dòng | CS110 và DS210 hợp lệ | Trùng lịch còn hiệu lực | Còn suất lúc chấp nhận | Đầu ra của yêu cầu ML301-A |
|---|---|---|---|---|
| R1 | Không | Bất kỳ | Bất kỳ | Không chấp nhận; trả rõ tiên quyết còn thiếu |
| R2 | Có | Có | Bất kỳ | Không chấp nhận và không vào chờ theo chính sách giả định |
| R3 | Có | Không | Có | Chấp nhận duy nhất một lần đăng ký khi giữ suất thành công; đối soát sức chứa |
| R4 | Có | Không | Không | Đủ điều kiện xét vào danh sách chờ; xác nhận thứ tự theo quy tắc của cơ sở, không hứa chắc được nhận lớp |

**Tiêu chí nghiệm thu đầu-cuối:**

1. **Given** hồ sơ An đã được phê duyệt nhưng chưa tới 01/03/2027, **When** tra lộ trình đang áp dụng, **Then** vẫn thấy nguồn CNTT-K2025.v1; đích chỉ là quan hệ chờ hiệu lực.
2. **Given** đến mốc hiệu lực và áp dụng thành công, **When** đối soát phần kết quả đã cho, **Then** thấy đúng một lộ trình đích và 9 tín chỉ học thuật cùng 2 tín chỉ điều kiện, không đổi DB101 thành trượt.
3. **Given** quyết định sửa điểm DB101 đã có nhưng công nhận DS210 điều chỉnh chưa hiệu lực, **When** An đăng ký ML301-A, **Then** chưa coi tiên quyết DS210 là đạt theo quy tắc tình huống.
4. **Given** DS210 đã được công nhận hợp lệ nhưng lịch nguồn vẫn trùng, **When** An đăng ký, **Then** trả lý do trùng lịch và không giữ suất.
5. **Given** An đã giải quyết lịch hợp lệ nhưng người khác giữ suất cuối trước, **When** xét yêu cầu An, **Then** không tạo đăng ký vượt sức chứa; xét danh sách chờ theo quy tắc.
6. **Given** cùng quyết định áp dụng bị gửi lại, **When** hệ thống xử lý lần nữa, **Then** trả kết quả đã xử lý hoặc tiếp tục phần lỗi có kiểm soát, không nhân đôi lộ trình, công nhận hay phí.

### 10.6. Vì sao chọn cấu trúc này?

- **Chốt phiên bản và thời gian trước khi tính kết quả:** Khóa K2025 không đủ để tự suy ra KHDL-K2025.v2. Lưu căn cứ áp dụng và khoảng hiệu lực giúp giải thích tại sao một đăng ký trước chuyển có thể khác một đăng ký sau chuyển.
- **Tách kết quả gốc khỏi công nhận:** DB101 có thể đạt ở nguồn nhưng chưa đáp ứng DS210. Việc phúc khảo tạo thay đổi căn cứ và quyết định công nhận điều chỉnh, không tạo lần thi mới hoặc xóa kết luận cũ.
- **Tách công nhận khỏi cấp suất:** Thỏa tiên quyết chỉ mở đường tới kiểm tra lịch và sức chứa. Bảng R1–R4 giữ được nguyên nhân từ chối cụ thể, đồng thời ngăn quyết định chuyển bị hiểu thành quyền ưu tiên suất cuối.
- **Khoanh vùng đầu ra đã xác nhận:** Tổng tín chỉ trong bảng không đại diện cho toàn chương trình. Tách phần học phí, điểm trung bình và tốt nghiệp chưa đủ dữ kiện giúp không phát hành kết luận vượt hồ sơ.

## 11. Kịch bản cần đối chiếu khi hoàn thiện yêu cầu

| Kịch bản | Kết quả cần quan sát |
|---|---|
| Ngành đích giống nhau nhưng có hai phiên bản chương trình | Hồ sơ chỉ rõ phiên bản áp dụng cho khóa và căn cứ, không tự chọn phiên bản mới nhất |
| Hồ sơ duyệt hôm nay, hiệu lực kỳ sau | Lộ trình nguồn vẫn chi phối đúng khoảng thời gian trước hiệu lực |
| Công nhận học phần nguồn 4 tín chỉ thay yêu cầu đích 3 tín chỉ | Không tự cộng phần dư; báo cáo giữ đúng đơn vị nguồn và đích |
| Một kết quả được đề xuất cho hai nhóm yêu cầu | Phát hiện tính trùng và áp dụng giới hạn theo chính sách |
| Điểm chính thức thay đổi sau phúc khảo | Xét lại kết luận bị ảnh hưởng, không xóa quyết định cũ |
| Sinh viên đã học lại nhiều lần | Chọn đúng kết quả được phép dùng; truy được lần đăng ký, lần thi |
| Chuyển đã duyệt nhưng còn đăng ký kỳ sau ở nguồn | Mỗi lần đăng ký được phân loại; không hủy hoặc chuyển lớp hàng loạt không có căn cứ |
| Hai người tranh suất cuối | Tối đa một đăng ký được xác nhận vào lớp; người còn lại có kết quả rõ ràng |
| Người ở danh sách chờ chuyển chuyên ngành | Xét lại quyền và thứ tự theo chính sách, không tự tăng ưu tiên |
| Tác vụ áp dụng chạy lại sau lỗi kỹ thuật | Không tạo trùng lộ trình, tín chỉ công nhận hoặc phí |
| Hai quyết định chuyển mâu thuẫn | Không áp dụng đồng thời; quyết định sau phải kiểm tra lại nguồn và dữ liệu |
| Quyết định bị thu hồi sau khi phát sinh điểm mới | Có phương án xử lý bằng căn cứ mới, giữ lịch sử học tập |
| Đổi phiên bản có thay đổi số tín chỉ tốt nghiệp | Tiến độ tính theo đúng phiên bản, không trộn mẫu số của hai chương trình |
| Còn nợ học phí | Áp dụng đúng điều kiện của cơ sở và phiên bản chính sách, không mặc định được chuyển hoặc bị cấm |

Các kịch bản trên phục vụ làm rõ nghiệp vụ. Chưa có phiên bản chính sách hoặc chưa có quyết định cho một ngoại lệ thì ghi nhận điểm chưa xác định, không xem một kết quả mong muốn là quy tắc đã được cơ sở xác nhận.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Ghi đè mã ngành và chương trình hiện tại | Bỏ qua khoảng hiệu lực; không giải thích được quyền học trước ngày chuyển | Sai: sửa mã nguồn thành mã đích trên toàn hồ sơ. Đúng: đóng quan hệ nguồn, mở quan hệ đích theo quyết định và giữ lịch sử |
| Chọn chương trình “mới nhất” cho mọi sinh viên chuyển | Nhầm phiên bản công bố với phiên bản áp dụng; sai yêu cầu tốt nghiệp của khóa | Ghi đích kèm phiên bản, nhóm/khóa áp dụng và căn cứ ngoại lệ; chặn áp dụng nếu chưa xác định được |
| Sửa DB101 thành trượt vì chưa công nhận DS210 | Trộn kết quả gốc với kết luận tương đương; làm sai bảng điểm và quyền học lại | Giữ DB101 đạt ở nguồn; lưu riêng DS210 chưa đáp ứng và ngưỡng B của bảng công nhận |
| Cộng 2 tín chỉ PE110 vào tín chỉ học thuật hoặc cộng phần dư nguồn | Không phân biệt đơn vị và khối phân bổ; báo tiến độ tốt nghiệp cao hơn thực tế | Trong ví dụ báo 9 học thuật, riêng 2 điều kiện; phần chênh chỉ xử lý nếu bảng chuyển đổi cho phép |
| Dùng điểm cao nhất của một lần học lại dù chính sách chọn lần khác | Không truy đúng lần đăng ký/lần thi; công nhận sai căn cứ | Chọn kết quả theo đúng phiên bản chính sách tại mốc chốt, ghi định danh lần được dùng và lý do |
| Phúc khảo vừa lên B là cho vào ML301-A | Bỏ qua công nhận điều chỉnh, lịch và suất; tạo quyền đăng ký không hợp lệ | Liên kết sửa điểm, chờ công nhận đủ hiệu lực rồi kiểm tra tiên quyết, trùng lịch, sức chứa và điều kiện chờ |
| Chuyển chuyên ngành là tự đẩy lên đầu danh sách chờ | Nhầm quyền học theo chương trình với ưu tiên phân bổ lớp; gây mất công bằng | Xét lại quyền vào chờ theo chính sách lớp và thời điểm, giữ hoặc thay đổi thứ tự chỉ khi có căn cứ cụ thể |
| Chạy lại quyết định tạo thêm công nhận hoặc khoản phí | Thiếu kiểm soát cùng quyết định đã xử lý; tổng tích lũy và công nợ bị nhân đôi | Đối chiếu định danh quyết định, phạm vi tác động và kết quả đã áp dụng; chỉ hoàn tất phần còn lỗi, đối soát lại tổng |

## Bài thực hành

Bốn bài dưới đây độc lập. Mọi mã, quy tắc bổ sung và số liệu chỉ có hiệu lực trong bài tương ứng tại Học viện Minh Hải giả định; không cộng dồn kết quả của các bài hoặc thay đổi dữ kiện An ở mục 10.

### Bài 1. Phân bổ tín chỉ sau chuyển

**Đầu vào:** Sinh viên Lan, K2025, chuyển CNTT-K2025.v1 → KHDL-K2025.v2. Bảng giả định MH-TH1.v1 ghi X101 (4 tín chỉ, A) thay Y101 (3 tín chỉ, bắt buộc); X102 (2 tín chỉ, B) thay Y102 (2 tín chỉ, tự chọn); PE101 (2 tín chỉ, Đạt) đáp ứng PE110 chỉ là điều kiện. Cả ba đủ ngưỡng; phần dư tín chỉ nguồn không được phân bổ, mỗi kết quả chỉ dùng một lần. Không có dữ liệu học phần khác.

**Yêu cầu đầu ra:** Lập bảng nguồn → yêu cầu đích → số tín chỉ ghi nhận; tính riêng tín chỉ học thuật, điều kiện và phần dư không được nhận. Nêu có đủ căn cứ kết luận số tín chỉ còn thiếu để tốt nghiệp hay không.

### Bài 2. Phê duyệt trước ngày hiệu lực

**Đầu vào:** Quyết định chuyển của Nam tại Minh Hải ký 20/06/2027, nhập hệ thống 22/06/2027, hiệu lực 01/07/2027. MH-TH2.v1 yêu cầu nguồn CNTT-K2025.v1 còn chi phối đến ngay trước ngày hiệu lực, đích KHDL-K2025.v2 từ ngày hiệu lực; các đăng ký trước chuyển được giữ để xét chuyển tiếp riêng, không tự hủy. Có một đăng ký nguồn hợp lệ ngày 25/06/2027. Tác vụ áp dụng ngày 01/07 thành công và được gửi lại cùng quyết định.

**Yêu cầu đầu ra:** Viết hai khoảng áp dụng không chồng lấn, xác định chương trình chi phối ngày 25/06 và 01/07, xử lý đăng ký ngày 25/06 và kết quả kỳ vọng khi tác vụ chạy lại. Giải thích vì sao không dùng ngày nhập hệ thống làm ngày chuyển.

### Bài 3. Suất cuối và danh sách chờ sau chuyển

**Đầu vào:** Hoa và Bình đã chuyển sang KHDL-K2025.v2, đều có CS110/DS210 được công nhận hợp lệ, ban đầu không trùng lịch. ML301-A chỉ còn một suất. Chính sách giả định MH-TH3.v1 chấp nhận yêu cầu hợp lệ giữ suất thành công trước; người hết chỗ vào hàng chờ theo thứ tự tiếp nhận. Yêu cầu của Bình giữ suất thành công trước yêu cầu của Hoa; Hoa là người chờ đầu tiên, Cường là người thứ hai và vẫn đủ mọi điều kiện. Trước khi Bình rút, Hoa được phép giữ một lớp nguồn có lịch trùng ML301-A. Khi có suất trống, chính sách bắt buộc kiểm tra lại tiên quyết và lịch; người không đạt chuyển sang “không đủ điều kiện chờ” kèm lý do và không giữ suất, sau đó xét người kế tiếp. Việc mời nhận suất vẫn phải theo thủ tục và thời hạn của chính sách, không coi thư mời là đăng ký đã xác nhận.

**Yêu cầu đầu ra:** Lập chuỗi kết quả từ tranh suất tới khi Bình rút: ai đã có suất, ai chờ, Hoa bị xử lý thế nào khi kiểm tra lại, ai được xét tiếp. Chỉ rõ kiểm tra cuối cùng trước khi xác nhận đăng ký cho Cường và vì sao ngày duyệt chuyển không quyết định ưu tiên.

### Bài 4. Học lại rồi phúc khảo sau mốc chốt

**Đầu vào:** Sinh viên Vân chuyển CNTT-K2025.v1 → KHDL-K2025.v2. MH-TH4.v1 quy định chọn kết quả chính thức của lần đăng ký hoàn tất hợp lệ gần nhất, không chọn điểm cao nhất; cần từ B để công nhận DB101 thành DS210 (3 tín chỉ). Lần đăng ký DK01, lần thi TH01 đạt B+; lần đăng ký học lại DK02, lần thi TH02 hoàn tất sau DK01, điểm C tại mốc chốt 18/02/2027. Ngày 25/02/2027 phúc khảo sửa TH02 thành B. Quyết định điều chỉnh công nhận DS210 có hiệu lực 02/03/2027; đích áp dụng từ 01/03/2027. Chưa có tín chỉ DS210 nào được nhận trước đó. Chính sách yêu cầu công nhận hiệu lực mới dùng cho tiên quyết; cùng quyết định công nhận gửi lại không được cộng trùng. Không có dữ liệu lịch hoặc sức chứa của ML301-A.

**Yêu cầu đầu ra:** Lập bảng kết quả được chọn và trạng thái DS210 tại mốc chốt, ngày 01/03 và từ 02/03. Chỉ ra những định danh cần nối với quyết định sửa điểm/công nhận; tính mức tăng tín chỉ khi xử lý lần đầu và xử lý lại; nêu điều còn thiếu để xác nhận vào ML301-A.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.**

| Nguồn | Yêu cầu đích | Ghi nhận |
|---|---|---|
| X101: 4 tín chỉ | Y101 bắt buộc | 3 tín chỉ học thuật; 1 tín chỉ nguồn dư không phân bổ |
| X102: 2 tín chỉ | Y102 tự chọn | 2 tín chỉ học thuật |
| PE101: 2 tín chỉ | PE110 điều kiện | 2 tín chỉ điều kiện, không cộng vào học thuật |

Tổng trong phạm vi bài là **5 tín chỉ học thuật, riêng 2 tín chỉ điều kiện**; dư 1 tín chỉ nguồn không được nhận. Không suy ra số còn thiếu để tốt nghiệp vì chưa có toàn bộ cấu trúc chương trình và các kết quả khác.

**Bài 2.** Hai khoảng theo ngày là nguồn đến hết 30/06/2027 và đích từ 01/07/2027; nếu biểu diễn nửa mở thì nguồn kết thúc tại đầu 01/07, đích bắt đầu đúng mốc ấy. Ngày 25/06 thuộc nguồn, ngày 01/07 thuộc đích sau áp dụng thành công. Đăng ký ngày 25/06 không tự hủy: giữ lịch sử và đưa vào xét chuyển tiếp theo quy tắc đã cho. Chạy lại cùng quyết định không tạo quan hệ đích, tín chỉ hay phí mới. Ngày 22/06 chỉ phản ánh ghi nhận dữ liệu; dùng nó làm hiệu lực sẽ tước quyền học nguồn sớm hơn căn cứ.

**Bài 3.** Bình nhận suất duy nhất, Hoa vào chờ trước Cường. Khi Bình rút, Hoa bị phát hiện trùng lịch nên chuyển sang “không đủ điều kiện chờ”, lưu lý do và không giữ suất. Cường được xét tiếp theo chính sách; chỉ xác nhận đăng ký sau kiểm tra lại chương trình áp dụng, tiên quyết, lịch, các điều kiện khác của chính sách và sức chứa tại lúc chấp nhận, cùng phản hồi trong hạn nếu có bước mời nhận. Việc giữ suất phải tạo một kết quả duy nhất, không cho hai người cùng được xác nhận. Ngày ký chuyển không nằm trong quy tắc ưu tiên MH-TH3.v1 nên không thể dùng để chen hàng.

**Bài 4.**

| Mốc | Kết quả dùng theo MH-TH4.v1 | Trạng thái DS210 |
|---|---|---|
| Chốt 18/02 | DK02/TH02, điểm C | Chưa công nhận, dù DK01/TH01 có B+ |
| 01/03 | TH02 đã sửa thành B; hồ sơ điều chỉnh chưa hiệu lực | Chưa dùng DS210 làm tiên quyết |
| Từ 02/03 | DK02/TH02 điểm B và quyết định công nhận đã hiệu lực | Đáp ứng DS210, ghi nhận 3 tín chỉ |

Quyết định sửa điểm nối tới Vân, DB101, DK02 và TH02; công nhận nối thêm yêu cầu DS210, KHDL-K2025.v2, MH-TH4.v1 cùng định danh và mốc hiệu lực quyết định. Giữ DK01/TH01 và lịch sử điểm C, không tạo lần thi giả để chứa B. Lần đầu công nhận tăng **3**, xử lý lại tăng **0** vì cùng căn cứ đã được áp dụng. Chưa thể xác nhận ML301-A: còn phải kiểm tra đầy đủ tiên quyết khác, lịch, kỳ mở đăng ký, sức chứa và các điều kiện áp dụng. Điểm B hoặc 3 tín chỉ không tự tạo suất lớp.

</details>

## Câu hỏi tự kiểm tra

Dùng đúng dữ kiện Học viện Minh Hải ở mục 10:

1. Sau khi chuyển có hiệu lực nhưng trước khi có công nhận điều chỉnh DS210, An có bao nhiêu tín chỉ học thuật được ghi nhận trong phạm vi bảng? DB101 có bị coi là trượt không?
2. Khi điểm DB101 lên B, có thể tự ghi đè kết luận công nhận cũ và cho An vào ML301-A ngay không?
3. Nếu yêu cầu đích DS210 được đáp ứng, An đã đủ quyền nhận suất cuối của ML301-A chưa?
4. Nếu tác vụ áp dụng quyết định chạy hai lần, lịch sử chương trình và số tín chỉ phải như thế nào?
5. Có thể từ dữ kiện này kết luận An còn đúng 3 tín chỉ để tốt nghiệp hoặc chắc chắn tốt nghiệp đúng hạn không?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–5</summary>

1. **9 tín chỉ học thuật**, cộng riêng **2 tín chỉ điều kiện**. DB101 vẫn đạt ở nguồn nhưng chưa đủ ngưỡng công nhận DS210.
2. **Không.** Phải xử lý quyết định sửa điểm và công nhận điều chỉnh có hiệu lực. Lịch sử kết luận cũ được giữ; sau đó vẫn cần kiểm tra điều kiện đăng ký.
3. **Chưa.** An còn xung đột lịch trong dữ kiện. Sau khi xử lý hợp lệ, phải kiểm tra sức chứa tại thời điểm chấp nhận; hết chỗ thì xét danh sách chờ theo quy tắc.
4. Chỉ có một kết quả áp dụng của cùng quyết định trong phạm vi lộ trình; không có khoảng hiệu lực chồng chéo, không nhân đôi công nhận hoặc khoản phí, vì chạy lại là xử lý cùng căn cứ chứ không phải một lần chuyển mới.
5. **Không.** Bảng chỉ là một phần kết quả. Còn cần toàn bộ yêu cầu chương trình đích, chuẩn đầu ra, tiên quyết, kế hoạch mở lớp và thời hạn học tập áp dụng.

</details>

## Checklist nghiệm thu

- [ ] Mỗi hồ sơ chỉ rõ cơ sở, lộ trình nguồn và đích, chương trình phiên bản, khóa áp dụng và căn cứ lựa chọn.
- [ ] Phiên bản chính sách chuyển, bảng công nhận và ngoại lệ được phê duyệt có thể truy xuất từ quyết định.
- [ ] Mốc chốt dữ liệu, ngày ký, ngày ghi nhận và ngày hiệu lực được lưu riêng; thử hồ sơ ký trước hiệu lực không đổi quyền nguồn sớm.
- [ ] Khoảng áp dụng nguồn và đích trong cùng lộ trình chính không chồng lấn hoặc hở ngoài chủ đích quyết định.
- [ ] Mỗi công nhận nối đúng kết quả gốc, lần đăng ký, lần thi và yêu cầu đích; thử học lại chọn đúng lần theo chính sách.
- [ ] Phân bổ không tính trùng, tách tín chỉ học thuật/điều kiện và xử lý chênh lệch nguồn–đích đúng bảng chuyển đổi.
- [ ] Phúc khảo sau mốc chốt mở điều chỉnh theo chính sách, giữ kết luận cũ và chỉ đổi tiên quyết khi đủ căn cứ hiệu lực.
- [ ] Mỗi đăng ký nguồn còn tồn tại được phân loại; không chuyển lớp hoặc hủy hàng loạt chỉ vì đổi ngành.
- [ ] Ca tranh suất cuối chỉ xác nhận tối đa một đăng ký; ca hết chỗ trả rõ kết quả chờ thay vì hứa chắc được nhận.
- [ ] Khi gọi người chờ đã chuyển chuyên ngành, hệ thống xét lại quyền, lịch và ưu tiên theo đúng phiên bản chính sách.
- [ ] Gửi lại cùng quyết định không nhân đôi lộ trình, công nhận hay phí; lỗi áp dụng còn lại có người và trạng thái xử lý.
- [ ] Đầu ra học phí, điểm trung bình và tốt nghiệp chỉ kết luận khi đủ quy tắc/dữ liệu; tiến độ tính theo đúng chương trình đích.

## Điểm chốt

Một quy trình chuyển ngành, chuyên ngành hoặc chương trình đáng tin cậy phải giữ được bốn câu trả lời:

- **Được chuyển theo căn cứ nào?** Cơ sở, thẩm quyền và phiên bản chính sách cụ thể.
- **Chuyển sang bộ yêu cầu nào, từ khi nào?** Chương trình phiên bản đúng phạm vi khóa và lịch sử hiệu lực rõ ràng.
- **Kết quả cũ được dùng ra sao?** Tách kết quả gốc, quyết định công nhận và phân bổ yêu cầu; giữ lịch sử học lại, phúc khảo và lần thi.
- **Những quyền, nghĩa vụ nào còn phải xử lý?** Đăng ký lớp, tiên quyết, lịch, suất học, danh sách chờ, học phí và điều kiện tốt nghiệp.

Mục tiêu không phải làm cho mọi dữ liệu đều mang tên ngành mới, mà là bảo đảm lộ trình mới được áp dụng đúng, trong khi mọi sự kiện học tập đã xảy ra vẫn giải thích và đối soát được.

## Tài liệu tham khảo

1. [Bộ Giáo dục và Đào tạo – Thông tư 08/2021/TT-BGDĐT, Ban hành Quy chế đào tạo trình độ đại học](https://vanban.chinhphu.vn/?docid=203159&pageid=27160).
   Tra cứu quy định về công nhận kết quả, chuyển đổi tín chỉ và chuyển chương trình/ngành; đối chiếu quy chế chi tiết của cơ sở và phạm vi khóa áp dụng, kể cả tài liệu đính chính trên trang nguồn.
2. [Bộ Giáo dục và Đào tạo – Thông tư 17/2021/TT-BGDĐT, Quy định về chuẩn chương trình đào tạo; xây dựng, thẩm định và ban hành chương trình đào tạo các trình độ của giáo dục đại học](https://congbao.chinhphu.vn/van-ban/thong-tu-so-17-2021-tt-bgddt-33957.htm).
   Tra cứu căn cứ mô tả chuẩn chương trình, cấu trúc và chuẩn đầu ra để thẩm định yêu cầu chương trình đích, thay vì chỉ so tên học phần.
3. [European Commission – ECTS Users’ Guide 2015](https://education.ec.europa.eu/document/ects-users-guide-2015).
   Tham khảo khái niệm tích lũy, chuyển đổi và công nhận tín chỉ gắn với kết quả học tập; đây là đối chiếu quốc tế, không phải quy tắc tự động áp dụng cho cơ sở tại Việt Nam.

Khi dùng cho một hồ sơ thực, cần kiểm tra hiệu lực văn bản, phạm vi áp dụng và quy chế của chính cơ sở tại thời điểm xét. Các mã MH trong bài chỉ là chính sách giả định, không thay cho những căn cứ đó.
