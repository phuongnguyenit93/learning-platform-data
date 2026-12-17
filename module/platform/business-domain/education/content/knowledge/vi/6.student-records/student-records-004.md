# Quan hệ giữa sinh viên, khóa và lớp sinh hoạt

> **Trọng tâm bài học:** Phân tích riêng sinh viên, khóa chương trình và quan hệ thành viên lớp sinh hoạt để xác định đúng người học đang được quản lý theo căn cứ nào. **Nguyên tắc cốt lõi:** Chuyển lớp sinh hoạt chỉ thay quan hệ quản lý trong khoảng hiệu lực được duyệt; không tự đổi chương trình áp dụng hay tạo, hủy lần đăng ký và lần thi.

## Mục tiêu học tập

- Phân biệt cá nhân, hồ sơ sinh viên, lần theo học chương trình, khóa và lớp sinh hoạt bằng định danh và phạm vi nghiệp vụ.
- Mô hình hóa quan hệ thành viên lớp có lịch sử, không chồng hiệu lực trong chính sách một lớp chính của EDU-A.
- Kiểm chứng chương trình áp dụng theo khóa và quyết định ngoại lệ, không suy từ mã lớp hoặc phiên bản mới nhất.
- Xử lý chuyển lớp, quay lại học và học thêm chương trình mà không ghi đè đăng ký, điểm hoặc quan hệ theo học khác.
- Thiết kế tình huống nghiệm thu cho ghi nhận muộn, xung đột chuyển lớp và báo cáo theo mốc lịch sử.

## 1. Bài toán cần làm rõ

Một danh sách ghi “Nguyễn An, khóa 2025, lớp CNTT25-A” có thể đủ để liên hệ cố vấn học tập, nhưng chưa đủ để xác định chương trình An phải hoàn thành, điều kiện đăng ký học phần hay kết quả nào được tính để xét tốt nghiệp.

Ba khái niệm này trả lời ba câu hỏi khác nhau:

- **Sinh viên**: ai đang có quan hệ học tập với cơ sở đào tạo?
- **Khóa**: người học thuộc nhóm tuyển sinh hoặc nhóm chương trình nào theo cách định nghĩa của cơ sở?
- **Lớp sinh hoạt**: người học được phân vào nhóm quản lý, cố vấn và sinh hoạt nào?

Bài này tập trung vào quan hệ nghiệp vụ giữa ba đối tượng, cách giữ lịch sử khi quan hệ thay đổi và ảnh hưởng đến đăng ký học, điểm, học phí, xét tốt nghiệp. Không dùng tên lớp để suy ra những dữ kiện học vụ phải có căn cứ riêng.

> Các ví dụ dưới đây thuộc **cơ sở đào tạo giả lập EDU-A**. Quy ước mã, số lượng lớp, cách tính niên khóa và điều kiện chuyển lớp đều là dữ liệu học tập, không phải quy định chung cho mọi trường. Khi phân tích hệ thống thật, phải xác nhận cơ sở, phạm vi chương trình và phiên bản chính sách áp dụng.

## 2. Phân biệt các đối tượng trước khi nối quan hệ

### 2.1. Cá nhân, hồ sơ sinh viên và lần theo học chương trình

Một người có thể nhập học, tạm dừng rồi học tiếp; có thể học chương trình thứ hai hoặc quay lại cơ sở ở một đợt tuyển sinh khác. Vì vậy, cần phân biệt ít nhất ba lớp nghĩa:

| Khái niệm | Ý nghĩa nghiệp vụ | Ví dụ |
|---|---|---|
| Cá nhân | Con người được nhận diện, không phụ thuộc một lần nhập học | Nguyễn An |
| Hồ sơ sinh viên tại cơ sở | Hồ sơ quản lý người học trong phạm vi một cơ sở đào tạo | Hồ sơ SV-0142 tại EDU-A |
| Lần theo học chương trình | Quan hệ học tập cụ thể giữa sinh viên và một chương trình, hình thức đào tạo, đợt nhập học | ENR-0142-01: An theo học CNTT chính quy từ năm 2025 |

“Lần theo học chương trình” là khái niệm phân tích để tách các quan hệ học tập; tên gọi thực tế có thể là hồ sơ chương trình, diện theo học hoặc hồ sơ nhập học. Nó **không phải lần đăng ký học phần**.

Không mặc định một người luôn có một mã sinh viên duy nhất suốt đời, cũng không mặc định học chương trình thứ hai bắt buộc có mã sinh viên mới. Cần xác nhận quy tắc cấp mã của cơ sở. Dù giao diện sử dụng mã nào, nghiệp vụ vẫn phải phân biệt được hai quan hệ theo học nếu chương trình, khóa, trạng thái hoặc điều kiện xét tốt nghiệp khác nhau.

Ví dụ, An học CNTT và học thêm chương trình Ngôn ngữ Anh. Hai quan hệ theo học có thể có:

- Khóa chương trình và chương trình áp dụng khác nhau.
- Lớp sinh hoạt, đơn vị quản lý và cố vấn khác nhau.
- Điều kiện đăng ký, học phí và tiến độ hoàn thành khác nhau.
- Quyết định công nhận tín chỉ riêng, dù có thể sử dụng cùng một kết quả gốc làm căn cứ.

Chỉ dùng mã sinh viên mà bỏ qua quan hệ theo học sẽ dễ gán nhầm chương trình hoặc cộng nhầm tín chỉ giữa hai chương trình.

### 2.2. “Khóa” phải được định nghĩa trong ngữ cảnh

Từ “khóa” có thể được dùng cho nhiều nghĩa:

| Cách dùng | Ví dụ | Câu hỏi phải làm rõ |
|---|---|---|
| Khóa tuyển sinh | Nhóm trúng tuyển đợt 2025 | Có tách theo đợt, cơ sở, hình thức đào tạo không? |
| Khóa của chương trình | CNTT chính quy, khóa 2025 | Khóa này gắn với chương trình và phiên bản nào? |
| Niên khóa dự kiến | 2025–2029 | Đây là kế hoạch hay thời hạn học tập được phép? |
| Khóa học ngắn hạn | Khóa nghiệp vụ 12 tuần | Có cùng mô hình quản lý với chương trình cấp bằng không? |

Trong bài này, **khóa chương trình** là nhóm người học cùng chương trình, hình thức đào tạo và đợt đầu vào được cơ sở xác định để quản lý học vụ. Đây là một quy ước của EDU-A, không phải định nghĩa bắt buộc cho mọi hệ thống.

Mã “2025” đơn lẻ không đủ định danh khóa. CNTT chính quy 2025 và Kế toán vừa làm vừa học 2025 không được tự động coi là cùng một khóa nghiệp vụ chỉ vì cùng năm.

Niên khóa dự kiến cũng không phải ngày tốt nghiệp thực tế. Người học chậm tiến độ vẫn có thể giữ khóa đầu vào ban đầu, tùy chính sách của cơ sở.

### 2.3. Lớp sinh hoạt là nhóm quản lý hành chính và hỗ trợ học tập

Lớp sinh hoạt thường được dùng để:

- Phân công cố vấn học tập, quản lý thông tin và liên hệ.
- Tổ chức sinh hoạt, phổ biến thông báo, hỗ trợ người học.
- Tổng hợp danh sách phục vụ công tác sinh viên theo phạm vi được giao.
- Theo dõi nhóm người học theo cơ cấu quản lý của cơ sở.

Lớp sinh hoạt có thể được gọi là **lớp hành chính**. Cần hỏi cơ sở hai tên này có đồng nghĩa hay không.

Không suy ra từ lớp sinh hoạt rằng tất cả thành viên:

- Cùng đăng ký các học phần trong một kỳ.
- Cùng thời khóa biểu hoặc cùng phòng thi.
- Đã đạt cùng số tín chỉ.
- Cùng mức học phí, học bổng hay tình trạng công nợ.
- Cùng đủ điều kiện tốt nghiệp.

Các kết luận này phải dựa vào dữ liệu nghiệp vụ tương ứng, không dựa vào việc cùng lớp sinh hoạt.

### 2.4. Những khái niệm không được nhập làm một

