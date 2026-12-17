# Giao dịch chậm xác nhận hoặc không khớp mã sinh viên

> **Trọng tâm bài học:** Xử lý khoản tiền chậm xác nhận hoặc sai mã sinh viên theo từng cơ sở, hồ sơ đào tạo và nghĩa vụ phát sinh cụ thể. **Nguyên tắc cốt lõi:** Tiền đã nhận, người học đã nhận diện, khoản phải thu đã được phân bổ và quyền học tập đã được phê duyệt là các kết luận riêng; không dùng một ảnh chuyển tiền hay một mã hợp lệ để thay thế cả bốn.

## Mục tiêu học tập

- Phân biệt khoản nhận tiền, hồ sơ nhận diện, phân bổ công nợ và quyết định về quyền đăng ký hoặc dự thi.
- Phân loại ngoại lệ ở kênh thanh toán, mã người học, nghĩa vụ đích và thẩm quyền xử lý để giao đúng đầu mối.
- Kiểm chứng hạn nộp bằng mốc nhận tiền có chứng cứ và đúng phiên bản chính sách của cơ sở.
- Tính tiền nhận còn hiệu lực, số phân bổ, tiền chưa phân bổ và công nợ mà không cộng trùng thông báo.
- Thiết kế kết quả xử lý sai mã, điều chỉnh phân bổ và xem xét quyền học tập có dấu vết, không tạo thêm tiền.

## 1. Vấn đề nghiệp vụ cần giải quyết

Trong quản lý đào tạo từ tuyển sinh đến tốt nghiệp, một khoản tiền có thể đã tới tài khoản của cơ sở nhưng chưa xuất hiện trên công nợ đúng người học. Ngược lại, người học có thể gửi ảnh báo chuyển tiền thành công trong khi cơ sở chưa có bằng chứng nhận tiền. Nếu coi hai trường hợp này như nhau, nhà trường dễ thu trùng, ghi có nhầm người, khóa đăng ký sai hoặc cho phép dự thi khi điều kiện tài chính chưa được đáp ứng.

Bài học thuộc phạm vi **BUSINESS_DOMAIN_EDUCATION**, tập trung vào cách xử lý ngoại lệ thanh toán gắn với hồ sơ học tập. Các mã, thời hạn và chính sách trong ví dụ là **giả định để học**, không phải quy định chung của mọi trường hay mô tả một quy định pháp luật.

## 2. Phân biệt đối tượng trước khi xử lý tiền

### 2.1. Tiền không gắn trực tiếp với một nhãn “học phí”

| Đối tượng | Ý nghĩa nghiệp vụ | Liên hệ với ngoại lệ thanh toán |
|---|---|---|
| Người học | Một cá nhân có định danh ổn định trong phạm vi quản lý đã xác định | Có thể có mã dự tuyển, mã sinh viên cũ, mã mới hoặc hồ sơ ở nhiều cơ sở |
| Hồ sơ đào tạo | Quan hệ học của người học với cơ sở, chương trình và khóa | Xác định khoản tiền được sử dụng cho quan hệ đào tạo nào |
| Kỳ học | Khoảng thời gian tổ chức đào tạo có mã và lịch riêng | Một khoản chuyển tiền có thể dùng để trả nợ kỳ cũ thay vì kỳ đang mở |
| Học phần | Đơn vị kiến thức trong chương trình, chẳng hạn Cơ sở dữ liệu | Mã học phần không đủ để xác định khoản phải thu của một sinh viên |
| Lớp học phần | Một đợt mở học phần cụ thể, có lịch, giảng viên và sức chứa | Chuyển tiền không tự giữ chỗ trong lớp học phần đã đầy |
| Lần đăng ký | Một lần người học đăng ký một lớp học phần | Học lại, hủy rồi đăng ký lại có thể phát sinh nghĩa vụ khác nhau |
| Lần thi | Một lần tham gia đánh giá của học phần theo quy chế | Lệ phí thi lại có thể gắn với lần thi cụ thể, không đồng nhất với học phí lần đăng ký |
| Khoản phải thu | Nghĩa vụ tiền đã được xác lập, có hạn và nguồn phát sinh | Là đích phân bổ; phải phân biệt khoản đang có hiệu lực với khoản đã hủy hoặc điều chỉnh |
| Giao dịch nhận tiền | Bằng chứng cơ sở nhận một số tiền qua một kênh | Chưa chắc đã biết người học hoặc khoản phải thu đích |
| Phân bổ tiền | Ghi nhận sử dụng một phần tiền đã nhận để thanh toán một nghĩa vụ | Có thể một giao dịch trả nhiều khoản hoặc nhiều giao dịch trả một khoản |

Một mã sinh viên đúng chỉ giúp nhận diện người học trong phạm vi áp dụng. Nó không tự xác định cơ sở nhận tiền, hồ sơ đào tạo, kỳ, lần đăng ký hay lần thi cần thanh toán.

Ví dụ, người học chuyển 700.000 đồng với nội dung “đóng tiền CSDL”. Cơ sở không thể chỉ từ tên học phần suy ra đây là học phí của lần học lại hay lệ phí thi lại. Hai nghĩa vụ cần được tra theo mã nguồn phát sinh và chính sách phân bổ.

### 2.2. Người chuyển tiền có thể không phải người học

Cha mẹ, đơn vị tài trợ hoặc doanh nghiệp có thể nộp hộ. Vì vậy:

- Tên chủ tài khoản khác tên sinh viên không phải bằng chứng giao dịch sai.
- Tên giống nhau không đủ chứng minh khoản tiền thuộc một người học.
- Một khoản nộp hộ có thể dành cho nhiều người học nếu cơ sở hỗ trợ và có bảng kê hợp lệ.
- Không chuyển tiền sang công nợ của người yêu cầu chỉ vì họ biết một mã giao dịch.

Khi người trúng tuyển chưa có mã sinh viên, chính sách cần xác định mã hồ sơ tuyển sinh có được dùng để nhận diện hay không và cách nối khoản tiền với hồ sơ đào tạo sau nhập học. Không coi mọi mã ngoài danh sách sinh viên hiện tại là tiền không xác định.

## 3. Ba trục trạng thái phải được tách riêng

Không nên dùng một cờ “đã thanh toán” để đại diện toàn bộ quá trình.

| Trục | Trạng thái minh họa | Câu hỏi cần trả lời |
|---|---|---|
| Xác nhận nhận tiền | Chưa có bằng chứng; đang xác minh; đã xác nhận; bị đảo/hoàn một phần hoặc toàn bộ | Cơ sở thực sự nhận bao nhiêu tiền còn hiệu lực? |
| Nhận diện | Chưa xác định; có ứng viên; có tranh chấp; đã xác định | Khoản tiền thuộc người học và hồ sơ nào? |
| Phân bổ | Chưa phân bổ; phân bổ một phần; phân bổ đủ; đã điều chỉnh | Khoản tiền đang thanh toán cho nghĩa vụ cụ thể nào? |

Một giao dịch có thể ở trạng thái **đã xác nhận nhận tiền, chưa xác định người học, chưa phân bổ**. Đây là tiền đã nhận cần xử lý, không phải một khoản phải thu đã được thanh toán.

Một yêu cầu của người học có thể ở trạng thái **đang xác minh, đã biết người học, chưa phân bổ**. Đây chưa phải tiền đã nhận chỉ vì hồ sơ có ảnh chuyển khoản.

