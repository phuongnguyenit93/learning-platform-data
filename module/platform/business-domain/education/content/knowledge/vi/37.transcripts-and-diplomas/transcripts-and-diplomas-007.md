# Phát hành, bàn giao và xác nhận người nhận bằng

> **Trọng tâm bài học:** Kiểm chứng riêng căn cứ phát hành, bản bằng sẵn sàng và quyền của người thực nhận trước khi hoàn tất bàn giao. **Nguyên tắc cốt lõi:** Một bản chỉ có một lần giao hoàn tất hợp lệ trong luồng này; lịch hẹn, thông báo hoặc cập nhật dở dang không thay thế được chứng cứ giao thực tế.

## Mục tiêu học tập

- Phân biệt trạng thái hồ sơ văn bằng, bản vật lý, lịch hẹn và lần bàn giao để không báo nhầm đã nhận.
- Thiết kế bộ kiểm tra quyền nhận trực tiếp hoặc nhận thay theo đúng hồ sơ, phạm vi và thời điểm.
- Lập biên nhận truy được bản đã trao, người nhận thực tế, căn cứ, nhân viên và chứng cứ.
- Xử lý hai quầy đồng thời, thao tác thử lại và sai lệch mất kết nối mà không tạo bàn giao trùng.
- Đối soát tồn bản cuối ca, theo dõi hồ sơ chưa nhận và giới hạn dữ liệu chia sẻ theo nhiệm vụ.

## 1. Bằng được phát hành chưa có nghĩa là người học đã nhận bằng

Trong nghiệp vụ quản lý đào tạo, quyết định công nhận tốt nghiệp, bản ghi văn bằng, bản bằng được tạo và lần bàn giao là các đối tượng khác nhau. Nếu gom chúng thành một trạng thái “đã cấp”, cơ sở đào tạo không thể trả lời chắc chắn: bằng nào đã được ký, bản nào đang ở kho, ai đã nhận, nhận thay theo căn cứ nào và bằng chứng bàn giao nằm ở đâu.

Bài học tập trung vào đoạn nghiệp vụ từ hồ sơ được phép phát hành đến bàn giao có chứng cứ. Việc xét tốt nghiệp, xử lý sai nội dung văn bằng, cấp lại hoặc thu hồi chỉ xuất hiện như đầu vào, điểm chặn hoặc luồng chuyển tiếp; không thay thế quy trình chuyên trách của các nghiệp vụ đó.

Sau bài học, người học cần phân tích được:

- Khi nào một hồ sơ được phép chuyển sang phát hành, và căn cứ đó thuộc chương trình, khóa học, cơ sở đào tạo, phiên bản chính sách nào.
- Cách tách trạng thái hồ sơ văn bằng, từng bản bằng và từng lần bàn giao.
- Ai được nhận trực tiếp hoặc nhận thay, dữ liệu nào đủ để xác nhận và khi nào phải dừng.
- Cách tránh bàn giao trùng khi nhiều quầy, nhiều kênh hoặc nhiều người cùng yêu cầu nhận.
- Cách ghi nhận giao thành công, giao thất bại, chưa đến nhận và sai lệch sau khi đã có biên nhận.

## 2. Phạm vi và các khái niệm không được nhập nhằng

| Khái niệm | Ý nghĩa trong nghiệp vụ | Không được coi là |
|---|---|---|
| Quyết định công nhận tốt nghiệp | Căn cứ được cơ quan/người có thẩm quyền của cơ sở đào tạo phê duyệt | Bằng vật lý đã được tạo hoặc đã được trao |
| Hồ sơ văn bằng | Bản ghi gắn người học, văn bằng, quyết định và dữ liệu được duyệt | Một tệp in tùy ý hoặc một lần hẹn nhận |
| Số hiệu phôi/bản vật lý | Định danh vật mang văn bằng theo cách quản lý của cơ sở | Mã sinh viên hoặc số thứ tự người đến nhận |
| Số vào sổ cấp văn bằng | Định danh trong sổ cấp theo quy tắc áp dụng | Mặc nhiên trùng số hiệu phôi |
| Bản bằng | Một đối tượng được kiểm soát khi tạo, ký, lưu kho và bàn giao | Toàn bộ hồ sơ tốt nghiệp |
| Lịch hẹn nhận | Cam kết phục vụ tại thời điểm, địa điểm, kênh xác định | Quyền sở hữu bằng hoặc bằng chứng đã nhận |
| Người nhận | Cá nhân thực tế nhận bản bằng trong một lần bàn giao | Luôn là người đứng tên trên bằng |
| Biên nhận | Chứng cứ của một lần bàn giao đã hoàn tất | Chỉ là nút “đã nhận” do nhân viên chọn |
| Thông báo sẵn sàng nhận | Thông tin để người học tổ chức việc nhận | Bằng chứng người học đã đọc hoặc đã cầm bằng |

Một sinh viên có thể có nhiều quan hệ đào tạo hoặc nhiều văn bằng ở các chương trình khác nhau. Vì vậy, khóa của hồ sơ không thể chỉ là mã sinh viên. Cần xác định ít nhất cơ sở đào tạo, người học, quan hệ/chương trình đào tạo, loại văn bằng và quyết định tương ứng.

Tên gọi và quy tắc đánh số trong bảng là mô hình phân tích. Cơ sở thực tế phải xác định thuật ngữ, thẩm quyền và cách quản lý theo quy định đang áp dụng, không tự lấy số hiệu phôi làm số vào sổ vì hai trường “đều có vẻ là số bằng”.

## 3. Bối cảnh xuyên suốt: một chính sách giả định, không phải quy định chung

Các ví dụ dưới đây dùng **Trường Đại học Minh Hòa**, một cơ sở giả định, với bộ quy tắc nội bộ **MH-VB-2027.1**, áp dụng cho đợt bàn giao tháng 7/2027. Các mốc thời gian và điều kiện chỉ là dữ liệu bài tập, không phải quy định pháp luật hay hướng dẫn cho mọi trường.

Người học khóa C2022 chương trình Công nghệ thông tin được xét theo **CT-CNTT-C2022 v2** và chính sách học vụ **MH-HV-C2022.3**. Khóa C2023 dùng chương trình khác; không được lấy bảng học phần và điều kiện của C2023 áp cho C2022.

MH-VB-2027.1 quy định trong tình huống học tập này:

1. Chỉ đưa vào danh sách phát hành khi đã có quyết định công nhận tốt nghiệp hợp lệ và dữ liệu văn bằng được duyệt.
2. Chỉ đưa một bản vật lý vào trạng thái sẵn sàng bàn giao sau khi hoàn tất các bước ký, kiểm tra và nhập vị trí lưu giữ.
3. Nhận trực tiếp phải đối chiếu danh tính với hồ sơ đã được xác minh. Trường hợp thay đổi thông tin giấy tờ phải được bộ phận có thẩm quyền xác nhận liên kết danh tính.
4. Nhận thay cần hồ sơ ủy quyền theo danh mục trường chấp nhận và giấy tờ của người nhận. Bộ phận kiểm tra phải xác định phạm vi, hiệu lực, người được ủy quyền và văn bằng được nhận.
5. Đợt này chỉ bàn giao tại trường hoặc trong lễ có quầy kiểm soát tương đương; không gửi qua đơn vị vận chuyển. Tính năng giao chuyển không được tự bật vì đã lưu một địa chỉ liên hệ.
6. Mọi điểm chặn bàn giao phải có mã lý do, căn cứ chính sách và người/bộ phận chịu trách nhiệm giải quyết. Không tự suy ra “còn một khoản thu là giữ bằng”.
7. Giao thành công phải liên kết đúng bản bằng, người nhận, nhân viên giao, thời điểm và chứng cứ. Sai sót sau xác nhận được xử lý bằng hồ sơ điều chỉnh có dấu vết, không xóa lịch sử.

Khi chuyển từ ví dụ sang triển khai, cần thay toàn bộ các quy tắc giả định bằng chính sách đã được cơ sở xác nhận, gồm hiệu lực, phạm vi khóa/chương trình, thẩm quyền phê duyệt và cách xử lý chuyển tiếp. Phiên bản chính sách phát hành có thể khác phiên bản chính sách học vụ dùng để xét tốt nghiệp.

## 4. Đầu vào phát hành: lấy kết quả đã duyệt, không xét tốt nghiệp lại ở quầy

### 4.1. Bộ căn cứ tối thiểu

Mỗi hồ sơ phát hành cần trỏ được đến:

- Người học và quan hệ đào tạo được công nhận.
- Quyết định công nhận tốt nghiệp, trạng thái hiệu lực và phiên bản dữ liệu đi kèm.
- Chương trình áp dụng cho khóa, phiên bản chính sách học vụ dùng để xét.
- Nội dung văn bằng đã duyệt: họ tên, thông tin nhận dạng cần in, ngành/chương trình, trình độ, kết quả hoặc nội dung khác theo mẫu được cơ sở chấp thuận.
- Căn cứ xử lý các điểm chặn nếu có; thông tin về hiệu lực phải được kiểm tra lại ở bước nhạy cảm như trước bàn giao.
- Mẫu văn bằng, lô/phôi và thẩm quyền ký phù hợp với đợt phát hành.

Cần phân biệt hai mốc: **dữ liệu được đóng tại thời điểm phê duyệt** và **hiệu lực hiện tại của căn cứ**. Nội dung đã duyệt không tự thay đổi theo điểm đang hiển thị mới nhất; nhưng nếu quyết định bị đình chỉ hiệu lực trước bàn giao thì không được bỏ qua chỉ vì bản in đã hoàn thành.

### 4.2. Giữ đúng ngữ nghĩa của dữ liệu học vụ

Trong hồ sơ xét tốt nghiệp của sinh viên Mai, học phần Cơ sở dữ liệu có thể liên quan đến:

| Thành phần | Ví dụ | Vai trò với phát hành |
|---|---|---|
| Học phần | CSDL-201 thuộc CT-CNTT-C2022 v2 | Xác định yêu cầu chương trình |
| Lớp học phần | CSDL-201-N02 trong học kỳ HK1-2025 | Xác định lần tổ chức giảng dạy |
| Kỳ học | HK1-2025 | Ngữ cảnh thời gian đào tạo |
| Lần đăng ký | DK-MAI-042, lần học lại | Phân biệt với đăng ký cũ |
| Lần thi | THI-MAI-042-02 | Phân biệt từng lần đánh giá |
| Kết quả được công nhận | KQ-MAI-088, đã duyệt | Là chứng cứ đã dùng khi xét |

Không lấy điểm mới nhất của bất kỳ lớp học phần nào để ghi đè kết quả xét tốt nghiệp đã duyệt. Học lại, phúc khảo hoặc công nhận tín chỉ có thể làm phát sinh một kết quả mới, nhưng phải qua luồng cập nhật và phê duyệt thích hợp trước khi ảnh hưởng hồ sơ văn bằng.

Một quyết định công nhận tín chỉ cho sinh viên chuyển trường là căn cứ học vụ, không phải điểm thi tại trường hiện tại. Trạng thái bàn giao không được buộc “phải có mã lớp học phần nội bộ” cho mọi tín chỉ nếu CT-CNTT-C2022 v2 cho phép công nhận theo quyết định riêng.

Các vấn đề tiên quyết, trùng lịch, tranh suất cuối hoặc danh sách chờ đã được xử lý ở đăng ký và tổ chức đào tạo. Tại phát hành bằng, chúng chỉ liên quan nếu tạo ra sai lệch đã được xác nhận trong hồ sơ xét tốt nghiệp. Quầy nhận không tự chạy lại toàn bộ kiểm tra đăng ký, cũng không cho qua một điểm chặn chính thức với lý do “đã học xong từ lâu”.

### 4.3. Điểm chặn phải có đối tượng và phạm vi

Một trạng thái “có vướng mắc” quá chung chung dễ làm giữ nhầm văn bằng. Ví dụ, sinh viên học hai chương trình và chỉ một chương trình đang có hồ sơ xét lại; không được mặc định chặn cả hai văn bằng.

Mỗi điểm chặn cần mô tả:

- Chặn phát hành, chặn bàn giao hay chỉ yêu cầu kiểm tra thông tin.
- Hồ sơ, bản bằng hoặc quan hệ đào tạo bị ảnh hưởng.
- Căn cứ và phiên bản chính sách.
- Thời điểm hiệu lực, điều kiện gỡ chặn.
- Người có thẩm quyền tạo, xác nhận và gỡ.
- Nội dung được phép thông báo cho người học.

Một yêu cầu phúc khảo đang mở không tự động chặn mọi văn bằng. Cần xác định kết quả nào đang bị xem xét, có ảnh hưởng quyết định công nhận tốt nghiệp không và đã có chỉ dẫn xử lý có thẩm quyền nào.

## 5. Tách các vòng đời để không báo sai “đã cấp”

### 5.1. Ba trục trạng thái chính

| Trục | Các trạng thái minh họa | Điều cần kiểm soát |
|---|---|---|
| Hồ sơ văn bằng | Chờ duyệt dữ liệu → Được phép phát hành → Đang phát hành → Đã phát hành | Có căn cứ phê duyệt, dữ liệu và thẩm quyền |
| Bản vật lý | Đang tạo → Chờ ký → Chờ kiểm tra → Sẵn sàng bàn giao → Đã bàn giao | Một bản cụ thể, vị trí và chuỗi giữ gìn |
| Lần bàn giao | Đã đặt hẹn → Đang xác minh → Chờ xác nhận → Hoàn tất | Người nhận và chứng cứ của đúng giao dịch |

Điểm chặn, tình trạng hủy/hỏng và sai lệch phải được mô hình hóa rõ, không nhất thiết ép tất cả vào một cột trạng thái duy nhất. Chẳng hạn, một bản “sẵn sàng bàn giao” có thể đang bị chặn tạm thời vì cần xác minh danh tính; bản đó chưa trở thành “đã bàn giao”.