| Đối tượng | Trả lời câu hỏi | Quan hệ với sinh viên |
|---|---|---|
| Học phần | Đơn vị học tập nào trong danh mục hoặc chương trình? | Có thể là bắt buộc, tự chọn, tương đương hoặc được công nhận theo chương trình áp dụng |
| Lớp học phần | Học phần được tổ chức thành nhóm giảng dạy nào trong một kỳ? | Sinh viên đăng ký vào một lần mở cụ thể |
| Kỳ học | Hoạt động học tập diễn ra trong giai đoạn nào? | Một lần theo học chương trình trải qua nhiều kỳ |
| Lần đăng ký học phần | Sinh viên đăng ký học phần/lớp học phần nào, ở lần nào, với trạng thái gì? | Là hồ sơ phát sinh theo từng đợt hoặc lần học, không phải tư cách thành viên lớp sinh hoạt |
| Lần thi | Sinh viên dự một lần đánh giá nào của học phần theo quy chế? | Có thể có nhiều lần thi gắn với một quá trình học, tùy mô hình của cơ sở |
| Lớp sinh hoạt | Sinh viên đang thuộc nhóm quản lý nào? | Được xác định bằng quan hệ phân lớp có thời hạn |

Học lại có thể tạo lần đăng ký mới; thi lại có thể chỉ tạo lần thi mới trong phạm vi một lần học, nếu chính sách cơ sở quy định như vậy. Chuyển lớp sinh hoạt không tự tạo ra cả hai loại hồ sơ này.

## 3. Mô hình quan hệ nghiệp vụ

### 3.1. Quan hệ cốt lõi

Một mô hình phân tích có thể tổ chức như sau:

```mermaid
flowchart TD
    P["Cá nhân"] --> S["Hồ sơ sinh viên tại cơ sở"]
    S --> A["Lần theo học chương trình A"]
    S --> B["Lần theo học chương trình B nếu có"]
    A --> KA["Khóa chương trình A"]
    A --> CA["Chương trình áp dụng A và căn cứ điều chỉnh"]
    A --> MA["Lịch sử thành viên lớp của lần theo học A"]
    B --> KB["Khóa chương trình B"]
    B --> CB["Chương trình áp dụng B và căn cứ điều chỉnh"]
    B --> MB["Lịch sử thành viên lớp của lần theo học B"]
    KA -->|"Có thể tổ chức nhiều lớp"| L["Lớp sinh hoạt"]
    MA -->|"Gắn lớp theo khoảng hiệu lực"| L
    MB -->|"Gắn lớp phù hợp phạm vi được phép"| L
```

Lược đồ trên không bắt buộc một thiết kế cơ sở dữ liệu. Mục tiêu là xác định rõ **quan hệ nào đang được quản lý** trước khi quyết định biểu mẫu hay bảng lưu trữ.

| Quan hệ | Quy tắc trong ví dụ EDU-A | Điểm cần xác nhận ở cơ sở thật |
|---|---|---|
| Hồ sơ sinh viên → lần theo học chương trình | Có thể có nhiều lần theo học | Có cho học song song, nhập học lại hoặc chuyển chương trình không? |
| Khóa chương trình → lớp sinh hoạt | Một khóa có thể có nhiều lớp | Có lớp ghép nhiều khóa hoặc nhiều ngành không? |
| Lần theo học → khóa | Có một khóa quản lý hiện hành tại một thời điểm | Khóa đầu vào có giữ nguyên khi chuyển ngành, bảo lưu hoặc quay lại học không? |
| Lần theo học → lớp sinh hoạt | Tối đa một lớp chính đang có hiệu lực | Có lớp phụ, nhóm cố vấn hoặc nhóm quản lý chuyên biệt không? |
| Khóa → chương trình áp dụng | Có một phiên bản mặc định theo quy tắc giả lập | Có nhiều phiên bản theo chuyên ngành, hình thức hoặc quyết định điều chỉnh không? |

Hai dòng cuối không được gộp thành quy tắc “mỗi lớp có một chương trình và mọi thành viên luôn dùng chương trình đó”. Chương trình áp dụng phải được truy được về quan hệ theo học và căn cứ học vụ.

Nếu cơ sở cho phép lớp ghép, phạm vi thành viên nên được khai báo rõ. Không dùng tiền tố tên lớp để kết luận rằng lớp chỉ được chứa sinh viên của một khóa.

### 3.2. Dữ liệu tối thiểu cần xác định

**Khóa chương trình**

- Định danh khóa, cơ sở đào tạo và đơn vị quản lý.
- Chương trình/ngành, hình thức đào tạo và đợt đầu vào.
- Niên khóa dự kiến, nếu có.
- Quy tắc xác định chương trình áp dụng và văn bản/phê duyệt làm căn cứ.

**Lớp sinh hoạt**

- Định danh ổn định, mã hiển thị và tên lớp.
- Phạm vi khóa/chương trình được nhận thành viên.
- Trạng thái hoạt động, thời gian hoạt động và đơn vị quản lý.
- Lịch sử cố vấn hoặc cán bộ phụ trách, nếu thuộc phạm vi bài toán.

**Quan hệ thành viên lớp**

- Quan hệ theo học được phân lớp.
- Lớp sinh hoạt đích.
- Ngày bắt đầu và kết thúc hiệu lực.
- Lý do, quyết định phê duyệt hoặc nguồn hình thành.
- Người ghi nhận, thời điểm ghi nhận và lịch sử điều chỉnh.

**Quan hệ chương trình áp dụng**

- Quan hệ theo học và phiên bản chương trình.
- Thời điểm bắt đầu áp dụng.
- Căn cứ áp dụng mặc định theo khóa hoặc quyết định ngoại lệ.
- Quy tắc chuyển tiếp, học phần tương đương và tín chỉ được công nhận, nếu có.

Định danh ổn định khác mã hiển thị. Đổi tên lớp từ CNTT25-A sang CNTT25-01 không nhất thiết là tạo lớp mới; chuyển thành viên sang một nhóm quản lý khác cũng không được coi là chỉ đổi tên lớp. Phải phân biệt theo quyết định nghiệp vụ thực tế.

### 3.3. Ràng buộc quan trọng

Trong chính sách giả lập **EDU-A/HSNH-2025.1**, áp dụng từ 01/09/2025 cho hồ sơ chương trình đại học chính quy:

1. Mỗi lần theo học đang hoạt động có một lớp sinh hoạt chính sau khi hoàn tất phân lớp.
2. Hai khoảng thành viên lớp chính của cùng một lần theo học không được chồng lấn.
3. Trạng thái “chờ phân lớp” được chấp nhận trong giai đoạn tiếp nhận, nhưng phải hiển thị riêng và có đơn vị xử lý.
4. Lớp nhận phải đang hoạt động và cho phép tiếp nhận chương trình/khóa liên quan.
5. Mọi chuyển lớp cần căn cứ phê duyệt theo thẩm quyền nội bộ.
6. Chuyển lớp không tự đổi khóa, chương trình áp dụng, kết quả học tập hoặc nghĩa vụ tài chính.
7. Điều chỉnh khóa hoặc chương trình là nghiệp vụ riêng, có căn cứ và đánh giá ảnh hưởng riêng.
8. Lịch sử thành viên không bị mất khi người học chuyển lớp, nghỉ học hoặc lớp ngừng hoạt động.

Đây là **bộ quy tắc mô phỏng đã chọn**, không phải các yêu cầu mặc định của hệ thống giáo dục. Ở một cơ sở khác, một người có thể không thuộc lớp sinh hoạt hoặc thuộc nhiều nhóm quản lý. Khi đó phải sửa mô hình và ràng buộc cho đúng.

## 4. Quản lý theo thời gian, không chỉ lưu “lớp hiện tại”

### 4.1. Hai thời điểm khác nhau

Một quyết định có thể được ghi vào hệ thống sau ngày bắt đầu có hiệu lực:

- **Thời điểm hiệu lực**: từ khi nào sinh viên thực sự được xem là thành viên lớp?
- **Thời điểm ghi nhận**: khi nào hệ thống tiếp nhận và lưu quyết định đó?