Trạng thái hồ sơ ngoại lệ cũng độc lập: mới mở, đang đối soát, chờ bổ sung, chờ phê duyệt, đã xử lý hoặc kết thúc không chấp nhận. “Đã đóng yêu cầu hỗ trợ” không được dùng thay cho “đã xác nhận tiền”.

### Các mốc thời gian cần giữ

1. Thời điểm người nộp khởi tạo lệnh.
2. Thời điểm tài khoản người nộp được báo ghi nợ, nếu có chứng cứ.
3. Thời điểm cơ sở được xác nhận ghi có hoặc mốc nhận tiền tương đương của kênh.
4. Thời điểm cơ sở nhận thông báo từ kênh thanh toán.
5. Thời điểm nhận diện đúng hồ sơ người học.
6. Thời điểm phân bổ vào khoản phải thu.
7. Thời điểm ra quyết định về hạn nộp và quyền học tập.

Các mốc này có thể khác nhau. Việc đối soát vào sáng hôm sau không tự làm khoản tiền nhận trước hạn thành nộp muộn. Đồng thời, lệnh khởi tạo trước hạn không tự chứng minh cơ sở nhận tiền trước hạn.

## 4. Phân loại ngoại lệ để giao đúng nơi xử lý

| Tình huống | Điều đã biết | Điều chưa được phép kết luận | Hướng xử lý |
|---|---|---|---|
| Người học báo đã trả, chưa thấy dòng tiền | Có yêu cầu và chứng cứ do người học cung cấp | Cơ sở đã nhận tiền | Tra kênh thanh toán và dữ liệu nhận tiền; giữ hồ sơ xác minh |
| Dòng tiền đã có, chưa có mã sinh viên | Có khoản nhận tiền hợp lệ | Khoản tiền thuộc người gửi yêu cầu đầu tiên | Đưa vào danh sách tiền chưa nhận diện; đối chiếu theo nhiều thuộc tính |
| Nội dung chuyển tiền chứa mã không tồn tại | Có mã được khai | Người nộp chắc chắn nhập sai | Kiểm tra mã dự tuyển, mã cũ, cơ sở khác hoặc biến đổi định dạng được cho phép |
| Mã tồn tại nhưng người học phủ nhận | Có thể đã nhận diện nhầm | Mã đúng định dạng là đủ để chốt | Tạm dừng phân bổ mới hoặc mở tranh chấp; kiểm tra chứng cứ |
| Đúng người học nhưng sai kỳ hoặc nghĩa vụ | Người học đã xác định | Khoản đến hạn mới nhất đã được thanh toán | Xem chính sách ưu tiên và yêu cầu điều chuyển có thẩm quyền |
| Tiền vào tài khoản cơ sở khác | Có chứng cứ ở một nơi khác | Cơ sở đang xét công nợ có quyền sử dụng ngay | Xử lý theo chính sách liên cơ sở; ghi rõ bên chịu trách nhiệm |
| Kênh gửi lại thông báo | Có sự kiện lặp | Có khoản tiền nhận mới | Đối chiếu định danh giao dịch; không tạo ghi nhận thu lần hai |
| Khoản nhận bị đảo hoặc hoàn | Có thay đổi giá trị hiệu lực | Mọi quyền học tập phải bị hủy ngay | Điều chỉnh số tiền, tính lại công nợ và xem xét tác động học vụ theo quy định |

Danh sách tiền chưa nhận diện là phạm vi nghiệp vụ để kiểm soát khoản đã nhận nhưng chưa gắn đúng đối tượng. Cách hạch toán kế toán chi tiết do cơ sở quyết định, không suy ra chỉ từ tên trạng thái này.

## 5. Luồng xử lý từ tiếp nhận đến kết thúc

```mermaid
flowchart TD
    A["Tiếp nhận yêu cầu và xác định cơ sở"] --> B["Đối soát khoản nhận với nguồn của kênh"]
    B --> C{"Đủ chứng cứ nhận tiền?"}
    C -->|Chưa| D["Giữ hồ sơ đang xác minh và xét tạm hoãn chế tài"]
    D -->|Có chứng cứ mới| B
    C -->|Có| E["Nhận diện người học và hồ sơ đào tạo"]
    E --> F{"Đã xác định duy nhất hồ sơ đích?"}
    F -->|Chưa| G["Giữ tiền chưa phân bổ và xử lý tranh chấp"]
    G -->|Có kết luận xác minh| E
    F -->|Rồi| H["Phân bổ vào khoản phải thu còn hiệu lực"]
    H --> I["Tính lại công nợ và hạn nộp theo chính sách"]
    I --> J["Chuyển quyết định học vụ đến người có thẩm quyền"]
    J --> K["Thông báo số tiền và kết quả quyền học tập"]
    K --> L["Kết thúc bằng kết luận có căn cứ và lịch sử"]
```

Hai nhánh chờ không tự biến thành thanh toán thất bại hoặc đã thu. Nếu hết thời hạn xử lý mà chưa có chứng cứ mới, người có thẩm quyền quyết định bước tiếp theo và thông báo theo chính sách; không tự xóa khoản tiền chưa nhận diện hay đóng nợ của người yêu cầu.

### Bước 1: Mở một hồ sơ ngoại lệ có thể theo dõi

Ghi nhận cơ sở, hồ sơ người học nếu biết, số tiền, loại tiền, kênh, mã giao dịch do người yêu cầu cung cấp, thời điểm và nghĩa vụ họ muốn thanh toán. Liên kết các lần liên hệ tiếp theo vào cùng hồ sơ khi thực sự là cùng một vấn đề.

Mã yêu cầu hỗ trợ không phải mã giao dịch nhận tiền. Nhiều yêu cầu có thể nói về một giao dịch; một yêu cầu cũng có thể cần tra nhiều giao dịch. Phải giữ hai quan hệ này riêng.

Thông báo ban đầu nên nói rõ phần nào đang xác minh và tác động hiện tại lên đăng ký hoặc dự thi. Không hứa “hệ thống sẽ tự mở khóa” nếu chưa có quy tắc cho trường hợp đó.

### Bước 2: Xác minh khoản tiền ở đúng phạm vi

Tra theo tổ hợp dữ liệu của kênh và bên nhận: cơ sở, tài khoản hoặc đơn vị chấp nhận thanh toán, loại tiền, định danh giao dịch và ngày nhận tiền. Định danh trùng chuỗi ở hai kênh không nhất thiết là cùng một khoản tiền.

Cần thống nhất nguồn có thẩm quyền cho từng trạng thái:

- Kênh nào cung cấp chứng cứ cơ sở nhận tiền.
- Trạng thái “thành công” của kênh có ý nghĩa nhận tiền cuối cùng hay chỉ nhận lệnh.
- Cách xử lý chênh lệch giữa thông báo tức thời và dữ liệu đối soát.
- Ai được kết luận khi hai nguồn chưa thống nhất.

Ảnh chụp là dữ liệu hỗ trợ tra cứu, không nên được dùng thay cho nguồn xác nhận nhận tiền. Nếu chưa có dữ liệu, kết quả đúng có thể là “chưa đủ cơ sở kết luận”, không phải tự động “thất bại”.

### Bước 3: Nhận diện đúng người học và hồ sơ đào tạo

