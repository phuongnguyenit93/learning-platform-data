# Chuyển trường và bàn giao hồ sơ học tập

> **Trọng tâm:** phân tích việc chuyển trường như ba kết quả độc lập: cho chuyển đi, tiếp nhận và công nhận kết quả học tập, thay vì một lần đổi trạng thái sinh viên. **Nguyên tắc cốt lõi:** mỗi kết luận phải truy được tới đúng cơ sở, chương trình theo khóa, phiên bản chính sách và phiên bản hồ sơ; bàn giao không được làm mất lịch sử lần đăng ký, lần thi hoặc nhân đôi quyền học.

## Mục tiêu học tập

- Phân biệt trạng thái hồ sơ chuyển trường với quan hệ học tập, tiếp nhận và xét công nhận tín chỉ.
- Lập danh mục bàn giao gắn định danh hai cơ sở, chương trình theo khóa, thời điểm chốt và kết quả của từng lần đăng ký, lần thi.
- Kiểm chứng công nhận tín chỉ khi có học lại, phúc khảo hoặc thay đổi phiên bản hồ sơ nguồn.
- Xác định tác động của chuyển trường tới đăng ký kỳ sau, suất học, danh sách chờ và học phí theo chính sách cụ thể.
- Thiết kế tiêu chí nghiệm thu cho bàn giao, đính chính và xử lý thông báo lặp mà không cấp sai quyền học.

## 1. Chuyển trường làm thay đổi điều gì?

Chuyển trường là một chuỗi quyết định giữa người học, cơ sở đang quản lý và cơ sở dự kiến tiếp nhận. Kết quả không chỉ là đổi tên trường trên hồ sơ. Nó ảnh hưởng tới quyền đăng ký học, chương trình áp dụng, kết quả đã tích lũy, học phí còn phải xử lý và đơn vị chịu trách nhiệm xác nhận thông tin.

Trong nghiệp vụ này cần tách ba kết quả:

1. **Quyết định tiếp nhận:** cơ sở đích đồng ý cho người học nhập học theo điều kiện cụ thể.
2. **Quyết định cho chuyển đi và bàn giao:** cơ sở nguồn xác định thời điểm kết thúc quyền học tại nguồn, chốt phạm vi hồ sơ và chuyển đúng người nhận.
3. **Quyết định công nhận kết quả học tập:** cơ sở đích xét từng kết quả của cơ sở nguồn đối với chương trình mà người học sẽ theo học.

Ba kết quả có thể diễn ra ở các thời điểm khác nhau. Thư tiếp nhận có điều kiện chưa phải là hồ sơ nhập học hoàn tất. Nhận được bảng điểm chưa có nghĩa mọi tín chỉ trong đó được công nhận.

**Phạm vi bài học:** chuyển giữa hai cơ sở đào tạo độc lập và bàn giao hồ sơ phục vụ tiếp nhận. Chuyển ngành hoặc chuyển cơ sở trong cùng hệ thống có thể dùng một phần quy trình tương tự nhưng phải xác định lại thẩm quyền, mã người học và quy định áp dụng. Trao đổi sinh viên một kỳ không mặc nhiên là chuyển trường.

> Các cơ sở, mã chương trình và chính sách trong bài đều là giả định học tập. Không dùng các thời hạn, điều kiện hoặc cách quy đổi minh họa làm quy định chung. Khi triển khai, mỗi quyết định phải gắn với cơ sở ban hành, văn bản hoặc cấu hình chính sách, phiên bản và phạm vi hiệu lực thực tế.

## 2. Đúng đối tượng trước khi chuyển dữ liệu

### 2.1. Một người, nhiều quan hệ học tập

Một người có thể có mã sinh viên tại trường nguồn và một mã khác tại trường đích. Vì vậy, không ghi đè mã nguồn bằng mã đích.

Mô hình nên phân biệt:

- **Người học:** định danh con người dùng để đối chiếu hồ sơ.
- **Quan hệ học tập tại cơ sở nguồn:** mã sinh viên, chương trình, khóa tuyển sinh, trạng thái và lịch sử hiệu lực tại nguồn.
- **Quan hệ học tập tại cơ sở đích:** hồ sơ tiếp nhận, mã sinh viên đích khi được cấp, khóa hoặc nhóm chương trình được xếp vào.
- **Hồ sơ chuyển trường:** liên kết hai quan hệ, yêu cầu, các quyết định và các lần bàn giao.

Việc nhận diện không chỉ dựa vào họ tên và ngày sinh. Cần bộ thông tin đối chiếu phù hợp, cơ chế xử lý đổi giấy tờ hoặc sai chính tả và người có thẩm quyền xác nhận trường hợp không khớp. Chưa xác minh được danh tính thì không tự gắn bảng điểm vào một sinh viên đích có tên giống nhau.

### 2.2. Không gom các đối tượng học vụ thành một “môn”

| Đối tượng | Ý nghĩa khi bàn giao |
|---|---|
| Học phần | Đơn vị trong danh mục hoặc chương trình, có mã, phiên bản nội dung và số tín chỉ |
| Lớp học phần | Một lần tổ chức giảng dạy học phần với lịch, giảng viên, sức chứa và cơ sở cụ thể |
| Kỳ học | Khoảng tổ chức đào tạo, có các mốc đăng ký, rút học phần, thi và chốt kết quả |
| Lần đăng ký | Một lần người học đăng ký vào lớp học phần; học lại tạo lần đăng ký riêng |
| Lần thi | Một lần dự thi hoặc đánh giá theo quy định; một lần đăng ký có thể có nhiều lần thi |
| Kết quả học phần | Kết quả được xác định từ các thành phần đánh giá theo chính sách áp dụng |
| Công nhận tín chỉ | Quyết định của cơ sở đích sử dụng bằng chứng nguồn để đáp ứng một yêu cầu của chương trình đích |

Nếu bảng điểm chỉ giữ “học phần MAT102: đạt”, cơ sở đích không biết người học đã học lại, kết quả nào là kết quả hiện hành và có lần thi nào đang phúc khảo. Ngược lại, xuất mọi điểm thành phần nhưng thiếu kết quả học phần chính thức cũng không đủ để xét công nhận.

Hồ sơ nguồn phải giữ được lịch sử đúng phạm vi cần bàn giao. Cách hiển thị bảng điểm có thể chỉ trình bày kết quả được phép công bố theo chính sách nguồn; bản ghi nghiệp vụ vẫn cần truy vết được các lần đăng ký và lần thi liên quan.

## 3. Các quyết định cần chốt với hai cơ sở

Trước khi thiết kế luồng, cần trả lời các câu hỏi nghiệp vụ cụ thể sau:

| Vấn đề | Điều phải được xác định |
|---|---|
| Đủ điều kiện nộp yêu cầu | Tình trạng học tập nào được phép đề nghị; đối tượng, hệ đào tạo, khóa và thời điểm nào được áp dụng |
| Đủ điều kiện tiếp nhận | Ai quyết định; có kiểm tra đầu vào, hạn nộp hồ sơ hoặc điều kiện bổ sung nào |
| Hiệu lực chuyển đi | Ngày quyết định, ngày bắt đầu có hiệu lực và kỳ học chịu tác động có khác nhau không |
| Đang học dở | Được hoàn thành kỳ hiện tại hay phải rút lớp; ai quyết định và xử lý học phí theo văn bản nào |
| Kết quả chưa ổn định | Điểm tạm, thi bổ sung, học lại và phúc khảo đang mở được bàn giao ra sao |
| Nghĩa vụ chưa xong | Công nợ, tài sản mượn hoặc hồ sơ thiếu được giải quyết, bảo lưu hoặc chuyển đầu mối thế nào |
| Chương trình ở đích | Xếp vào chương trình và phiên bản nào; theo khóa nào; ai phê duyệt ngoại lệ |
| Thất bại giữa chừng | Khi đích từ chối hoặc người học rút yêu cầu, quan hệ học tập tại nguồn được xử lý ra sao |

Không tự đặt quy tắc “còn nợ thì cấm chuyển” hoặc “đã có thư tiếp nhận thì xóa đăng ký đang học”. Nếu chính sách của cơ sở cho phép bàn giao hồ sơ học tập trong khi khoản phải thu còn mở, hệ thống phải thể hiện được hai việc đó đồng thời.