Thời điểm được gọi là “đã phát hành” phải được trường định nghĩa. Trong ví dụ MH-VB-2027.1, đó là khi bản đã ký được kiểm tra đạt, thông tin được ghi nhận vào sổ tương ứng và được phê duyệt đưa ra phục vụ bàn giao. Đây không phải thời điểm sinh viên nhận.

### 5.2. Chuyển trạng thái bàn giao

```mermaid
stateDiagram-v2
    [*] --> DaDatHen
    DaDatHen --> DangXacMinh: Người nhận đến
    DaDatHen --> KhongDen: Hết khung hẹn, chưa nhận
    DangXacMinh --> ChoXacNhan: Đủ điều kiện, lấy đúng bản
    DangXacMinh --> CanBoSung: Thiếu hoặc lệch căn cứ
    CanBoSung --> DangXacMinh: Hồ sơ được bổ sung, xác minh lại
    ChoXacNhan --> HoanTat: Xác nhận nhận và chứng cứ đầy đủ
    ChoXacNhan --> HuyLanGiao: Dừng trước bàn giao
    HoanTat --> [*]
    KhongDen --> [*]
    HuyLanGiao --> [*]
```

“Không đến” đóng một lịch hẹn hoặc lần phục vụ, không đóng hồ sơ văn bằng. Một người có thể đặt hẹn lại nhưng không được tạo thêm bản bằng chỉ vì hẹn cũ kết thúc.

Sau hoàn tất, không đưa trạng thái về “chưa nhận” bằng thao tác sửa trực tiếp. Nếu xác nhận nhầm, mở hồ sơ sai lệch, bảo toàn biên nhận cũ và ghi sự kiện xử lý tiếp theo. Việc xác định bản bằng đang ở đâu phải dựa trên kiểm kê và chứng cứ, không dựa vào mong muốn sửa báo cáo.

## 6. Quy trình phát hành và bàn giao có kiểm soát

### 6.1. Chuẩn bị danh sách và tạo bản bằng

1. **Chốt danh sách phát hành:** đối chiếu quyết định và dữ liệu đã duyệt; ghi rõ đợt, người phê duyệt, phiên bản.
2. **Kiểm tra trùng:** cùng một hồ sơ không được cấp hai bản chính đang có hiệu lực theo luồng phát hành thông thường. Các trường hợp cấp lại, bản sao hoặc loại chứng nhận khác phải có nghiệp vụ và định danh riêng.
3. **Gán số và phôi:** ghi quan hệ giữa hồ sơ, số vào sổ và phôi; việc gán hay ghi hỏng phải có dấu vết. Không tái sử dụng tùy tiện số đã ghi vào một giao dịch bị hủy.
4. **Tạo, ký, kiểm tra:** đối chiếu đúng nội dung, đúng người có thẩm quyền, đúng mẫu và đúng bản. Bản lỗi đi sang luồng xử lý lỗi, không được đưa vào khay nhận.
5. **Nhập nơi lưu giữ:** ghi vị trí đủ để lấy đúng bản, tình trạng bản và người tiếp nhận giữ. Khi chuyển đến địa điểm lễ, phải có danh sách giao nhận giữa các bộ phận.

Chức năng “in thành công” chỉ nói việc tạo đầu ra đã diễn ra. Nó không chứng minh bản được ký hợp lệ, không chứng minh kiểm tra đạt và càng không chứng minh đã trao.

### 6.2. Thông báo và đăng ký nhận

Chỉ thông báo sẵn sàng nhận sau khi bản thực sự đạt điều kiện phục vụ. Nội dung nên nêu địa điểm, khoảng thời gian, cách nhận trực tiếp/nhận thay, nhóm giấy tờ cần chuẩn bị và kênh xử lý vướng mắc theo chính sách đã chốt.

Không đưa số giấy tờ định danh đầy đủ hoặc tệp văn bằng vào danh sách công khai. Thông báo qua tài khoản học vụ hay kênh liên hệ chỉ là hoạt động truyền tin; trường phải lưu trạng thái gửi/không gửi được riêng với trạng thái bàn giao.

Lịch hẹn phải gắn đúng hồ sơ văn bằng. Người học đến nhận bằng chương trình A không được mặc định nhận luôn bằng chương trình B nếu chưa đủ điều kiện và chưa xác định rõ ý định.

### 6.3. Xác minh người nhận

Tại quầy, nhân viên cần trả lời lần lượt:

1. Người đến nhận là người đứng tên hay người được ủy quyền?
2. Danh tính thực tế có khớp căn cứ đã xác minh không?
3. Nếu nhận thay, ủy quyền có bao phủ đúng người, đúng văn bằng, đúng hành vi và thời điểm không?
4. Có điểm chặn còn hiệu lực hoặc bản đã được nhận tại kênh khác không?
5. Bản được lấy ra có đúng số và nội dung thuộc hồ sơ đang xử lý không?

Không dùng mã QR hẹn nhận, ảnh chụp màn hình, email báo sẵn sàng hoặc việc biết mã sinh viên làm bằng chứng duy nhất về quyền nhận. Mã hẹn giúp tìm lịch; quyền nhận phải qua bước xác minh.

Với giấy tờ đổi số, đổi họ tên hoặc dữ liệu viết không đồng nhất, nhân viên quầy không tự sửa nội dung văn bằng. Chuyển kiểm tra liên kết danh tính hoặc luồng chỉnh sửa dữ liệu tương ứng, đồng thời ghi rõ vì sao lần giao chưa hoàn tất.

### 6.4. Lấy bản và xác nhận bàn giao

Khi điều kiện đạt:

- Chọn đúng bản vật lý; đối chiếu ít nhất định danh bản và hồ sơ.
- Cho người nhận kiểm tra nội dung theo cách trường quy định.
- Tạo biên nhận gắn người nhận thực tế, tư cách nhận, căn cứ ủy quyền nếu có.
- Thu chữ ký hoặc chứng cứ xác nhận theo phương thức được cơ sở phê duyệt.
- Xác nhận bản đã được trao, ghi thời điểm thực tế và nhân viên thực hiện.
- Cập nhật đồng nhất bản bằng và giao dịch bàn giao; hiển thị kết quả rõ ràng cho nhân viên.

Chữ ký trên một biên bản tập thể phải liên kết được về từng bản đã nhận. Không thể chỉ có một tệp ảnh danh sách chung mà không biết dòng ký nào tương ứng hồ sơ nào.

Tại lễ, việc gọi tên hoặc trao một bìa tượng trưng không nhất thiết là bàn giao bản bằng. Phải xác định rõ sự kiện nào là nghi lễ và sự kiện nào tạo bằng chứng nhận thật.

### 6.5. Kết ca, kiểm kê và theo dõi chưa nhận

Cuối ca hoặc khi chuyển kho, cần đối chiếu:

- Bản đầu ca và bản nhận bổ sung.
- Bản đã giao theo biên nhận hoàn tất.
- Bản lỗi/hỏng, bản chuyển vị trí có chứng từ.
- Bản còn tại vị trí kiểm kê.
- Sai lệch chưa giải quyết và người phụ trách.