Ưu tiên tham chiếu thanh toán do cơ sở phát hành nếu nó liên kết được với hồ sơ hoặc khoản phải thu. Với chuyển khoản tự do, so khớp số tiền, thời điểm, bên nhận, mã tham chiếu, hồ sơ đào tạo và chứng cứ nộp hộ.

Quy tắc làm sạch như bỏ khoảng trắng hoặc chuẩn hóa chữ hoa chỉ được áp dụng trong giới hạn đã được phê duyệt. Không tự bỏ số 0 đầu mã, đoán chữ thành số hoặc chọn mã gần giống nhất rồi ghi có.

Khi có nhiều ứng viên, đưa vào xử lý thủ công. Không tiết lộ cho người gửi yêu cầu tên, công nợ hay lịch học của sinh viên khác để họ “chọn đúng người”.

### Bước 4: Phân bổ vào nghĩa vụ còn hiệu lực

Trước khi phân bổ, kiểm tra:

- Khoản phải thu còn hiệu lực, chưa được thanh toán đủ và thuộc đúng hồ sơ.
- Có chỉ định thanh toán hợp lệ hay phải áp dụng thứ tự ưu tiên của cơ sở.
- Tiền đã bị dùng cho khoản khác, hoàn trả hoặc nằm trong tranh chấp hay chưa.
- Học phần, lớp học phần, kỳ, lần đăng ký và lần thi có đúng đối tượng phát sinh phí không.
- Học bổng, miễn giảm, hủy đăng ký hoặc chuyển lớp có làm thay đổi nghĩa vụ không.

Nếu số tiền nhận ít hơn khoản phải thu, chỉ ghi nhận phần đã phân bổ và giữ số dư còn nợ. Nếu nhận nhiều hơn, phần chưa phân bổ là số tiền cần tiếp tục xử lý, không tự trở thành khoản thu của học phần khác.

Ví dụ, khoản phải thu là 5.000.000 đồng nhưng cơ sở chỉ xác nhận nhận 4.990.000 đồng. Không tự coi 10.000 đồng thiếu là phí ngân hàng rồi tất toán. Chính sách kênh phải nói rõ nghĩa vụ theo số tiền người nộp trả, số tiền cơ sở nhận và cách chịu phí.

### Bước 5: Đánh giá lại hạn nộp và quyền học tập

Sau khi nhận diện hoặc phân bổ, chạy lại đánh giá theo đúng mốc thời gian và chính sách áp dụng. Có thể cần bỏ phí chậm nộp đã phát sinh nhầm hoặc đề xuất khôi phục quyền đăng ký.

Nhưng đủ điều kiện tài chính không thay thế các điều kiện khác: tiên quyết học phần, giới hạn tín chỉ, lịch trùng, sức chứa lớp học phần, tình trạng học tập và điều kiện dự thi vẫn cần xét riêng.

Việc kiểm tra này phải dùng chương trình áp dụng cho **khóa của người học**, không dùng mặc định chương trình mới nhất. Khi hai người cùng đủ tài chính tranh suất cuối, kết quả phân bổ tiền không phải thứ tự cấp chỗ: xử lý theo quy tắc nhận đăng ký và danh sách chờ của cơ sở, không vượt sĩ số. Học lại phải nối tới đúng lần đăng ký mới; phúc khảo hoặc công nhận tín chỉ chỉ làm đổi nghĩa vụ khi có quyết định học vụ có hiệu lực và quy tắc tài chính tương ứng, không phải cứ nộp tiền hoặc hết nợ là được công nhận kết quả.

### Bước 6: Kết thúc có kết quả rõ ràng

Hồ sơ chỉ nên kết thúc khi đã ghi rõ một kết quả: đã ghi nhận đúng nghĩa vụ; đã giữ phần dư để xử lý tiếp; đã hoàn tiền; đã điều chỉnh ghi nhận nhầm; hoặc không đủ chứng cứ sau quá trình xử lý theo quy định. Hồ sơ chưa nhận diện được không nên bị đóng chỉ vì đã quá thời gian phục vụ.

Kết quả gửi người học cần nêu số tiền đã xác nhận, khoản được phân bổ, công nợ còn lại, quyết định về hạn nộp và quyền học tập, cùng cách yêu cầu xem xét lại.

## 6. Gắn quy tắc với cơ sở và phiên bản chính sách

Một quy tắc “chuyển trước hạn thì không tính muộn” còn thiếu nhiều thông tin để áp dụng.

| Nhóm quy tắc | Nội dung cần xác định |
|---|---|
| Phạm vi | Cơ sở, chương trình, nhóm người học, kênh và loại nghĩa vụ |
| Hiệu lực | Mã phiên bản, khoảng hiệu lực, cách chọn phiên bản khi hồ sơ xử lý muộn |
| Mốc hạn | Ngày giờ, múi giờ, lịch ngày làm việc và cách xử lý ngày nghỉ |
| Mốc được công nhận | Khởi tạo lệnh, ghi nợ, cơ sở nhận tiền hoặc mốc riêng có điều kiện |
| Ngoại lệ chờ xác minh | Ai được áp dụng, thời hạn, chứng cứ, quyền tạm thời và điểm kết thúc |
| Phân bổ | Theo chỉ định, theo khoản đến hạn hay theo một thứ tự khác |
| Quyền học tập | Điều kiện giữ chỗ, đăng ký, dự thi, cấp giấy tờ hoặc xét tốt nghiệp |
| Điều chỉnh | Thẩm quyền sửa phân bổ, miễn phí, hồi tố quyền lợi và xử lý liên cơ sở |

Không mặc định phiên bản mới nhất áp dụng cho mọi giao dịch cũ. Mỗi quyết định cần giữ mã chính sách đã dùng và căn cứ chọn nó. Nếu cơ sở ban hành thay đổi hồi tố, việc xét lại phải là một đợt điều chỉnh có dấu vết.

### Ví dụ chính sách giả định

Cơ sở **CS-HN**, chương trình **CNTT-CT01**, kỳ **HK1-2026**, áp dụng chính sách **TC-HN-2026.2** cho đợt thu học phí và lệ phí thi lại trong ví dụ:

- Hạn nhận tiền là 17:00 ngày 10/09/2026, theo múi giờ của cơ sở là UTC+07:00.
- Được tính đúng hạn nếu nguồn xác nhận của kênh chứng minh cơ sở nhận tiền không muộn hơn hạn.
- Thông báo đến trễ không thay đổi thời điểm nhận tiền đã được xác minh.
- Hồ sơ có căn cứ ban đầu được tạm hoãn áp dụng chế tài tài chính trong một ngày làm việc kể từ khi tiếp nhận, theo lịch làm việc của cơ sở.
- Tạm hoãn chế tài không đồng nghĩa đã thanh toán, không tự cấp quyền dự thi và không bảo đảm giữ chỗ lớp học phần.
- Hết thời gian tạm hoãn mà chưa đủ chứng cứ thì chuyển đánh giá theo cơ chế xem xét tiếp hoặc kết thúc tạm hoãn có thông báo, không tự tạo một khoản nhận tiền.

Đây là một lựa chọn chính sách minh họa. Nếu cơ sở khác công nhận thời điểm người nộp bị ghi nợ, kết quả có thể khác; không được đem quy tắc CS-HN sang áp dụng mặc nhiên.