Mỗi quy tắc có điều kiện cần được truy về đúng **cơ sở + phiên bản chính sách + đối tượng áp dụng + thời điểm hiệu lực**. Nếu hồ sơ được nộp trước ngày đổi chính sách nhưng được duyệt sau ngày đó, phải có quy tắc chuyển tiếp, không chỉ lấy phiên bản mới nhất tại lúc bấm duyệt.

## 4. Trạng thái hồ sơ khác trạng thái học tập

Có thể mô tả vòng đời hồ sơ chuyển trường như sau:

```mermaid
flowchart TD
    A[Yêu cầu được tiếp nhận] --> B[Kiểm tra điều kiện và bằng chứng]
    B --> C[Chờ bổ sung hoặc chờ phản hồi]
    C --> B
    B --> D[Đủ điều kiện trình quyết định]
    D --> E[Quyết định đã được phê duyệt]
    E --> F[Chốt kế hoạch hiệu lực và xử lý học vụ]
    F --> G[Đã phát hành gói bàn giao]
    G --> H[Đích xác nhận đã nhận]
    H --> I[Đối soát và đóng hồ sơ bàn giao]
    B --> J[Từ chối hoặc rút yêu cầu]
    D --> J
```

Đây là mô hình tham khảo, không bắt buộc hai trường dùng cùng tên trạng thái. Gói có thể phát hành trước ngày chuyển có hiệu lực; kế hoạch xử lý phải chỉ rõ các việc còn chờ và cập nhật sau chốt, không lấy ngày phát hành thay ngày hiệu lực. Điểm quan trọng là không dùng một trường trạng thái cho tất cả các việc sau:

| Trục theo dõi | Ví dụ giá trị |
|---|---|
| Hồ sơ chuyển trường | Đang thẩm định, chờ quyết định, đã bàn giao, đã đóng |
| Quan hệ học tập tại nguồn | Đang học, nghỉ được duyệt, đã chuyển đi từ ngày hiệu lực |
| Hồ sơ tiếp nhận ở đích | Tiếp nhận có điều kiện, đã nhập học, không được tiếp nhận |
| Gói bàn giao | Đang chuẩn bị, đã phát hành, đã nhận, bị yêu cầu bổ sung |
| Xét công nhận tín chỉ | Chưa xét, đang xét, đã có quyết định, cần xét lại một phần |

Ví dụ: gói hồ sơ đã được nhận nhưng hai học phần vẫn đang chờ xét tương đương. Hồ sơ bàn giao có thể đã hoàn thành theo tiêu chí thống nhất, trong khi quá trình công nhận tín chỉ tiếp tục ở một hồ sơ riêng.

### Thời gian hiệu lực và thời gian ghi nhận

Cần lưu ít nhất:

- Ngày người học nộp yêu cầu.
- Ngày ký quyết định và người phê duyệt.
- Ngày quyết định bắt đầu có hiệu lực.
- Thời điểm hệ thống ghi nhận thay đổi.
- Thời điểm chốt dữ liệu trong từng gói bàn giao.

Một quyết định có hiệu lực từ 01/09 nhưng được nhập ngày 03/09 không được làm biến mất lịch sử người học đã được hệ thống xử lý ngày 02/09. Trường hợp điều chỉnh có hiệu lực hồi tố phải được duyệt và xử lý tác động riêng, không sửa ngầm một ngày để mọi dữ liệu trông như đã đúng từ đầu.

## 5. Luồng nghiệp vụ từ yêu cầu đến xác nhận bàn giao

### Bước 1: Tiếp nhận yêu cầu có định danh

Ghi nhận người đề nghị, cơ sở đích dự kiến, lý do hoặc loại yêu cầu theo phạm vi được phép thu thập, kỳ dự kiến chuyển và các giấy tờ cần có. Phát sinh một mã hồ sơ duy nhất cho một yêu cầu.

Yêu cầu gửi lại do mạng chậm không được tạo thêm một hồ sơ đang xử lý. Nếu người học thật sự đổi trường đích, phải xác định đó là cập nhật có phiên bản hay một yêu cầu thay thế, đồng thời xử lý hồ sơ cũ.

### Bước 2: Thẩm định ở nguồn và làm rõ tiếp nhận ở đích

Cơ sở nguồn kiểm tra điều kiện thuộc thẩm quyền của mình. Cơ sở đích xác nhận điều kiện tiếp nhận theo chính sách của đích. Hai bên không dùng chung một cờ “đủ điều kiện” mà không biết ai kết luận.

Bằng chứng có thể là thư tiếp nhận chính thức, xác nhận điện tử hoặc tài liệu khác được hai cơ sở chấp nhận. Cần ghi ngày phát hành, thời hạn hoặc điều kiện đi kèm. Bản người học tải lên cần được phân biệt với văn bản đã xác minh.

### Bước 3: Xác định kế hoạch kết thúc học vụ tại nguồn

Liệt kê các việc bị ảnh hưởng tại thời điểm dự kiến chuyển:

- Lớp học phần đang học, đã đăng ký cho kỳ sau và yêu cầu trong danh sách chờ.
- Lịch thi, lần thi bổ sung, kết quả chưa chốt và đơn phúc khảo.
- Học phí đã thu, khoản phải thu, quyền hoàn hoặc bù trừ nếu có.
- Học bổng, ký túc xá, tài sản hoặc dịch vụ liên quan thuộc phạm vi xử lý của từng đơn vị.
- Tài liệu còn thiếu hoặc cần trả bản gốc.

Kết quả là một kế hoạch xử lý có chủ sở hữu và hạn hoàn thành, không phải thao tác xóa hàng loạt dữ liệu.

### Bước 4: Phê duyệt và áp dụng đúng thời điểm

Sau quyết định, hệ thống có thể vẫn chờ ngày hiệu lực. Các quyền học được giữ, hạn chế hoặc kết thúc phải theo quyết định và chính sách, không theo việc nhân viên đã mở màn hình hồ sơ.

Tại ngày hiệu lực, cần đối chiếu lại các thay đổi phát sinh kể từ lúc thẩm định. Chẳng hạn người học vừa đăng ký thêm một lớp hoặc vừa có kết quả phúc khảo thì danh sách xử lý cũ đã thiếu.

### Bước 5: Chốt, kiểm tra và phát hành gói hồ sơ

Chụp dữ liệu tại một thời điểm xác định, lập danh mục tệp và dữ liệu, kiểm tra tính nhất quán rồi mới phát hành. Người có quyền xem dữ liệu không mặc nhiên có quyền ký xác nhận hoặc phát hành hồ sơ chính thức.

### Bước 6: Nhận, kiểm tra và xác nhận

Cơ sở đích xác nhận đúng người học, nguồn phát hành, số phiên bản gói và mức đầy đủ. Phản hồi phải phân biệt:

- Đã nhận được gói qua kênh chuyển.
- Đã xác thực nguồn phát hành và tính toàn vẹn.
- Hồ sơ đủ để xử lý tiếp hay còn thiếu.
- Đã có quyết định tiếp nhận hoặc công nhận tín chỉ.

Một thư báo giao thành công của kênh vận chuyển chỉ chứng minh việc chuyển, không chứng minh người phụ trách học vụ đã chấp nhận nội dung.

## 6. Gói bàn giao cần mang theo ngữ nghĩa học vụ

### 6.1. Danh mục hồ sơ

| Nhóm | Nội dung nghiệp vụ cần giữ |
|---|---|
| Định danh và liên hệ hồ sơ | Mã người học nguồn, mã hồ sơ chuyển, thông tin đối chiếu được phép dùng, đầu mối xử lý |
| Căn cứ quyết định | Quyết định chuyển đi, văn bản tiếp nhận liên quan, ngày hiệu lực, phạm vi và điều kiện |
| Chương trình nguồn | Mã chương trình, khóa, phiên bản chương trình áp dụng; yêu cầu tốt nghiệp hoặc cấu trúc cần thiết để hiểu kết quả |
| Kết quả học tập | Học phần, tín chỉ, thang điểm, kết quả chính thức, kỳ, lần đăng ký và tham chiếu lần thi liên quan |
| Ngữ cảnh học phần | Đề cương đúng phiên bản đã học, nội dung, khối lượng và minh chứng cần cho xét tương đương |
| Vấn đề đang mở | Phúc khảo, điểm chưa chốt, lần thi được phép hoàn thành, hồ sơ đang chờ sửa |
| Trạng thái tại nguồn | Lịch sử và mốc hiệu lực cần thiết, không chỉ một nhãn hiện tại |
| Kiểm soát gói | Mã gói, phiên bản, thời điểm chốt dữ liệu, đơn vị phát hành, danh mục, cơ chế xác thực |