Quan hệ kiểm kê minh họa cho một địa điểm:

```text
Tồn đầu + Nhận vào - Đã giao - Chuyển ra - Loại khỏi kho theo chứng từ
= Tồn cuối dự kiến
```

Không trừ một lịch hẹn “đã đến” hay một giao dịch “chờ ký” khỏi tồn như thể bản đã giao. Nếu đã trao bản nhưng cập nhật bị gián đoạn, ghi nhận sai lệch ngay và xử lý trên chứng cứ thực tế trước khi phục vụ tiếp hồ sơ đó.

Người chưa nhận vẫn nằm trong danh sách lưu giữ. Chính sách lưu giữ, nhắc nhận, xác minh lại trước ngày nhận mới và xử lý quá hạn phải do cơ sở quy định; không tự hủy văn bằng vì người học bỏ một lịch hẹn.

## 7. Ma trận quyết định ở quầy

| Tình huống | Kết quả theo MH-VB-2027.1 | Chứng cứ hoặc bước tiếp theo |
|---|---|---|
| Người đứng tên đến, danh tính khớp, bản sẵn sàng, không bị chặn | Cho chuyển đến xác nhận nhận | Lưu kết quả đối chiếu và biên nhận |
| Người nhận thay đủ điều kiện ủy quyền | Cho nhận thay sau xác minh | Lưu quan hệ ủy quyền và người nhận thực tế |
| Người thân biết mã sinh viên nhưng không có căn cứ nhận thay | Chưa bàn giao | Hướng dẫn bổ sung theo danh mục được chấp nhận |
| Ủy quyền đã hết hiệu lực hoặc không bao phủ văn bằng đang nhận | Chưa bàn giao | Ghi lý do, không dùng “người quen” để bỏ qua |
| Giấy tờ mới khác hồ sơ, chưa có xác nhận liên kết | Tạm dừng lần giao | Chuyển bộ phận xác minh, không kết luận giả mạo chỉ từ sai khác |
| Bản còn chờ ký hoặc chưa kiểm tra đạt | Chưa bàn giao | Xử lý tại bộ phận phát hành |
| Hệ thống báo đã nhận ở quầy khác | Dừng giao thêm | Mở biên nhận trước đó, đối chiếu và xử lý sai lệch nếu có |
| Người học báo có phúc khảo nhưng không có điểm chặn được xác lập | Không tự động giữ bằng | Kiểm tra ảnh hưởng và chỉ dẫn có thẩm quyền |
| Bản in sai tên | Không trao bản sai | Chuyển luồng chỉnh sửa/xử lý bản lỗi, giữ dấu vết |
| Người học muốn gửi về nhà nhưng đợt này không hỗ trợ | Không tự gửi | Chọn kênh đã được phê duyệt |

Nếu trường khác cho phép giao chuyển, cần mô hình riêng về người được phép nhận, theo dõi vận chuyển, chứng cứ giao đúng người, hoàn hàng và mất/hỏng. Trạng thái “đơn vị vận chuyển đã lấy” không được đồng nhất với “người có quyền đã nhận”.

## 8. Dữ liệu cần đủ để truy vết nhưng không thu quá mức

### 8.1. Bộ dữ liệu nghiệp vụ

| Nhóm | Trường dữ liệu tiêu biểu | Mục đích |
|---|---|---|
| Hồ sơ | Mã hồ sơ văn bằng, người học, chương trình/khóa, loại văn bằng | Không giao nhầm giữa các quan hệ đào tạo |
| Căn cứ | Quyết định, phiên bản dữ liệu duyệt, chương trình, chính sách | Giải thích vì sao được phát hành |
| Bản bằng | Mã bản, số hiệu phôi, số vào sổ, tình trạng, vị trí | Kiểm soát đúng vật mang văn bằng |
| Phát hành | Đợt, thời điểm kiểm tra đạt, người duyệt, người ký theo hồ sơ | Phân biệt với lần bàn giao |
| Người nhận | Mã người nhận, họ tên, tư cách nhận, kết quả xác minh | Chứng minh ai nhận |
| Ủy quyền | Mã hồ sơ, phạm vi, hiệu lực, kết quả kiểm tra | Chứng minh quyền nhận thay |
| Lần giao | Mã giao dịch, quầy/kênh, nhân viên, thời điểm thực tế, kết quả | Truy vết từng lần phục vụ |
| Chứng cứ | Tham chiếu biên nhận, phương thức xác nhận, thời điểm lưu | Chứng minh bàn giao |
| Ngoại lệ | Lý do dừng, điểm chặn, hồ sơ sai lệch, người xử lý | Tránh sửa mất lịch sử |

Không mặc định lưu bản chụp toàn bộ giấy tờ trong mọi trường hợp. Cơ sở cần xác định dữ liệu phải lưu, dữ liệu chỉ đối chiếu, người được xem và thời hạn lưu theo chính sách phù hợp. Một bản ghi “đã đối chiếu” phải gắn người thực hiện và phương thức đủ rõ, không chỉ là một ô tích vô danh.

### 8.2. Phân quyền theo hành vi

- **Bộ phận đào tạo:** quản lý căn cứ phát hành và dữ liệu được duyệt.
- **Bộ phận văn bằng:** quản lý bản, số, phôi, trạng thái phát hành và lưu giữ.
- **Nhân viên bàn giao:** xác minh và bàn giao trong phạm vi được phân công; không tự sửa kết quả học vụ hoặc nội dung đã duyệt.
- **Người phê duyệt ngoại lệ:** xử lý trường hợp có căn cứ theo thẩm quyền; không dùng quyền này để bỏ qua điều kiện không được phép miễn.
- **Bộ phận kiểm tra/đối soát:** xem chứng cứ cần thiết và lập hồ sơ sai lệch.
- **Người học/người được ủy quyền:** chỉ xem phần thông tin được cho phép đối với hồ sơ của mình.

Nguyên tắc tách người chuẩn bị, người kiểm tra, người phê duyệt cần được xác định theo rủi ro và cơ cấu trường. Không gán một chức danh chung là “quản trị viên” rồi cho sửa mọi dữ liệu.

## 9. Những lỗi dễ xảy ra khi có nhiều quầy hoặc nhiều kênh

### 9.1. Hai người cùng yêu cầu nhận một bản

Mai đăng ký tự nhận ở quầy A; người được ủy quyền cũng đến quầy B. Hai yêu cầu đều có thể hợp lệ về danh tính, nhưng không được tạo hai giao dịch hoàn tất cho cùng một bản.

Cần có một điểm kiểm tra cuối cùng có khả năng ngăn bàn giao đồng thời. Khi một quầy đang xác nhận, quầy khác phải thấy bản đang được xử lý và không thể tự hoàn tất. Việc giữ chỗ xử lý phải gắn nhân viên, thời điểm và cách giải phóng nếu hủy; không để một lần mở màn hình khóa bản mãi mãi.