## 7. Xử lý sát hạn đăng ký, dự thi và tốt nghiệp

### 7.1. Chậm xác nhận sát hạn đăng ký

Người học báo chuyển tiền lúc 16:40; cơ sở xác nhận tiền nhận lúc 16:42 nhưng chỉ nhận thông báo lúc 18:10. Theo chính sách giả định ở trên, khoản đó được xem là nhận trước hạn 17:00, nếu đúng người học và đủ số tiền cho nghĩa vụ cần xét.

Khi xác nhận muộn làm người học bỏ lỡ đợt đăng ký, cần tách hai kết luận:

1. Điều kiện tài chính đã đáp ứng đúng hạn.
2. Việc đăng ký bù vào lớp học phần nào còn khả thi và được ai phê duyệt.

Không tự chèn người học vào lớp đã đủ sĩ số. Cơ sở cần cơ chế đăng ký bổ sung, chuyển lớp tương đương hoặc phương án học tập khác theo quy chế.

### 7.2. Lệ phí thi lại đang chờ nhận diện

Một khoản tiền có thể đủ cho lệ phí lần thi thứ hai nhưng đã bị phân bổ nhầm vào học phí học lại. Cần xác định lần thi đích, điều kiện dự thi và hạn danh sách thi; không dùng trạng thái “hết nợ học phí” để suy ra “đã nộp lệ phí thi”.

Nếu được dự thi có điều kiện, quyết định phải có người phê duyệt, thời hạn và cách xử lý kết quả sau xác minh. Đây là quyết định học vụ riêng, không sửa trạng thái tài chính thành đã thu để vượt điều kiện.

### 7.3. Xác nhận công nợ để xét tốt nghiệp

Một ảnh chuyển tiền không đủ thay cho xác nhận hoàn thành nghĩa vụ tài chính. Tuy nhiên, tiền đã nhận đúng hạn nhưng chưa phân bổ cũng không nên bị bỏ qua khi xem xét hồ sơ.

Cần xác định phiên bản chốt công nợ cho đợt xét tốt nghiệp, người có quyền xử lý ngoại lệ và cách cập nhật kết luận sau khi đối soát. Hoàn thành nghĩa vụ tài chính chỉ là một điều kiện của đợt xét, không thay cho hoàn thành tín chỉ hoặc các yêu cầu đào tạo khác.

## 8. Sửa ghi nhận nhầm mà không mất lịch sử

Giả sử khoản 3.000.000 đồng thuộc sinh viên A đã bị phân bổ vào công nợ sinh viên B vì nội dung chứa nhầm một mã hợp lệ.

Cách xử lý cần thể hiện được chuỗi sau:

1. Đánh dấu phân bổ đang tranh chấp và ngăn sử dụng phần tiền đó cho thao tác mới nếu chính sách yêu cầu.
2. Kiểm tra chứng cứ để kết luận người học và hồ sơ đích.
3. Người có thẩm quyền phê duyệt điều chỉnh; tách người đề xuất và người duyệt đối với trường hợp được quy định.
4. Tạo bản ghi đảo hoặc điều chỉnh cho phân bổ vào B, liên kết với bản ghi gốc.
5. Phân bổ khoản tiền còn hiệu lực sang nghĩa vụ hợp lệ của A.
6. Tính lại công nợ, phí chậm nộp và các quyết định tài chính liên quan của cả hai hồ sơ.
7. Chuyển tác động học vụ phát sinh cho đơn vị có thẩm quyền xem xét.

Không sửa mã sinh viên trên bản ghi cũ rồi làm như chưa từng ghi nhận B. Lịch sử cần trả lời được ai sửa, vì sao sửa, căn cứ gì, số tiền nào và các quyền đã phát sinh trước đó.

Nếu B đã được dự thi dựa trên ghi nhận nhầm, phát hiện sai tài chính không tự đồng nghĩa hủy bài thi. Nếu A đã bị thu phí muộn nhầm, chuyển tiền về A cũng chưa đủ: khoản phí và quyền lợi bị ảnh hưởng cần được đánh giá riêng.

### Bảo toàn số tiền

Với một khoản nhận đã xác nhận, trong một loại tiền và tại cùng thời điểm:

> Tiền nhận còn hiệu lực = tổng phân bổ còn hiệu lực + tiền chưa phân bổ.

Tiền nhận còn hiệu lực phải được xác định sau các khoản đảo hoặc hoàn đã thực sự được ghi nhận. Khoản hoàn mới đề nghị nhưng chưa thực hiện cần được theo dõi riêng, không trừ hai lần. Tiền đang tranh chấp hoặc chờ hoàn có thể là phần bị hạn chế sử dụng trong số chưa phân bổ, không phải tiền mới cộng thêm.

Trong ví dụ chuyển từ B sang A, tổng tiền nhận vẫn là 3.000.000 đồng. Điều chỉnh chỉ thay đích phân bổ, không tạo thêm một giao dịch nhận 3.000.000 đồng cho A.

## 9. Kiểm soát xử lý trùng và sai lệch kéo dài

### 9.1. Một giao dịch, nhiều thông báo

Kênh thanh toán có thể gửi thông báo nhiều lần; nhân viên cũng có thể nhập dòng đối soát khi thông báo đã được xử lý. Quy tắc nghiệp vụ phải bảo đảm một giao dịch nhận tiền thực chỉ được ghi nhận một lần trong phạm vi định danh của kênh.

Khi nhận thông báo lặp:

- Nếu cùng giao dịch và cùng kết quả, ghi nhận đã kiểm tra, không cộng tiền.
- Nếu cùng giao dịch nhưng trạng thái mới khác, xem đó là cập nhật hoặc xung đột cần giải quyết.
- Nếu chỉ cùng số tiền và nội dung, chưa đủ kết luận là trùng. Sinh viên có thể chuyển hai lần thật.

Người học nộp lần hai vì lần đầu chưa hiển thị cần được xử lý như khả năng nộp thừa. Không tự xóa lần nhận đầu và không tự hoàn khoản nào khi chưa xác định yêu cầu cùng thẩm quyền.

### 9.2. Đối soát không chỉ tìm giao dịch thiếu

Cần kiểm tra cả hai chiều:

- Khoản cơ sở đã nhận nhưng chưa vào sổ theo dõi người học.
- Khoản đã ghi nhận cho người học nhưng không có bằng chứng nhận tiền tương ứng.
- Tiền đã nhận nhưng còn chưa nhận diện hoặc chưa phân bổ.
- Phân bổ vượt tiền còn hiệu lực hoặc vượt nghĩa vụ còn phải trả.
- Khoản đảo, hoàn hoặc điều chỉnh chưa phản ánh vào công nợ.
- Quyết định đăng ký, dự thi hoặc tốt nghiệp chưa được xem xét lại sau kết quả đối soát.

Các hồ sơ sát hạn học vụ nên có mức ưu tiên riêng. Chỉ xếp theo tuổi hồ sơ có thể bỏ sót một khoản lệ phí nhỏ đang chặn lần thi ngay trước thời điểm chốt danh sách.

## 10. Dữ liệu hồ sơ và trách nhiệm tối thiểu

### 10.1. Dữ liệu cần giữ để giải trình