Không phải mọi trường hợp đều phải chuyển toàn bộ thông tin ở mọi nhóm. Hai bên cần thống nhất tập bắt buộc và tập được yêu cầu bổ sung theo mục đích. Dữ liệu tài chính chi tiết, sức khỏe, kỷ luật hoặc hoàn cảnh cá nhân không nên tự động được đưa vào gói học tập chỉ vì hệ thống nguồn có sẵn.

### 6.2. Các thuộc tính giúp tránh diễn giải sai

Mỗi kết quả cần đủ thông tin để trả lời:

1. Điểm đang ở trạng thái tạm, chính thức hay đã được điều chỉnh?
2. Thang điểm là gì; giá trị rỗng có nghĩa chưa có điểm hay không áp dụng?
3. Kết quả này thuộc lần đăng ký nào và do lần thi hoặc tổ hợp thành phần nào tạo ra?
4. Đây là học lần đầu, học lại hay thi lại trong cùng một lần đăng ký?
5. Quy tắc nào chọn kết quả dùng để tích lũy ở trường nguồn?
6. Có quyết định phúc khảo hoặc thay thế kết quả nào phát hành sau khi chốt gói không?

Không đổi “chưa có điểm” thành 0. Không hiểu điểm chữ giống nhau ở hai cơ sở là cùng một giá trị. Không suy rằng cùng số tín chỉ là cùng nội dung hoặc cùng đơn vị khối lượng đào tạo.

### 6.3. Gói phát hành là một phiên bản có thể đối chiếu

Ví dụ cấu trúc thông tin kiểm soát:

```yaml
handoverId: TR-MA-2026-014
packageVersion: 1
sourceInstitution: MA
destinationInstitution: BS
sourceStudentId: MA-K25-041
sourceProgramVersion: MA-BA-2025-v2
sourcePolicyVersion: MA-CT-2026-v1
effectiveTransferDate: 2026-09-01
snapshotAt: "2026-08-25T16:00:00+07:00"
openItems:
  - reference: PK-88
    kind: GRADE_APPEAL
    registrationId: R05
    examAttemptId: E05
    state: PENDING
```

Đây chỉ là ví dụ thông tin, không phải mẫu pháp lý hay định dạng tích hợp bắt buộc. Gói thực tế còn cần danh mục tài liệu, kiểm soát truy cập và cách xác thực được hai cơ sở chấp thuận.

## 7. Công nhận tín chỉ ở đích không phải sao chép bảng điểm

Cơ sở nguồn chứng nhận người học đã học gì và có kết quả gì. Cơ sở đích quyết định những kết quả đó đáp ứng yêu cầu nào của **chương trình đích áp dụng cho người học**.

Một quyết định công nhận cần liên kết tối thiểu:

- Người học và quan hệ học tập tại đích.
- Chương trình, khóa hoặc nhóm áp dụng, phiên bản tại đích.
- Một hoặc nhiều kết quả nguồn cùng gói hồ sơ làm bằng chứng.
- Học phần hoặc nhóm yêu cầu được đáp ứng ở đích.
- Số tín chỉ được công nhận, cách xử lý điểm nếu có.
- Quyết định, người duyệt, phiên bản chính sách và thời điểm hiệu lực.
- Điều kiện hoặc giới hạn, chẳng hạn chỉ dùng cho nhóm tự chọn đã được chỉ định.

### Những trường hợp cần xét rõ

- **Một học phần nguồn tương đương một học phần đích:** vẫn phải xét nội dung, khối lượng, kết quả và chính sách.
- **Nhiều học phần nguồn đáp ứng một yêu cầu đích:** lưu toàn bộ bằng chứng, không cộng tín chỉ tùy ý.
- **Một kết quả nguồn được đề nghị dùng cho nhiều yêu cầu:** kiểm tra chính sách chống tính trùng; không mặc định được nhân đôi tín chỉ tích lũy.
- **Chỉ được công nhận vào nhóm tự chọn:** không tự coi là đã đạt một học phần bắt buộc có nội dung gần giống.
- **Kết quả nguồn đang phúc khảo:** có thể phải chờ, hoặc được xử lý có điều kiện nếu chính sách đích cho phép; cần nêu rõ điều kiện.
- **Chương trình đích đã đổi:** không xét theo phiên bản mới nhất của toàn trường nếu người học được xếp vào phiên bản khác.

Sau công nhận, việc cho đăng ký lớp học phần vẫn phải kiểm tra điều kiện tiên quyết, kỳ mở lớp, trùng lịch, giới hạn tín chỉ và sức chứa. Công nhận một học phần tiên quyết chỉ giải quyết một phần của điều kiện đăng ký, không tạo quyền chiếm suất cuối.

## 8. Xử lý đăng ký, danh sách chờ, thi và tài chính

### 8.1. Đăng ký tại nguồn

Tại mốc chuyển có hiệu lực, mỗi lần đăng ký phải có kết quả xử lý rõ: được tiếp tục hoàn thành, được rút theo quyết định, bị hủy vì chưa có hiệu lực hoặc một trạng thái khác được chính sách cho phép.

Đừng xóa lần đăng ký. Cần giữ lý do thay đổi, ngày hiệu lực và liên kết quyết định để giải thích điểm, học phí hoặc báo cáo sau này.

Nếu việc chuyển đi giải phóng một suất trong lớp học phần:

1. Xác định đúng lớp và đúng lần đăng ký đang chiếm suất.
2. Ghi nhận kết thúc hoặc rút lần đăng ký theo quy tắc.
3. Chuyển việc phân bổ suất cho cơ chế quản lý lớp và danh sách chờ.
4. Kiểm tra lại điều kiện người được nhận suất tại thời điểm được mời hoặc xác nhận.

Một tác vụ chuyển trường chạy lại không được giải phóng suất hai lần. Nếu một sinh viên khác đồng thời tranh suất cuối, số người chiếm suất phải được quyết định nhất quán bởi nghiệp vụ đăng ký; màn hình chuyển trường không tự cộng sức chứa hoặc bỏ qua người đang chờ.

Yêu cầu chờ ở nguồn cũng cần được kết thúc hoặc giữ theo quyết định. Không mang thứ tự chờ sang trường đích vì hai danh sách có phạm vi, lớp và chính sách khác nhau.

### 8.2. Đăng ký tại đích

Trước khi cho người học đăng ký, cần biết:

- Quan hệ học tập ở đích đã đủ điều kiện kích hoạt chưa.
- Chương trình và phiên bản nào đang áp dụng.
- Quyết định công nhận nào đã có hiệu lực.
- Học phần tiên quyết nào còn chưa đủ bằng chứng.
- Lớp học phần đích nào còn chỗ và có trùng lịch với các lớp đã đăng ký không.

Nếu công nhận tín chỉ bị điều chỉnh sau khi đã đăng ký một lớp phụ thuộc, hệ thống phải lập danh sách ảnh hưởng để xử lý theo chính sách. Không tự âm thầm xóa lớp hoặc giữ mọi quyền học mà không có người chịu trách nhiệm quyết định.

### 8.3. Lần thi và phúc khảo

Chuyển đi không mặc nhiên đóng quyền phúc khảo một lần thi đã diễn ra. Cũng không mặc nhiên cho phép người đã chuyển đi dự mọi lần thi bổ sung tại nguồn. Hai quyền này cần được xác định độc lập trong quyết định hoặc chính sách áp dụng.

Kết quả phúc khảo phải chỉ đúng lần thi và lần đăng ký. Không lấy điểm được sửa của lần học trước để thay điểm lần học lại nếu hai hồ sơ không liên quan.

### 8.4. Học phí và khoản phải thu

Việc học vụ chấm dứt và việc tài chính được quyết toán là hai mốc có thể khác nhau. Cần đối chiếu theo từng lần đăng ký và khoản thu:

- Khoản đã thu còn được hoàn hoặc bù trừ bao nhiêu theo chính sách nguồn.
- Khoản phải thu vẫn còn, được miễn giảm hay được điều chỉnh bằng chứng từ nào.
- Lớp được phép học hết kỳ có tiếp tục tính học phí không.
- Khoản thu ở đích phát sinh theo chương trình và đăng ký nào.

Không chuyển số dư học phí từ nguồn sang đích nếu không có cơ chế và thỏa thuận cho phép. Không tự tính hoàn phí chỉ từ số tín chỉ được công nhận ở đích.