Ví dụ, quyết định chuyển An từ lớp A sang lớp B có hiệu lực ngày 01/03/2026, nhưng được nhập ngày 05/03/2026. Hai loại báo cáo có thể trả lời khác nhau:

- “An thuộc lớp nào vào ngày 03/03 theo hồ sơ đã được cập nhật đầy đủ?” → lớp B.
- “Tại thời điểm chốt dữ liệu ngày 03/03, hệ thống đã ghi nhận An ở lớp nào?” → có thể vẫn là lớp A.

Nếu báo cáo cần tái hiện điều đã biết tại thời điểm chốt, chỉ giữ ngày hiệu lực là chưa đủ. Phải lưu phiên bản dữ liệu hoặc dấu vết điều chỉnh phù hợp với yêu cầu đó.

### 4.2. Quy ước khoảng hiệu lực

Bài này dùng khoảng **[từ ngày, đến trước ngày)**:

- Ngày bắt đầu được tính.
- Ngày kết thúc không được tính.
- Chưa có ngày kết thúc nghĩa là quan hệ còn mở; không đồng nghĩa mọi trạng thái học tập đều đang hoạt động.

| Quan hệ theo học | Lớp | Từ ngày | Đến trước ngày | Căn cứ |
|---|---|---|---|---|
| ENR-0142-01 | CNTT25-A | 01/09/2025 | 01/03/2026 | Phân lớp đầu khóa |
| ENR-0142-01 | CNTT25-B | 01/03/2026 | Chưa xác định | Quyết định chuyển lớp CL-0326-07 |

Ngày 28/02/2026, An thuộc lớp A. Ngày 01/03/2026, An thuộc lớp B. Không có một ngày vừa thuộc cả hai lớp chính.

Cơ sở có thể dùng cách biểu diễn ngày kết thúc bao gồm ngày cuối. Điều quan trọng là thống nhất một quy ước và không trộn hai cách khi nhập liệu, chuyển lớp hoặc lập báo cáo.

### 4.3. Trạng thái học tập không đồng nhất với quan hệ lớp

Một người có thể còn quan hệ lớp trong lịch sử nhưng đang bảo lưu hoặc đã thôi học. Vì vậy:

```text
Danh sách lớp tại ngày D
    ≠ Danh sách sinh viên đang học tại ngày D
    ≠ Danh sách được phép đăng ký học kỳ T
```

Ba danh sách có thể trùng nhau trong một số trường hợp, nhưng tiêu chí khác nhau:

- Danh sách lớp: dựa trên quan hệ thành viên và ngày hiệu lực.
- Danh sách đang học: thêm điều kiện trạng thái của lần theo học.
- Danh sách được đăng ký: thêm kỳ học, chương trình, điều kiện học vụ, thời hạn và các ràng buộc được chính sách cho phép áp dụng.

Cơ sở phải xác định bảo lưu có đóng quan hệ lớp hay giữ nguyên để tiện quản lý. Không suy ra hành vi này chỉ từ nhãn “bảo lưu”.

## 5. Các luồng thay đổi thường gặp

### 5.1. Nhập học và phân lớp đầu khóa

1. Xác nhận quan hệ theo học phát sinh từ hồ sơ nhập học hợp lệ.
2. Xác định cơ sở, chương trình, hình thức đào tạo và khóa đầu vào.
3. Xác định phiên bản chương trình áp dụng theo khóa và các ngoại lệ đã được duyệt.
4. Phân vào lớp sinh hoạt phù hợp hoặc ghi nhận đang chờ phân lớp.
5. Ghi hiệu lực, nguồn phân lớp và người chịu trách nhiệm xử lý.
6. Kiểm tra danh sách sau phân lớp, gồm cả người chưa được phân và người bị gán trùng.

Chưa phân lớp không có nghĩa là chưa có hồ sơ sinh viên. Ngược lại, có tên trong một danh sách dự kiến chưa chứng minh đã nhập học chính thức.

### 5.2. Chuyển lớp sinh hoạt trong cùng khóa

Yêu cầu chuyển lớp phải chỉ rõ:

- Chuyển quan hệ theo học nào.
- Từ lớp nào sang lớp nào.
- Có hiệu lực khi nào và căn cứ nào phê duyệt.
- Có thay cố vấn, đơn vị quản lý hoặc quyền truy cập không.
- Cần điều chỉnh báo cáo, thông báo hoặc dữ liệu liên quan nào.

Khi được duyệt, đóng khoảng lớp cũ và mở khoảng lớp mới theo cùng mốc hiệu lực. Không xóa lịch sử lớp cũ.

**Không tự động** hủy lớp học phần, đổi lịch thi, chuyển công nợ, sửa điểm hoặc chọn phiên bản chương trình mới. Nếu quyết định chuyển lớp đi kèm những thay đổi đó, phải mô tả và phê duyệt từng ảnh hưởng riêng.

### 5.3. Bảo lưu rồi quay lại học

Câu “An học cùng khóa sau khi quay lại” có thể mang ít nhất hai nghĩa:

- An học chung một số lớp học phần với khóa sau.
- An được đổi lớp sinh hoạt để thuận tiện quản lý cùng khóa sau.

Không nghĩa nào tự chứng minh An đã đổi khóa đầu vào hoặc chương trình áp dụng.

Ở EDU-A, ví dụ quyết định quay lại chỉ thay lớp sinh hoạt sang CNTT26-C nhưng ghi rõ giữ khóa CNTT-CQ-2025 và chương trình CNTT-2025-v1. Khi đó tên lớp có “26” không được dùng để tự chuyển An sang chương trình năm 2026.

Nếu quy định yêu cầu chuyển sang chương trình mới, cần căn cứ riêng về chương trình đích, môn cần bổ sung, học phần tương đương và tín chỉ được công nhận. Không xử lý bằng thao tác sửa tên khóa cho khớp tên lớp.

### 5.4. Chuyển ngành hoặc học thêm chương trình

Chuyển ngành có thể được cơ sở quản lý bằng một quan hệ theo học mới hoặc bằng quyết định thay đổi quan hệ hiện có. Phải thống nhất mô hình với cách trường quản lý hồ sơ.

Dù chọn mô hình nào, cần trả lời:

- Chương trình nguồn kết thúc, tạm dừng hay tiếp tục?
- Khóa và chương trình đích nào được áp dụng?
- Kết quả học phần cũ nào được công nhận và theo quyết định nào?
- Lớp sinh hoạt nào quản lý ở mỗi giai đoạn?
- Nghĩa vụ tài chính nào giữ lại, điều chỉnh hoặc phát sinh?
- Các báo cáo lịch sử phải thể hiện quá trình chuyển đổi như thế nào?

Học thêm chương trình không phải đổi lớp của chương trình cũ. Nếu hai quan hệ cùng tồn tại, mỗi quan hệ phải có khóa, chương trình áp dụng và phân lớp phù hợp, tránh ghi đè dữ liệu của nhau.

### 5.5. Tách lớp, ghép lớp và ngừng hoạt động

Tách hoặc ghép lớp sinh hoạt là thay đổi cơ cấu quản lý, không mặc nhiên thay đổi nội dung đào tạo:

- Lưu lớp cũ và thời điểm ngừng tiếp nhận/hoạt động.
- Xác định lớp kế thừa và các thành viên được chuyển.
- Ghi quyết định, ngày hiệu lực và người phụ trách.
- Kiểm tra không mất thành viên, không tạo hai lớp chính đồng thời.
- Giữ khả năng lập danh sách của lớp cũ ở các mốc trước đó.

Ngừng hoạt động một lớp không phải xóa hồ sơ sinh viên hoặc kết thúc lần theo học của mọi thành viên.

## 6. Chương trình áp dụng mới là căn cứ học vụ, không phải tên lớp

### 6.1. Cách truy ra căn cứ

Khi An đăng ký học phần hoặc xét tốt nghiệp, cần đi theo chuỗi:

```text
Quan hệ theo học cần xử lý
    → Khóa/chương trình liên quan
    → Phiên bản chương trình áp dụng và quyết định ngoại lệ có hiệu lực
    → Quy định học vụ đúng cơ sở, phiên bản, phạm vi và thời điểm
    → Kết quả học tập, tín chỉ được công nhận và hồ sơ đăng ký liên quan
    → Kết luận cho nghiệp vụ đang thực hiện
```