| Nhóm | Dữ liệu trọng tâm |
|---|---|
| Khoản nhận | Cơ sở nhận, kênh, bên nhận, định danh giao dịch, số tiền, loại tiền, trạng thái có hiệu lực |
| Người học | Định danh ổn định, mã dùng khi chuyển tiền, hồ sơ đào tạo, vai trò người nộp hộ nếu có |
| Nghĩa vụ | Mã khoản phải thu, kỳ, nguồn phát sinh, lần đăng ký hoặc lần thi tương ứng |
| Mốc thời gian | Thời điểm khởi tạo, nhận tiền, nhận thông báo, phân bổ và quyết định |
| Chứng cứ | Nguồn, mã tra soát, thời điểm thu thập và người xác minh |
| Chính sách | Cơ sở áp dụng, mã phiên bản, quy tắc hạn nộp và ngoại lệ đã dùng |
| Điều chỉnh | Liên kết bản ghi gốc, số tiền điều chỉnh, lý do, người đề xuất và người duyệt |
| Tác động | Công nợ sau xử lý, chế tài, quyền học tập đã đánh giá và kết quả thông báo |

Chỉ thu dữ liệu đủ phục vụ xác minh. Không yêu cầu mật khẩu ngân hàng, mã OTP hay toàn bộ lịch sử tài khoản. Chứng cứ chứa số tài khoản hoặc thông tin người nộp hộ cần giới hạn người xem; trao đổi với bên không có quyền thì che phần không cần thiết.

### 10.2. Trách nhiệm theo quyết định, không theo tên phòng ban cố định

- Bộ phận tiếp nhận mở hồ sơ, thu thông tin cần thiết và cập nhật tiến độ.
- Đơn vị phụ trách thu xác minh tiền nhận, đối soát và đề xuất phân bổ.
- Đơn vị quản lý hồ sơ xác minh mã cũ, mã mới, chuyển cơ sở hoặc quan hệ đào tạo.
- Người phê duyệt tài chính chấp thuận điều chỉnh trong hạn mức được giao.
- Đơn vị đào tạo hoặc khảo thí quyết định đăng ký bổ sung, dự thi có điều kiện và các tác động học vụ.
- Đầu mối liên cơ sở xử lý trường hợp tiền nhận và nghĩa vụ thuộc hai phạm vi khác nhau.

Tên phòng ban có thể khác giữa các cơ sở, nhưng mỗi loại quyết định phải có một chủ thể chịu trách nhiệm và thời hạn xử lý rõ ràng.

## 11. Sản phẩm mẫu: xử lý ngoại lệ từ đối soát đến quyết định học vụ

### 11.1. Bối cảnh và dữ kiện đầu vào

Sử dụng chính sách giả định **TC-HN-2026.2** ở mục 6. Tất cả giao dịch dưới đây cùng loại tiền VND, thuộc cơ sở CS-HN và không có phí kênh, miễn giảm, hoàn hoặc đảo tiền.

Trước khi xử lý, chưa có khoản nào trong bảng được phân bổ:

| Hồ sơ | Khoản phải thu còn hiệu lực | Chứng cứ nhận tiền | Dữ liệu nhận diện |
|---|---:|---|---|
| A, học phí HK1-2026 | 4.800.000 | Giao dịch T01, 4.800.000; nhận 16:50 ngày 10/09; thông báo đến 08:00 ngày 11/09 | Đúng tham chiếu thanh toán của A |
| B, học phí HK1-2026 | 3.000.000 | Giao dịch T02, 3.000.000; nhận 16:30 ngày 10/09 | Nội dung chứa mã C, nhưng hồ sơ chứng cứ được người có thẩm quyền xác nhận thuộc B |
| C, học phí HK1-2026 | 3.000.000 | Không có khoản nhận riêng của C | Mã C xuất hiện trong T02 nhưng chưa được phân bổ |
| D, lệ phí lần thi thứ hai của học phần HP101 | 500.000 | Chỉ có ảnh người học gửi lúc 16:45 ngày 10/09; chưa có xác nhận cơ sở nhận tiền | Đã biết hồ sơ D và lần thi cần thanh toán |

Giả định thêm:

- Cơ sở tiếp nhận yêu cầu D lúc 16:50 ngày 10/09 và chấp thuận tạm hoãn chế tài trong giới hạn chính sách. Chưa có quyết định dự thi có điều kiện.
- T01 được kênh thông báo lại lần hai sau khi thông báo đầu đã được xử lý.
- Các lớp học phần không được bảo đảm còn chỗ chỉ vì nghĩa vụ tài chính đã đáp ứng.
- Xét tại thời điểm T01 và T02 đã được xác minh và phân bổ đúng, còn D vẫn đang xác minh.

Hồ sơ xử lý cần chốt năm quyết định sau:

1. A và B có được tính nhận tiền đúng hạn không?
2. T02 có làm giảm công nợ của C không?
3. Tổng tiền đã nhận, đã phân bổ và công nợ còn lại của bốn hồ sơ là bao nhiêu?
4. Có được ghi nhận D đã trả hoặc tự cấp quyền dự thi không?
5. Thông báo lặp của T01 và quyết định mở quyền đăng ký cho A phải được xử lý thế nào?

### 11.2. Kết quả đối soát và phân bổ

**A và B:** đều nhận tiền trước 17:00 ngày 10/09 theo chứng cứ đã xác minh. A không bị coi nộp muộn chỉ vì thông báo đến ngày hôm sau. B được phân bổ theo kết quả xác minh có thẩm quyền, không theo mã sai trong nội dung chuyển tiền.

**C:** không được giảm nợ. T02 chưa từng phân bổ vào C trong dữ kiện, nên không cần tạo một bút toán đảo phân bổ giả cho C. Chỉ cần giữ dấu vết mã khai sai và căn cứ xác định B.

**Số tiền tại thời điểm xét:**

- Tổng nghĩa vụ ban đầu: 4.800.000 + 3.000.000 + 3.000.000 + 500.000 = **11.300.000 đồng**.
- Tổng tiền đã xác nhận nhận: 4.800.000 + 3.000.000 = **7.800.000 đồng**.
- Tổng phân bổ còn hiệu lực: **7.800.000 đồng**; tiền chưa phân bổ của hai khoản đã xác nhận: **0 đồng**.
- Công nợ còn lại: A = 0; B = 0; C = 3.000.000; D = 500.000. Tổng còn nợ = **3.500.000 đồng**.
- Ảnh chuyển khoản của D không được cộng thành 500.000 đồng tiền đã nhận. Khoản nợ của D vẫn tồn tại, có ghi chú đang xác minh và quyết định tạm hoãn chế tài riêng.

**Quyền học tập:** D chưa đủ căn cứ để tự được dự thi theo dữ kiện. A đủ điều kiện tài chính cho nghĩa vụ đã xét, nhưng việc đăng ký vẫn phụ thuộc điều kiện học vụ và khả năng bố trí lớp học phần. Nếu A đã bỏ lỡ hạn do xác nhận muộn, chuyển đề nghị xử lý đăng ký bổ sung theo thẩm quyền.

**Thông báo lặp:** T01 vẫn là một khoản nhận 4.800.000 đồng. Không cộng thêm tiền, không phân bổ thêm và không tạo số dư thừa chỉ vì kênh thông báo lần hai.

### 11.3. Bộ kết quả bàn giao và tiêu chí chấp nhận