## 9. Sản phẩm mẫu: chuyển khi còn phúc khảo và đã đăng ký kỳ sau

### 9.1. Dữ kiện

Sinh viên An, mã MA-K25-041, đang theo **MA-BA-2025-v2**, khóa K2025 tại cơ sở giả định Minh An (MA). An đề nghị sang cơ sở Bắc Sơn (BS).

Trong tình huống này:

- **MA-CT-2026-v1** áp dụng cho hồ sơ của An: chuyển có hiệu lực ngày 01/09/2026; các lớp của kỳ bắt đầu sau ngày này phải được rút trước hiệu lực; quyền giải quyết phúc khảo đã nộp hợp lệ vẫn tiếp tục.
- **BS-TN-2026-v3** quy định thư tiếp nhận còn có điều kiện cho tới khi nhận được hồ sơ nguồn đã xác thực.
- BS xếp An vào **BS-BA-2026-v3**, nhóm tiếp nhận K2026.
- **BS-CN-2026-v2** áp dụng riêng cho việc công nhận của An: chỉ xét kết quả nguồn chính thức và đạt theo chính sách nguồn; một bằng chứng không được dùng trùng cho hai khoản tín chỉ công nhận trong tình huống này; công nhận tín chỉ không đưa điểm nguồn vào điểm trung bình tại BS.
- Hội đồng BS đã xác định đề cương các học phần dưới đây đủ tương đương về nội dung và khối lượng khi kết quả nguồn đủ điều kiện.
- Quyết định cho chuyển đi ký ngày 20/08, gói phiên bản 1 chốt ngày 25/08; người phụ trách dự kiến xử lý các đăng ký kỳ sau ngày 28/08.

Bảng học vụ tại MA:

| Học phần nguồn | Tín chỉ | Kỳ và lần đăng ký | Lần thi liên quan | Trạng thái ở ngày chốt gói |
|---|---:|---|---|---|
| EDU101 | 3 | HK1-2025, R01 | E01 | Điểm 7,0; chính thức; đạt |
| MAT102 | 3 | HK1-2025, R02 | E02 | Điểm 4,0; chính thức; không đạt |
| MAT102 học lại | 3 | HK2-2025, R04 | E04 | Điểm 6,5; chính thức; đạt; là kết quả tích lũy hiện hành tại MA |
| ENG201 | 2 | HK2-2025, R05 | E05 | Điểm 4,8; đang phúc khảo PK-88; chưa có kết quả cuối theo quy định tình huống |
| BUS202 | 3 | HK1-2026, R06 | Chưa có | Đã đăng ký lớp MA-BUS202-01, kỳ bắt đầu 05/09/2026 |

Theo danh mục tương đương đã được phê duyệt trong tình huống:

| Bằng chứng nguồn | Yêu cầu chương trình BS-BA-2026-v3 |
|---|---|
| EDU101 đạt | EDU110, 3 tín chỉ |
| MAT102 đạt | MAT120, 3 tín chỉ |
| ENG201 đạt với kết quả cuối đủ điều kiện | ENG210, 2 tín chỉ |

Trong BS-BA-2026-v3, học phần ENG210 là tiên quyết của học phần COM310, đang được mở thành lớp COM310-01. An cũng muốn vào lớp MGT220-01 còn một suất và lớp này trùng một buổi với COM310-01. Chính sách đăng ký giả định **BS-DK-2026-v1** áp dụng cho An không cho giữ hai lớp trùng buổi; suất được phân bổ theo thứ tự danh sách chờ hợp lệ trước rồi mới tới yêu cầu đăng ký mới, sau khi kiểm tra lại điều kiện tại thời điểm cấp suất. Trạng thái các lớp này phải được kiểm tra lại khi đăng ký, không giữ nguyên theo ảnh chụp lúc tư vấn.

### 9.2. Bộ kết quả bàn giao và công nhận hoàn chỉnh

Bảng dưới là sản phẩm đầu ra kỳ vọng của tình huống, không phải khẳng định các tác vụ dự kiến đã xảy ra. Nhánh hoàn tất giả định người có thẩm quyền đã rút R06 ngày 28/08, PK-88 kết thúc ngày 30/08 với E05 đạt 5,6 và BS đã xác thực đủ các bản bổ sung. Nếu một điều kiện chưa xảy ra, giữ đúng trạng thái chờ tương ứng.

| Mốc / sản phẩm | Nội dung đầu ra và căn cứ kiểm chứng |
|---|---|
| Gói TR-MA-2026-014 phiên bản 1, chốt 25/08 | Đúng MA-K25-041, MA-BA-2025-v2, MA-CT-2026-v1; ghi ngày hiệu lực 01/09; có R01/E01, R02/E02, R04/E04, R05/E05 và R06 theo bảng dữ kiện; PK-88 còn mở, R06 chưa rút tại thời điểm chốt |
| Biên bản xử lý R06 ngày 28/08 | R06 rút theo MA-CT-2026-v1, gắn MA-BUS202-01 và quyết định chuyển; trả đúng một suất; đối soát học phí thành đầu việc riêng, không tự đặt số tiền hoàn |
| Bản bổ sung xử lý R06 | Liên kết gói phiên bản 1, nêu trạng thái trước/sau, người xác nhận và thời điểm xử lý; không sửa ảnh chụp ngày 25/08 thành trạng thái tương lai |
| Quyết định công nhận đợt đầu tại BS | Theo BS-CN-2026-v2 và BS-BA-2026-v3: R01 đáp ứng EDU110 = 3 tín chỉ; R04 đáp ứng MAT120 = 3 tín chỉ; tổng 6; R02 chỉ giữ lịch sử; ENG210 chờ, BUS202 không có kết quả để xét |
| Bản bổ sung phúc khảo ngày 30/08 | Dẫn PK-88, R05/E05, kết quả cuối 5,6 đủ điều kiện theo MA; MA phát hành chính thức, BS xác thực và ghi nhận bản nào đã dùng để xét |
| Quyết định công nhận bổ sung tại BS | ENG210 được công nhận 2 tín chỉ sau phê duyệt có hiệu lực; tổng hiện hành 8, phần tăng thêm 2; không đưa điểm MA vào điểm trung bình BS theo BS-CN-2026-v2 |
| Kiểm tra đăng ký sau công nhận | ENG210 đáp ứng tiên quyết COM310, nhưng BS-DK-2026-v1 vẫn chặn giữ đồng thời COM310-01 và MGT220-01 trùng buổi; suất MGT220-01 phải xét lại theo danh sách chờ hợp lệ và sức chứa hiện thời |
| Kết thúc bàn giao | Từ ngày hiệu lực 01/09, nguồn ghi chuyển đi theo quyết định; đích chỉ hoàn tất tiếp nhận khi điều kiện BS-TN-2026-v3 đã đủ. Đóng bàn giao sau xác nhận đủ và đối soát; khoản tài chính còn mở chỉ chuyển sang đầu mối riêng nếu tiêu chí đóng cho phép |

**Ba lựa chọn thiết kế và lý do:**

1. **Giữ ảnh chụp cùng bản bổ sung:** vì người nhận cần giải thích quyết định 6 tín chỉ đã dựa trên bằng chứng nào, kể cả khi tổng hiện hành về sau là 8. Ghi đè gói cũ sẽ làm mất căn cứ kiểm toán.
2. **Công nhận theo yêu cầu chương trình đích, không cộng các dòng nguồn:** vì R02 và R04 là hai lần đăng ký MAT102, không phải hai phần nội dung khác nhau; chỉ bằng chứng được chấp nhận mới đáp ứng MAT120.
3. **Tách rút đăng ký, phân bổ suất và quyết toán phí:** vì rút R06 làm thay đổi quyền chiếm suất nhưng số tiền hoàn còn phụ thuộc quy định tài chính; người kế tiếp vẫn phải được kiểm tra đủ điều kiện, không nhận suất chỉ vì có thông báo chuyển đi.

**Ngoại lệ cần chặn:** nếu BS chỉ nhận được thông báo người học nói phúc khảo đã đạt mà chưa có bản chính thức, ENG210 vẫn chờ theo BS-CN-2026-v2. Nếu MA gửi lại cùng bản bổ sung, BS ghi nhận lần nhận nhưng không công nhận thêm 2 tín chỉ lần nữa.

Tiêu chí chấp nhận cho bộ kết quả:

- **Cho trước** gói phiên bản 1 có PK-88 còn mở, **khi** BS xét đợt đầu, **thì** chỉ công nhận 6 tín chỉ đủ căn cứ và lưu ENG210 đang chờ cùng lý do.
- **Cho trước** R06 đã rút và suất đã trả, **khi** nhận lại cùng thông báo, **thì** số suất trống không tăng lần nữa và lịch sử xử lý dẫn cùng quyết định.
- **Cho trước** quyết định bổ sung ENG210 đã có hiệu lực, **khi** An yêu cầu giữ hai lớp trùng buổi, **thì** không chấp nhận cả hai dù tiên quyết đã đủ.
- **Cho trước** kênh chuyển báo thành công nhưng BS chưa xác nhận đủ hồ sơ, **khi** rà soát đóng bàn giao, **thì** hồ sơ còn chờ xác nhận thay vì tự chuyển sang đã hoàn tất.

### 9.3. Các câu kiểm chứng tình huống

1. Ngày 25/08, dữ liệu nào được đưa vào gói bàn giao và phần nào phải gắn trạng thái chưa kết thúc?
2. Có thể cộng 3 tín chỉ của R02 và 3 tín chỉ của R04 thành 6 tín chỉ MAT102 không?
3. BS có thể hoàn tất công nhận bao nhiêu tín chỉ từ dữ kiện đã đủ điều kiện? ENG201 được xử lý thế nào?
4. Ngày 28/08 cần xử lý gì với R06 và suất tại MA-BUS202-01?
5. Ngày 30/08, PK-88 có quyết định cuối: E05 đạt 5,6 và kết quả ENG201 đủ điều kiện theo chính sách nguồn. Hai bên phải làm gì nếu gói phiên bản 1 đã được nhận?
6. Sau khi công nhận ENG210, An có được đăng ký đồng thời COM310-01 và MGT220-01 không?
7. Nếu MA phát hành nhầm hai lần thông báo hoàn thành chuyển đi, điều gì cần giữ nguyên?

<details>
<summary>9.4. Đáp án đối chiếu 7 câu kiểm chứng tình huống</summary>

**Câu 1:** gói có các định danh, chương trình nguồn, chính sách, quyết định và dữ liệu học tập cần thiết. Giữ R02 và R04 là hai lần đăng ký khác nhau; xác định R04 là bằng chứng kết quả tích lũy hiện hành. ENG201 gắn PK-88 đang mở. R06 phải phản ánh đúng trạng thái tại ngày chốt: đang đăng ký và có kế hoạch rút, không ghi là đã rút khi thao tác chưa xảy ra. Ngày hiệu lực chuyển vẫn là 01/09, không đổi thành ngày phát hành gói.

**Câu 2:** không. Hai lần đăng ký của cùng học phần không tạo hai phần nội dung khác nhau để cộng tín chỉ. Theo dữ kiện, kết quả đạt R04 được dùng để xét MAT120; R02 vẫn là lịch sử tại nguồn.

**Câu 3:** các bằng chứng đủ điều kiện cho EDU110 và MAT120 tạo cơ sở công nhận tổng cộng **6 tín chỉ**, sau quyết định hợp lệ của BS. Hai tín chỉ ENG210 còn chờ. Không cộng 3 tín chỉ BUS202 chưa học, không tính R02 lần thứ hai và không tự nhập điểm 7,0 hoặc 6,5 vào điểm trung bình BS.

**Câu 4:** rút R06 theo quyết định và chính sách đã nêu, ghi rõ lý do, ngày xử lý và hiệu lực. Đối chiếu học phí riêng. Suất được trả đúng một lần cho nghiệp vụ lớp học phần; nếu có danh sách chờ, việc mời người kế tiếp tuân theo cơ chế của lớp. Gói đã chốt trước đó cần được bổ sung bằng thông tin xử lý R06 theo quy trình bàn giao thống nhất.

**Câu 5:** MA giữ bản gói phiên bản 1 để đối chiếu, phát hành bổ sung hoặc phiên bản thay thế có chỉ rõ thay đổi của E05/R05 và căn cứ PK-88. BS xác thực bản mới, liên kết với hồ sơ cũ và xét bổ sung ENG210. Khi quyết định bổ sung có hiệu lực, tổng tín chỉ được công nhận trong ví dụ là **8**, không phải thêm lại cả 8 vào 6 đã công nhận.

**Câu 6:** chưa thể kết luận được quyền đăng ký chỉ từ công nhận tín chỉ. An đã có thể đáp ứng phần tiên quyết ENG210 sau quyết định, nhưng hai lớp vẫn trùng lịch. Theo giả định không cho phép đăng ký trùng buổi, An không thể giữ cả hai; cần chọn hoặc tìm lớp khác. Suất cuối của MGT220-01 còn phải qua kiểm tra cạnh tranh và danh sách chờ tại thời điểm đăng ký.

**Câu 7:** không tạo lần chuyển đi thứ hai, không rút R06 thêm lần nữa, không giải phóng thêm suất, không hoàn phí hai lần và không nhân đôi số tín chỉ công nhận. Lần nhận lại cần được ghi nhận như thông báo lặp của cùng quyết định hoặc phiên bản, không như nghiệp vụ mới.

</details>

## 10. Bổ sung, đính chính và hủy sau phát hành

### Bổ sung hồ sơ thiếu

Nếu đích báo thiếu đề cương EDU101, nguồn bổ sung đúng phiên bản An đã học. Một đề cương hiện hành cùng mã nhưng đã đổi nội dung không thay thế được bằng chứng cũ nếu chưa được giải thích và chấp nhận.

Ghi rõ tài liệu bổ sung cho gói nào, thay thế tệp nào hay chỉ thêm mới. Không yêu cầu người nhận đoán bản nào là chính thức từ tên tệp.

### Đính chính kết quả

Khi có phúc khảo, sửa sai hoặc thu hồi kết quả:

1. Nguồn xác định đúng kết quả bị tác động và thẩm quyền sửa.
2. Phát hành bản đính chính liên kết quyết định và gói đã gửi.
3. Đích xác nhận đã nhận và đánh giá ảnh hưởng tới quyết định công nhận.
4. Rà soát học phần tiên quyết, lớp đang đăng ký, tiến độ học và xét tốt nghiệp đã dùng kết quả đó.
5. Ghi kết quả xử lý và người chịu trách nhiệm, kể cả khi quyết định đích không thay đổi.

Bản nhận mới không được xóa bằng chứng rằng trước đó đích đã quyết định dựa trên bản cũ.

### Rút yêu cầu hoặc hủy quyết định

Trước khi được phê duyệt, việc rút yêu cầu thường chỉ ảnh hưởng hồ sơ chuyển. Sau khi quyết định đã có hiệu lực, quay lại trường nguồn có thể cần quyết định khôi phục hoặc tiếp nhận mới tùy chính sách.

Không thiết kế nút “hoàn tác” để tự phục hồi mọi đăng ký, suất học, học phí và quyền dự thi. Suất cũ có thể đã được cấp cho người khác; lớp đã bắt đầu; BS có thể đã tạo quan hệ học tập. Cần một quy trình xử lý tác động ở cả hai cơ sở, không chỉ đổi lại một nhãn trạng thái.

## 11. Bảo mật, thẩm quyền và trách nhiệm giữ hồ sơ

Bàn giao không đồng nghĩa nguồn xóa sạch lịch sử. Nghĩa vụ giữ hồ sơ, cung cấp bản xác nhận và thời hạn lưu phải được xác định theo chính sách và yêu cầu áp dụng cho từng cơ sở.

Các kiểm soát nghiệp vụ quan trọng:

- Chỉ gửi tới người nhận và kênh đã được xác minh; không dùng địa chỉ do một tin nhắn không rõ nguồn cung cấp.
- Xác định căn cứ cho việc chia sẻ, mục đích, loại dữ liệu và sự đồng ý khi trường hợp đó cần có.
- Giới hạn hồ sơ theo mục đích tiếp nhận và xét công nhận; không gửi kèm toàn bộ ghi chú nội bộ.
- Phân quyền tách người chuẩn bị, người kiểm tra, người phê duyệt và người phát hành khi quy trình yêu cầu.
- Ghi nhận ai xem, phát hành, tải, nhận và xác nhận phiên bản nào.
- Có cách báo gửi nhầm, hạn chế tiếp tục truy cập và xử lý sự cố; không coi xóa thư đã gửi là thu hồi hoàn toàn dữ liệu.
- Bảo vệ cả tệp lẫn thông tin bổ sung qua email hoặc điện thoại. Không xác nhận điểm cho người gọi chỉ vì họ biết mã sinh viên.
- Với người học chưa thành niên hoặc người đại diện, xác minh quyền yêu cầu và quyền nhận thông tin theo quy định thực tế, không tự suy từ quan hệ được khai báo.