Khóa có thể cung cấp phiên bản mặc định. Tuy nhiên, cần lưu hoặc truy được căn cứ cá nhân nếu sinh viên chuyển chương trình, thuộc diện chuyển tiếp hoặc có quyết định riêng.

**Không lấy phiên bản chương trình mới nhất của trường làm mặc định cho tất cả sinh viên.** Phiên bản mới được ban hành không tự động thay thế phiên bản đang áp dụng cho khóa trước.

### 6.2. Ví dụ có hai phiên bản chương trình

Dữ liệu giả lập của EDU-A tại mốc An quay lại học, khác mốc chuyển A → B trong sản phẩm mẫu ở mục 7:

| Thành phần | Dữ kiện |
|---|---|
| Khóa CNTT-CQ-2025 | Mặc định áp dụng CNTT-2025-v1 |
| Khóa CNTT-CQ-2026 | Mặc định áp dụng CNTT-2026-v1 |
| ENR-0142-01 của An | Khóa CNTT-CQ-2025; chương trình áp dụng CNTT-2025-v1 |
| Lớp sinh hoạt hiện tại của An | CNTT26-C, lớp ghép được phép nhận người học khóa 2025 quay lại |
| Tiên quyết cho Cấu trúc dữ liệu ở CNTT-2025-v1 | Đạt Lập trình cơ bản |
| Tiên quyết cho Cấu trúc dữ liệu ở CNTT-2026-v1 | Đạt Lập trình cơ bản và Toán rời rạc |

Đây là điều kiện giả lập để minh họa, không phải quy định học phần thực tế.

Khi kiểm tra An đăng ký Cấu trúc dữ liệu:

1. Xác định đúng ENR-0142-01.
2. Xác nhận CNTT-2025-v1 vẫn áp dụng, không có quyết định chuyển tiếp khác.
3. Kiểm tra kết quả Lập trình cơ bản theo quy tắc kết quả hợp lệ của phiên bản học vụ liên quan.
4. Kiểm tra thêm lịch, chỗ học và các điều kiện đăng ký khác.

Không yêu cầu thêm Toán rời rạc chỉ vì lớp sinh hoạt mang mã “26”. Nếu kết quả Lập trình cơ bản đến từ trường khác, phải xem quyết định công nhận cho chương trình này, không chỉ nhìn vào chứng chỉ được tải lên hồ sơ.

### 6.3. Tác động đến những tình huống dễ nhầm

| Tình huống | Dữ liệu phải kiểm tra | Điều không được suy ra từ lớp sinh hoạt |
|---|---|---|
| Điều kiện tiên quyết | Chương trình áp dụng, quy định kết quả hợp lệ, kết quả đã chốt hoặc tín chỉ được công nhận | Cùng lớp thì cùng đủ điều kiện |
| Trùng lịch | Các lần đăng ký còn hiệu lực, lịch của lớp học phần và các thành phần bắt buộc liên quan | Khác lớp sinh hoạt thì không thể trùng lịch |
| Tranh suất cuối | Chỉ tiêu và quyền chiếm chỗ của lớp học phần, thứ tự ưu tiên đã được duyệt, kết quả xác nhận | Chuyển sang lớp sinh hoạt có tên giống lớp học phần sẽ có chỗ |
| Danh sách chờ | Hàng chờ của lớp học phần, trạng thái đủ điều kiện, quy tắc mời/xác nhận và hạn phản hồi | Có tên trong lớp sinh hoạt là đã đăng ký thành công |
| Học lại | Lần đăng ký cũ và mới, chương trình áp dụng, quy tắc tính kết quả sau học lại | Chuyển sang lớp sinh hoạt khóa sau là đã tạo hồ sơ học lại |
| Phúc khảo | Học phần, lần học/lần thi và kết quả bị khiếu nại, quyết định phúc khảo, quy tắc hiệu lực điểm | Chuyển lớp sẽ chuyển điểm sang hồ sơ khác hoặc thay đối tượng phúc khảo |
| Công nhận tín chỉ | Quyết định công nhận, nguồn kết quả, học phần đích, số tín chỉ và phạm vi chương trình | Đổi khóa hoặc đổi lớp thì mọi tín chỉ cũ tự được tính |
| Học phí | Đối tượng thu, kỳ thu, số tín chỉ đăng ký, biểu phí và chính sách áp dụng | Mọi thành viên lớp sinh hoạt đều đóng cùng số tiền |
| Xét tốt nghiệp | Chương trình áp dụng, kết quả được tính, yêu cầu hoàn thành và các điều kiện theo chính sách | Cùng niên khóa dự kiến thì tốt nghiệp cùng lúc |

Đối với suất cuối và danh sách chờ, cần có kết quả phân bổ chỗ nhất quán cho từng lớp học phần. Thay đổi hồ sơ lớp sinh hoạt chỉ ảnh hưởng nếu có **quy tắc ưu tiên rõ ràng, đã được phê duyệt** dùng thuộc tính đó; không được phát sinh ưu tiên ngầm.

Phúc khảo có thể làm thay đổi kết quả dùng cho tiên quyết hoặc xét tốt nghiệp. Việc đánh giá lại điều kiện phải theo thời điểm hiệu lực và quy tắc của cơ sở, không tự suy ra rằng mọi đăng ký trước đây đều phải được hủy hay được hợp thức hóa hồi tố.

## 7. Sản phẩm mẫu: An chuyển lớp nhưng không đổi chương trình

### 7.1. Dữ kiện

Tất cả dữ kiện trong mục này là giả lập tại EDU-A:

- An có hồ sơ SV-0142 và quan hệ theo học ENR-0142-01.
- ENR-0142-01 thuộc khóa CNTT-CQ-2025, áp dụng CNTT-2025-v1.
- An thuộc lớp CNTT25-A từ 01/09/2025 đến trước 01/03/2026.
- Quyết định CL-0326-07 chuyển An sang CNTT25-B từ 01/03/2026; được ghi nhận ngày 05/03/2026.
- Quyết định chỉ thay lớp sinh hoạt, không đổi chương trình hay trạng thái học tập.
- Trong kỳ 2025-2026-2, An đã đăng ký lớp học phần CSDL-252-02.
- Lớp sinh hoạt CNTT25-B có nhiều sinh viên học lớp học phần CSDL-252-03.
- Quy tắc học vụ giả lập EDU-A/HV-2025.1 và quy tắc hồ sơ EDU-A/HSNH-2025.1 vẫn áp dụng cho quan hệ theo học của An.

### 7.2. Kết quả cần có

| Câu hỏi | Kết luận từ dữ kiện |
|---|---|
| Sau cập nhật, An thuộc lớp sinh hoạt nào tại ngày 02/03/2026? | CNTT25-B, theo hiệu lực quyết định |
| An thuộc lớp nào tại ngày 28/02/2026? | CNTT25-A |
| Chương trình áp dụng có đổi không? | Không, vẫn CNTT-2025-v1 |
| An có tự chuyển sang CSDL-252-03 không? | Không, đăng ký CSDL-252-02 vẫn được giữ |
| An có tự bị tính lại học phí vì đổi lớp sinh hoạt không? | Không có căn cứ từ quyết định này; nghĩa vụ tài chính vẫn theo hồ sơ thu và chính sách tương ứng |
| Có thể suy ra điều An đã thấy trên hệ thống ngày 03/03 không? | Không chỉ từ ngày hiệu lực; phải xem dữ liệu được ghi nhận tại thời điểm đó |
| Báo cáo cố vấn hiện tại nên phân An cho ai? | Người phụ trách lớp B có hiệu lực tại ngày lập danh sách, trong phạm vi quyền được cấp |

Nếu An muốn chuyển lớp học phần để học cùng bạn lớp B, đó là yêu cầu đăng ký riêng. Phải kiểm tra chỗ, lịch, điều kiện, hạn thay đổi và kết quả xác nhận; không dùng quyết định chuyển lớp sinh hoạt làm xác nhận đã chuyển lớp học phần.

