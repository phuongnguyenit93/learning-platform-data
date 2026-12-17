# Đối chiếu đúng phiên bản chương trình của từng sinh viên

> **Trọng tâm bài học:** Chọn đúng bộ yêu cầu chương trình cho từng hồ sơ theo học trước khi đối chiếu kết quả tích lũy. **Nguyên tắc cốt lõi:** Chỉ dùng chương trình, sửa đổi và chính sách có căn cứ áp dụng tại cơ sở đào tạo; mọi kết luận phải truy được về bằng chứng, không chọn phiên bản theo hướng có lợi hơn cho kết quả.

## Mục tiêu học tập

1. Xác định chương trình và bộ quy định học vụ áp dụng cho từng sinh viên tại một lần xét.
2. Phân biệt phiên bản chương trình với phiên bản học phần, kết quả học tập và chính sách.
3. Đối chiếu từng yêu cầu, xử lý học lại, học phần tương đương và tín chỉ được công nhận mà không tính trùng.
4. Giải thích vì sao một sinh viên đáp ứng, chưa đáp ứng hoặc chưa thể kết luận, kèm căn cứ và đơn vị cần xử lý tiếp.

## 1. Vấn đề nghiệp vụ cần giải quyết

Trong xét tốt nghiệp, câu hỏi không chỉ là “sinh viên đã tích lũy bao nhiêu tín chỉ?” mà còn là “những kết quả đó đã đáp ứng những yêu cầu nào của chương trình đang được phép áp dụng cho người này?”. Hai sinh viên cùng ngành, cùng đợt xét có thể chịu các yêu cầu khác nhau vì thuộc khóa tuyển sinh khác nhau, chuyển ngành, chuyển cơ sở, quay lại sau bảo lưu hoặc có quyết định chuyển chương trình riêng.

Dùng chương trình mới nhất cho tất cả sinh viên có thể tạo ra cả hai loại sai sót:

- Báo thiếu học phần mới đối với sinh viên vẫn được học theo chương trình cũ.
- Báo đủ tín chỉ đối với sinh viên đã chuyển sang chương trình khác nhưng chưa đáp ứng cơ cấu bắt buộc của chương trình đích.

Bài học này thuộc phạm vi phân tích nghiệp vụ giáo dục và đào tạo của **BUSINESS_DOMAIN_EDUCATION**. Trọng tâm là mối liên hệ giữa hồ sơ đào tạo cá nhân, chương trình theo khóa, kết quả học tập và lần xét tốt nghiệp. Không trình bày lại các kỹ thuật BA cơ bản.

> Các mã cơ sở, chương trình, ngưỡng tín chỉ và điều kiện trong bài đều là dữ liệu giả định phục vụ học tập. Không dùng chúng thay cho quy định hiện hành của một trường. Khi triển khai thực tế, mỗi quy tắc phải gắn với cơ sở đào tạo, văn bản hoặc quyết định, phiên bản, phạm vi áp dụng và thẩm quyền phê duyệt cụ thể.

## 2. Xác định đúng đối tượng và đơn vị đối chiếu

### 2.1. “Chương trình của khóa” chưa đủ để xác định chương trình của một người

Khóa tuyển sinh là căn cứ quan trọng để gán chương trình ban đầu. Tuy nhiên, khóa không phải khóa tra cứu duy nhất cho mọi lần xét. Hồ sơ cá nhân có thể có quyết định hợp lệ làm thay đổi ngành, chuyên ngành, chương trình hoặc một phần yêu cầu áp dụng.

Cần phân biệt:

| Khái niệm | Ý nghĩa khi xét tốt nghiệp | Nhầm lẫn cần tránh |
|---|---|---|
| Cơ sở đào tạo | Đơn vị có chương trình và quy định học vụ được áp dụng | Dùng cùng một quy tắc cho các cơ sở chỉ vì tên ngành giống nhau |
| Khóa tuyển sinh | Nhóm đầu vào dùng để xác lập chương trình ban đầu | Đổi chương trình chỉ vì sinh viên đang học cùng khóa sau |
| Chương trình đào tạo | Cấu trúc các yêu cầu cần hoàn thành để nhận văn bằng tương ứng | Coi danh sách học phần đang mở là chương trình |
| Phiên bản chương trình | Một cấu hình yêu cầu xác định, có căn cứ ban hành và phạm vi áp dụng | Ghi đè cấu hình cũ bằng cấu hình mới |
| Hồ sơ áp dụng chương trình | Mối liên hệ được xác nhận giữa một sinh viên và chương trình áp dụng | Chỉ suy đoán bằng năm nhập học |
| Bộ quy định học vụ | Quy tắc về kết quả được dùng, cách tính, thời hạn, xử lý ngoại lệ | Giả định toàn bộ quy định luôn đi kèm một phiên bản chương trình |
| Lần xét tốt nghiệp | Một lần đánh giá theo dữ liệu và quy tắc được chốt | Xem kết quả xét cũ là kết luận luôn đúng sau mọi thay đổi |

Một chương trình cũ có thể tiếp tục áp dụng cho khóa cũ trong khi một quy định học vụ mới áp dụng cho nhiều khóa. Ngược lại, một sửa đổi chỉ có hiệu lực cho khóa mới. Phải đọc điều khoản áp dụng của từng quyết định, không đồng nhất hai trục phiên bản này.

### 2.2. Phân biệt học phần và các lần phát sinh

| Đối tượng | Ví dụ giả định | Vai trò |
|---|---|---|
| Học phần | CSDL301, Cơ sở dữ liệu, 3 tín chỉ | Đơn vị kiến thức trong yêu cầu chương trình |
| Lớp học phần | CSDL301-N02 mở ở HK1-2025 | Nơi tổ chức giảng dạy cho một kỳ cụ thể |
| Kỳ học | HK1 năm học 2025–2026 | Bối cảnh thời gian mở lớp, đăng ký và ghi nhận kết quả |
| Lần đăng ký | ĐK-A-02 vào lớp CSDL301-N02 | Một lần sinh viên đăng ký học; có trạng thái riêng |
| Lần thi | THI-A-02-1, THI-A-02-2 | Các lần đánh giá liên quan đến lần học, không mặc nhiên là hai lần tích lũy |
| Kết quả được sử dụng | Kết quả được chọn theo chính sách học lại, thi lại và xử lý điểm | Đầu vào xét đáp ứng yêu cầu, có nguồn gốc truy vết |

Sinh viên đăng ký hai lần một học phần 3 tín chỉ không có nghĩa là tích lũy 6 tín chỉ. Hai lần thi cũng không phải hai học phần. Ngược lại, hai học phần khác mã có thể được phép thay thế nhau, nhưng phải có căn cứ tương đương hoặc công nhận phù hợp với chương trình đang xét.

Đăng ký hợp lệ, vượt qua kiểm tra tiên quyết hoặc có chỗ trong lớp không tự tạo ra tín chỉ tốt nghiệp. Tín chỉ chỉ được sử dụng khi có kết quả hoặc quyết định công nhận đủ điều kiện theo bộ quy tắc áp dụng.

## 3. Hồ sơ bằng chứng để xác định phiên bản áp dụng

Mục tiêu của phân tích là trả lời được: **ai được áp dụng cái gì, từ khi nào, vì quyết định nào và trong phạm vi nào**.

Một hồ sơ đối chiếu cần có ít nhất bốn nhóm thông tin.

### 3.1. Danh tính đào tạo của sinh viên

- Mã sinh viên và mã hồ sơ theo học, tránh gộp hai chương trình học song song.
- Cơ sở, trình độ, hình thức đào tạo, ngành và chuyên ngành nếu có.
- Khóa tuyển sinh ban đầu và lịch sử chuyển ngành, chuyển chương trình hoặc chuyển cơ sở.
- Tình trạng theo học và các quyết định có ảnh hưởng đến chương trình áp dụng.