Một bản sao gửi cho người học và bản chính thức gửi tới đích có thể khác cách xác thực hoặc phạm vi sử dụng. Cần mô tả rõ thay vì cùng đặt tên “bảng điểm” rồi coi hai bản có giá trị giống nhau.

## 12. Đối soát và điều kiện đóng hồ sơ

Không chỉ kiểm đếm số tệp. Cần đối soát theo nội dung nghiệp vụ:

| Điểm kiểm tra | Bằng chứng cần có |
|---|---|
| Đúng người | Ánh xạ định danh nguồn và đích đã xác minh |
| Đúng quyết định | Mã quyết định, cơ sở ban hành, ngày và phạm vi hiệu lực |
| Đúng chương trình | Nguồn đúng phiên bản đã học; đích đúng phiên bản được xếp vào |
| Đúng kết quả | Các lần học, lần thi liên quan không bị gộp; trạng thái điểm rõ |
| Đúng phiên bản gói | Có danh mục, thời điểm chốt và liên kết bản bổ sung hoặc thay thế |
| Đúng xử lý đang mở | Phúc khảo, đăng ký kỳ sau, tài chính có người theo dõi và kết quả hoặc cách chuyển tiếp |
| Đúng xác nhận | Người nhận có thẩm quyền đã phản hồi, không chỉ kênh chuyển báo thành công |

Tiêu chí đóng hồ sơ cần chỉ rõ việc nào bắt buộc đã xong và việc nào được phép theo dõi ở hồ sơ khác. Ví dụ: bàn giao có thể được đóng khi BS xác nhận nhận đủ gói cùng danh sách phúc khảo đang mở và hai bên thống nhất cơ chế cập nhật. Việc công nhận ENG210 vẫn chờ ở hồ sơ xét công nhận. Nếu chính sách yêu cầu kết quả cuối mới cho đóng, phải chờ theo chính sách đó.

Không dùng một chỉ số “đã chuyển 100%” khi chưa nói rõ nó đo chuyển trạng thái học tập, chuyển tệp hay hoàn tất công nhận tín chỉ.

## 13. Các tình huống kiểm chứng trọng yếu

| Tình huống | Kết quả nghiệp vụ cần quan sát |
|---|---|
| Gửi lại cùng yêu cầu chuyển | Một hồ sơ đang xử lý, không hai quyết định song song do thao tác lặp |
| Có thư tiếp nhận nhưng chưa đủ điều kiện | Đích giữ trạng thái có điều kiện; không coi là nhập học hoàn tất |
| Tên khớp nhưng định danh mâu thuẫn | Dừng gắn hồ sơ, chuyển kiểm tra danh tính; không gửi nhầm bảng điểm |
| Quyết định ký hôm nay, hiệu lực kỳ sau | Quyền học hiện tại xử lý theo mốc hiệu lực và chính sách, không bị đóng sớm |
| Học phần cùng mã nhưng khác phiên bản đề cương | Không tự động coi tương đương; dùng bằng chứng đúng lần học |
| Hai lần đăng ký cùng học phần | Giữ riêng lịch sử; không cộng trùng tín chỉ công nhận |
| Phúc khảo xong sau phát hành | Có bản bổ sung, xác nhận nhận và đánh giá ảnh hưởng ở đích |
| Nguồn gửi bản bổ sung hai lần | Một thay đổi có hiệu lực; không cộng tín chỉ, hoàn phí hoặc trả suất hai lần |
| Chuyển đi đồng thời tranh suất cuối | Rút đăng ký và phân bổ suất nhất quán, không vượt sức chứa |
| Có công nhận tiên quyết nhưng hai lớp trùng lịch | Không bỏ qua kiểm tra lịch hoặc điều kiện lớp |
| Gói nhận được nhưng thiếu tài liệu bắt buộc | Có phản hồi thiếu và đầu mối bổ sung; chưa tuyên bố hồ sơ đủ |
| Hủy chuyển sau khi suất cũ đã được cấp | Không tự chiếm lại suất; thực hiện quyết định xử lý tác động |
| Hai cơ sở áp dụng chính sách khác nhau | Mỗi kết luận mang đúng cơ sở và phiên bản, không dùng một bộ quy tắc chung |

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Đổi sang “đã chuyển đi” ngay ngày ký | Gộp ngày ban hành với ngày hiệu lực; sinh viên mất quyền học trước thời điểm được phép | Sai: ký 20/08 thì khóa học ngay. Đúng: lưu riêng ngày ký 20/08 và hiệu lực 01/09, xử lý quyền từng lớp theo MA-CT-2026-v1 |
| Xuất MAT102 thành hai khoản 3 tín chỉ để đích cộng 6 | Nhầm lần đăng ký học lại với học phần khác; công nhận vượt khối lượng thực học | Giữ R02/E02 và R04/E04 riêng, ghi kết quả tích lũy nguồn, chỉ ánh xạ bằng chứng hợp lệ sang MAT120 theo BS-CN-2026-v2 |
| Coi thông báo chuyển tệp thành xác nhận hồ sơ đủ | Không phân biệt giao nhận kỹ thuật, xác thực và chấp nhận nghiệp vụ; đích có thể thiếu đề cương để xét | Ghi ba kết quả riêng: đã nhận, đã xác thực, đủ/thiếu; chỉ đóng bàn giao khi đạt tiêu chí đã thống nhất và có người có thẩm quyền xác nhận |
| Ghi đè gói cũ khi phúc khảo đổi điểm | Chỉ quan tâm điểm hiện tại; không giải thích được vì sao quyết định cũ khác quyết định mới | Giữ phiên bản 1, phát hành bản bổ sung dẫn PK-88/R05/E05, chỉ rõ phần thay đổi và quyết định công nhận bị ảnh hưởng |
| Công nhận ENG210 rồi cho giữ cả hai lớp trùng buổi | Coi tiên quyết là điều kiện duy nhất; tạo xung đột lịch hoặc chiếm suất không hợp lệ | Sau công nhận, kiểm tra tiếp lịch và sức chứa của từng lớp theo BS-DK-2026-v1; từ chối giữ đồng thời hai lớp trùng buổi |
| Thông báo chuyển đi lặp làm trả suất hoặc hoàn phí lần hai | Dùng mỗi lần nhận thông báo như một nghiệp vụ mới; vượt sức chứa sau phân bổ hoặc sai công nợ | Đối chiếu cùng quyết định, lần đăng ký và hành động đã xử lý; thông báo lặp chỉ bổ sung dấu vết nhận, không phát sinh thêm lần trả suất hay chứng từ hoàn |
| Dùng quy định mới nhất của đích cho mọi người chuyển tới | Bỏ qua chương trình theo khóa và điều khoản chuyển tiếp; xét sai tương đương hoặc quyền đăng ký | Lưu BS-BA-2026-v3 và chính sách áp dụng cho đúng nhóm tiếp nhận; khi thay đổi phiên bản phải có căn cứ áp dụng, không tự chuyển toàn bộ hồ sơ cũ |

## Bài thực hành

Bốn bài dưới đây **độc lập** với nhau và với tình huống An. Tên cơ sở, mã, ngày và chính sách đều giả định; chỉ dùng điều kiện đã cho, không suy thêm quy định học vụ chung.

### Bài 1 — Giữ đúng bằng chứng học lại

Sinh viên P-A17 thuộc cơ sở P, chương trình P-K2025-v1. Học phần STA101 có 3 tín chỉ: lần đăng ký R11 tại lớp P-STA101-01, kỳ HK1-2025, lần thi E11 có kết quả chính thức không đạt; lần học lại R12 tại lớp P-STA101-03, kỳ HK2-2025, lần thi E12 chính thức đạt 7,0. Chính sách P-KQ-v1 chọn R12 làm kết quả tích lũy hiện hành. Q tiếp nhận theo Q-K2026-v2; Q-CN-v2 đã duyệt tương đương nội dung STA101 với QSTA110 (3 tín chỉ), chỉ công nhận một lần từ bằng chứng đạt và không nhập điểm nguồn vào điểm trung bình Q. Gói P-Q-017 phiên bản 1 đã xác thực, không có mục đang mở.