Nếu một bên đã nhận, bên còn lại được thông báo theo mức dữ liệu được phép. Không công khai giấy tờ hoặc hồ sơ ủy quyền của người đã nhận cho bất kỳ người hỏi nào.

### 9.2. Nhấn xác nhận hai lần hoặc mất kết nối

Một lần nhấn lại phải trả về cùng kết quả cho cùng giao dịch, không sinh thêm biên nhận hoặc ghi thêm một lần giao. Khi màn hình không biết lần trước đã thành công chưa, cần tra cứu mã giao dịch trước khi thử tạo giao dịch mới.

Phân biệt ba tình huống:

- Chưa trao bản và chưa có xác nhận: có thể hủy lần giao theo quyền.
- Đã lưu chứng cứ nhưng chưa biết kết quả cập nhật: tra cứu và đối soát, không trao thêm.
- Đã trao bản ngoài đời nhưng hệ thống chưa ghi hoàn tất: lập sai lệch, giữ chứng cứ và khóa xử lý tiếp cho đến khi xác minh.

Không báo thành công nếu chỉ lưu được một phần, chẳng hạn có biên nhận nhưng trạng thái bản vẫn còn sẵn sàng cho quầy khác.

### 9.3. Phục vụ khi hệ thống gián đoạn

MH-VB-2027.1 không cho phép tự phát hành hoặc bàn giao ngoại tuyến bằng danh sách tự in. Nếu cơ sở thực tế có quy trình ngoại tuyến, quy trình đó phải được phê duyệt trước và quy định rõ: bản nào được mang ra, ai kiểm soát, đánh số biên nhận thế nào, ngăn giao trùng giữa các điểm ra sao, nhập bù và đối soát khi nào.

“Ghi giấy rồi nhập sau” không phải một phương án đầy đủ nếu cùng bản bằng vẫn đang hiển thị có thể nhận tại quầy khác.

## 10. Sản phẩm mẫu: bàn giao có chứng cứ tại Minh Hòa

### Tình huống A: nhận thay đúng phạm vi — hồ sơ đầu-cuối

Mai thuộc C2022, hồ sơ VB-MAI-01 đã phát hành, bản BB-0842 sẵn sàng tại kho K1. Mai ủy quyền cho chị nhận riêng văn bằng này trong khoảng thời gian còn hiệu lực. Hồ sơ ủy quyền đã được xác minh; chị đến với giấy tờ khớp căn cứ.

Kết quả: nhân viên đối chiếu bản BB-0842, xác nhận chị là người nhận thay, hoàn tất biên nhận và chuyển bản sang đã bàn giao. Trên báo cáo, người đứng tên vẫn là Mai; người nhận thực tế là chị. Không thay người nhận thực tế thành Mai để “dễ thống kê”.

**Bộ đầu ra của lần giao.** Bổ sung các định danh minh họa UQ-MAI-07 (căn cứ nhận thay), NG-NHAN-07 (chị của Mai), NV-07 (nhân viên), GD-MAI-01 và BN-MAI-01 để cụ thể hóa đúng ca A. Giả định kiểm tra cuối và trao bản lúc 09:30 ngày 15/07/2027 +07:00, hệ thống ghi nhận lúc 09:31 cùng ngày; không còn điểm chặn, UQ-MAI-07 vẫn có hiệu lực tại 09:30 và trường đã phê duyệt cách xác nhận nhận. Các mã này không làm thay đổi nội dung văn bằng hay chương trình của Mai.

| Thành phần phiếu BG-MAI-01 | Giá trị hoặc bằng chứng đầu ra |
|---|---|
| Phạm vi căn cứ | Minh Hòa; C2022; CT-CNTT-C2022 v2; MH-HV-C2022.3; MH-VB-2027.1; quyết định và dữ liệu duyệt được dẫn từ VB-MAI-01 |
| Bản trước giao | BB-0842; đúng hồ sơ VB-MAI-01; đã phát hành, sẵn sàng, vị trí K1; kiểm tra lại hiệu lực và quyền nhận ngay trước xác nhận |
| Quyền nhận thực tế | NG-NHAN-07 nhận thay Mai; UQ-MAI-07 bao phủ đúng BB-0842/văn bằng liên quan, hành vi và thời điểm; NV-07 ghi kết quả đối chiếu danh tính |
| Biên nhận | BN-MAI-01 thuộc GD-MAI-01; tham chiếu người thực nhận, tư cách nhận thay, căn cứ UQ-MAI-07 và chứng cứ xác nhận theo phương thức đã duyệt |
| Thời gian | Trao thực tế 15/07/2027 09:30 +07:00; ghi nhận 09:31 cùng ngày; giữ riêng hai mốc, không đổi thời điểm trao thành thời điểm nhập |
| Kết quả đồng nhất | GD-MAI-01 hoàn tất; BB-0842 đã bàn giao, không còn sẵn sàng ở quầy khác; báo cáo VB-MAI-01 ghi đã nhận bởi người nhận thay |
| Đối soát K1 của riêng ca | Tồn đầu 1 + nhận vào 0 − đã giao 1 − chuyển ra 0 − loại khỏi kho 0 = tồn cuối dự kiến 0; gắn BN-MAI-01 làm căn cứ xuất |
| Dữ liệu được chia sẻ | Người có nhiệm vụ mở được chứng cứ; danh sách công khai không kèm giấy tờ hoặc hồ sơ ủy quyền; Mai vẫn là người đứng tên văn bằng |

Trình tự hoàn chỉnh là lấy căn cứ từ hồ sơ đã duyệt, xác minh người nhận thay, kiểm đúng BB-0842, lấy chứng cứ nhận, trao đúng bản và hoàn tất trạng thái nhất quán, rồi đối soát tồn. Một dòng “đã nhận” không đủ nếu không mở lại được quan hệ BN-MAI-01 → GD-MAI-01 → BB-0842 → VB-MAI-01 và căn cứ quyền nhận.

**Ba lựa chọn thiết kế có chủ đích:**

1. **Tách người đứng tên khỏi người thực nhận.** Danh sách tốt nghiệp vẫn phản ánh Mai, còn BN-MAI-01 phản ánh người chị đã cầm bản. Gộp hai vai trò sẽ làm mất bằng chứng nhận thay dù tổng số đã nhận không đổi.
2. **Ràng buộc giao dịch vào đúng bản và kiểm quyền ở bước cuối.** Một hồ sơ đặt hẹn trước không bảo đảm UQ-MAI-07 còn hiệu lực lúc giao; hai quầy phải cùng kiểm soát BB-0842 để không tạo hai lần giao hoàn tất.
3. **Tách sự thật ngoài đời khỏi tiến độ cập nhật.** Khi đã trao bản, thao tác nhập bù là khôi phục đúng chứng cứ của GD-MAI-01, không phải quyền trao thêm một bản. Giữ hai thời điểm và mã giao dịch giúp xử lý mất kết nối mà không sửa mất lịch sử.