Đây là đầu ra nghiệp vụ của cả ca, không chỉ là phép tính tổng. Mỗi dòng lưu liên kết tới chứng cứ và quyết định thật trong hồ sơ, không chỉ lưu nhãn kết quả.

| Hồ sơ | Kết luận tài chính theo TC-HN-2026.2 | Công nợ VND | Hành động tiếp theo và đầu mối |
|---|---|---:|---|
| A | T01 nhận đúng hạn, phân bổ 4.800.000 vào học phí HK1-2026; thông báo lặp không tạo khoản nhận mới | 0 | Đơn vị đào tạo xét đăng ký bổ sung nếu đã lỡ hạn; kiểm tra chương trình theo khóa, tiên quyết, lịch và chỗ trước khi chấp thuận |
| B | T02 nhận đúng hạn, phân bổ 3.000.000 theo chứng cứ xác minh B; giữ nội dung khai mã C trong lịch sử | 0 | Đơn vị thu thông báo kết quả nhận diện đúng và khoản phải thu đã trả |
| C | Không có khoản nhận hay phân bổ riêng; mã C trong T02 không phải quyền sử dụng tiền | 3.000.000 | Không mở quyền dựa trên T02; tiếp nhận yêu cầu riêng nếu C cung cấp chứng cứ mới |
| D | Chưa xác nhận nhận 500.000; không phân bổ; có quyết định tạm hoãn chế tài riêng | 500.000 | Đơn vị thu tiếp tục xác minh; khảo thí chỉ xét quyền dự thi theo quyết định học vụ có thẩm quyền, hiện chưa có quyết định đó |

Các tiêu chí chấp nhận cho hồ sơ mẫu:

1. **Given** nguồn kênh xác nhận T01 được nhận lúc 16:50 ngày 10/09, **When** thông báo đến 08:00 ngày 11/09, **Then** quyết định đúng hạn dùng 16:50 theo TC-HN-2026.2 và lưu riêng thời điểm thông báo; không tự phát sinh phí muộn do độ trễ thông báo.
2. **Given** chứng cứ có thẩm quyền xác định T02 thuộc B dù nội dung chứa mã C, **When** phân bổ lần đầu, **Then** chỉ giảm nợ B 3.000.000 và giữ C còn nợ 3.000.000; không tạo đảo phân bổ vào C khi chưa từng có phân bổ đó.
3. **Given** D chỉ có ảnh chuyển khoản và được tạm hoãn chế tài, **When** chốt công nợ và danh sách thi theo dữ kiện, **Then** D vẫn nợ 500.000, hồ sơ ở trạng thái đang xác minh và không tự được cấp quyền thi.
4. **Given** T01 đã được ghi nhận, **When** kênh gửi lại cùng thông báo trong cùng phạm vi giao dịch, **Then** tổng nhận của ca vẫn là 7.800.000; tổng phân bổ vẫn là 7.800.000 và tiền chưa phân bổ bằng 0.
5. **Given** A đã đủ tài chính nhưng lớp đích hết chỗ, **When** xét yêu cầu đăng ký bổ sung, **Then** không vượt sĩ số; ghi kết quả từ chối, phương án lớp khác hoặc danh sách chờ đúng quy chế, không đánh dấu lại A chưa trả tiền để biểu diễn kết quả học vụ.

Ba lựa chọn thiết kế cần giải thích khi bàn giao:

- **Tách thời điểm nhận tiền khỏi thời điểm thông báo:** bảo vệ kết luận đúng hạn của A nhưng vẫn đo được độ trễ vận hành; không sửa dấu thời gian của kênh cho khớp ngày xử lý.
- **Giữ chứng cứ sai mã thay vì ghi đè:** B được ghi nhận đúng mà vẫn giải thích được vì sao không phân bổ cho C. Mã hợp lệ chỉ là một dữ kiện, không thắng kết luận xác minh có thẩm quyền.
- **Tách kết luận tài chính khỏi phê duyệt học vụ:** D chưa được coi đã trả chỉ vì cần dự thi; A cũng không được chiếm suất lớp chỉ vì đã trả. Nhánh thiếu chứng cứ hoặc hết chỗ có kết quả và chủ thể xử lý riêng.

Nếu T02 đã bị phân bổ nhầm cho C trước khi phát hiện, đó là một **nhánh ngoại lệ khác với dữ kiện ca mẫu**: phải phê duyệt đảo/điều chỉnh phân bổ gốc rồi phân bổ sang B, giữ tổng nhận không đổi và xem xét tác động lên cả hai hồ sơ. Không cộng nhánh này vào tổng 7.800.000 của ca đang xét.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Thấy ảnh báo thành công là ghi D đã trả | Nhầm chứng cứ người nộp với xác nhận cơ sở nhận tiền; giảm nợ hoặc mở quyền thi khi chưa có tiền | Giữ hồ sơ đang xác minh, tra nguồn nhận tiền của kênh, tách tạm hoãn chế tài khỏi xác nhận thanh toán |
| Dùng ngày thông báo để tính A nộp muộn | Gộp các mốc thời gian; tạo phí hoặc khóa đăng ký sai | Giữ cả mốc nhận và mốc thông báo; áp dụng mốc được công nhận theo đúng cơ sở và phiên bản chính sách |
| Chọn C vì mã C hợp lệ trong T02 | Tự động tin mã nhập mà bỏ qua hồ sơ chứng cứ; tiền bị gán nhầm người | Chặn phân bổ khi có xung đột, xác minh có thẩm quyền, phân bổ cho B và lưu lý do không dùng mã C |
| Ghi nhận thêm tiền mỗi khi T01 được báo lại | Không đối chiếu định danh kênh và bên nhận; sinh nộp thừa giả | Nhận diện cùng giao dịch trong đúng phạm vi, lưu sự kiện lặp nhưng không tăng khoản nhận hay phân bổ |
| Ghi “học phí HP101” cho cả học lại và thi lần hai | Thiếu nguồn phát sinh cụ thể; có tiền nhưng nghĩa vụ đích vẫn chưa trả | Gắn khoản phải thu với kỳ, lớp học phần, lần đăng ký hoặc lần thi; đổi phân bổ chỉ sau khi kiểm tra thẩm quyền |
| Sửa mã B thành A trên phân bổ cũ rồi xóa dấu vết | Che mất lịch sử và không biết quyền nào đã dựa trên dữ liệu sai | Tạo điều chỉnh có liên kết bản gốc, phê duyệt, tính lại công nợ cả hai và chuyển tác động học vụ để xem xét |
| Thu đủ tiền là tự thêm người học vào lớp còn một chỗ | Dùng trạng thái tài chính thay quy tắc tuyển chỗ; vượt sĩ số hoặc bỏ qua tiên quyết | Xét chương trình theo khóa, trùng lịch, thứ tự nhận đăng ký và danh sách chờ bằng quyết định học vụ riêng |

## Bài thực hành

Bốn bài độc lập dưới đây không cộng số tiền với nhau hoặc với ca mẫu. Dùng TC-HN-2026.2 ở mục 6 khi bài không nêu thêm; tất cả số tiền là VND, không có phí kênh, miễn giảm, hoàn hoặc đảo ngoài dữ kiện.

### Bài 1. Chọn đúng mốc thời gian