### 7.3. Bộ quy tắc và đầu ra nghiệm thu hoàn chỉnh

Giả định bổ sung cho chính kịch bản này: hai lớp A và B đều đang hoạt động, cùng thuộc phạm vi tiếp nhận CNTT-CQ-2025; cán bộ có quyền ghi nhận quyết định đã duyệt. Trước khi ghi nhận ngày 05/03/2026, hệ thống chỉ có quan hệ A còn mở. Luồng xử lý từ đầu đến cuối là tiếp nhận CL-0326-07, đối chiếu ENR-0142-01 và phạm vi quyết định, kiểm tra lớp nhận cùng lịch sử hiện có, sau đó xác nhận một thay đổi trọn vẹn và đối soát đầu ra.

| Mã | Điều kiện kiểm tra | Kết quả bắt buộc |
|---|---|---|
| R01 | Quyết định chỉ rõ ENR-0142-01 và mốc 01/03/2026; người ghi nhận đủ quyền | Cho tiếp tục kiểm tra, chưa coi việc tiếp nhận là đã chuyển lớp |
| R02 | B hoạt động và nhận khóa/chương trình của An tại ngày hiệu lực | Cho tiếp tục; không sửa khóa để làm cho hồ sơ phù hợp B |
| R03 | Lịch sử hiện tại chưa bị quyết định khác thay đổi | Đóng A tại mốc 01/03/2026 và mở B cùng mốc trong một kết quả xác nhận |
| R04 | Quyết định không có nội dung đổi chương trình hoặc lớp học phần | Giữ CNTT-CQ-2025, CNTT-2025-v1 và lần đăng ký CSDL-252-02 |
| R05 | Ngày ghi nhận 05/03 muộn hơn ngày hiệu lực 01/03 | Lưu cả hai ngày, người ghi nhận, quyết định và dấu vết phiên bản trước để phục vụ báo cáo |
| R06 | Xác nhận xong | Đối soát đúng một lớp chính tại từng mốc, giữ nguyên các hồ sơ ngoài phạm vi thay đổi |

**Bản ghi nghiệp vụ sau xác nhận:**

| Quan hệ theo học | Khóa | Chương trình | Lớp sinh hoạt | Khoảng hiệu lực | Căn cứ |
|---|---|---|---|---|---|
| ENR-0142-01 | CNTT-CQ-2025 | CNTT-2025-v1 | CNTT25-A | [01/09/2025, 01/03/2026) | Phân lớp đầu khóa; kết thúc theo CL-0326-07 |
| ENR-0142-01 | CNTT-CQ-2025 | CNTT-2025-v1 | CNTT25-B | [01/03/2026, chưa xác định) | CL-0326-07; ghi nhận 05/03/2026 |

Bảng trên là góc nhìn tổng hợp, không yêu cầu sao chép khóa/chương trình vào từng bản ghi thành viên. Nhật ký thay đổi và phiên bản trước cần cho phép tái hiện hệ thống đã biết gì trước ngày 05/03; không thay lịch sử đó bằng bảng hiệu lực hiện tại.

**Ba điểm phân tích thiết kế:**

1. Chọn ENR-0142-01 làm phạm vi chuyển để chương trình thứ hai, nếu có, không bị chuyển theo chỉ vì cùng mã sinh viên.
2. Dùng mốc giáp ranh và xác nhận trọn vẹn để không tạo khoảng trống hoặc hai lớp chính; ngày 28/02 trả A, ngày 01/03 trả B.
3. Tách hiệu lực khỏi ghi nhận để trả lời được cả danh sách đúng theo quyết định và danh sách đã được biết lúc chốt; tách đăng ký/điểm/tài chính để không phát sinh tác động ngoài thẩm quyền.

**Ngoại lệ và tiêu chí Given–When–Then:**

- **Đường thành công:** Cho hồ sơ và quyền thỏa R01–R03, khi xác nhận CL-0326-07, thì tạo đúng hai khoảng trong bảng, giữ đăng ký CSDL-252-02 và xuất kết quả đối soát; không chuyển An sang CSDL-252-03.
- **Lớp đích không hợp lệ:** Cho B đã ngừng hoạt động trước 01/03/2026, khi ghi nhận quyết định, thì chặn xác nhận và yêu cầu xử lý quyết định/lớp đích theo thẩm quyền. A không bị đóng riêng lẻ, khóa và chương trình không bị sửa để lách kiểm tra.
- **Xung đột đồng thời:** Cho cán bộ khác vừa xác nhận chuyển An sang C dựa trên cùng hồ sơ cũ, khi cán bộ hiện tại xác nhận sang B, thì báo hồ sơ đã thay đổi và yêu cầu đối chiếu lại căn cứ. Không nhận cả hai hoặc âm thầm ghi đè C; người có thẩm quyền phải xử lý quyết định xung đột trước khi thử lại.

## 8. Các câu hỏi cần chốt với cơ sở đào tạo

Thay vì hỏi chung “sinh viên thuộc lớp nào?”, nên làm rõ:

1. “Khóa” trong từng biểu mẫu đang chỉ khóa tuyển sinh, khóa chương trình hay niên khóa dự kiến?
2. Định danh khóa có cần phân biệt cơ sở, ngành, hình thức, đợt nhập học và chuyên ngành không?
3. Một người được có bao nhiêu quan hệ theo học đồng thời? Mã sinh viên được cấp theo quy tắc nào?
4. Quan hệ lớp sinh hoạt thuộc hồ sơ cá nhân, hồ sơ sinh viên hay từng quan hệ theo học?
5. Mỗi quan hệ theo học có tối đa một lớp chính hay có nhiều nhóm quản lý? Có được chưa phân lớp không?
6. Có lớp ghép khóa/ngành không? Điều kiện tiếp nhận thành viên được thể hiện ở đâu?
7. Ai được đề nghị, duyệt, ghi nhận hoặc sửa quyết định phân lớp? Ngày hiệu lực được xác định thế nào?
8. Bảo lưu, quay lại học, học chậm tiến độ và chuyển ngành có làm đổi khóa hoặc chương trình không?
9. Phiên bản chương trình được xác định theo khóa thế nào? Ngoại lệ cá nhân được lưu và phê duyệt ra sao?
10. Khi điều chỉnh hồi tố, cần sửa báo cáo đã chốt hay phát hành bản điều chỉnh? Có phải giữ bản trước đó không?
11. Cố vấn cũ còn được xem dữ liệu nào sau chuyển lớp? Cố vấn mới được truy cập từ khi nào?
12. Sĩ số của lớp sinh hoạt là giới hạn quản lý hay ràng buộc bắt buộc? Có khác sức chứa lớp học phần không?
13. Các báo cáo “sĩ số”, “đang học”, “theo khóa”, “đủ điều kiện tốt nghiệp” sử dụng ngày và tiêu chí nào?
14. Với từng quy tắc trên, văn bản/phê duyệt nào áp dụng, phiên bản nào và cho nhóm người học nào?

Câu trả lời cần được gắn với nguồn và phạm vi hiệu lực. Không dùng câu trả lời của một khoa cho toàn trường nếu thẩm quyền và phạm vi chưa được xác nhận.

## 9. Quy tắc kiểm tra và tình huống nghiệm thu

### 9.1. Những bất biến nên kiểm chứng

Theo bộ quy tắc mô phỏng của EDU-A:

- Không gán sinh viên của cơ sở khác vào lớp nếu chưa có quan hệ theo học hợp lệ tại EDU-A.
- Không có hai lớp sinh hoạt chính chồng hiệu lực cho cùng một quan hệ theo học.
- Chuyển lớp phải xử lý quan hệ cũ và mới như một thay đổi hoàn chỉnh; không để trạng thái trung gian thành kết quả chính thức.
- Không cho chuyển vào lớp đã ngừng hoạt động tại ngày bắt đầu hiệu lực.
- Không tự đổi khóa hoặc chương trình khi tên lớp, cố vấn hay đơn vị quản lý thay đổi.
- Kết quả học phần gắn đúng quan hệ theo học/lần đăng ký/lần thi, không bị chuyển nhầm theo danh sách lớp.
- Truy được danh sách thành viên tại mốc lịch sử theo loại báo cáo đã thống nhất.
- Phân biệt người chưa được phân lớp với hồ sơ mất liên kết hoặc sai dữ liệu.
- Mỗi ngoại lệ phải có căn cứ, phạm vi và người phê duyệt, không chỉ là một ghi chú tự do.