**Nhánh ngoại lệ.** Nếu UQ-MAI-07 bị xác nhận hết hiệu lực trước bước trao, dừng lần giao, giữ BB-0842 tại vị trí kiểm soát và ghi lý do; không dùng lịch hẹn để cho qua. Nếu đã trao và ký BN-MAI-01 nhưng màn hình mất kết nối, tra cứu GD-MAI-01, chặn xử lý tiếp BB-0842 và đối soát chứng cứ; chưa xác minh xong thì chưa báo hoàn tất chỉ vì người nhận đã rời quầy. Nếu sau hoàn tất phát hiện sai tên hoặc sai tư cách nhận, giữ biên nhận gốc và mở hồ sơ xử lý đúng thẩm quyền, không tự đưa BB-0842 về sẵn sàng.


### Tình huống B: kết quả phúc khảo xuất hiện sau khi đã chốt phát hành

An có quyết định công nhận tốt nghiệp, bản bằng đang chờ ký. Một kết quả phúc khảo mới có khả năng ảnh hưởng xếp loại. Bộ phận có thẩm quyền đang xác định quyết định nào cần điều chỉnh.

Kết quả: không tự lấy điểm mới để in lại, cũng không tự tiếp tục ký như không có sự kiện. Ghi nhận sự kiện vào hồ sơ và xin kết luận xử lý theo MH-HV-C2022.3 cùng quy trình văn bằng tương ứng. Nếu có điểm chặn được xác lập, nó phải có phạm vi và người chịu trách nhiệm; bàn giao chỉ tiếp tục khi căn cứ đã rõ.

### Tình huống C: công nhận tín chỉ không có lớp học phần tại trường

Khoa chuyển trường, được công nhận một học phần bằng quyết định CN-018 theo CT-CNTT-C2022 v2. Kết quả này nằm trong hồ sơ xét tốt nghiệp đã duyệt. Không có lần đăng ký hoặc lần thi tại Minh Hòa cho học phần đó.

Kết quả: không chặn phát hành vì thiếu mã lớp nội bộ. Kiểm tra quyết định công nhận và quan hệ với yêu cầu chương trình; không tạo giả một lần thi để làm hồ sơ “đủ trường dữ liệu”.

### Tình huống D: đúng người nhưng dữ liệu chưa khớp

Linh đến nhận với giấy tờ mới. Hồ sơ lưu số giấy tờ cũ, chưa có xác nhận liên kết; tên trên bản bằng cũng có dấu hiệu cần đối chiếu với dữ liệu đã duyệt.

Kết quả: lần giao chưa hoàn tất, ghi lý do và chuyển đúng bộ phận. Không sửa trực tiếp tên trên bản ghi rồi giao bản in cũ. Sau khi danh tính và nội dung được xác định, xử lý tiếp theo luồng phù hợp, giữ liên kết với lần phục vụ bị dừng.

## 11. Tiêu chí kiểm chứng yêu cầu

Các tiêu chí dưới đây kiểm tra hành vi nghiệp vụ, không thay thế quy định chính thức của cơ sở:

1. **Tách phát hành và nhận:** khi hồ sơ đã phát hành nhưng chưa có giao dịch hoàn tất, báo cáo phải hiển thị chưa nhận.
2. **Đúng chương trình:** một hồ sơ C2022 vẫn trỏ đến CT-CNTT-C2022 v2, không chuyển sang yêu cầu C2023 khi có chương trình mới.
3. **Đúng bản:** không thể hoàn tất bằng một mã bản thuộc hồ sơ văn bằng khác.
4. **Nhận thay:** thiếu căn cứ ủy quyền hợp lệ phải dừng trước bàn giao; không thể chỉ tích “người thân”.
5. **Điểm chặn:** khi có điểm chặn còn hiệu lực đúng phạm vi, nhân viên quầy không thể bỏ qua bằng thao tác thông thường.
6. **Không chặn lan:** điểm chặn của văn bằng A không tự lan sang văn bằng B nếu căn cứ không quy định.
7. **Đồng thời:** hai quầy cùng xác nhận một bản chỉ có tối đa một giao dịch hoàn tất.
8. **Thử lại:** gửi lại cùng yêu cầu xác nhận không tạo biên nhận hoặc bàn giao mới.
9. **Không đến:** kết thúc lịch hẹn vì không đến không làm bản chuyển sang đã nhận hay bị hủy.
10. **Lỗi bản:** bản chưa kiểm tra đạt không xuất hiện trong danh sách có thể bàn giao.
11. **Chứng cứ:** mỗi lần giao hoàn tất mở được biên nhận và xác định được người thực nhận, tư cách nhận, nhân viên, bản đã trao.
12. **Lễ tốt nghiệp:** đánh dấu đã tham dự lễ không tự hoàn tất bàn giao bằng.
13. **Sửa sai:** điều chỉnh sau giao giữ nguyên dấu vết biên nhận cũ và bổ sung hồ sơ xử lý.
14. **Truy cập:** người không có quyền không xem được hồ sơ giấy tờ hoặc ủy quyền của người khác.
15. **Đối soát:** tổng bản còn giữ và các giao dịch dịch chuyển giải thích được chênh lệch kiểm kê; lịch hẹn không được tính là đã giao.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Báo đã nhận khi bản chỉ mới ký hoặc phát hành | Trộn trạng thái hồ sơ với giao thực tế; làm mất người còn chờ nhận và sai tồn | Tách ba trục trạng thái; chỉ ghi đã bàn giao khi có đúng giao dịch, bản và chứng cứ hoàn tất |
| Dùng QR hẹn nhận hoặc ảnh giấy tờ làm quyền nhận thay | Chứng minh có thông tin lịch hẹn không chứng minh được quyền đại diện | Đối chiếu người thực nhận và căn cứ ủy quyền đúng phạm vi/hiệu lực; thiếu căn cứ thì ghi lần giao chưa hoàn tất |
| Ghi người đứng tên vào ô người thực nhận dù chị đã nhận thay | Báo cáo trông gọn nhưng không thể chứng minh ai nhận và dựa vào đâu | Giữ hai quan hệ riêng; biên nhận dẫn người thực nhận, tư cách và hồ sơ ủy quyền được phân quyền |
| Hai quầy cùng bấm hoàn tất một bản | Kiểm tra chỉ ở lúc mở màn hình không ngăn được yêu cầu đến đồng thời | Kiểm soát quyền xử lý BB cụ thể tại bước cuối; chỉ một lần hoàn tất, lần còn lại đọc kết quả hiện hành và dừng |
| Thử lại bằng mã giao dịch mới khi phản hồi bị mất | Có thể tạo hai biên nhận cho một sự kiện đã xảy ra | Tra cứu mã cũ và chứng cứ trước khi thử; yêu cầu lặp phải trả cùng kết quả, sai lệch chuyển quy trình đối soát |
| Sửa tên bản in hoặc tạo lần thi giả tại quầy | Nhân viên bàn giao vượt quyền; che sai dữ liệu nguồn hoặc công nhận tín chỉ hợp lệ | Chuyển đúng chủ nguồn/thẩm quyền; giữ căn cứ duyệt, không sửa kết quả học vụ hay nội dung văn bằng để giao cho kịp |
| Trừ cả lịch hẹn vắng mặt khỏi tồn hoặc dùng danh sách ngoại tuyến tự in | Tồn kho không còn khớp hiện vật và có nguy cơ giao trùng giữa điểm phục vụ | Đối soát chỉ theo giao dịch có chứng cứ; không giao ngoại tuyến khi MH-VB-2027.1 chưa cho phép, giữ hồ sơ chưa nhận để hẹn lại |