Sinh viên E còn nợ học phí HK1-2026 là 2.400.000. Giao dịch E01 được nguồn kênh xác nhận cơ sở nhận đủ lúc 16:55 ngày 10/09/2026; thông báo đến 09:00 ngày 11/09. Tham chiếu E đúng, khoản phải thu còn hiệu lực và tiền chưa được dùng cho khoản khác. Yêu cầu: xác định trục nhận tiền, nhận diện, phân bổ sau xử lý; kết luận đúng hạn và nợ còn lại. Nêu một điều không thể suy ra về đăng ký lớp học phần.

### Bài 2. Sai mã nhưng chưa đủ để chọn người nhận

Giao dịch U01 được xác nhận nhận 3.600.000 lúc 16:20 ngày 10/09. Nội dung chứa mã F; F và G cùng có khoản học phí 3.600.000 còn nợ. Một người tự nhận nộp hộ G gửi mã giao dịch, nhưng nguồn hồ sơ chưa xác minh quan hệ nộp hộ hoặc chỉ định thanh toán; F chưa được hỏi theo quy trình. Chưa phân bổ khoản nào. Yêu cầu: ghi trạng thái khoản nhận và công nợ F/G, tính tiền chưa phân bổ, chỉ ra dữ liệu cần xác minh và nội dung phản hồi không làm lộ dữ liệu của người khác.

### Bài 3. Đã phân bổ nhầm và lại nhận thông báo lặp

H và I mỗi người có khoản phải thu 3.000.000 còn hiệu lực, ban đầu chưa trả. Cơ sở nhận duy nhất giao dịch X01 trị giá 3.000.000, đã phân bổ hết cho I. Sau đó chứng cứ và người có thẩm quyền xác nhận X01 thuộc H; quyết định điều chỉnh được duyệt. Kênh gửi lại đúng thông báo X01 ban đầu. Yêu cầu: lập chuỗi điều chỉnh có dấu vết, tính tiền nhận, phân bổ còn hiệu lực, tiền chưa phân bổ và nợ H/I sau hoàn tất. Nêu cách xử lý nếu I đã có quyền dự thi dựa trên phân bổ nhầm; không giả định có quyền tự hủy bài thi.

### Bài 4. Đủ tiền nhưng tranh suất cuối

CS-HN xét đăng ký HP202 cho khóa K2025 theo chương trình **CNTT-CT01-K2025-v1** và quy chế đăng ký giả định **DK-HN-2026.1**. Quy chế này yêu cầu đã đạt HP101 theo kết quả được công bố, không trùng lịch, và xét yêu cầu đăng ký hợp lệ theo thứ tự tiếp nhận; khi hết chỗ, chỉ vào danh sách chờ nếu người học đồng ý. Trước khi xét K và J, lớp HP202-L01 còn một chỗ; HP202-L02 còn chỗ nhưng trùng lịch của J. J đã đạt HP101, không trùng lịch L01 và chỉ có một khoản phải thu 1.800.000; giao dịch J01 nhận đủ 1.800.000 trước hạn nhưng được xác nhận muộn, nay đã phân bổ đúng. Khi J được phép nộp lại yêu cầu hợp lệ, K đã có một yêu cầu hợp lệ được tiếp nhận trước J và đã nhận suất cuối theo quy chế; J đồng ý vào danh sách chờ. Không có quyền hồi tố ưu tiên chỗ cho người được xác nhận tiền muộn. Yêu cầu: viết kết luận tài chính, kết quả đăng ký L01/L02, trạng thái danh sách chờ và hai tiêu chí Given–When–Then. Nêu cách xét lại nếu J chỉ đang chờ phúc khảo HP101 thay vì đã có kết quả đạt.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** E01 đã xác nhận nhận; E đã nhận diện; phân bổ 2.400.000 vào khoản học phí hợp lệ và nợ còn 0. Mốc nhận 16:55 trước hạn 17:00 nên đúng hạn theo TC-HN-2026.2, dù thông báo đến sáng hôm sau. Không thể suy ra E được vào lớp mong muốn, vì tài chính không thay tiên quyết, lịch và sức chứa.
2. **Bài 2:** Nhận tiền đã xác nhận 3.600.000 nhưng nhận diện chưa chốt, chưa phân bổ; tiền chưa phân bổ 3.600.000, F và G mỗi người vẫn nợ 3.600.000. Cần kiểm tra nguồn tham chiếu, hồ sơ nộp hộ, chỉ định của người có quyền và đối chiếu dữ liệu nhận tiền với đầu mối có thẩm quyền, không yêu cầu người gửi chọn từ danh sách hồ sơ người học. Phản hồi phù hợp: “Đã tiếp nhận yêu cầu, khoản tiền đang được xác minh hồ sơ đích; cần bổ sung chứng cứ chỉ định thanh toán theo hướng dẫn của cơ sở.” Không nêu tên, công nợ hay lịch của F cho người tự nhận nộp hộ G, vì họ chưa có quyền xem các dữ liệu đó.
3. **Bài 3:** Giữ phân bổ gốc vào I, lưu quyết định và chứng cứ, tạo đảo/điều chỉnh 3.000.000 liên kết bản gốc rồi phân bổ 3.000.000 cho H. Sau hoàn tất: tiền nhận còn hiệu lực 3.000.000; phân bổ còn hiệu lực 3.000.000 cho H; tiền chưa phân bổ 0; H nợ 0, I nợ 3.000.000. Thông báo lặp chỉ được đánh dấu đã đối chiếu, không tăng tiền nhận; bản ghi đảo phân bổ cũng không phải khoản hoàn tiền ra ngoài. Quyền dự thi của I phải chuyển khảo thí hoặc đơn vị có thẩm quyền xem xét theo quy chế, kèm lịch sử; không tự hủy kết quả chỉ vì phân bổ thay đổi.
4. **Bài 4:** J đã trả đúng hạn, đã phân bổ 1.800.000, nợ nghĩa vụ đã xét bằng 0; không biến kết quả hết chỗ thành chưa trả. L01 không cấp chỗ cho J vì K đã nhận suất cuối đúng thứ tự; ghi J vào danh sách chờ theo đồng ý. L02 không đăng ký vì trùng lịch, dù còn chỗ. Tiêu chí thứ nhất: **Given** J đã đủ tài chính nhưng L01 đầy sau yêu cầu hợp lệ trước đó của K, **When** xét yêu cầu J, **Then** không vượt sĩ số và ghi vào danh sách chờ. Tiêu chí thứ hai: **Given** L02 còn chỗ nhưng lịch trùng với đăng ký hiện có của J, **When** xét L02 theo DK-HN-2026.1, **Then** không nhận đăng ký và ghi lý do trùng lịch. Nếu HP101 còn chờ phúc khảo thì chưa có kết quả đạt được công bố, nên chưa đáp ứng tiên quyết theo chính sách giả định; chờ quyết định có hiệu lực rồi xét lại điều kiện và khả năng có chỗ tại thời điểm đó, không dùng thanh toán làm bằng chứng đạt HP101.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “đã xác nhận nhận tiền” chưa đồng nghĩa một khoản học phí đã được thanh toán?
2. Cùng một chuỗi mã giao dịch ở hai kênh có đủ để coi là thông báo trùng không? Cần giữ phạm vi nào?
3. Tạm hoãn chế tài tài chính khác xác nhận đã trả và quyết định dự thi có điều kiện như thế nào?
4. Vì sao sửa mã sinh viên trên phân bổ gốc không thay thế được một quyết định điều chỉnh có lịch sử?
5. Khi công nhận tín chỉ hoặc phúc khảo làm thay đổi kết quả học vụ, công nợ có tự động về 0 không?
6. Điều gì sai nếu luôn áp dụng phiên bản chính sách tài chính mới nhất cho khoản nhận cũ?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Tiền có thể đã vào cơ sở nhưng chưa xác định người học hoặc chưa phân bổ vào khoản phải thu cụ thể. Chỉ nghĩa vụ được phân bổ hợp lệ mới được giảm nợ; tiền chưa phân bổ không phải bằng chứng mọi khoản học phí đã hết nợ.
2. Không. Cần phạm vi cơ sở, kênh, bên nhận và quy tắc định danh giao dịch của kênh, cùng dữ liệu liên quan để đối chiếu. Hai chuỗi giống nhau ở hai kênh có thể là hai khoản nhận thật; gộp nhầm sẽ bỏ sót tiền của người học.
3. Tạm hoãn chỉ thay cách áp dụng chế tài trong khoảng thời gian được duyệt, không tạo tiền nhận hay giảm nợ. Dự thi có điều kiện là quyết định học vụ riêng với thẩm quyền và thời hạn; cả hai đều không cho phép ghi tài chính thành đã thu khi chưa có chứng cứ.
4. Sửa đè làm mất đối tượng từng được ghi có, căn cứ quyết định và các quyền đã phát sinh. Điều chỉnh phải nối tới bản gốc, số tiền và người duyệt để giải thích được công nợ trước/sau của cả hai hồ sơ và kiểm tra bảo toàn tiền.
5. Không. Quyết định học vụ phải có hiệu lực, thuộc đúng chương trình theo khóa và đúng lần đăng ký/lần thi, sau đó mới xét quy tắc tài chính về hủy, giảm hoặc giữ khoản phải thu. Tiền đã nhận cũng không tự thành tín chỉ được công nhận hay kết quả phúc khảo đạt.
6. Có thể làm thay mốc công nhận đúng hạn hoặc quyền ngoại lệ của giao dịch đã phát sinh. Phải chọn phiên bản theo phạm vi và hiệu lực quy định, giữ căn cứ chọn; chỉ xét lại hồi tố khi có quyết định phù hợp, không mặc định bản mới áp dụng ngược.