Việc trở lại học sau bảo lưu không tự động có nghĩa là chuyển sang chương trình mới. Cần kiểm tra quyết định tiếp nhận trở lại và quy định chuyển tiếp của cơ sở.

### 3.2. Hồ sơ áp dụng chương trình

Nên thể hiện được các thông tin sau, dù hệ thống tổ chức dữ liệu theo cách nào:

| Nhóm thông tin | Ví dụ |
|---|---|
| Định danh áp dụng | AP-SV022-01 |
| Sinh viên/hồ sơ theo học | SV022 / hồ sơ CNTT chính |
| Chương trình và phiên bản | CT-CNTT-2022/v1 |
| Phạm vi | Toàn chương trình, hoặc phần yêu cầu bị điều chỉnh rõ ràng |
| Căn cứ | Quyết định phân chương trình cho khóa hoặc quyết định cá nhân |
| Hiệu lực nghiệp vụ | Ngày bắt đầu và, nếu có, ngày kết thúc áp dụng |
| Trạng thái | Đề xuất, đã phê duyệt, đã kết thúc, bị thay thế |
| Thời điểm ghi nhận | Khi hồ sơ được nhập hoặc sửa trong hệ thống |
| Liên kết lịch sử | Hồ sơ trước đó và lý do thay đổi |

Phải tách **ngày quyết định có hiệu lực** với **ngày nhập quyết định**. Một quyết định nhập muộn có thể ảnh hưởng đến lần xét đã chốt; hệ thống cần biết đó là bổ sung dữ liệu, sửa sai hay thay đổi chính sách để xử lý theo thẩm quyền.

### 3.3. Bộ yêu cầu và quy định đi kèm

Định danh được:

- Phiên bản cấu trúc chương trình: nhóm bắt buộc, tự chọn, chuyên ngành, học phần tốt nghiệp.
- Các quyết định sửa đổi, điều khoản chuyển tiếp và đối tượng được hưởng.
- Phiên bản quy tắc học lại, chọn kết quả, tính tín chỉ và tính điểm trung bình.
- Quyết định tương đương, thay thế học phần hoặc công nhận kết quả học tập.
- Các điều kiện ngoài danh sách học phần nếu thuộc phạm vi xét: chuẩn đầu ra, thời gian học, điều kiện hành chính hoặc tài chính theo chính sách cụ thể.

Không biến mọi điều kiện trên thành một con số tín chỉ. Miễn học, miễn thi, đạt chuẩn đầu ra và công nhận tín chỉ là các kết luận có ý nghĩa khác nhau; chỉ cộng tín chỉ khi quyết định và chính sách cho phép.

### 3.4. Bằng chứng của lần xét

Mỗi lần xét nên lưu tham chiếu hoặc bản chốt của:

- Hồ sơ áp dụng chương trình đã dùng.
- Các phiên bản quy tắc và quyết định ngoại lệ đã dùng.
- Dữ liệu học tập, công nhận và tình trạng xử lý tại thời điểm chốt.
- Kết quả đối chiếu từng yêu cầu, lý do chưa đạt hoặc chưa kết luận.
- Người hoặc đơn vị xác nhận và lịch sử điều chỉnh.

Chỉ lưu “đủ 120 tín chỉ” là không đủ để tái dựng kết luận.

## 4. Quy trình chọn đúng chương trình trước khi tính tín chỉ

### Bước 1: Khoanh đúng phạm vi xét

Xác định cơ sở, hồ sơ theo học, văn bằng mục tiêu, đợt xét và thời điểm chốt dữ liệu. Một người học hai chương trình phải có hai phạm vi đối chiếu riêng, kể cả khi một số kết quả có thể được dùng chung theo quy định.

### Bước 2: Tìm hồ sơ áp dụng đã được phê duyệt

Bắt đầu từ chương trình phân cho khóa tuyển sinh, sau đó đối chiếu các quyết định cá nhân và điều khoản chuyển tiếp. Dùng cơ chế ưu tiên có căn cứ từ chính sách của cơ sở; không tự đặt quy tắc “quyết định mới nhất luôn thắng”.

Các tình huống cần dừng kết luận tự động:

- Không có hồ sơ áp dụng đủ căn cứ.
- Có hai hồ sơ được phê duyệt cùng hiệu lực, cùng phạm vi nhưng mâu thuẫn.
- Quyết định đổi ngành có hiệu lực nhưng chưa xác định chương trình đích.
- Có sửa đổi chương trình nhưng chưa rõ áp dụng cho khóa hiện hữu hay chỉ khóa mới.

Trong các trường hợp này, kết quả phù hợp là **chưa thể đối chiếu vì thiếu hoặc xung đột căn cứ**, không phải “sinh viên không đủ điều kiện”.

### Bước 3: Ghép các sửa đổi đúng phạm vi

Có thể có chương trình gốc kèm quyết định thay thế một học phần cho một nhóm sinh viên. Cần biết sửa đổi là:

- Áp dụng cho toàn bộ chương trình.
- Chỉ thay đổi một nhóm yêu cầu.
- Chỉ dành cho một số khóa hoặc một danh sách sinh viên.
- Có lựa chọn chuyển tiếp, cần sinh viên đăng ký và đơn vị có thẩm quyền xác nhận.
- Sửa lỗi hành chính nhưng không thay đổi yêu cầu học thuật.

Kết quả của bước này phải là một bộ yêu cầu xác định. Không ghép phần dễ nhất của nhiều phiên bản để tạo ra một “chương trình lai” không có căn cứ.

### Bước 4: Xác định bộ quy tắc học vụ áp dụng

Bộ quy tắc có thể phụ thuộc vào cơ sở, trình độ, khóa, thời điểm và loại quyết định. Cần xác định riêng quy tắc chọn kết quả học lại, điểm chốt sau phúc khảo, công nhận tín chỉ, điều kiện chuyên ngành và điều kiện xét tốt nghiệp.

Một trường có thể cho học phần thay thế đáp ứng yêu cầu tốt nghiệp nhưng quy định khác về tính điểm trung bình. Phải thể hiện riêng **đáp ứng yêu cầu**, **tín chỉ được tính** và **điểm được đưa vào công thức**.

### Bước 5: Chốt bộ yêu cầu cho lần đối chiếu

Ghi rõ bộ yêu cầu và bằng chứng đã chọn trước khi tính. Nếu căn cứ thay đổi trong lúc xử lý, đánh dấu lần tính cũ bị ảnh hưởng và tạo lần tính mới theo quy trình. Không âm thầm đổi phiên bản dưới một kết quả đã công bố.

### Sơ đồ chọn căn cứ và đối chiếu

```mermaid
flowchart TD
    A["Khoanh cơ sở, hồ sơ theo học và thời điểm chốt"] --> B["Tra hồ sơ áp dụng và quyết định có hiệu lực"]
    B --> C{"Căn cứ đầy đủ và không xung đột?"}
    C -->|Không| D["Chưa thể kết luận; chuyển đơn vị đào tạo xác minh"]
    C -->|Có| E["Ghép sửa đổi đúng khóa và phạm vi"]
    E --> F["Chốt phiên bản chương trình và chính sách học vụ"]
    F --> G["Chọn kết quả học lại, thi lại và công nhận hợp lệ"]
    G --> H["Phân bổ vào từng yêu cầu; chống cộng trùng"]
    H --> I{"Mọi yêu cầu chương trình đều đạt?"}
    I -->|Có| J["Đáp ứng chương trình; chưa thay kết luận tốt nghiệp toàn bộ"]
    I -->|Không| K["Chưa đáp ứng; nêu yêu cầu thiếu và bằng chứng bị loại"]
    J --> L["Lưu bản chốt và nguồn gốc để tái dựng"]
    K --> L
    L --> M{"Có căn cứ hoặc điểm chính thức thay đổi?"}
    M -->|Có| N["Xác định tác động; tạo lần đánh giá lại theo thẩm quyền"]
    N --> B
```