Nếu hai cán bộ cùng chuyển một sinh viên, lần xác nhận sau phải kiểm tra trạng thái hiện tại và phiên bản hồ sơ đã dùng khi đề nghị. Không được để một quyết định vô tình ghi đè quyết định kia hoặc tạo hai lớp chính cùng hiệu lực.

### 9.2. Bảng tình huống kiểm tra

| Tình huống | Kết quả mong đợi theo chính sách giả lập |
|---|---|
| Sinh viên nhập học hợp lệ nhưng chưa phân lớp | Hiển thị “chờ phân lớp”, vẫn giữ quan hệ theo học và chương trình đã xác định |
| Chuyển A → B đúng ngày giáp ranh | Ngày trước mốc thuộc A, từ mốc thuộc B; không có khoảng chồng |
| Mở thêm quan hệ lớp chính C khi B vẫn còn hiệu lực | Không chấp nhận kết quả chồng lấn; yêu cầu xử lý quan hệ hiện có hoặc sửa mốc |
| Đổi tên lớp A nhưng giữ nguyên đơn vị nhóm quản lý | Không tạo lại toàn bộ quan hệ thành viên chỉ vì đổi tên |
| Ghi nhận muộn quyết định chuyển lớp | Giữ cả hiệu lực và thời điểm ghi nhận, kiểm tra báo cáo bị ảnh hưởng |
| Chuyển vào lớp không nhận khóa/chương trình của sinh viên | Từ chối hoặc chuyển sang luồng ngoại lệ được cơ sở quy định, không tự đổi khóa |
| Sinh viên học chương trình thứ hai | Không ghi đè khóa, chương trình hoặc lớp của chương trình thứ nhất |
| Bảo lưu rồi học cùng khóa sau | Chỉ đổi các quan hệ được quyết định cho phép; không tự đổi chương trình |
| Chuyển lớp sinh hoạt trong kỳ | Lần đăng ký lớp học phần, lần thi và điểm vẫn gắn đúng đối tượng cũ |
| Hai sinh viên cùng giành một chỗ lớp học phần | Xử lý ở nghiệp vụ phân bổ chỗ; lớp sinh hoạt không tạo thêm sức chứa |
| Sinh viên được công nhận học phần từ nơi khác | Chỉ tính vào chương trình đích khi quyết định công nhận hợp lệ cho chương trình đó |
| Phúc khảo đổi điểm sau một đợt xét điều kiện | Lưu kết quả điều chỉnh và xử lý đánh giá lại theo chính sách, không sửa lớp để “sửa” điều kiện |
| Người học đã thôi học xuất hiện trong danh sách lớp lịch sử | Có thể đúng; báo cáo đang học phải lọc thêm trạng thái tại mốc yêu cầu |
| Hai cán bộ chuyển cùng một hồ sơ dựa trên dữ liệu cũ | Phát hiện xung đột, không âm thầm nhận cả hai kết quả |

### 9.3. Đối soát sau thay đổi hàng loạt

Khi tách hoặc ghép nhiều lớp, cần đối soát:

- Số người thuộc phạm vi chuyển trước khi thực hiện.
- Số người chuyển thành công, không đổi và chưa xử lý, kèm lý do.
- Người bị mất lớp chính hoặc có nhiều lớp chính sau hiệu lực.
- Thành viên ngoài phạm vi khóa/chương trình được phép.
- Các chương trình áp dụng trước và sau, để phát hiện thay đổi không được yêu cầu.
- Quyền truy cập, danh sách cố vấn và báo cáo chịu ảnh hưởng.

Không cộng trực tiếp sĩ số các lớp tại nhiều mốc để suy ra số người học duy nhất. Một người có thể xuất hiện ở lớp A tháng trước và lớp B tháng này, hoặc có hai quan hệ theo học. Báo cáo phải nêu rõ đang đếm cá nhân, hồ sơ sinh viên hay quan hệ theo học.

## Bài thực hành

Các bài độc lập tại cơ sở giả lập EDU-A, dùng EDU-A/HSNH-2025.1 cho hồ sơ đại học chính quy; quy tắc bổ sung của từng bài chỉ áp dụng trong bài đó.

### Bài 1. Tách cá nhân khỏi quan hệ theo học

Lan có một hồ sơ SV-L01 tại EDU-A. ENR-L-CNTT thuộc CNTT-CQ-2025, áp dụng CNTT-2025-v1 và lớp CNTT25-A. ENR-L-ANH thuộc ANH-CQ-2026, áp dụng ANH-2026-v1 và đang chờ phân lớp. Cả hai quan hệ đang hoạt động tại ngày 10/09/2026; EDU-A cho phép học song song và chấp nhận chờ phân lớp khi tiếp nhận chương trình mới.

**Đầu ra:** Lập hai dòng gồm quan hệ theo học, khóa, chương trình và lớp/trạng thái phân lớp. Nêu số cá nhân, số hồ sơ sinh viên và số quan hệ theo học, rồi chỉ ra dữ liệu nào không được ghi đè khi phân lớp cho ENR-L-ANH.

### Bài 2. Phân biệt ngày hiệu lực và ngày hệ thống biết

Hà có ENR-H01, thuộc lớp KTA từ 01/09/2025. Quyết định QD-H02 chuyển sang KTB từ 15/02/2026, được ghi nhận ngày 20/02/2026. Trước ngày 20/02, hệ thống chỉ biết quan hệ KTA còn mở; không có thay đổi nào khác. Hai lớp hợp lệ, quyết định đã duyệt và hệ thống lưu được lịch sử phiên bản.

**Đầu ra:** Viết hai khoảng thành viên sau cập nhật theo quy ước [từ, đến trước). Trả lớp của Hà tại ngày 14/02, ngày 15/02 theo hồ sơ đầy đủ và lớp mà hệ thống đã ghi nhận khi chốt ngày 18/02; giải thích vì sao hai loại báo cáo không mâu thuẫn.

### Bài 3. Hai yêu cầu chuyển lớp từ cùng hồ sơ cũ

ENR-M01 của Minh đang thuộc A từ 01/09/2025, khóa CNTT-CQ-2025 và chương trình CNTT-2025-v1. B và C đều được phép nhận Minh. Hai yêu cầu đã có căn cứ phê duyệt đều hiệu lực từ 01/10/2026: YC-B muốn chuyển A → B và YC-C muốn chuyển A → C. Cả hai dùng cùng phiên bản hồ sơ A đang mở. YC-B đã được xác nhận trước; sau đó YC-C mới được xác nhận. Quy tắc xử lý của bài: yêu cầu dựa trên hồ sơ cũ phải bị chặn để đối chiếu lại, không tự chọn quyết định thắng theo ngày văn bản.

**Đầu ra:** Viết lịch sử thành viên sau YC-B và kết quả trả cho YC-C. Soạn hai tiêu chí nghiệm thu gồm dữ liệu được phép đổi và dữ liệu phải giữ khi phát hiện xung đột; xác định bước xử lý tiếp theo mà không tự phê duyệt lại quyết định.

### Bài 4. Quay lại học, tiên quyết và suất cuối

Tại cơ sở giả lập EDU-A, sử dụng các quy tắc sau:

- Mỗi quan hệ theo học có tối đa một lớp sinh hoạt chính tại một thời điểm.
- Chuyển lớp sinh hoạt không tự đổi khóa hoặc chương trình.
- Lớp ghép CNTT26-C được phép nhận sinh viên CNTT-CQ-2025 quay lại học.
- Khóa CNTT-CQ-2025 áp dụng CNTT-2025-v1, trong đó Cấu trúc dữ liệu chỉ yêu cầu đạt Lập trình cơ bản.
- CNTT-2026-v1 yêu cầu đạt cả Lập trình cơ bản và Toán rời rạc cho Cấu trúc dữ liệu.
- Quy định kết quả giả lập cho phép dùng điểm Lập trình cơ bản đã chốt đạt để kiểm tra tiên quyết.