</details>

## Checklist nghiệm thu

- [ ] Mỗi hồ sơ có cơ sở, hồ sơ đào tạo, chương trình theo khóa và phiên bản chính sách được dùng để quyết định.
- [ ] Tách thời điểm khởi tạo, nhận tiền, nhận thông báo và phân bổ; kết luận đúng hạn chỉ dùng mốc được chính sách công nhận.
- [ ] Xác nhận tiền có nguồn kênh đủ thẩm quyền; ảnh chuyển tiền đơn lẻ không tự giảm nợ.
- [ ] Trạng thái nhận tiền, nhận diện, phân bổ và xử lý yêu cầu được ghi riêng, kể cả nhánh thiếu chứng cứ hoặc tranh chấp.
- [ ] Khoản phân bổ nối tới khoản phải thu còn hiệu lực và đúng kỳ, lớp học phần, lần đăng ký hoặc lần thi.
- [ ] Thử thông báo lặp, mã sai nhưng hợp lệ, nộp hộ và cùng chuỗi mã khác kênh; không tạo thêm tiền hoặc gộp nhầm khoản nhận.
- [ ] Tổng tiền nhận còn hiệu lực bằng tổng phân bổ còn hiệu lực cộng tiền chưa phân bổ trong cùng loại tiền và thời điểm xét.
- [ ] Điều chỉnh có liên kết bản gốc, căn cứ, người duyệt và kết quả công nợ trước/sau; không sửa đè lịch sử.
- [ ] Kiểm tra tác động học vụ riêng: tiên quyết theo chương trình của khóa, trùng lịch, suất cuối, danh sách chờ và quyết định dự thi.
- [ ] Tạm hoãn chế tài có thời hạn và điểm đánh giá lại; không đồng nhất với đã trả hoặc tự cấp quyền học tập.
- [ ] Hồ sơ sát hạn đăng ký, chốt thi hoặc xét tốt nghiệp có đầu mối, ưu tiên và kết quả thông báo rõ ràng.
- [ ] Chứng cứ được giới hạn người xem, che dữ liệu không cần thiết; không thu mật khẩu, OTP hoặc lịch sử ngân hàng ngoài nhu cầu tra soát.

## 12. Những điểm cần giữ khi chốt thiết kế nghiệp vụ

- Tách tiền đã nhận, người học đã xác định, nghĩa vụ đã thanh toán và quyền học tập đã được chấp thuận.
- Giữ nguyên bằng chứng và mốc thời gian của kênh; quyết định đúng hạn phải truy được đến phiên bản chính sách của cơ sở.
- Mã sinh viên đúng định dạng không thay cho xác minh hồ sơ, nhất là khi có mã cũ, nộp hộ hoặc nhiều cơ sở.
- Phân bổ theo khoản phải thu có hiệu lực và nguồn phát sinh cụ thể; không nhầm học phần với lớp học phần, lần đăng ký hoặc lần thi.
- Điều chỉnh phải bảo toàn số tiền và lịch sử; tác động tài chính cùng tác động học vụ cần được xem xét đủ.
- Kết thúc hồ sơ ngoại lệ bằng một kết luận có thể giải trình, không bằng việc làm biến mất khoản tiền hoặc khoản nợ chưa được xử lý.

## Tài liệu tham khảo

Các nguồn dưới đây phục vụ tra cứu nền và xác định đúng văn bản áp dụng, không thay thế quy chế của cơ sở hoặc chứng cứ nhận tiền của từng kênh. Khi triển khai thật, phải kiểm tra hiệu lực, văn bản sửa đổi và hợp đồng dịch vụ tại thời điểm xét; TC-HN-2026.2 và DK-HN-2026.1 trong bài chỉ là chính sách giả định.

1. **Chính phủ, Nghị định 52/2024/NĐ-CP về thanh toán không dùng tiền mặt** — Tra cứu khuôn khổ hoạt động thanh toán và vai trò các bên trước khi thiết kế phối hợp xác minh khoản nhận. Tìm theo số văn bản tại [Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/).
2. **Ngân hàng Nhà nước, Thông tư 15/2024/TT-NHNN quy định về cung ứng dịch vụ thanh toán không dùng tiền mặt** — Tra cứu nội dung dịch vụ, trách nhiệm và việc tra soát/khiếu nại để phân biệt hồ sơ xử lý tại cơ sở đào tạo với quy trình của tổ chức cung ứng dịch vụ. Tìm theo số văn bản tại [Ngân hàng Nhà nước Việt Nam](https://sbv.gov.vn/).
3. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học** — Tra cứu khung đào tạo và trách nhiệm cụ thể hóa quy chế của cơ sở khi đánh giá ảnh hưởng của xác nhận tiền muộn đến đăng ký, kết quả học tập và tốt nghiệp; không suy ra một quy tắc nộp học phí dùng chung cho mọi trường. Tìm theo số văn bản tại [Bộ Giáo dục và Đào tạo](https://moet.gov.vn/).