Nhánh thiếu căn cứ dừng kết luận chính thức, không được nhập chung với nhánh đã xác định chương trình nhưng còn thiếu yêu cầu. Khi đánh giá lại, giữ mã lần cũ và quan hệ thay thế để không mất lịch sử.

## 5. Đối chiếu từ cấu trúc yêu cầu xuống từng kết quả

### 5.1. Mỗi yêu cầu cần có điều kiện rõ ràng

Một bộ yêu cầu có thể gồm:

- Hoàn thành tất cả học phần bắt buộc của nhóm.
- Đạt tối thiểu một số tín chỉ trong danh sách tự chọn cho phép.
- Chọn đúng một nhánh chuyên ngành và đáp ứng các yêu cầu của nhánh đó.
- Hoàn thành khóa luận hoặc một tổ hợp học phần thay thế được phê duyệt.
- Thỏa điều kiện về mức điểm hoặc chuẩn đầu ra theo chính sách áp dụng.

Cần định danh ổn định cho từng yêu cầu, ví dụ Y-CB-01 hoặc Y-TC-CN. Chỉ so sánh tổng tín chỉ sẽ bỏ qua học phần bắt buộc còn thiếu, danh sách tự chọn không hợp lệ và tín chỉ vượt nhóm không được bù cho nhóm khác.

### 5.2. Chuẩn hóa tập kết quả có thể sử dụng

Trước khi phân bổ kết quả vào yêu cầu, làm rõ:

1. Kết quả thuộc đúng sinh viên và hồ sơ theo học nào.
2. Lần đăng ký nào tạo ra kết quả, có bị hủy hoặc được điều chỉnh không.
3. Những lần thi và phúc khảo nào ảnh hưởng đến kết quả chốt.
4. Chính sách chọn kết quả giữa các lần học là gì.
5. Có quyết định công nhận hoặc tương đương nào còn hiệu lực, đúng phạm vi không.
6. Tín chỉ, mức đạt và cách dùng điểm đã được xác nhận chưa.

Không tự giả định “lấy điểm cao nhất” hoặc “lấy lần gần nhất”. Đó là nội dung phải lấy từ phiên bản chính sách học vụ cụ thể của cơ sở.

### 5.3. Phân bổ kết quả vào yêu cầu

Với mỗi kết quả được phép dùng:

- Thử đáp ứng học phần đích hoặc nhóm yêu cầu theo đúng danh sách và quyết định tương đương.
- Kiểm tra tín chỉ được công nhận cho mục tiêu đó, không chỉ số tín chỉ gốc trên bảng điểm.
- Áp dụng giới hạn dùng chung và giới hạn chuyển đổi theo chính sách.
- Không sử dụng một kết quả để tăng hai lần tổng tín chỉ tích lũy của cùng chương trình.
- Không tự chuyển tín chỉ dư từ nhóm này sang bù nhóm khác nếu không có quy tắc cho phép.

Một học phần có thể đồng thời chứng minh nhiều tiêu chí, chẳng hạn vừa thuộc chuyên ngành vừa đáp ứng một chuẩn năng lực. Điều đó không đồng nghĩa được cộng tín chỉ hai lần. Hệ thống cần tách quan hệ “chứng minh tiêu chí” với phép cộng tín chỉ.

### 5.4. Trả ra kết quả có thể giải thích

| Nội dung kết quả | Ví dụ |
|---|---|
| Yêu cầu | Tự chọn chuyên ngành, tối thiểu 12 tín chỉ trong danh sách CT-CNTT-2024/v1 |
| Bằng chứng được nhận | 10 tín chỉ từ bốn kết quả hợp lệ |
| Bằng chứng không được nhận | 2 tín chỉ ngoài danh sách, chưa có quyết định tương đương |
| Kết luận | Chưa đáp ứng |
| Phần thiếu | 2 tín chỉ trong danh sách hợp lệ |
| Căn cứ | Phiên bản chương trình, quy tắc phân bổ, quyết định đã kiểm tra |
| Hành động phù hợp | Cố vấn kiểm tra phương án học bổ sung hoặc quy trình công nhận nếu có cơ sở |

Phải tách “không được nhận vì ngoài phạm vi” với “chưa xác minh được vì thiếu quyết định”. Hai tình huống tạo công việc xử lý khác nhau.

## 6. Sản phẩm mẫu: cùng đợt xét nhưng khác chương trình

### 6.1. Cơ sở và chính sách giả định

Cơ sở giả định **Đại học Minh Sơn** có hai chương trình ngành CNTT:

| Nhóm yêu cầu | CT-CNTT-2022/v1 | CT-CNTT-2024/v1 |
|---|---:|---:|
| Cơ sở bắt buộc | 30 | 28 |
| Ngành bắt buộc | 48 | 48 |
| Chuyên ngành bắt buộc | 18 | 24 |
| Tự chọn hợp lệ | 12 | 12 |
| Học phần tốt nghiệp | 12 | 12 |
| Tổng tối thiểu theo cơ cấu này | **120** | **124** |

Giả định cho bài toán này:

- Không được dùng tín chỉ dư của nhóm cơ sở để bù nhóm tự chọn.
- Không cộng trùng tín chỉ của cùng một kết quả.
- Các học phần bắt buộc trong từng nhóm đã được kiểm tra riêng; bảng tổng hợp không thay thế kiểm tra đó.
- Tín chỉ công nhận chỉ có hiệu lực khi có quyết định đã phê duyệt, ghi rõ chương trình đích và yêu cầu được đáp ứng.
- Bộ quy tắc được xác nhận cho đợt xét là HV-MS-2026/v2, trong phạm vi các hồ sơ này. Đây là giả định của tình huống, không phải quy tắc áp dụng chung.
- Các điều kiện ngoài đối chiếu chương trình không được cung cấp đầy đủ. Vì vậy chỉ kết luận về mức độ đáp ứng chương trình, chưa kết luận toàn bộ điều kiện tốt nghiệp.

### 6.2. Sinh viên An: không được áp chương trình mới chỉ vì đang xét ở năm sau

An thuộc khóa 2022, có hồ sơ AP-AN-01 áp dụng CT-CNTT-2022/v1. Không có quyết định chuyển chương trình. Kết quả được phép sử dụng sau xử lý học lại và công nhận phân bổ như sau:

| Nhóm | Tín chỉ hợp lệ của An | Yêu cầu áp dụng | Kết quả |
|---|---:|---:|---|
| Cơ sở bắt buộc | 30 | 30 | Đạt |
| Ngành bắt buộc | 48 | 48 | Đạt |
| Chuyên ngành bắt buộc | 18 | 18 | Đạt |
| Tự chọn | 12 | 12 | Đạt |
| Học phần tốt nghiệp | 12 | 12 | Đạt |
| Tổng | **120** | **120** | Đủ theo cơ cấu |

Giả định mọi yêu cầu chi tiết trong các nhóm đều đạt. Kết luận: An **đáp ứng yêu cầu chương trình CT-CNTT-2022/v1 trong lần đối chiếu này**.