Bình có quan hệ theo học ENR-B01 thuộc CNTT-CQ-2025 và CNTT-2025-v1. Bình thuộc CNTT25-A đến trước 01/09/2026. Quyết định quay lại học chuyển Bình sang CNTT26-C từ 01/09/2026, không có nội dung đổi chương trình. Bình đã đạt Lập trình cơ bản, chưa học Toán rời rạc.

Trong kỳ 2026-2027-1, Bình đang có một lần đăng ký còn hiệu lực với lịch bắt buộc sáng thứ Hai. Lớp học phần Cấu trúc dữ liệu muốn đăng ký cũng học trùng khoảng giờ sáng thứ Hai, còn một chỗ. Chi và Bình cùng yêu cầu chỗ cuối đó. Chi không trùng lịch và đáp ứng tiên quyết của chương trình áp dụng cho Chi. Quy tắc đăng ký giả lập của kỳ này không cho đăng ký khi còn trùng lịch bắt buộc và chỉ xác nhận người đáp ứng đủ điều kiện; không có ưu tiên theo lớp sinh hoạt.

Hãy trả lời:

1. Từ 01/09/2026, Bình thuộc khóa, chương trình và lớp sinh hoạt nào?
2. Bình có đạt điều kiện tiên quyết của Cấu trúc dữ liệu không?
3. Bình có đủ điều kiện được xác nhận vào chỗ cuối không?
4. Có thể chỉ nhìn tên lớp CNTT26-C để buộc Bình học Toán rời rạc không?
5. Nếu Bình tham gia danh sách chờ, cần giữ những phân biệt dữ liệu nào?
6. Danh sách sinh viên của CNTT25-A tại ngày 31/08/2026 có được mất tên Bình sau khi chuyển lớp không?

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1

| Quan hệ theo học | Khóa | Chương trình | Phân lớp |
|---|---|---|---|
| ENR-L-CNTT | CNTT-CQ-2025 | CNTT-2025-v1 | CNTT25-A |
| ENR-L-ANH | ANH-CQ-2026 | ANH-2026-v1 | Chờ phân lớp |

Có 1 cá nhân, 1 hồ sơ sinh viên và 2 quan hệ theo học, vì học hai chương trình không tạo thêm con người. Phân lớp ENR-L-ANH chỉ mở quan hệ lớp của diện theo học đó, không sửa lớp CNTT25-A, khóa hoặc chương trình của ENR-L-CNTT; trạng thái chờ phân lớp không làm mất quan hệ học chương trình Anh.

### Bài 2

KTA có khoảng [01/09/2025, 15/02/2026); KTB có khoảng [15/02/2026, chưa xác định). Theo hiệu lực đầy đủ, ngày 14/02 thuộc KTA, ngày 15/02 thuộc KTB. Tại lúc chốt ngày 18/02, hệ thống đã ghi nhận KTA vì chưa nhận QD-H02. Hai câu trả lời dùng hai tiêu chí thời gian khác nhau; cần ghi nhãn loại báo cáo và giữ phiên bản trước thay vì sửa ngầm bản chốt.

### Bài 3

Sau YC-B, quan hệ A có khoảng [01/09/2025, 01/10/2026) và B có khoảng [01/10/2026, chưa xác định); khóa và chương trình giữ nguyên. YC-C bị chặn do hồ sơ nguồn đã thay đổi, không mở quan hệ C.

- Cho phiên bản nguồn còn hiện hành và YC-B hợp lệ, khi xác nhận YC-B, thì đóng A và mở B cùng mốc; không đổi khóa, chương trình, lần đăng ký hay lần thi vì quyết định chỉ chuyển lớp sinh hoạt.
- Cho YC-B đã xác nhận, khi YC-C dùng phiên bản cũ, thì trả kết quả xung đột, giữ nguyên kết quả A/B và không ghi thay đổi một phần. Cán bộ phải xem lại hồ sơ mới và chuyển người có thẩm quyền đối chiếu hai căn cứ; không tự chuyển tiếp B → C hay xóa YC-B để thử lại.

Hai tiêu chí bảo vệ một lớp chính tại một mốc và tránh coi thứ tự bấm nút là căn cứ phê duyệt nghiệp vụ mới.

### Bài 4

1. Bình vẫn thuộc CNTT-CQ-2025, áp dụng CNTT-2025-v1, nhưng lớp sinh hoạt là CNTT26-C. Ba giá trị không bắt buộc có cùng tiền tố năm.
2. Bình đạt tiên quyết đã nêu vì kết quả Lập trình cơ bản đã chốt đạt. Không áp thêm điều kiện của phiên bản 2026 khi chưa có căn cứ chuyển chương trình.
3. Chưa đủ điều kiện đăng ký vì đang trùng lịch bắt buộc. Đạt tiên quyết không đồng nghĩa đủ mọi điều kiện. Chi đáp ứng các điều kiện đã nêu; việc xác nhận chỗ phải giữ kết quả phân bổ nhất quán, không xác nhận cả hai.
4. Không. Phải dựa trên chương trình áp dụng và quyết định có hiệu lực.
5. Phải phân biệt thành viên lớp sinh hoạt, yêu cầu vào hàng chờ, trạng thái còn trùng lịch và lần đăng ký đã xác nhận. Việc có cho người chưa đủ điều kiện vào hàng chờ hay không chưa được đề bài quy định; cần bổ sung quy tắc đó trước khi quyết định nhận yêu cầu. Khi có chỗ, phải kiểm tra lại điều kiện theo chính sách.
6. Không được mất nếu đó là báo cáo thành viên theo ngày hiệu lực. Bình thuộc A tại ngày 31/08/2026; chuyển lớp chỉ kết thúc quan hệ từ mốc kế tiếp.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một mã sinh viên chưa đủ để xác định chương trình áp dụng khi người học có hai diện theo học?
2. Lớp sinh hoạt khác lớp học phần ở mục đích và cách phát sinh quan hệ với sinh viên như thế nào?
3. Khi đổi tên lớp nhưng không đổi nhóm quản lý thực tế, có cần tạo lại toàn bộ quan hệ thành viên không? Vì sao?
4. Tại sao ngừng hoạt động lớp không đồng nghĩa kết thúc lần theo học của mọi thành viên?
5. Học lại, thi lại và công nhận tín chỉ có thể làm phát sinh những hồ sơ khác nhau nào, và vì sao không xử lý chúng bằng chuyển lớp sinh hoạt?
6. Nếu phúc khảo làm đổi điểm dùng cho tiên quyết sau một lần đăng ký đã xác nhận, có được tự hủy lần đăng ký chỉ từ sự thay đổi điểm không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Mã sinh viên định vị hồ sơ tại cơ sở nhưng hai quan hệ theo học có thể khác khóa, phiên bản chương trình và ngoại lệ. Phải chọn đúng quan hệ theo học rồi truy căn cứ áp dụng để không dùng yêu cầu của chương trình này xét cho chương trình kia.
2. Lớp sinh hoạt phục vụ quản lý, cố vấn qua quan hệ thành viên có hiệu lực; lớp học phần là lần tổ chức giảng dạy trong kỳ, sinh viên tham gia qua hồ sơ đăng ký. Vì vậy cùng lớp sinh hoạt không buộc cùng lịch hoặc cùng số tín chỉ đăng ký.
3. Không nhất thiết; nếu chỉ đổi mã/tên hiển thị và định danh nhóm vẫn giữ, cập nhật thông tin tên theo yêu cầu lưu lịch sử là đủ. Tạo lại thành viên sẽ làm sai quá trình phân lớp dù không có quyết định chuyển nhóm.
4. Quyết định ngừng lớp thay cơ cấu quản lý, còn trạng thái theo học thuộc hồ sơ học tập riêng. Cần quyết định phân lớp kế thừa hoặc xử lý người chưa phân lớp, không tự đánh dấu mọi người thôi học.
5. Học lại có thể tạo lần đăng ký mới; thi lại có thể tạo lần thi mới theo chính sách; công nhận tín chỉ cần quyết định gắn nguồn kết quả với học phần/chương trình đích. Các hồ sơ có đối tượng và căn cứ khác nhau, còn chuyển lớp chỉ đổi nhóm quản lý.
6. Không tự hủy. Phải giữ kết quả trước/sau phúc khảo, thời điểm hiệu lực và tra quy tắc đánh giá lại của cơ sở cho đúng kỳ, phiên bản và phạm vi. Nếu chính sách chưa xác định cách xử lý hồi tố thì cần người có thẩm quyền chốt, không sửa lớp hoặc điểm lịch sử để hợp thức hóa kết luận.