**Đầu ra:** lập hai dòng lịch sử nguồn giữ đủ học phần, lớp, kỳ, lần đăng ký và lần thi; lập một dòng công nhận gồm bằng chứng được dùng, yêu cầu đích, số tín chỉ, chương trình và chính sách áp dụng. Giải thích có được cộng 6 tín chỉ hoặc lấy trung bình điểm hai lần học không.

### Bài 2 — Ảnh chụp không phải trạng thái tương lai

Tại cơ sở R, sinh viên R-09 theo R-K2024-v3 có quyết định chuyển ký 10/07/2026, hiệu lực 01/08/2026. R-CT-v4 cho phép hoàn thành lớp hiện tại kết thúc 30/07; bắt buộc rút lớp của kỳ bắt đầu sau ngày hiệu lực trước 01/08. R21 là đăng ký lớp R-ECO201-01 của kỳ hiện tại; R22 là đăng ký lớp R-LAW202-02 của kỳ bắt đầu 05/08. Gói phiên bản 1 chốt 15/07 khi cả hai còn đăng ký. R22 thực sự được rút ngày 20/07. Nơi nhận S yêu cầu mọi thay đổi sau chốt phải được bổ sung, có xác nhận nhận; chưa có dữ kiện về chính sách hoàn phí.

**Đầu ra:** lập bảng 3 mốc 15/07, 20/07, 01/08 cho quan hệ học tập, R21, R22; nêu nội dung bản bổ sung và điều có thể/không thể kết luận về học phí. Không giả định R21 đã đạt vì chỉ biết ngày kết thúc lớp.

### Bài 3 — Đính chính làm mất căn cứ tiên quyết

U-26 học theo U-K2025-v1 tại U. V nhận người học vào V-K2026-v1 và đã công nhận U101 từ R31/E31 thành V101 (3 tín chỉ) theo V-CN-v3, dựa trên gói U-V-026 phiên bản 1 có kết quả chính thức đạt. V101 là tiên quyết của V201; lần đăng ký VR40 tại lớp V-V201-01 đã được chấp nhận. Sau đó U phát hành bản đính chính chính thức phiên bản 2: R31/E31 không đạt; không có kết quả đạt khác thay thế. V-CN-v3 quy định tạm ngừng dùng khoản công nhận bị đính chính để cấp đăng ký mới, trình người có thẩm quyền xét lại; không tự hủy đăng ký đã có, phải rà soát riêng ảnh hưởng. Hồ sơ không cung cấp kết quả xét lại cuối cùng.

**Đầu ra:** lập kế hoạch 5 bước từ nhận bản mới đến xử lý tác động tại V; nêu rõ điều gì đã biết, điều gì còn chờ quyết định đối với 3 tín chỉ V101 và VR40. Chỉ ra bằng chứng cần giữ để giải thích vì sao VR40 từng được chấp nhận.

### Bài 4 — Bàn giao cùng lúc phân bổ suất cuối

T chuyển từ W sang X, từ chương trình W-K2025-v2 sang X-K2026-v1. Quyết định W-CT-44 hiệu lực 01/09/2026 yêu cầu rút đăng ký WR50 tại lớp W-BUS101-01 của kỳ bắt đầu 05/09. Lớp có sức chứa 30, đang đủ 30 người gồm T. W-DK-v2 ưu tiên người chờ hợp lệ theo thứ tự, kiểm tra lại điều kiện khi cấp suất: W1 đứng đầu, còn đủ điều kiện và xác nhận nhận suất trong tình huống này; W2 đứng sau; N gửi yêu cầu đăng ký mới cùng lúc rút WR50. Hai thông báo giống nhau về W-CT-44/WR50 được gửi tới bộ phận lớp. W-DK-v2 không cho vượt sức chứa; cùng một lần rút chỉ giải phóng một suất.

X-TN-v1 chỉ hoàn tất tiếp nhận sau xác thực đủ hồ sơ. X đã nhận tệp gói W-X-044 phiên bản 1 nhưng thiếu đề cương đúng phiên bản của học phần W101 (3 tín chỉ). X-CN-v2 yêu cầu đề cương đó để xét tương đương X101 trong X-K2026-v1; chưa có quyết định công nhận. W-CT-v2 cho đóng bàn giao khi X xác nhận đủ hồ sơ và đã ghi kết quả xử lý WR50; xét công nhận là hồ sơ riêng.

**Đầu ra:** lập bảng xử lý WR50, số người chiếm suất, W1, W2, N, thông báo lặp, tiếp nhận X và xét X101; viết 3 tiêu chí Cho trước–Khi–Thì cho suất, nhận hồ sơ và đóng bàn giao. Nêu việc cần làm tiếp, không tự cho T có tín chỉ X101.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1:** hai dòng nguồn là `STA101 / P-STA101-01 / HK1-2025 / R11 / E11 / không đạt` và `STA101 / P-STA101-03 / HK2-2025 / R12 / E12 / đạt 7,0`. Dòng công nhận dùng R12/E12 trong gói P-Q-017 phiên bản 1 để đáp ứng QSTA110, 3 tín chỉ, Q-K2026-v2, Q-CN-v2, sau quyết định hợp lệ của Q. P-KQ-v1 giải thích vì sao R12 là kết quả tích lũy nguồn. Không cộng 6 vì đây là hai lần học của cùng nội dung; không lấy trung bình điểm vì Q-CN-v2 không nhập điểm nguồn vào điểm trung bình Q.

**Bài 2:**

| Mốc | Quan hệ tại R | R21 | R22 |
|---|---|---|---|
| 15/07 | Chưa đến hiệu lực chuyển; giữ quyền theo R-CT-v4 | Còn đăng ký lớp hiện tại | Còn đăng ký, kèm kế hoạch rút; không ghi rút trước khi xử lý |
| 20/07 | Vẫn chưa đến hiệu lực chuyển | Được tiếp tục tới khi lớp kết thúc theo chính sách | Đã rút, gắn quyết định, ngày xử lý và lớp cụ thể |
| 01/08 | Chuyển đi có hiệu lực | Giữ lịch sử lớp đã kết thúc 30/07; chưa đủ dữ kiện kết luận điểm hoặc đạt | Không còn chiếm suất; không rút hay trả suất lần nữa |

Bản bổ sung dẫn gói phiên bản 1, R22, trạng thái trước/sau và chứng cứ xử lý 20/07; cần S xác nhận nhận. Giữ ảnh chụp 15/07 vì nó đúng ở thời điểm chốt. Chỉ có thể mở đối soát khoản phí gắn R22; chưa thể xác định số tiền hoàn hoặc khẳng định được hoàn do không có chính sách tài chính.

**Bài 3:** (1) V xác thực bản đính chính, nguồn phát hành và liên kết phiên bản 1; (2) đối chiếu đúng U-26, U-K2025-v1, R31/E31, ghi không đạt và giữ bản cũ; (3) theo V-CN-v3, đánh dấu khoản công nhận V101 cần xét lại, ngừng dùng nó cho đăng ký mới; (4) trình người có thẩm quyền quyết định với V-K2026-v1, chưa tự kết luận thu hồi vĩnh viễn 3 tín chỉ; (5) rà soát riêng VR40, các quyền học/thi và kế hoạch học bị ảnh hưởng, lưu quyết định xử lý cùng đầu mối theo dõi. VR40 không tự bị xóa vì chính sách đã yêu cầu xét riêng. Gói phiên bản 1, quyết định công nhận cũ, mốc hiệu lực và nhật ký chấp nhận VR40 chứng minh tại thời điểm đó hệ thống dùng căn cứ nào; bản mới không được xóa lịch sử này.

**Bài 4:**

| Đối tượng | Kết quả |
|---|---|
| WR50 | Rút theo W-CT-44 và giữ lịch sử, trả đúng một suất |
| Số người chiếm suất | 30 → 29 khi rút; 29 → 30 khi W1 được cấp và xác nhận; không tăng sức chứa |
| W1 | Được ưu tiên và đã đủ điều kiện theo W-DK-v2, nhận suất duy nhất |
| W2 | Không nhận thêm suất trong ca này; tiếp tục theo danh sách chờ của lớp |
| N | Không được vượt W1 hoặc chiếm suất thứ 31; có thể xử lý yêu cầu chờ theo W-DK-v2 nếu cơ chế đó cho phép |
| Thông báo lặp | Ghi thêm lần nhận của cùng hành động, không tạo lần rút/trả suất thứ hai |
| Tiếp nhận X | Mới nhận tệp, chưa đủ xác thực hồ sơ theo X-TN-v1 vì thiếu tài liệu bắt buộc |
| X101 | Chờ đủ đề cương và quyết định theo X-CN-v2, không tự có 3 tín chỉ chỉ vì W101 ghi 3 tín chỉ |