Nếu phần mềm chọn CT-CNTT-2024/v1 vì đó là chương trình mới nhất, phần mềm sẽ yêu cầu sai các nội dung chuyên ngành của chương trình đích và có thể báo thiếu tín chỉ. Sửa bằng cách xác định lại hồ sơ áp dụng, không bằng cách tạo ngoại lệ “cho An tốt nghiệp thiếu”.

### 6.3. Sinh viên Bình: đủ tổng trên bảng điểm vẫn có thể thiếu yêu cầu

Bình cũng nhập học năm 2022 nhưng có quyết định chuyển chương trình đã phê duyệt sang CT-CNTT-2024/v1. Quyết định có hiệu lực trước lần xét. Tổng tín chỉ đạt hiển thị trên bảng điểm là 124.

Sau đối chiếu đúng chương trình:

| Nhóm | Được dùng cho yêu cầu | Yêu cầu | Chênh lệch |
|---|---:|---:|---:|
| Cơ sở bắt buộc | 28 | 28 | 0 |
| Ngành bắt buộc | 48 | 48 | 0 |
| Chuyên ngành bắt buộc | 24 | 24 | 0 |
| Tự chọn hợp lệ | 10 | 12 | Thiếu 2 |
| Học phần tốt nghiệp | 12 | 12 | 0 |
| Tổng đã phân bổ hợp lệ | **122** | **124** | **Thiếu 2** |

Hai tín chỉ còn lại nằm ngoài danh sách tự chọn của chương trình đích và chưa có quyết định cho phép sử dụng. Vì vậy:

- Tổng tín chỉ đạt trên bảng điểm: 124.
- Tổng tín chỉ được dùng trong cơ cấu đang xét: 122.
- Kết luận: chưa đáp ứng nhóm tự chọn, thiếu 2 tín chỉ hợp lệ.

Không được đổi lại CT-CNTT-2022/v1 chỉ để Bình vừa đủ điều kiện, trừ khi có quyết định hợp lệ thay đổi chương trình áp dụng. Cũng không được tự công nhận hai tín chỉ ngoài danh sách chỉ vì tổng số học đã nhiều.

### 6.4. Sinh viên Chi: thiếu căn cứ khác với thiếu tín chỉ

Chi có hai hồ sơ đã phê duyệt cùng ghi còn hiệu lực: một hồ sơ chỉ CT-CNTT-2022/v1, hồ sơ còn lại chỉ CT-CNTT-2024/v1. Chưa có bằng chứng hồ sơ nào thay thế hồ sơ nào.

Kết quả phù hợp là **chưa thể xác định bộ yêu cầu áp dụng**. Hồ sơ cần chuyển tới đơn vị quản lý đào tạo để xác minh quyết định và phạm vi hiệu lực. Không chọn chương trình có tổng tín chỉ thấp hơn, không dựa vào lần cập nhật dữ liệu gần nhất.

Có thể tính thử theo hai phương án để phục vụ xác minh nếu quy trình cho phép, nhưng phải ghi rõ đó là mô phỏng, không phải kết quả xét chính thức.

### 6.5. Phiếu kết quả đầu-cuối và quyết định thiết kế

Để đóng gói sản phẩm mẫu, bổ sung mã đợt giả định **XTN-MS-2026-01**, chốt dữ liệu ngày **01/12/2026** tại Đại học Minh Sơn. Mỗi sinh viên trong ví dụ chỉ xét hồ sơ CNTT chính; các căn cứ đã phê duyệt nêu trên có hiệu lực tại mốc chốt. Đây là quy ước riêng của sản phẩm mẫu, không bổ sung điều kiện tốt nghiệp ngoài mục 6.1.

**Quy trình hoàn thành phiếu:** Khóa phạm vi từng hồ sơ → xác nhận căn cứ chương trình → chọn HV-MS-2026/v2 → dùng kết quả đã chốt và quyết định công nhận hợp lệ → phân bổ theo các bảng 6.2, 6.3 → xuất các phiếu sau. Với Chi, quy trình dừng ở bước xác định căn cứ, không tạo một tổng tín chỉ chính thức theo chương trình tự chọn.

| Trường kết quả | ĐC-AN-01 | ĐC-BINH-01 | ĐC-CHI-01 |
|---|---|---|---|
| Phạm vi | An / CNTT chính / Minh Sơn / XTN-MS-2026-01 | Bình / CNTT chính / Minh Sơn / XTN-MS-2026-01 | Chi / CNTT chính / Minh Sơn / XTN-MS-2026-01 |
| Mốc chốt | 01/12/2026 | 01/12/2026 | 01/12/2026 |
| Căn cứ áp dụng | AP-AN-01; chưa có quyết định chuyển | Quyết định chuyển đã phê duyệt, hiệu lực trước lần xét | Hai hồ sơ cùng phạm vi, cùng hiệu lực, chưa rõ quan hệ thay thế |
| Chương trình được chọn | CT-CNTT-2022/v1 | CT-CNTT-2024/v1 | Chưa xác định được |
| Chính sách | HV-MS-2026/v2 | HV-MS-2026/v2 | Ghi nhận HV-MS-2026/v2 của đợt, chưa đủ căn cứ để phân bổ |
| Kết quả chi tiết | Cơ sở 30/30; ngành 48/48; chuyên ngành 18/18; tự chọn 12/12; tốt nghiệp 12/12 | Cơ sở 28/28; ngành 48/48; chuyên ngành 24/24; tự chọn 10/12; tốt nghiệp 12/12 | Chưa lập kết quả chính thức theo nhóm |
| Tổng được dùng | 120/120 tín chỉ; mọi yêu cầu chi tiết đã đạt theo giả định | 122/124 tín chỉ; 2 tín chỉ ngoài danh sách không được dùng | Không xác định, không ghi 0 tín chỉ |
| Kết luận thành phần | Đáp ứng chương trình | Chưa đáp ứng chương trình, thiếu 2 tín chỉ tự chọn hợp lệ | Chưa thể kết luận do xung đột căn cứ |
| Bước tiếp theo | Chuyển kiểm tra các điều kiện tốt nghiệp khác | Cố vấn xác định học bổ sung hoặc trình công nhận nếu có căn cứ | Đơn vị quản lý đào tạo xác minh quyết định, hiệu lực và hồ sơ thay thế |
| Nguồn gốc cần kèm | Danh sách kết quả được chọn, lần đăng ký, lần thi và quyết định phân bổ | Danh sách kết quả được nhận/bị loại, quyết định chuyển và lý do loại 2 tín chỉ | Cả hai hồ sơ xung đột và yêu cầu xác minh; không ghi đè một hồ sơ |

Phiếu cùng bảng phân bổ và các bằng chứng kèm theo là sản phẩm bàn giao, không chỉ là một cờ “đủ/thiếu”. Chưa phiếu nào tự cấp trạng thái được tốt nghiệp, vì tình huống chưa cung cấp các điều kiện khác.

Ba quyết định thiết kế quan trọng:

1. **Tách chọn căn cứ khỏi tính tín chỉ:** An và Bình có cùng khóa đầu vào nhưng chương trình hiện áp dụng khác nhau. Tách hai bước ngăn hệ thống dùng năm xét hoặc tổng điểm để chọn ngược chương trình.
2. **Tách tổng đạt khỏi tổng phân bổ:** Bình có 124 tín chỉ đạt nhưng chỉ 122 tín chỉ đáp ứng cơ cấu đích. Giữ cả số bị loại và lý do giúp cố vấn chọn đúng việc phải làm, thay vì yêu cầu học thêm tùy ý.
3. **Dùng ba trạng thái kết luận:** Chi thiếu căn cứ, không phải đã được chứng minh thiếu yêu cầu. Phân biệt trạng thái này tránh gửi thông báo học bù khi chưa biết yêu cầu nào thực sự áp dụng.