</details>

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Một ô “khóa/lớp” dùng cho cả chương trình, phân lớp và thời khóa biểu | Gộp ba ý nghĩa làm sai điều kiện học và khó truy vết | Tách khóa, chương trình áp dụng, quan hệ thành viên lớp và đăng ký lớp học phần; mã lớp chỉ là thông tin hiển thị |
| Suy khóa từ “26” trong tên lớp rồi áp CNTT-2026-v1 hoặc bản mới nhất cho mọi thành viên | Đồng nhất nhóm quản lý với căn cứ học vụ, buộc học phần ngoài chương trình được duyệt | Truy ENR → khóa → phiên bản/ngoại lệ có hiệu lực; CNTT26-C vẫn có thể chứa ENR thuộc CNTT-2025-v1 |
| Ghi điểm và danh sách đăng ký duy nhất vào lớp sinh hoạt | Chuyển lớp làm mất hoặc gán nhầm lần học, lần thi và kết quả | Giữ kết quả theo đúng quan hệ theo học/lần đăng ký/lần thi; dùng lớp sinh hoạt để lọc báo cáo quản lý, không làm chủ hồ sơ điểm |
| Xóa thành viên A khi chuyển B để danh sách hiện tại “sạch” | Mất lịch sử và không giải thích được báo cáo chốt trước đó | Đóng A, mở B cùng mốc; giữ ngày ghi nhận và dấu vết phiên bản để truy cả hiệu lực lẫn dữ liệu đã biết |
| Một nút “chuyển khóa/lớp” đồng thời xử lý bảo lưu, đổi chương trình và công nợ | Phạm vi quyết định không rõ, tác động ngoài thẩm quyền | Tách từng loại thay đổi, căn cứ phê duyệt và đối soát; chuyển lớp đơn thuần phải giữ chương trình, đăng ký và nghĩa vụ tài chính |
| Có tên trong lớp được coi là đang học, đã đóng học phí hoặc đủ tốt nghiệp | Dùng tư cách thành viên thay trạng thái và điều kiện nghiệp vụ | Mỗi báo cáo nêu ngày chốt và thêm điều kiện từ trạng thái theo học, hồ sơ thu hoặc kết quả xét chương trình tương ứng |
| Cộng các dòng theo học hoặc sĩ số nhiều mốc thành số cá nhân | Một người học hai chương trình hoặc xuất hiện ở cả A/B bị đếm lặp | Công bố đơn vị đếm; báo cáo cá nhân loại trùng theo cá nhân, báo cáo quan hệ theo học đếm ENR trong cùng phạm vi và mốc |
| Sao chép quy tắc một lớp chính hay điều kiện chuyển lớp từ trường khác | Khác cơ sở, thẩm quyền hoặc phiên bản khiến từ chối/tiếp nhận sai | Gắn mã cơ sở, phiên bản, thời điểm và nhóm áp dụng cho từng quy tắc; đối chiếu quy chế cùng quyết định ngoại lệ trước triển khai |

## Checklist nghiệm thu

- [ ] Mỗi dòng phân lớp xác định được cơ sở và quan hệ theo học, không chỉ mã cá nhân hoặc tên lớp.
- [ ] Khóa, lớp sinh hoạt và chương trình áp dụng được tách biệt; thử trường hợp lớp ghép khóa mà không tự đổi chương trình.
- [ ] Quy tắc học vụ và phân lớp có phiên bản, phạm vi đối tượng, mốc hiệu lực và căn cứ của cơ sở cụ thể.
- [ ] Chuyển lớp A → B tạo hai khoảng giáp ranh đúng quy ước, không mất hoặc chồng lớp chính.
- [ ] Hồ sơ chờ phân lớp được nhận diện riêng, không bị hiểu là chưa có quan hệ theo học.
- [ ] Lớp đích ngừng hoạt động hoặc ngoài phạm vi tiếp nhận bị chặn trước khi đóng lớp nguồn.
- [ ] Hai yêu cầu chuyển lớp từ cùng hồ sơ cũ tạo kết quả xung đột rõ ràng, không âm thầm ghi đè hoặc nhận hai lớp chính.
- [ ] Ghi nhận muộn giữ được ngày hiệu lực, ngày ghi nhận và dữ liệu cần tái hiện báo cáo đã chốt.
- [ ] Chuyển lớp không đổi ngoài phạm vi lần đăng ký, lần thi, điểm, công nhận tín chỉ hoặc công nợ; yêu cầu thay đổi riêng có căn cứ riêng.
- [ ] Báo cáo nêu đơn vị đếm và mốc thời gian; thử người học hai chương trình, bảo lưu và thành viên lớp lịch sử.
- [ ] Quyền cố vấn/cán bộ được đối soát theo phạm vi và ngày hiệu lực; chuyển lớp không mở toàn bộ hồ sơ cho người ngoài quyền.

## Tổng kết

Sinh viên là chủ thể, khóa là căn cứ phân nhóm theo cách tổ chức đào tạo, còn lớp sinh hoạt là quan hệ quản lý có thể thay đổi theo thời gian. Để xử lý đúng, cần đặt chúng trong từng quan hệ theo học, giữ lịch sử hiệu lực và xác định rõ chương trình áp dụng.

Nguyên tắc kiểm chứng quan trọng nhất là: **đổi lớp sinh hoạt không tự đổi căn cứ học vụ**. Điều kiện tiên quyết, trùng lịch, suất học, danh sách chờ, học lại, phúc khảo, công nhận tín chỉ và xét tốt nghiệp phải được kiểm tra bằng đúng hồ sơ và chính sách của cơ sở, không bằng tên lớp hay năm ghi trong mã.

## Tài liệu tham khảo

1. [Bộ GDĐT, Thông tư 10/2016/TT-BGDĐT: Quy chế công tác sinh viên đối với chương trình đào tạo đại học hệ chính quy](https://vanban.chinhphu.vn/?docid=184784&pageid=27160).
   Tra cứu phần tổ chức quản lý sinh viên, lớp sinh viên, lớp học phần và vai trò hỗ trợ quản lý; dùng để đối chiếu thuật ngữ lớp sinh hoạt của từng cơ sở, không mặc định hai tên luôn đồng nghĩa.
2. [Bộ GDĐT, Thông tư 08/2021/TT-BGDĐT: Quy chế đào tạo trình độ đại học](https://vanban.chinhphu.vn/default.aspx?docid=203159&pageid=27160).
   Tra cứu căn cứ tổ chức đào tạo, chương trình, đăng ký học và chuyển đổi/công nhận kết quả; đối chiếu phạm vi khóa tuyển sinh, văn bản đính chính và quy chế cụ thể của cơ sở trước khi gắn quy tắc vào hồ sơ.
3. [1EdTech, EDU-API: Higher Education Student System Interoperability](https://www.imsglobal.org/edu-api).
   Tham khảo việc trao đổi riêng dữ liệu cá nhân, danh mục học tập, quan hệ tham gia và kết quả giữa hệ thống quản lý sinh viên với hệ thống học tập; không coi mô hình trao đổi dữ liệu là quy định phân lớp hành chính của Việt Nam.

Các văn bản được dẫn theo số và phiên bản đã nêu để phục vụ tra cứu, không phải khẳng định toàn bộ quy định còn áp dụng cho mọi khóa ở thời điểm triển khai. Cần kiểm tra tình trạng hiệu lực, văn bản sửa đổi/thay thế và quy định nội bộ tương ứng. EDU-A/HSNH-2025.1 và EDU-A/HV-2025.1 trong bài là chính sách giả lập, không phải văn bản pháp luật.