Ba tiêu chí: **Cho trước** lớp đủ 30 và W1 đủ điều kiện đứng đầu, **khi** WR50 rút cùng yêu cầu mới N, **thì** chỉ W1 nhận suất, tổng không vượt 30 kể cả khi thông báo rút đến hai lần. **Cho trước** thiếu đề cương W101, **khi** X nhận tệp, **thì** ghi đã nhận nhưng còn thiếu và giữ tiếp nhận chưa hoàn tất. **Cho trước** X chưa xác nhận đủ, **khi** W rà soát đóng, **thì** chưa được đóng dù WR50 đã xử lý. Việc tiếp theo là W bổ sung đúng đề cương, X xác thực và xác nhận đủ; khi đó W có thể đóng bàn giao theo W-CT-v2, còn X tiếp tục xét công nhận riêng. Hai cơ sở dùng chính sách riêng nên việc cấp suất ở W không thay cho điều kiện tiếp nhận ở X.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một hồ sơ bàn giao đã đóng vẫn có thể còn hồ sơ công nhận tín chỉ đang mở?
2. Học lại và thi lại khác nhau thế nào khi lập bằng chứng bàn giao?
3. Gói chốt trước ngày hiệu lực chuyển đi nên phản ánh trạng thái lúc chốt hay trạng thái dự kiến? Vì sao?
4. Vì sao cùng mã học phần và cùng số tín chỉ ở hai trường vẫn chưa đủ kết luận tương đương?
5. Điều gì có thể sai nếu một điều chỉnh công nhận tín chỉ chỉ cập nhật tổng tích lũy mà không rà soát các lớp phụ thuộc?
6. Vì sao hủy quyết định chuyển không được tự phục hồi suất lớp cũ và mọi quyền dự thi?

<details>
<summary>Đáp án gợi ý cho 6 câu tự kiểm tra</summary>

1. Bàn giao xác nhận hồ sơ đã chuyển đủ theo tiêu chí hai bên; công nhận là quyết định học thuật riêng của đích đối với chương trình áp dụng. Hai hồ sơ có thể có thời điểm hoàn tất khác nhau nếu chính sách cho phép và có đầu mối theo dõi phần còn mở.
2. Học lại tạo lần đăng ký riêng, có thể ở lớp và kỳ khác; thi lại có thể là lần thi khác trong cùng lần đăng ký tùy chính sách. Phải giữ quan hệ học phần–lớp–kỳ–lần đăng ký–lần thi để không cộng tín chỉ trùng hoặc sửa nhầm kết quả.
3. Phản ánh sự thật tại lúc chốt và ghi riêng kế hoạch tương lai. Nếu ghi dự kiến như đã xảy ra, người nhận sẽ hiểu sai quyền học hoặc kết quả xử lý; thay đổi thực tế sau chốt cần được bổ sung có phiên bản.
4. Mã có phạm vi cơ sở và phiên bản nội dung; số tín chỉ chưa chứng minh cùng chuẩn đầu ra hoặc cùng khối lượng quy đổi. Đích phải xét bằng chứng đúng phiên bản trong chương trình áp dụng và chính sách công nhận của mình.
5. Một lớp có thể đã được đăng ký dựa vào học phần tiên quyết nay không còn đủ căn cứ; tiến độ hoặc điều kiện tốt nghiệp cũng có thể sai. Cần lập danh sách ảnh hưởng và quyết định xử lý theo chính sách, không âm thầm xóa lớp hoặc bỏ qua tác động.
6. Suất có thể đã cấp cho người khác, lịch thi hoặc điều kiện dự thi có thể thay đổi và đích có thể đã kích hoạt quan hệ học tập. Phục hồi cần quyết định và kiểm tra hiện trạng thay vì đảo ngược một nhãn trạng thái làm vượt sức chứa hay cấp quyền sai.

</details>

## Checklist nghiệm thu

- [ ] Định danh nguồn–đích đã đối chiếu; hồ sơ có tên giống nhưng định danh mâu thuẫn không bị tự gắn nhầm.
- [ ] Mỗi quyết định chỉ rõ cơ sở, chương trình theo khóa, phiên bản chính sách và phạm vi hiệu lực áp dụng.
- [ ] Ngày ký, ngày hiệu lực, thời điểm ghi nhận và thời điểm chốt gói được phân biệt; ca hiệu lực muộn không làm mất quyền học sớm.
- [ ] Gói giữ đúng học phần, lớp học phần, kỳ, lần đăng ký và lần thi; học lại không làm cộng hai lần tín chỉ cho cùng yêu cầu đích.
- [ ] Danh mục tài liệu, thang điểm, đề cương đúng phiên bản và trạng thái kết quả đủ để đích diễn giải; điểm chưa có không bị đổi thành 0.
- [ ] Phúc khảo đang mở có định danh và đầu mối; kết quả sau chốt tạo bản bổ sung có liên kết, không ghi đè bằng chứng đã dùng.
- [ ] Từng đăng ký kỳ sau có kết quả xử lý; gửi lại thông báo rút không làm trả suất hoặc hoàn phí thêm lần nữa.
- [ ] Ca tranh suất cuối kiểm tra thứ tự chờ, điều kiện hiện thời và sức chứa; rút một đăng ký không cho hai người cùng nhận suất.
- [ ] Công nhận tín chỉ chỉ đáp ứng đúng yêu cầu của chương trình đích; kiểm tra tiên quyết, trùng lịch và suất vẫn chạy riêng khi đăng ký.
- [ ] Chỉ người nhận/kênh đã xác minh được nhận dữ liệu cần thiết; quyền phát hành và lịch sử truy cập được đối chiếu.
- [ ] Xác nhận đã nhận, đã xác thực, đủ hồ sơ và đã công nhận được lưu riêng; đóng bàn giao có bằng chứng đúng tiêu chí và đầu mối cho việc còn mở.
- [ ] Hủy hoặc đính chính đã có danh sách ảnh hưởng tới đăng ký, thi, phí và tốt nghiệp; không tự phục hồi quyền khi chưa có quyết định phù hợp.

## 14. Kết luận

Một quy trình chuyển trường tốt giữ được ba sự thật độc lập: **nguồn đã chứng nhận điều gì, đích đã tiếp nhận theo điều kiện nào và kết quả nào đã được công nhận trong chương trình đích**.

Các mối nối quyết định chất lượng là định danh người học, chương trình theo khóa, các lần đăng ký và lần thi, thời điểm hiệu lực, phiên bản chính sách và phiên bản hồ sơ bàn giao. Nếu giữ đúng các mối nối đó, hệ thống có thể xử lý học lại, phúc khảo, đăng ký đang mở và đính chính mà không làm mất lịch sử hoặc cấp sai quyền học.

## Tài liệu tham khảo

1. **Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học.** Tra cứu các nội dung chuyển cơ sở đào tạo, công nhận kết quả học tập và chuyển đổi tín chỉ; khi áp dụng cần đối chiếu văn bản sửa đổi/thay thế, quy định của cơ sở và đối tượng thực tế. Cổng chính thức để tìm theo số hiệu: [Bộ Giáo dục và Đào tạo](https://moet.gov.vn/).
2. **European Commission — ECTS Users’ Guide (2015).** Tra cứu các mục về công nhận tín chỉ, Transcript of Records và tài liệu phục vụ dịch chuyển người học; dùng để đối chiếu cách mô tả bằng chứng và khối lượng, không coi ECTS tự động tương đương tín chỉ tại mọi cơ sở. Tra theo tên tài liệu tại [European Education Area](https://education.ec.europa.eu/).
3. **1EdTech — Comprehensive Learner Record (CLR) Standard 2.0.** Tra cứu mô hình kết quả học tập, bên phát hành, bằng chứng và trao đổi hồ sơ để thiết kế thông tin bàn giao có thể kiểm chứng; chuẩn trao đổi không thay quyết định tiếp nhận hoặc công nhận của trường đích. Tra theo tên chuẩn tại [1EdTech Consortium](https://www.1edtech.org/).

Các liên kết là cổng chính thức, không phải đường dẫn văn bản con đã đối chiếu trong bài. Bài không khẳng định tính hiện hành pháp lý của từng văn bản; trước triển khai phải chốt văn bản và phiên bản áp dụng cho đúng cơ sở, khóa, chương trình và thời điểm.