**Nhánh ngoại lệ:** Nếu có quyết định công nhận chính thức cho đúng 2 tín chỉ của Bình sau mốc chốt, không sửa âm thầm ĐC-BINH-01. Đơn vị có thẩm quyền kiểm tra phạm vi và thời điểm được phép sử dụng, tạo ĐC-BINH-02 tham chiếu lần cũ nếu được đánh giá lại; khi đủ căn cứ, nhóm tự chọn có thể đạt 12/12 và tổng phân bổ 124/124. Nếu quyết định chỉ dành cho chương trình khác hoặc vẫn chờ duyệt, giữ nguyên kết luận thiếu 2 tín chỉ.

## 7. Xử lý các tình huống làm lệch đối chiếu

### 7.1. Học phần đổi mã, đổi nội dung hoặc không còn mở

Trùng tên không chứng minh tương đương; khác mã cũng không chứng minh khác nội dung hoàn toàn. Cần biết quyết định cho phép thay thế:

- Học phần nguồn và học phần hoặc yêu cầu đích.
- Chương trình, khóa, cơ sở và khoảng áp dụng.
- Điều kiện điểm, tín chỉ, nội dung hoặc học bổ sung nếu có.
- Hướng thay thế: được dùng A thay B không mặc nhiên suy ra B thay A.
- Tổ hợp cần thiết: một học phần thay một học phần hay nhiều học phần cùng thay một yêu cầu.
- Thẩm quyền, trạng thái phê duyệt và tác động đến tính điểm.

Nếu một học phần của chương trình cũ ngừng mở, đó là nhu cầu tổ chức phương án hoàn thành cho khóa cũ. Không tự sửa chương trình áp dụng của sinh viên sang khóa mới để làm mất yêu cầu cũ.

### 7.2. Học lại và thi lại

Giả sử An có hai lần đăng ký CSDL301, mỗi lần đều gắn một lớp học phần và kỳ học cụ thể. Lần đầu chưa đạt; lần sau có hai lần thi và kết quả chốt đạt.

Cần truy được:

1. Chính sách nào quyết định kết quả được dùng.
2. Lần thi nào hoặc kết quả tổng kết nào tạo bằng chứng đạt cuối cùng.
3. Học phần được đáp ứng một lần và cộng 3 tín chỉ một lần.
4. Việc tính điểm trung bình có theo cùng cách chọn hay có quy tắc riêng.

Không xóa lịch sử chưa đạt để làm sạch kết quả xét. Lịch sử có thể cần cho quy tắc về số lần học hoặc các phép tính khác của cơ sở.

### 7.3. Phúc khảo chưa kết thúc

Một yêu cầu bắt buộc có kết quả đang phúc khảo phải thể hiện tình trạng xử lý và chính sách chốt tương ứng. Không được tự coi điểm đang được kiến nghị là điểm chính thức.

Tùy quy định được xác nhận, lần xét có thể dùng điểm đã công bố hiện hành hoặc chờ kết quả xử lý. Dù chọn cách nào, phải ghi rõ phiên bản điểm, tình trạng phúc khảo và điều kiện tính lại. Khi kết quả phúc khảo chính thức làm thay đổi kết luận, cần tạo dấu vết đánh giá lại và xử lý kết quả đã công bố theo thẩm quyền.

### 7.4. Công nhận tín chỉ, miễn học và chuẩn đầu ra

Một chứng chỉ hoặc học phần ở cơ sở khác có thể dẫn đến các quyết định khác nhau:

- Công nhận tín chỉ cho một học phần cụ thể.
- Công nhận một số tín chỉ trong nhóm tự chọn.
- Miễn học nhưng vẫn phải tham gia một hình thức đánh giá.
- Xác nhận đạt chuẩn đầu ra nhưng không phát sinh tín chỉ học phần.

Không diễn giải tất cả thành “đã đạt một học phần tương đương”. Với Bình, hai tín chỉ ngoài danh sách chỉ được đưa vào nhóm thiếu khi có căn cứ cho phép đúng chương trình đích; đề nghị đang chờ phê duyệt chưa đủ để kết luận.

### 7.5. Tiên quyết, trùng lịch, tranh suất cuối và danh sách chờ

Các quy tắc này phát sinh trước hoặc trong quá trình học, nhưng nguồn gốc của chúng vẫn có thể ảnh hưởng đến dữ liệu xét:

| Tình huống | Cần giữ đúng bối cảnh | Ý nghĩa khi đối chiếu tốt nghiệp |
|---|---|---|
| Tiên quyết | Chương trình áp dụng và quy tắc đăng ký tại thời điểm đăng ký | Không dùng quy tắc tiên quyết mới để tự hủy hiệu lực kết quả cũ |
| Trùng lịch | Các lớp học phần, buổi học hoặc lịch thi trong kỳ liên quan | Nếu có bất thường, xác minh xử lý đã phê duyệt; không suy từ tên học phần |
| Hai người tranh suất cuối | Kết quả xác nhận chỗ và trạng thái từng lần đăng ký | Yêu cầu đăng ký gửi thành công chưa chứng minh đã có đăng ký hợp lệ |
| Danh sách chờ | Thời điểm và quyết định chuyển từ chờ sang chính thức | Đang chờ không tạo kết quả học tập hoặc tín chỉ |
| Học lại sau khi được xếp chỗ | Lần đăng ký mới, lớp và kỳ mới, chính sách chọn kết quả | Không cộng thêm tín chỉ chỉ vì có lần học thứ hai |

Bài toán xét tốt nghiệp không thay thế bài toán phân chỗ hoặc kiểm tra lịch. Nó sử dụng kết quả đã được xác nhận từ các quy trình đó. Nếu nguồn dữ liệu mâu thuẫn, cần phân loại và chuyển xác minh đúng đơn vị; không tự hợp thức hóa hoặc xóa kết quả.

## 8. Thay đổi chương trình và kiểm soát tác động

Mỗi thay đổi cần trả lời ba câu hỏi:

1. Thay đổi yêu cầu cho ai?
2. Có ảnh hưởng đến kết quả đã công nhận hoặc lần xét đã chốt không?
3. Ai được quyết định áp dụng và ai cần được thông báo?

| Thay đổi | Phân tích tác động cần làm |
|---|---|
| Ban hành chương trình cho khóa mới | Xác nhận có hay không điều khoản tác động khóa cũ |
| Sửa danh mục tự chọn cho khóa hiện hữu | Xác định kết quả đã học và đăng ký đang diễn ra được bảo lưu ra sao |
| Chuyển ngành cho một sinh viên | Xác định chương trình đích và quyết định công nhận kết quả cũ |
| Sửa sai hồ sơ áp dụng | Tìm những lần xét đã dùng hồ sơ sai và trình xử lý |
| Bổ sung quyết định tương đương | Xác định phạm vi, thời điểm và các hồ sơ cần đối chiếu lại |
| Thay đổi điểm sau phúc khảo | Tính lại yêu cầu và phép tính chịu ảnh hưởng, không đổi các dữ kiện không liên quan |

Không sửa trực tiếp một phiên bản đã dùng rồi để kết quả lịch sử tự thay đổi. Nếu cơ sở xử lý bằng quyết định đính chính thay vì tạo mã chương trình mới, hệ thống vẫn phải giữ được nội dung trước/sau, căn cứ và quan hệ áp dụng.

Trước khi áp thay đổi diện rộng, có thể đối chiếu mô phỏng để thống kê sinh viên chuyển từ đạt sang chưa đạt, chưa đạt sang đạt hoặc cần xác minh. Mô phỏng không thay cho quyết định có hiệu lực.

## 9. Hợp đồng kết quả giữa các đơn vị nghiệp vụ