## Bài thực hành

Trong đợt tháng 7/2027 theo MH-VB-2027.1, xét các ca độc lập sau, không cộng dồn thành một hồ sơ:

### Bài 1. Danh tính đúng nhưng bản chưa ký

Hồ sơ VB-102 đã có quyết định công nhận tốt nghiệp, bản BB-102 còn chờ ký. Người học xuất trình đúng giấy tờ và yêu cầu nhận ngay vì đã đặt vé đi xa.

### Bài 2. Có mã hẹn nhưng chưa có quyền nhận thay

Người thân đến nhận BB-104 với mã hẹn và ảnh giấy tờ của sinh viên, nhưng chưa có căn cứ ủy quyền theo danh mục trường.

### Bài 3. Công nhận tín chỉ không phát sinh lần thi nội bộ

Khoa có quyết định công nhận tín chỉ hợp lệ trong hồ sơ xét tốt nghiệp C2022; màn hình kiểm tra báo thiếu lần thi nội bộ cho học phần được công nhận.

### Bài 4. Chỉ một người được nhận ở hai quầy

Hồ sơ VB-101 đã phát hành, bản BB-101 ở trạng thái sẵn sàng. Người đứng tên đến quầy A; cùng lúc người có hồ sơ ủy quyền đã được xác minh đến quầy B. Chưa ai nhận.

### Bài 5. Đã trao bản nhưng chưa rõ kết quả cập nhật

Bản BB-103 đã trao cho người nhận trực tiếp, người đó đã ký biên nhận. Màn hình bị mất kết nối trước khi nhân viên biết giao dịch đã hoàn tất hay chưa.

Với mỗi ca, hãy nêu: có được giao ngay không, cần kiểm tra hoặc xử lý gì, trạng thái nào được phép đổi và chứng cứ nào phải lưu. Không dùng một đáp án chung “chuyển quản trị viên”.

### Bài 6. Thiết kế kết ca và xử lý thử lại

Ca độc lập tại K1 theo MH-VB-2027.1: tồn đầu ca 12 bản, nhận thêm 3 bản có chứng từ, 5 bản đã giao với biên nhận hoàn tất, 2 bản chuyển sang K2 có chứng từ; không có bản bị loại khỏi kho. Trong 5 bản đã giao có BB-201, GD-201 và BN-201; một thông báo hoàn tất GD-201 đến lặp hai lần. Ba lịch hẹn khác không đến và bản tương ứng vẫn ở K1. Kiểm kê thực tế K1 có 8 bản; một bản trong số đó BB-208 có người nhận đã đến nhưng hệ thống gián đoạn trước khi trao và trước khi ký, chưa có giao dịch hoàn tất. Chính sách đợt không cho phép giao ngoại tuyến.

Yêu cầu: tính tồn cuối dự kiến, kết luận chênh lệch và cách xử lý GD-201, các lịch vắng, BB-208. Viết bốn tiêu chí Given–When–Then phủ thông báo lặp, mất kết nối trước trao, đủ chứng cứ xác nhận giao và quyền xem biên nhận. Chỉ rõ vì sao cân bằng tồn chưa đủ để chứng minh đúng người nhận.

<details>
<summary>Đáp án gợi ý Bài 1–6</summary>


- **Bài 1:** chưa được bàn giao vì bản chưa ký và chưa đạt điều kiện. Lịch hẹn và chi phí đi lại không thay thế điều kiện phát hành. Ghi nhận lần phục vụ chưa thành công, xử lý lịch nhận phù hợp; không đổi BB-102 sang đã nhận.
- **Bài 2:** chưa giao. Mã hẹn giúp tìm hồ sơ, không chứng minh quyền nhận. Ghi lý do thiếu căn cứ, hướng dẫn bổ sung; bản vẫn thuộc kho kiểm soát.
- **Bài 3:** không tạo lần thi giả. Đối chiếu CN-018 hoặc quyết định tương ứng với CT-CNTT-C2022 v2 và hồ sơ xét đã duyệt, sửa quy tắc kiểm tra sai qua đúng thẩm quyền. Không vì lỗi thiết kế dữ liệu mà mặc định phủ nhận kết quả công nhận.
- **Bài 4:** có thể bàn giao cho một người đã qua kiểm tra cuối, không phải cả hai. Cần ngăn hoàn tất đồng thời trên cùng bản, kiểm tra hiệu lực quyền nhận và cập nhật trạng thái tại mọi quầy. Lưu người thực nhận và căn cứ tương ứng; lần còn lại không hoàn tất.
- **Bài 5:** không trao thêm và không lập một lần nhận mới. Tra cứu giao dịch, đối chiếu biên nhận đã ký và bản thực tế đã ra khỏi kho; nếu chưa ghi nhận đầy đủ thì mở xử lý sai lệch theo thẩm quyền. Giữ thời điểm giao thực tế riêng với thời điểm hoàn thiện cập nhật.

- **Bài 6:** tồn cuối dự kiến = 12 + 3 − 5 − 2 = **8 bản**, trùng kiểm kê, chênh lệch 0. GD-201 lặp chỉ đối soát cùng giao dịch/biên nhận, không tăng số đã giao lên 6 hoặc 7. Lịch vắng không trừ tồn và không hủy hồ sơ văn bằng. BB-208 chưa trao, chưa ký nên vẫn thuộc tồn kiểm soát; ghi nhận lần phục vụ bị gián đoạn hoặc hẹn lại theo quy trình, không đánh dấu đã nhận và không giao bằng danh sách tự in.
  1. **Given** GD-201 đã hoàn tất và BN-201 liên kết BB-201, **When** nhận lại thông báo cùng giao dịch, **Then** vẫn một lần giao và một biên nhận, tồn vẫn 8; có dấu vết tiếp nhận lặp.
  2. **Given** BB-208 chưa trao/chưa ký và hệ thống gián đoạn, **When** người nhận yêu cầu nhận ngoại tuyến, **Then** chưa bàn giao theo MH-VB-2027.1, giữ vị trí bản và lý do; không sinh xác nhận hoàn tất.
  3. **Given** một bản đủ điều kiện, đúng người có quyền và đúng mã giao dịch, **When** có trao thực tế và chứng cứ nhận theo phương thức đã duyệt, **Then** trạng thái giao dịch/bản cùng hoàn tất, kiểm kê và báo cáo cùng truy về biên nhận tương ứng; không báo thành công khi mới lưu một phần.
  4. **Given** biên nhận có giấy tờ hoặc căn cứ ủy quyền, **When** người không có nhiệm vụ mở hoặc xuất báo cáo, **Then** không được xem dữ liệu nhạy cảm đó; người có nhiệm vụ chỉ xem phần phục vụ xác minh, hành vi được ghi dấu vết.
  
  Cân bằng số lượng chỉ chứng minh tổng dịch chuyển khớp tồn; vẫn có thể giao nhầm người hoặc nhầm hai bản mà tổng không đổi. Phải đối chiếu từng bản với hồ sơ, người có quyền và chứng cứ giao thực tế.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hồ sơ đã phát hành chưa đủ để kết luận người học đã nhận bản bằng?