Một kết quả đối chiếu hữu ích cho phòng đào tạo, khoa và cố vấn cần có:

| Thành phần | Nội dung tối thiểu |
|---|---|
| Phạm vi | Sinh viên, hồ sơ theo học, cơ sở, đợt xét, thời điểm chốt |
| Căn cứ chương trình | Hồ sơ áp dụng, chương trình, phiên bản, sửa đổi liên quan |
| Căn cứ học vụ | Các quy tắc, quyết định công nhận và ngoại lệ được sử dụng |
| Chi tiết | Từng yêu cầu, kết quả đáp ứng, tín chỉ được dùng, phần còn thiếu |
| Tình trạng | Đáp ứng; chưa đáp ứng; hoặc chưa thể kết luận |
| Vấn đề dữ liệu | Hồ sơ thiếu, xung đột, phúc khảo hoặc công nhận chưa hoàn tất |
| Nguồn gốc | Lần đăng ký, kết quả chốt, quyết định và lịch sử điều chỉnh |
| Trách nhiệm | Đơn vị xác minh hoặc người có thẩm quyền xử lý tiếp |
| Phiên bản đánh giá | Mã lần đối chiếu và quan hệ với lần trước nếu tính lại |

“Đáp ứng chương trình” là một kết quả thành phần. Nếu còn điều kiện tài chính, hành chính hoặc chuẩn đầu ra cần kiểm tra riêng, báo cáo phải thể hiện ranh giới đó. Không đổi trạng thái cuối thành “được tốt nghiệp” chỉ vì bộ học phần đã đủ.

## 10. Các bất biến nghiệp vụ và tiêu chí kiểm chứng

### 10.1. Bất biến cần bảo vệ

- Mỗi yêu cầu được đánh giá phải truy được về bộ yêu cầu có căn cứ áp dụng cho đúng hồ sơ theo học.
- Không tự chọn chương trình mới nhất, dễ nhất hoặc ít tín chỉ nhất.
- Không cộng trùng tín chỉ do nhiều lần đăng ký, nhiều lần thi hay nhiều quan hệ tương đương.
- Quyết định chưa phê duyệt không được sử dụng như quyết định đã có hiệu lực.
- Tổng tín chỉ chỉ là một điều kiện; không thay thế cấu trúc bắt buộc và danh mục hợp lệ.
- Mọi ngoại lệ phải có phạm vi, thẩm quyền và căn cứ, không chỉ là ghi chú tự do.
- Có thể tái dựng một lần xét từ dữ liệu và phiên bản quy tắc đã sử dụng.
- Dữ liệu chưa rõ không được trình bày như một kết luận học thuật chắc chắn.

### 10.2. Một số kịch bản nghiệm thu ở mức nghiệp vụ

| Đầu vào | Kết quả mong đợi |
|---|---|
| An còn áp dụng CT-CNTT-2022/v1, không có quyết định chuyển | Đối chiếu CT-CNTT-2022/v1, không chọn CT-CNTT-2024/v1 |
| Bình có 124 tín chỉ đạt nhưng chỉ 10 tín chỉ tự chọn hợp lệ | Báo thiếu 2 tín chỉ ở nhóm tự chọn, không báo đủ bằng tổng |
| Hai hồ sơ áp dụng cùng phạm vi đang mâu thuẫn | Báo cần xác minh căn cứ, không tự chọn theo thời điểm nhập |
| Hai lần đăng ký một học phần 3 tín chỉ, kết quả được chọn đạt | Đáp ứng một lần và cộng 3 tín chỉ theo chính sách đã chọn |
| Học phần nguồn có quyết định tương đương chỉ cho chương trình khác | Không tự dùng cho chương trình đang xét |
| Kết quả chỉ đang nằm trong danh sách chờ của lớp | Không sinh bằng chứng tích lũy |
| Điểm chốt được thay đổi sau phúc khảo | Đánh dấu lần đối chiếu bị ảnh hưởng, tính lại theo quy trình |
| Có quyết định công nhận chuẩn đầu ra nhưng không công nhận tín chỉ | Có thể đạt tiêu chí chuẩn đầu ra, không tự cộng tín chỉ |

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Sai: gán chương trình mới nhất cho cả đợt xét | Chỉ lưu mã ngành, bỏ hồ sơ áp dụng cá nhân; sinh viên khóa cũ bị báo thiếu học phần không thuộc chương trình của mình | Đúng: tra cơ sở, hồ sơ theo học, quyết định phân/chuyển và phạm vi hiệu lực. Với An giữ CT-CNTT-2022/v1 khi chưa có quyết định chuyển |
| Sai: Bình có tổng 124 nên đánh dấu đáp ứng | Dùng một tổng tín chỉ thay cho kiểm tra cấu trúc; 2 tín chỉ ngoài danh sách che khuất phần thiếu tự chọn | Đúng: xuất cả tổng đạt 124 và tổng phân bổ 122, ghi tự chọn 10/12 và lý do loại 2 tín chỉ |
| Sai: một học phần 3 tín chỉ có hai lần thi nên cộng 6 | Gộp lần thi với đơn vị tích lũy; làm tăng giả tổng đáp ứng | Đúng: truy các lần thi về đúng lần đăng ký, chọn kết quả theo HV-MS-2026/v2, đáp ứng học phần và cộng 3 tín chỉ một lần |
| Sai: đề nghị công nhận đang chờ được tính như quyết định đã duyệt | Không phân biệt trạng thái xử lý; sinh viên có thể được báo đủ trước khi được công nhận | Đúng: giữ tín chỉ chưa được công nhận ngoài tập phân bổ, nêu hồ sơ đang xử lý; chỉ đánh giá lại khi quyết định có hiệu lực đúng chương trình đích |
| Sai: chọn hồ sơ của Chi theo ngày nhập gần nhất | Nhầm ngày ghi nhận với hiệu lực và quan hệ thay thế; kết luận phụ thuộc thao tác nhập liệu | Đúng: báo xung đột căn cứ và chuyển xác minh. Chỉ chọn sau khi có bằng chứng hồ sơ nào thay thế hoặc điều chỉnh phạm vi hồ sơ nào |
| Sai: dùng quyết định thay A cho B ở chương trình khác, hoặc đảo B thay A | Cho rằng tương đương áp dụng toàn trường và hai chiều; đáp ứng sai yêu cầu học thuật | Đúng: kiểm tra cơ sở, chương trình, khóa, hướng, điều kiện và thẩm quyền của từng quyết định trước khi phân bổ |
| Sai: sửa điểm sau phúc khảo ngay trên kết quả xét đã công bố | Không giữ bản chốt và quan hệ tính lại; không tái dựng được kết luận cũ hay xác định hồ sơ chịu ảnh hưởng | Đúng: lưu phiên bản điểm chính thức mới, tìm các lần xét đã dùng điểm cũ, tạo lần đối chiếu mới và trình xử lý kết quả công bố theo thẩm quyền |

## Bài thực hành

Mỗi bài dưới đây là một ca độc lập tại Đại học Minh Sơn, không cộng dồn thay đổi giữa các bài. Dùng cơ cấu chương trình ở mục 6.1 và HV-MS-2026/v2 trong phạm vi các hồ sơ CNTT chính được nêu; không suy ra quy tắc cho cơ sở khác.

### Bài 1. Lập phiếu chọn chương trình

**Đầu vào:** An thuộc khóa 2022; AP-AN-01 đã phê duyệt, còn hiệu lực, chỉ CT-CNTT-2022/v1. Cố vấn đề nghị chuyển sang CT-CNTT-2024/v1 để đồng bộ đợt xét nhưng chưa có quyết định chuyển. Không có hồ sơ áp dụng khác.

**Đầu ra:** Viết phiếu 4 trường: chương trình được chọn, căn cứ chọn, cách xử lý đề nghị cố vấn, bằng chứng cần có nếu thực sự chuyển. Không đưa ra quyết định tốt nghiệp.

### Bài 2. Tính lại bảng phân bổ

**Đầu vào:** Bình đã chuyển hợp lệ sang CT-CNTT-2024/v1. Trước bổ sung: tổng tín chỉ đạt 124, phân bổ hợp lệ 122, trong đó tự chọn 10/12; 2 tín chỉ ngoài danh sách chưa được nhận. Nay có thêm một kết quả đạt chính thức 2 tín chỉ đúng danh sách tự chọn, trước mốc chốt, không trùng kết quả nào. Các yêu cầu chi tiết khác đều đạt; điều kiện tốt nghiệp ngoài chương trình chưa được cung cấp.

**Đầu ra:** Lập bảng trước/sau gồm tổng tín chỉ đạt, tự chọn được dùng, tổng phân bổ, tín chỉ đạt chưa phân bổ và kết luận thành phần. Giải thích tại sao không kết luận “được tốt nghiệp”.

### Bài 3. Phân loại hồ sơ công nhận

**Đầu vào:** Xét riêng Bình với tự chọn 10/12 và tổng phân bổ 122/124 của CT-CNTT-2024/v1. Hai tín chỉ đã đạt ngoài danh sách hiện nằm trong đề nghị công nhận đang chờ phê duyệt, không phải kết quả học mới. Đánh giá ba phương án độc lập: A vẫn chờ duyệt; B có quyết định đã duyệt, có hiệu lực trước chốt và cho dùng đúng 2 tín chỉ vào tự chọn CT-CNTT-2024/v1; C đã duyệt nhưng chỉ cho CT-CNTT-2022/v1. Các điều kiện khác giữ nguyên.

**Đầu ra:** Lập bảng A/B/C với số tín chỉ tự chọn được dùng, tổng phân bổ, kết luận chương trình và lý do. Với A, thêm một dòng công việc cần theo dõi, không giả lập quyết định phê duyệt.

### Bài 4. Thiết kế xử lý xung đột căn cứ

**Đầu vào:** Chi có hai hồ sơ đã phê duyệt, cùng phạm vi CNTT chính tại Minh Sơn, cùng còn hiệu lực: CT-CNTT-2022/v1 và CT-CNTT-2024/v1; chưa biết hồ sơ nào thay thế. Mô phỏng cho thấy chương trình đầu đủ, chương trình sau thiếu. Một nhân viên đề nghị chọn chương trình đầu. Đơn vị đào tạo chưa xác minh quyết định gốc.

**Đầu ra:** Viết trạng thái kết quả chính thức, hai thông tin cần xác minh, đơn vị xử lý và điều kiện để được chạy đối chiếu chính thức. Thêm một tiêu chí nghiệm thu ngăn mô phỏng bị dùng thay kết luận chính thức.

### Bài 5. Tái dựng kết quả học lại và phúc khảo

**Đầu vào:** An vẫn thuộc CT-CNTT-2022/v1. CSDL301 có 3 tín chỉ; ĐK-A-01 tại lớp CSDL301-N01 kỳ HK1-2024 chưa đạt. ĐK-A-02 tại lớp CSDL301-N02 kỳ HK1-2025 có THI-A-02-1 và THI-A-02-2; kết quả KQ-A-02 đã chốt đạt. HV-MS-2026/v2 đã xác nhận dùng KQ-A-02 cho yêu cầu CSDL301 trong ca này. Một đề nghị phúc khảo đang mở, chưa có điểm chính thức mới. Quy tắc chốt giả định của chính ca này cho dùng điểm chính thức hiện hành và đánh giá lại khi kết quả phúc khảo chính thức ảnh hưởng yêu cầu. Chưa cung cấp quy tắc tính điểm trung bình.