2. Lịch hẹn và căn cứ ủy quyền trả lời hai câu hỏi khác nhau nào?
3. Một người có hai chương trình thì điểm chặn của một văn bằng có được tự lan sang văn bằng còn lại không?
4. Vì sao phải lưu riêng người đứng tên và người thực nhận khi nhận thay?
5. Cùng mã giao dịch được gửi lại sau mất kết nối có làm phát sinh một lần bàn giao mới không? Cần đối chiếu gì trước?
6. Vì sao biên nhận đầy đủ nhưng trạng thái bản còn sẵn sàng vẫn chưa phải kết quả hoàn tất sạch?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Phát hành xác nhận căn cứ và việc chuẩn bị bản theo quy trình của trường; người học chỉ được ghi đã nhận khi lần giao thực tế có chứng cứ và liên kết đúng bản, đúng người có quyền.
2. Lịch hẹn trả lời khi nào, ở đâu dự kiến phục vụ hồ sơ; căn cứ ủy quyền cùng xác minh danh tính trả lời ai được nhận thay, nhận văn bằng nào, vào thời điểm nào. Mã hẹn không tự sinh quyền đại diện.
3. Không. Phải kiểm tra đối tượng, phạm vi và hiệu lực của căn cứ chặn; cùng mã sinh viên không đủ làm hai quan hệ đào tạo có cùng trạng thái xử lý.
4. Người đứng tên là chủ thể kết quả đào tạo; người thực nhận là người cầm bản trong sự kiện giao. Giữ riêng mới đối chiếu được đúng người ký, căn cứ nhận thay và trách nhiệm giao, không làm Mai như thể đã trực tiếp đến quầy.
5. Không tự phát sinh. Phải tra mã cũ, chứng cứ nhận, trạng thái BB và vị trí thực tế để biết chưa giao, đã giao hoặc còn sai lệch. Tạo giao dịch mới ngay sẽ che sự kiện cũ hoặc gây nhận trùng.
6. Chứng cứ và trạng thái đang mâu thuẫn; quầy khác có thể tiếp tục trao hoặc tồn bị báo sai. Giữ chứng cứ, ngăn xử lý tiếp bản và đối soát theo thẩm quyền trước khi công bố kết quả nhất quán, không chỉ sửa một nhãn cho báo cáo đẹp.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Hồ sơ xác định đúng người học, cơ sở, chương trình/khóa, văn bằng và quyết định tương ứng.
- [ ] Dữ liệu đã duyệt được giữ đúng bản; hiệu lực hiện tại của căn cứ được kiểm lại trước bàn giao.
- [ ] Hồ sơ phát hành, từng bản vật lý và từng lần giao có trạng thái riêng, không suy từ lịch hẹn hoặc tham dự lễ.
- [ ] Bản lấy từ kho khớp hồ sơ, số và nội dung được phép giao, đã ký và kiểm tra đạt.
- [ ] Người thực nhận được xác minh; nhận thay có căn cứ đúng người, hành vi, văn bằng và hiệu lực tại bước cuối.
- [ ] Mọi điểm chặn có đối tượng, phạm vi, căn cứ và người xử lý; không chặn lan sang chương trình khác.
- [ ] Hai quầy đồng thời chỉ tạo tối đa một lần giao hoàn tất của cùng bản trong luồng này.
- [ ] Thử lại cùng giao dịch trả về cùng kết quả, không thêm biên nhận hoặc xuất tồn lần hai.
- [ ] Lần giao hoàn tất truy được bản, người thực nhận, tư cách, nhân viên, thời điểm thực tế và chứng cứ.
- [ ] Mất kết nối và sai lệch sau giao có đường đối soát, giữ lịch sử; không tự giao ngoại tuyến khi chưa được phép.
- [ ] Tồn cuối đối chiếu từng giao dịch dịch chuyển và hiện vật; người chưa nhận vẫn được theo dõi, lịch vắng không bị trừ như đã giao.
- [ ] Quyền xem/chia sẻ biên nhận và ủy quyền giới hạn theo nhiệm vụ; dữ liệu nhạy cảm không xuất vào danh sách công khai.

## 13. Kết luận

Một lần bàn giao đáng tin cậy phải trả lời đủ: **được phát hành theo căn cứ nào, bản nào được trao, trao cho ai, người đó có quyền nhận không và chứng cứ nào xác nhận việc trao**.

Thiết kế đúng không dừng ở trạng thái “đã cấp”. Nó giữ nguyên ngữ nghĩa chương trình và kết quả học vụ đã duyệt, kiểm soát từng bản bằng, tách lịch hẹn khỏi giao thực tế, ngăn nhận trùng và bảo toàn lịch sử khi có sai lệch.

## Tài liệu tham khảo

Các quy tắc MH-VB-2027.1, MH-HV-C2022.3 và các mã nghiệp vụ là giả định phục vụ bài học. Trước triển khai phải kiểm tra văn bản sửa đổi, thay thế, phạm vi chuyển tiếp và quy trình của đúng cơ sở tại thời điểm áp dụng; các nguồn dưới đây không tự xác lập quyền nhận thay hoặc thời hạn lưu mọi loại chứng cứ.

1. **Bộ Giáo dục và Đào tạo, Thông tư 10/2026/TT-BGDĐT, Quy chế văn bằng, chứng chỉ của hệ thống giáo dục quốc dân.** Tra khung quản lý, cấp và lưu hồ sơ văn bằng để xác định căn cứ phát hành, sổ và trách nhiệm của cơ sở; phân biệt nghiệp vụ cấp với biên nhận giao thực tế. [Văn bản trên Cổng Chính phủ](https://vanban.chinhphu.vn/?docid=217140&pageid=27160).
2. **Quốc hội, Bộ luật Dân sự số 91/2015/QH13.** Tra nội dung về đại diện, phạm vi đại diện và ủy quyền khi xác định căn cứ nhận thay; đồng thời đối chiếu quy định chuyên ngành và quy trình hợp lệ của cơ sở, không tự suy quan hệ gia đình thành quyền nhận. [Hồ sơ văn bản chính thức](https://vanban.chinhphu.vn/?docid=183188&pageid=27160).
3. **W3C, PROV-Overview, tổng quan họ tài liệu PROV.** Tra cách mô tả mối liên hệ giữa đối tượng, hoạt động và người chịu trách nhiệm để phân tích chuỗi hồ sơ → bản → lần giao → chứng cứ; đây là tham khảo về dấu vết dữ liệu, không phải quy định cấp phát văn bằng. [Tài liệu W3C](https://www.w3.org/TR/prov-overview/).