**Đầu ra:** Vẽ chuỗi truy vết bằng danh sách liên kết, tính tín chỉ dùng cho yêu cầu CSDL301, nêu dữ liệu không được xóa và thiết kế nhánh xử lý sau phúc khảo. Chỉ rõ điều gì chưa thể kết luận về điểm trung bình.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Bài 1:** Chọn CT-CNTT-2022/v1; căn cứ AP-AN-01 đã phê duyệt, còn hiệu lực. Đề nghị đồng bộ chưa làm thay đổi hồ sơ. Muốn chuyển cần quyết định hoặc điều khoản chuyển tiếp có thẩm quyền, áp dụng cho An, xác định chương trình đích, hiệu lực và cách công nhận kết quả cũ. Sau chuyển phải đối chiếu lại; cùng đợt xét không tạo quyền tự đổi chương trình.
2. **Bài 2:** Bảng trước/sau lần lượt là: tổng đạt **124 → 126**; tự chọn **10 → 12**; tổng phân bổ **122 → 124**; tín chỉ đạt chưa phân bổ **2 → 2**. Bình chuyển từ chưa đáp ứng sang đáp ứng chương trình theo giả định mọi yêu cầu chi tiết khác đã đạt. Hai tín chỉ ngoài danh sách cũ không tự trở nên hợp lệ; kết quả mới bổ sung đủ nhóm thiếu. Chưa kết luận tốt nghiệp toàn bộ vì thiếu dữ kiện về các điều kiện khác.
3. **Bài 3:** A: tự chọn **10**, phân bổ **122**, chưa đáp ứng vì đề nghị chưa có hiệu lực. B: tự chọn **12**, phân bổ **124**, đáp ứng chương trình theo các giả định vì quyết định cho dùng đúng tín chỉ vào đúng nhóm trước chốt. C: tự chọn **10**, phân bổ **122**, chưa đáp ứng vì sai chương trình đích. Cả ba không làm tổng tín chỉ đạt tăng từ 124, vì không có kết quả học mới. Công việc cho A: đơn vị quản lý đào tạo theo dõi hồ sơ công nhận, bổ sung căn cứ phê duyệt và hiệu lực; chỉ đánh giá lại khi đủ căn cứ theo quy trình.
4. **Bài 4:** Trạng thái chính thức là **chưa thể kết luận do xung đột căn cứ**, không chọn chương trình cho kết quả đủ. Cần xác minh (i) nội dung và phạm vi hiệu lực của từng quyết định gốc; (ii) quan hệ thay thế hoặc sửa đổi giữa chúng. Đơn vị quản lý đào tạo xác nhận bộ yêu cầu được phép dùng trước khi đối chiếu chính thức. Tiêu chí nghiệm thu: khi còn xung đột, mọi bản tính thử phải gắn nhãn mô phỏng, không được phát sinh kết luận chính thức hay thay thế hồ sơ áp dụng. Lý do: kết quả có lợi không phải căn cứ pháp định chương trình của Chi.
5. **Bài 5:** Chuỗi tối thiểu: yêu cầu CSDL301 của CT-CNTT-2022/v1 → học phần CSDL301 → ĐK-A-02 → lớp CSDL301-N02 → HK1-2025 → THI-A-02-1/THI-A-02-2 → KQ-A-02 → quy tắc chọn HV-MS-2026/v2 và lần đối chiếu sử dụng. Tín chỉ được tính là **3, không phải 6**. Giữ ĐK-A-01, kết quả chưa đạt, các lần thi và tình trạng phúc khảo; lịch sử không bị xóa chỉ vì đã chọn kết quả sau. Theo quy tắc chốt được đề cho, dùng KQ-A-02 hiện hành, không dùng điểm đang kiến nghị. Khi có kết quả phúc khảo chính thức, xác định lần xét bị ảnh hưởng và đánh giá lại theo thẩm quyền, giữ liên kết trước/sau. Chưa được tính hoặc kết luận điểm trung bình vì quy tắc tính điểm chưa được cung cấp.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một chương trình cũ có thể đi cùng một phiên bản quy định học vụ mới mà không mâu thuẫn?
2. Một quyết định được nhập sau ngày chốt nhưng có ngày hiệu lực trước chốt có tự động làm kết quả cũ sai không?
3. Khác nhau thế nào giữa “chưa đáp ứng yêu cầu” và “chưa thể kết luận vì thiếu căn cứ”?
4. Một học phần được dùng chứng minh hai tiêu chí có luôn được cộng tín chỉ hai lần không? Vì sao?
5. Danh sách chờ và yêu cầu đăng ký gửi thành công có thể thay cho bằng chứng tích lũy không? Cần phân biệt điều gì khi có tranh suất cuối?
6. Khi tìm thấy trùng lịch hoặc kiểm tra tiên quyết bất thường trong lịch sử học, bộ phận xét tốt nghiệp có được tự xóa kết quả học tập không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Chương trình quy định bộ yêu cầu; quy định học vụ điều chỉnh cách tổ chức, chọn và xử lý kết quả trong phạm vi của nó. Hai quyết định có điều khoản áp dụng độc lập, nên phải kiểm tra cơ sở, khóa và hiệu lực từng văn bản, không buộc số phiên bản phải đồng bộ.
2. Không tự động. Phải xác định đây là dữ liệu nhập muộn, sửa sai hay thay đổi căn cứ, kiểm tra phạm vi và thẩm quyền xử lý rồi xác định lần xét chịu ảnh hưởng. Không lấy ngày nhập thay ngày hiệu lực và không âm thầm ghi đè kết quả đã công bố.
3. “Chưa đáp ứng” đòi hỏi đã xác định bộ yêu cầu hợp lệ và chứng minh còn thiếu. “Chưa thể kết luận” là thiếu hoặc xung đột căn cứ để đánh giá chắc chắn; bước tiếp theo là xác minh dữ liệu, không mặc nhiên yêu cầu sinh viên học bổ sung.
4. Không. Quan hệ chứng minh nhiều tiêu chí khác với phép cộng tín chỉ. Chỉ tính theo chính sách được phép dùng và chống cộng trùng một kết quả trong cùng tổng tích lũy của chương trình.
5. Không. Đang chờ hoặc gửi yêu cầu chưa chứng minh được xác nhận chỗ; xác nhận đăng ký cũng chưa chứng minh kết quả đạt. Với suất cuối, cần trạng thái cuối của từng lần đăng ký và quyết định chuyển chờ sang chính thức, không suy từ thứ tự thông báo gửi yêu cầu.
6. Không. Cần dùng chương trình và chính sách tại thời điểm đăng ký, xác minh xử lý đã được phê duyệt với đơn vị phụ trách; quy trình xét sử dụng kết quả đã được xác nhận. Bất thường có thể tạo yêu cầu xác minh nhưng không tự cho phép hủy bằng chứng học tập hoặc áp quy tắc mới hồi tố.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi lần xét xác định được sinh viên, hồ sơ theo học, cơ sở, đợt xét và mốc chốt, không gộp hai chương trình song song.
- [ ] Hồ sơ áp dụng trỏ đúng phiên bản chương trình theo khóa và quyết định cá nhân có hiệu lực; không chọn mặc định chương trình mới nhất.
- [ ] Phiên bản quy định học vụ có căn cứ, thẩm quyền và phạm vi riêng, không suy ra chỉ từ mã chương trình.
- [ ] Thiếu hoặc xung đột căn cứ tạo trạng thái chưa thể kết luận và công việc xác minh, không tạo kết luận thiếu tín chỉ chính thức.
- [ ] Bảng đối chiếu kiểm tra đủ từng yêu cầu bắt buộc và danh sách tự chọn, không chỉ tổng tín chỉ.
- [ ] Mọi tín chỉ công nhận/thay thế kiểm chứng đúng chương trình đích, hướng thay thế, trạng thái duyệt và hiệu lực trước khi sử dụng.
- [ ] Kết quả học lại, thi lại truy được về học phần, lớp học phần, kỳ học, lần đăng ký và các lần thi; một kết quả không bị cộng trùng.
- [ ] Điểm đang phúc khảo thể hiện đúng trạng thái; quy tắc chốt và điều kiện đánh giá lại đã được xác nhận cho cơ sở cụ thể.
- [ ] Các ca tiên quyết, trùng lịch, suất cuối và danh sách chờ giữ nguồn gốc đăng ký, không biến yêu cầu đăng ký thành bằng chứng tích lũy.
- [ ] Báo cáo tách tổng tín chỉ đạt, tổng phân bổ và phần bị loại; nêu lý do cùng yêu cầu thiếu để cố vấn xử lý.
- [ ] Lần đánh giá lại giữ bản chốt cũ, căn cứ thay đổi và quan hệ trước/sau; có thể tái dựng kết luận từng lần.
- [ ] Kết luận đáp ứng chương trình không bị hiển thị thành được tốt nghiệp khi các điều kiện khác chưa được kiểm tra.

## 12. Ghi nhớ

Đối chiếu đúng phiên bản bắt đầu từ **hồ sơ áp dụng chương trình của từng sinh viên**, không bắt đầu từ phép cộng tín chỉ hay chương trình đang được công bố mới nhất.

Một kết luận có thể tin cậy phải trả lời đủ bốn điều: **đúng người và hồ sơ theo học; đúng chương trình cùng quy định áp dụng; đúng bằng chứng được phép sử dụng; giải thích được từng yêu cầu đã đạt, còn thiếu hoặc cần xác minh**.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu khái niệm và căn cứ đào tạo, không phải xác nhận các quy tắc giả định của Minh Sơn. Khi áp dụng thực tế, phải kiểm tra văn bản sửa đổi/thay thế, điều khoản chuyển tiếp và quy chế cụ thể có hiệu lực cho đúng cơ sở, khóa và thời điểm xét.

1. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT: Ban hành Quy chế đào tạo trình độ đại học.** Tra cứu các nội dung về chương trình, đánh giá kết quả học tập, công nhận kết quả và điều kiện công nhận tốt nghiệp để xác định câu hỏi cần đối chiếu với quy chế của cơ sở. [Bản ghi văn bản trên Cổng Thông tin điện tử Chính phủ](https://vanban.chinhphu.vn/?docid=203159&pageid=27160).
2. **Bộ Giáo dục và Đào tạo, Thông tư 17/2021/TT-BGDĐT: Quy định về chuẩn chương trình đào tạo; xây dựng, thẩm định và ban hành chương trình đào tạo các trình độ của giáo dục đại học.** Tra cứu cấu trúc, chuẩn đầu ra và căn cứ ban hành chương trình, phục vụ xác định bộ yêu cầu và hồ sơ phiên bản cần lưu. [Bản ghi văn bản trên Cổng Thông tin điện tử Chính phủ](https://vanban.chinhphu.vn/?docid=203478&pageid=27160).
3. **European Commission, ECTS Users’ Guide 2015, mục 3 và 4.** Tra cứu tích lũy tín chỉ, mô tả chương trình và công nhận kết quả học tập khi chuyển đổi; đây là tài liệu tham chiếu quốc tế, không dùng để tự quy đổi tín chỉ Việt Nam sang ECTS. [Ấn phẩm chính thức của Liên minh châu Âu](https://op.europa.eu/en/publication-detail/-/publication/da7467e6-8450-11e5-b8b7-01aa75ed71a1).
