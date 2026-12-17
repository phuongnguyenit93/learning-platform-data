# Dữ liệu giả lập của Trường Minh Sơn cho hai khóa 2024 và 2025 theo quy chế HV-2026.1

> **Trọng tâm bài học:** Khóa đúng chương trình, phiên bản chính sách và ảnh dữ liệu độc lập trước khi tính chỗ học, học phí, kết quả thi hoặc tiến độ của từng ca. **Nguyên tắc cốt lõi:** Mỗi kết luận phải truy về dữ kiện được cấp tại đúng thời điểm; một kết quả đúng ở ca A không trở thành đầu vào hay quyền ưu tiên của ca B hoặc ca C.

## Mục tiêu học tập

- Phân biệt học phần, lớp học phần, lần đăng ký, lượt mời và lần thi trong bộ dữ liệu Minh Sơn.
- Lập hồ sơ kiểm tra HP101 theo CT2024 hoặc CT2025 và hiệu lực tại từng lần nộp.
- Tái dựng diễn tiến chỗ cuối, danh sách chờ và lời mời có thời hạn mà không cấp trùng chỗ.
- Tính khoản hoàn, trạng thái đạt và phần tín chỉ còn thiếu theo từng ca độc lập.
- Thiết kế bộ khởi tạo và bằng chứng nghiệm thu đủ để phát hiện dữ liệu chéo ca hoặc kết luận vượt phạm vi.

## 1. Phạm vi và cách dùng bộ dữ liệu

Bài thuộc chương **Thực hành xuyên suốt**, module **BUSINESS_DOMAIN_EDUCATION**. Mục tiêu là chuẩn bị một bộ dữ liệu nhất quán để phân tích nghiệp vụ đào tạo: chương trình áp dụng theo khóa, điều kiện đăng ký, phân bổ suất học, danh sách chờ, thay đổi đăng ký, học phí, kết quả thi và tiến độ hoàn thành chương trình.

Đây là **tình huống giả lập**, không phải quy định chung của các trường và không phải bản mô tả một cơ sở đào tạo có thật. Mọi kết luận bên dưới chỉ có phạm vi **Trường Minh Sơn, phiên bản chính sách HV-2026.1, kỳ 2026-1**, trừ khi một ca nêu phạm vi khác. Không mang ngưỡng điểm, thời hạn giữ chỗ hay mức hoàn phí ở đây áp sang trường khác hoặc phiên bản khác.

Kiến thức BA nền tảng đã có trong module BUSINESS_ANALYSIS. Bài này tập trung vào dữ liệu và ý nghĩa nghiệp vụ giáo dục, không giảng lại phương pháp BA tổng quát.

**Mã tình huống thực hành:** `hoc-phan-csdl`.

Bộ dữ liệu hỗ trợ một lát cắt của vòng đời sinh viên, từ hồ sơ chương trình đã được gán đến đăng ký, học, thi và kiểm tra tiến độ. Nó không cung cấp hồ sơ tuyển sinh, quyết định nhập học hay toàn bộ điều kiện xét tốt nghiệp. Không tự dựng thêm các dữ kiện đó để kết luận sinh viên đã đủ điều kiện tốt nghiệp.

## 2. Các thực thể phải tách riêng

| Khái niệm | Ý nghĩa trong bài | Ví dụ hoặc tham chiếu |
|---|---|---|
| Khóa tuyển sinh | Nhóm sinh viên được tiếp nhận theo khóa, làm căn cứ xác định chương trình áp dụng | Khóa 2024 và khóa 2025 |
| Chương trình áp dụng | Bộ yêu cầu đào tạo được gán cho sinh viên; cần lưu đúng định danh, không chỉ lưu năm | CT2024, CT2025 |
| Kỳ học | Đơn vị thời gian tổ chức đào tạo | 2026-1 |
| Học phần | Đơn vị nội dung học thuật, chưa phải một nhóm lớp cụ thể | CSDL; HP101 là học phần dùng để kiểm tra điều kiện |
| Lớp học phần | Một lần tổ chức giảng dạy học phần trong kỳ, có lịch, sức chứa và danh sách riêng | CSDL-261-01, CSDL-261-02 |
| Lần đăng ký | Một yêu cầu đăng ký của một sinh viên, có thời điểm tiếp nhận và kết quả xử lý | Yêu cầu thứ tự 501 hoặc 502 trong ca A |
| Lượt mời nhận chỗ | Cơ hội có thời hạn dành cho người chờ, chưa đồng nghĩa đã xác nhận đăng ký | Mời SV0242 sau khi có người rút |
| Lần thi | Một lần tham dự đánh giá có kết quả và căn cứ tính lần thi | Không đồng nhất với lần đăng ký hoặc bản ghi xin hoãn |
| Kết quả công nhận tín chỉ | Quyết định ghi nhận học phần/tín chỉ đã học hoặc tương đương | Công nhận HP101 tương đương cho SV0242 |
| Kết quả học phần | Kết quả chính thức dùng để xác định đạt, học lại và tích lũy | Kết quả được sửa từ 4,8 thành 5,2 sau phúc khảo |

Một học phần có thể được mở thành nhiều lớp học phần. Chuyển từ lớp 01 sang lớp 02 không làm đổi học phần, nhưng làm đổi nơi giữ chỗ và lịch học. Một sinh viên có thể gửi lại yêu cầu đăng ký sau khi yêu cầu trước không đủ điều kiện; đó không phải là tự phục hồi vị trí ưu tiên cũ. Một lần hoãn thi được duyệt không được diễn giải thành một lần thi trượt.

Định danh và phiên bản cần đi cùng nhau. **CT2024/CT2025 là chương trình áp dụng; HV-2026.1 là phiên bản chính sách học vụ**. Hai loại định danh này không thay thế nhau. Tên CT2024 không đủ để suy ra toàn bộ nội dung chương trình, cũng không chứng minh mọi sinh viên khóa 2024 luôn có cùng một lịch sử điều chỉnh chương trình.

## 3. Hồ sơ nền dùng chung

### 3.1. Phạm vi hiệu lực

| Thuộc tính | Giá trị được cấp | Cách sử dụng |
|---|---|---|
| Cơ sở đào tạo | Trường Minh Sơn, giả lập | Giới hạn phạm vi chính sách |
| Phiên bản học vụ | HV-2026.1 | Gắn với quy tắc được sử dụng trong bộ ca |
| Kỳ học | 2026-1 | Giới hạn lần mở lớp và đăng ký |
| Múi giờ | UTC+7 | Áp dụng cho mọi mốc giờ của tình huống |
| Học phần đang xét | CSDL | Không tự đặt mã học phần khác |
| Lớp chính | CSDL-261-01 | Sức chứa 40 |
| Trạng thái đầu mỗi ca đăng ký độc lập | 39 đăng ký đã xác nhận | Còn 1 chỗ trước khi xử lý ca |
| Nghĩa vụ tài chính đầu ca đăng ký | SV0241 và SV0242 đều không nợ | Không tạo thêm lỗi chặn vì nợ |

Các giờ như 08:55, 09:00, 09:01 và 10:00 chỉ là mốc trong ca, cùng múi giờ UTC+7. Bộ dữ liệu chưa cho ngày lịch cụ thể. Không ghép các mốc đó thành một lịch sử thực tế liên ngày hoặc đổi sang ngày khác.

### 3.2. Sinh viên và chương trình áp dụng

| Sinh viên | Khóa | Chương trình áp dụng | Căn cứ kiểm tra điều kiện HP101 |
|---|---:|---|---|
| SV0241 | 2024 | CT2024 | Phải có kết quả đạt HP101 |
| SV0242 | 2025 | CT2025 | Chấp nhận HP101 tương đương đã được duyệt và có hiệu lực ở thời điểm xét |

Cần kiểm tra **kết quả áp dụng cho chính sinh viên và đúng thời điểm**, không chỉ tìm thấy tên HP101 trong một danh mục. Có đề nghị công nhận, đã duyệt, và đã có hiệu lực là các ý nghĩa khác nhau.

- Với SV0241, căn cứ được cấp là yêu cầu **đạt HP101**.
- Với SV0242, căn cứ được cấp cho phép sử dụng **HP101 tương đương đã duyệt**.
- Trong ca A, đề bài xác nhận cả hai đã đủ điều kiện tại thời điểm nộp.
- Trong ca B, công nhận của SV0242 chỉ có hiệu lực lúc 09:00; không dùng dữ kiện ca A để cho qua yêu cầu 08:55.
- Không suy rộng thành “CT2024 không bao giờ chấp nhận tương đương” hoặc “CT2025 chấp nhận mọi học phần tương đương”. Bộ dữ liệu chỉ xác định cách xét HP101 trong tình huống này.

### 3.3. Dữ liệu tối thiểu để quyết định có thể kiểm tra lại

Không bắt buộc dùng một thiết kế cơ sở dữ liệu cụ thể, nhưng hồ sơ quyết định cần trả lời được các câu hỏi sau:

| Nhóm dữ liệu | Thông tin phải truy vết |
|---|---|
| Phạm vi chính sách | Trường nào, phiên bản HV nào, chương trình nào và kỳ nào đã được dùng |
| Sinh viên | Mã sinh viên, chương trình áp dụng, kết quả/công nhận HP101 liên quan |
| Hiệu lực công nhận | Trạng thái duyệt, thời điểm hiệu lực và bằng chứng quyết định |
| Yêu cầu đăng ký | Sinh viên, lớp đích, thời điểm nộp, thứ tự hợp lệ nếu có, kết quả và lý do |
| Suất học | Sức chứa, số đã xác nhận, chỗ đang được giữ theo lời mời và hạn giữ |
| Lịch học | Các buổi phải tham gia của lớp đích và các môn sinh viên đang có |
| Tài chính | Tình trạng nợ khi xét, khoản học phí phát sinh, căn cứ rút và khoản hoàn |
| Thi và kết quả | Hoãn được duyệt, lần thi thực tế, kết quả trước/sau phúc khảo, kết quả có hiệu lực |
| Tiến độ chương trình | Nhóm yêu cầu, tín chỉ được tính, tín chỉ chuyển đổi được công nhận, phần còn thiếu |

Đây là danh sách thông tin cần có, không phải dữ kiện đã được cung cấp đầy đủ. Ví dụ, bộ ca cho biết quyết định công nhận có hiệu lực lúc 09:00 nhưng không cho mã văn bản quyết định. Khi dựng hồ sơ thực tế phải bổ sung mã đó; khi giải bài không bịa một số quyết định để lấp chỗ trống.

## 4. Các ảnh chụp dữ liệu độc lập

> **Quy tắc khởi tạo:** A, B và C là các ca đăng ký độc lập. Mỗi ca bắt đầu lại từ 39/40 chỗ xác nhận ở lớp CSDL-261-01. Các ca học phí, thi và tích lũy là ca học vụ riêng. Không lấy kết quả cuối ca A làm đầu vào cho B hoặc cộng tiền, số người, lần thi của các ca thành một hồ sơ duy nhất.


### Sơ đồ sử dụng bộ ca mà không làm nhiễm dữ liệu

```mermaid
flowchart TD
    A["Chọn một ca và mục đích kiểm tra"] --> B["Khóa Minh Sơn, HV-2026.1, kỳ và múi giờ"]
    B --> C["Khởi tạo lại ảnh dữ liệu của riêng ca"]
    C --> D["Chọn CT2024 hoặc CT2025 của đúng sinh viên"]
    D --> E["Đối chiếu căn cứ và thời điểm hiệu lực"]
    E --> F{"Đủ dữ kiện cho kết luận đang xét?"}
    F -->|Chưa đủ| G["Ghi dữ kiện thiếu, không tự điền chính sách"]
    F -->|Đã đủ| H["Thực hiện quyết định theo thứ tự và mốc của ca"]
    H --> I["Đối chiếu chỗ, quyền, tiền hoặc kết quả đúng phạm vi"]
    I --> J{"Kết quả và bằng chứng khớp?"}
    J -->|Chưa khớp| K["Giữ sai lệch, xác định nguồn gây khác biệt"]
    K --> E
    J -->|Khớp| L["Lưu phiếu kết quả và giới hạn suy luận"]
    G --> L
    L --> M["Kết thúc ca, không chuyển trạng thái sang ca kế"]
    M -->|Chọn ca tiếp theo| A
```

Sơ đồ là quy trình dùng dữ liệu học tập, không áp đặt kiến trúc hay thao tác giao dịch cho hệ thống của trường. Nhánh thiếu dữ kiện không thay thế kết luận chắc chắn đã có: chẳng hạn ở ca C vẫn biết có trùng giờ, dù chưa biết lịch đầy đủ của lớp 02.

### 4.1. Ca A: hai sinh viên tranh chỗ cuối và xử lý danh sách chờ

**Dữ liệu đầu vào**

| Mục | Dữ kiện |
|---|---|
| Lớp | CSDL-261-01, sức chứa 40, đang có 39 xác nhận |
| SV0241 | Đủ điều kiện theo CT2024, không nợ, không trùng lịch |
| SV0242 | Đủ điều kiện theo CT2025, không nợ, không trùng lịch |
| Thứ tự tiếp nhận hợp lệ | 501 của SV0241, sau đó 502 của SV0242 |
| Khi SV0241 rút | 10:00 |
| Sau khi rút | Mời người đầu danh sách chờ, giữ chỗ 30 phút |
| Cửa sổ của SV0242 | Có thể nhận trước 10:30 nếu vẫn đủ điều kiện |

501 và 502 là **thứ tự xử lý được cấp trong ca A**, không phải mã sinh viên, số chỗ hay số lần thi. Chúng cho biết yêu cầu nào được xét trước; không có căn cứ để dùng hai số này như ưu tiên vĩnh viễn cho mọi ca sau.

**Những điều người học cần xác định**

1. Ai được chỗ còn lại, ai vào chờ?
2. Tại từng bước có bao nhiêu người đã xác nhận?
3. Sau khi rút, chỗ đang trống hoàn toàn hay được giữ cho một người theo lời mời?
4. Vì sao nhận lời mời vẫn cần kiểm tra điều kiện?
5. Thông tin nào phải xuất hiện trong thông báo và lịch sử xử lý?

Một lời mời cần phân biệt được người nhận, lớp được mời, hạn giữ và hành động cần làm. Không thông báo “đã đăng ký thành công” khi sinh viên mới chỉ được mời.

### 4.2. Ca B: thời điểm có hiệu lực của công nhận HP101

**Dữ liệu đầu vào**

| Mốc | Sự kiện |
|---|---|
| Đầu ca | CSDL-261-01 có 39/40 chỗ xác nhận |
| 08:55 | SV0242 nộp yêu cầu đăng ký |
| 09:00 | Công nhận HP101 tương đương của SV0242 bắt đầu có hiệu lực |
| 09:01 | SV0242 được nộp lại yêu cầu đăng ký |

Theo dữ kiện ca này, yêu cầu 08:55 **không được giữ chỗ và không tự vào danh sách chờ**. Công nhận có hiệu lực lúc 09:00 không tạo hiệu lực ngược cho yêu cầu 08:55. Lần nộp lại được xét theo thời điểm nộp 09:01.

**Những điều người học cần xác định**

1. Tại 08:55, SV0242 đã đủ điều kiện HP101 chưa?
2. Hệ thống cần lưu lý do gì cho yêu cầu không đủ điều kiện?
3. Sự kiện 09:00 có tự biến yêu cầu cũ thành một đăng ký hợp lệ không?
4. Khi xét 09:01, phải đọc lại dữ liệu nào ngoài quyết định công nhận?
5. Từ các dữ kiện đã cho có thể đảm bảo còn chỗ lúc 09:01 không?

Bộ ca không mô tả mọi yêu cầu của sinh viên khác giữa 08:55 và 09:01. Vì vậy, “được phép nộp lại” không đồng nghĩa “được hứa chắc chỗ”.

### 4.3. Ca C: phát hiện trùng lịch khi mời nhận chỗ

**Dữ liệu đầu vào**

| Mục | Dữ kiện |
|---|---|
| Khởi tạo ca độc lập | CSDL-261-01 có 39/40 chỗ xác nhận |
| Tình huống xét | Tại bước mời SV0242 nhận chỗ |
| Buổi thực hành lớp 01 | Thứ Ba, 08:00–10:00 |
| Môn SV0242 đang có | Thứ Ba, 09:00–11:00 |
| Lớp thay thế | CSDL-261-02, học thứ Tư, còn 2 chỗ |
| Giới hạn chuyển lớp | Phải kiểm tra lại điều kiện và có sự đồng ý của sinh viên |

**Những điều người học cần xác định**

1. Hai buổi trùng nhau ở khoảng nào?
2. Có được xác nhận SV0242 vào lớp 01 chỉ vì đã có lời mời không?
3. Lớp 02 là một lựa chọn đề xuất hay một đăng ký đã được đảm bảo?
4. Cần bổ sung dữ kiện gì trước khi xác nhận sang lớp 02?

Ngày thứ Tư tự nó chưa đủ chứng minh lớp 02 không trùng với toàn bộ lịch của sinh viên. Cần biết giờ học cụ thể và các buổi liên quan, kiểm tra lại lịch đang có, điều kiện học vụ, tình trạng tài chính và số chỗ tại thời điểm xác nhận.

Bộ ca không quy định cách bỏ qua người đang trùng lịch, giữ vị trí chờ cho họ hay mời người kế tiếp trong ca C. Không tự thêm một quy tắc hàng chờ rồi trình bày như nội dung của HV-2026.1.

### 4.4. Ca học phí: rút đúng hạn

Đây là ca riêng, không gán mặc định cho lần rút của SV0241 trong ca A.

| Dữ kiện | Giá trị |
|---|---:|
| Số tín chỉ CSDL | 3 |
| Đơn giá mỗi tín chỉ | 450.000 đồng |
| Tình trạng rút | Đúng hạn theo dữ kiện ca |
| Tỷ lệ hoàn | 100% |
| Hệ quả học vụ | Trả chỗ, thu hồi quyền học |

**Yêu cầu:** tính khoản học phí và khoản hoàn, đồng thời xác định thay đổi ở đăng ký, chỗ học và quyền học.

Đề bài đã xác nhận “đúng hạn” nhưng chưa cho ngày kết thúc hạn rút hay phương thức hoàn. Không tự chọn một ngày hoặc hứa tiền về tài khoản ngay khi ghi nhận rút. Khoản được hoàn theo quy tắc và trạng thái giao dịch hoàn tiền thực tế là hai thông tin khác nhau.

### 4.5. Ca thi và phúc khảo

Các dữ kiện học vụ sau thuộc HV-2026.1 của Trường Minh Sơn trong bộ giả lập:

- Ngưỡng đạt học phần: **từ 5,0**.
- Hoãn thi được duyệt: **chưa tiêu lần thi**.
- Thi bù và thi lại phải được phân biệt; không gộp thành một loại sự kiện.
- Một kết quả **4,8** được phúc khảo thành **5,2**.
- Sau kết quả phúc khảo, phải cập nhật trạng thái đạt, quyền học lại và điểm tích lũy liên quan.

**Yêu cầu:** phân biệt bản ghi hoãn với lần thi thực tế, xác định trạng thái học phần trước/sau phúc khảo và nêu các hồ sơ cần cập nhật đồng bộ.

Bộ dữ liệu không cho số lần thi tối đa, cách quy đổi điểm chữ, cách thay thế điểm khi học lại hay tổng số tín chỉ đã học. Không suy ra những quy tắc đó từ ngưỡng đạt 5,0.

### 4.6. Ca kiểm tra tiến độ nhóm tự chọn

| Thành phần | Số tín chỉ |
|---|---:|
| Yêu cầu của nhóm tự chọn | 9 |
| Đã được tính vào nhóm, gồm cả tín chỉ chuyển đổi được công nhận | 6 |
| Phần cần xác định | Số còn thiếu |

**Yêu cầu:** tính khoảng thiếu và giải thích vì sao không được cộng lại các tín chỉ chuyển đổi một lần nữa.

Đề bài không nói CSDL thuộc nhóm tự chọn này. Không lấy 3 tín chỉ CSDL ở ca học phí để tự kết luận sinh viên đã đủ nhóm. Hoàn thành một nhóm cũng chưa chứng minh đã hoàn thành mọi điều kiện tốt nghiệp.

## 5. Tổ chức kiểm tra dữ liệu trước khi ra quyết định

### 5.1. Khóa dữ liệu theo phạm vi

Một quyết định đăng ký nên được diễn đạt dưới dạng:

> Xét yêu cầu của sinh viên X vào lớp Y thuộc kỳ 2026-1, theo chương trình được gán cho X, trong phạm vi Trường Minh Sơn và phiên bản HV-2026.1, tại thời điểm T.

Cách diễn đạt này ngăn ba lỗi thường gặp:

- Lấy điều kiện của CT2024 áp cho SV0242 chỉ vì hai người đăng ký cùng lớp.
- Dùng công nhận có hiệu lực sau thời điểm nộp để sửa ngược kết quả xét ở thời điểm trước.
- Áp tình trạng lịch học hoặc số chỗ đã cũ vào lần xác nhận hiện tại.

### 5.2. Phân biệt trạng thái đăng ký

Để đọc bộ ca, có thể dùng các nhãn mô tả sau, không coi đây là danh mục trạng thái bắt buộc của một phần mềm cụ thể:

| Nhãn mô tả | Ý nghĩa | Đã có quyền học chưa? |
|---|---|---|
| Không đủ điều kiện | Yêu cầu không qua kiểm tra tại thời điểm xét | Chưa |
| Đang chờ | Chưa được chỗ, có vị trí trong hàng chờ của ca áp dụng | Chưa |
| Được mời | Có cơ hội nhận chỗ với hạn giữ cụ thể | Chưa |
| Đã xác nhận | Đăng ký được chấp nhận sau các kiểm tra cần thiết | Có theo phạm vi đăng ký |
| Đã rút | Đăng ký đã được rút, chỗ và quyền học bị thu hồi theo ca | Không còn quyền từ đăng ký đó |

Không được diễn giải “không đủ điều kiện” thành “đang chờ” trong ca B. Cũng không được tính người được mời là người đã xác nhận khi báo sĩ số.

Trong ca A, một chỗ đang giữ cho lời mời chưa hết hạn không được đồng thời cấp cho một yêu cầu khác. Kiểm tra nghiệp vụ cốt lõi là **không có hai xác nhận hoặc hai quyền giữ đồng thời trên cùng chỗ cuối**. Đây là điều cần bảo toàn dù hệ thống dùng cơ chế triển khai nào.

### 5.3. Mỗi sự kiện cần giữ được nguyên nhân

| Sự kiện | Căn cứ cần nhìn thấy trong hồ sơ |
|---|---|
| Chấp nhận yêu cầu 501 | Điều kiện hợp lệ, thứ tự trước 502, còn chỗ |
| Đưa 502 vào chờ | Đã đủ điều kiện nhưng hết chỗ sau khi cấp cho 501 |
| Từ chối yêu cầu 08:55 | Công nhận HP101 chưa có hiệu lực tại thời điểm nộp |
| Mời nhận chỗ | Có chỗ được trả, đúng người đầu hàng chờ, hạn giữ |
| Không xác nhận lớp 01 ở ca C | Trùng buổi thực hành với lịch đang có |
| Chuyển sang lớp 02 nếu được chấp nhận | Đã kiểm tra lại và sinh viên đồng ý |
| Rút đúng hạn ở ca học phí | Căn cứ đúng hạn, số tiền được hoàn, chỗ/quyền bị thu hồi |
| Đổi kết quả sau phúc khảo | Kết quả cũ, kết quả mới và căn cứ phúc khảo |
| Ghi nhận tiến độ tự chọn | Chỉ tính tín chỉ được công nhận vào đúng nhóm, không trùng |

Các căn cứ này không nhất thiết nằm trong một bảng dữ liệu, nhưng phải liên kết được về cùng quyết định. Chỉ lưu “thành công/thất bại” sẽ không giải thích được tại sao hai sinh viên học cùng học phần có kết quả đăng ký khác nhau.

### 5.4. Sản phẩm mẫu: phiếu kiểm chứng ca A từ tiếp nhận đến nhận chỗ

**Đầu vào.** Dùng riêng ca A: Trường Minh Sơn, HV-2026.1, kỳ 2026-1, UTC+7; lớp CSDL-261-01 có 40 chỗ, 39 xác nhận; SV0241 theo CT2024 và SV0242 theo CT2025 đều đủ điều kiện, không nợ, không trùng lịch. Yêu cầu được tiếp nhận theo thứ tự 501 rồi 502. SV0241 rút lúc 10:00, lời mời cho đầu hàng chờ có quyền nhận trong 30 phút. Không lấy mốc công nhận 09:00 của ca B thêm vào ca này.

**Đầu ra hoàn chỉnh.** Phiếu học tập `MS-A-01` dưới đây là mã minh họa cho một sản phẩm kiểm chứng, không phải số quyết định thật được bộ nguồn cung cấp. Người kiểm tra đọc ảnh khởi tạo, xử lý theo thứ tự, ghi mỗi mốc ổn định và phân biệt kết quả chắc chắn với nhánh kết thúc có điều kiện.

| Dòng của MS-A-01 | Kết quả và bằng chứng cần giữ |
|---|---|
| Phạm vi | Minh Sơn / HV-2026.1 / 2026-1 / UTC+7 / ca A / CSDL-261-01; hai sinh viên gắn đúng CT2024, CT2025 |
| Khởi tạo | 39 xác nhận, 0 chỗ giữ; chưa có kết quả xử lý 501 hoặc 502 của lần chạy này |
| Xử lý 501 | SV0241 được xác nhận; số xác nhận 40, chỗ giữ 0; lý do: đủ điều kiện, thứ tự hợp lệ trước 502 và còn một chỗ |
| Xử lý 502 | SV0242 chờ, chưa có quyền học từ yêu cầu này; vẫn 40 xác nhận, 0 chỗ giữ; lý do: đã cấp chỗ cuối cho 501 |
| Rút lúc 10:00 và mời | Đăng ký của SV0241 đã rút, quyền học tương ứng bị thu hồi; 39 xác nhận, 1 chỗ giữ cho SV0242; chưa ghi nhận khoản hoàn vì ca A không cấp dữ kiện rút đúng hạn |
| Thông báo đúng | “SV0242 được mời nhận chỗ CSDL-261-01, cần thực hiện nhận trước 10:30 UTC+7 và được kiểm tra lại điều kiện; lời mời chưa phải xác nhận đăng ký.” |
| Nhánh kết thúc đạt | **Nếu** SV0242 nhận trước 10:30 và vẫn đủ điều kiện: đăng ký xác nhận, chỗ giữ kết thúc; 40 xác nhận, 0 chỗ giữ; lưu quan hệ yêu cầu chờ → lời mời → xác nhận |
| Nhánh chưa kết thúc | Chưa có hành động nhận thì giữ kết luận “được mời”; tại đúng 10:30 không chấp nhận theo cửa sổ “trước 10:30”; cần quy tắc bổ sung cho bước tiếp theo, không tự mời người khác |
| Hồ sơ bàn giao | Lưu nguồn ảnh, sinh viên/chương trình, thứ tự, các mốc xử lý, hạn mời, kết quả kiểm tra lại và người hoặc đơn vị thực hiện; không đưa dữ liệu từ ca khác vào phiếu |

Các dòng có tổng 39 xác nhận + 1 giữ hoặc 40 xác nhận + 0 giữ đều chiếm đủ 40 chỗ trong các mốc ổn định đã cho. Không diễn đạt 39 + 1 giữ thành “40 sinh viên đã đăng ký”; ngược lại cũng không coi chỗ đang giữ là chỗ tự do để cấp lần hai.

**Ba quyết định thiết kế và lý do:**

1. **Lưu mã ca cùng ảnh khởi tạo.** Nhờ vậy kết quả A không lan sang B, nơi công nhận HP101 có mốc hiệu lực riêng. Chỉ có mã sinh viên và tên lớp sẽ không chỉ ra dữ kiện nào là đầu vào của lần kiểm tra.
2. **Lưu xác nhận và giữ chỗ thành hai đại lượng riêng.** Đây là cách vừa bảo toàn sức chứa, vừa thông báo đúng quyền học; không cần cam kết một kỹ thuật khóa dữ liệu cụ thể để kiểm chứng bất biến.
3. **Giữ kết quả lịch sử và điều kiện của nhánh kết thúc.** Phiếu giải thích được vì sao 502 chờ rồi được mời, và không báo thành công khi chưa có bằng chứng nhận hợp lệ; quan hệ thời gian giúp kiểm tra rõ ranh giới 10:30.

**Nghiệm thu đầu-cuối và ngoại lệ.** Given ảnh ca A đúng 39/40 và hai hồ sơ đủ điều kiện, When xử lý 501 rồi 502, Then chỉ SV0241 có xác nhận mới, SV0242 chờ. Given bước rút/mời lúc 10:00, When xem sĩ số và quyền chỗ, Then phải thấy 39 xác nhận và 1 chỗ giữ, không cấp thêm trên chỗ đó. Given lời mời này, When có bằng chứng nhận trước 10:30 và kiểm tra lại đạt, Then mới đổi thành 40 xác nhận/0 giữ. When nhận đúng 10:30 hoặc chưa có bằng chứng đủ điều kiện, Then không xác nhận từ lời mời đó; không tự tạo quy tắc ưu tiên tiếp theo. Trường hợp trùng lịch của ca C phải được kiểm thử trên ca C độc lập, không gán ngược cho ca A.

## Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Hệ quả hoặc nguyên nhân | Cách sửa cụ thể |
|---|---|---|
| Chạy B từ kết quả 40 xác nhận của A | Dữ liệu chéo ca làm sai nguyên nhân hết chỗ, không tái hiện được bộ nguồn | Khởi tạo lại 39 xác nhận và dữ kiện hiệu lực riêng của B; gắn mã ca vào bằng chứng |
| Dùng CT2024 cho cả hai vì cùng học CSDL | SV0242 có thể bị xét bằng điều kiện không thuộc chương trình được gán | Lưu quan hệ SV0241–CT2024 và SV0242–CT2025; đọc đúng căn cứ HP101 của mỗi người |
| Cho công nhận 09:00 sửa ngược yêu cầu 08:55 | Giữ chỗ hoặc vào chờ trái dữ kiện ca B | Giữ kết quả không đủ điều kiện lúc 08:55; 09:01 là lần xét mới, kiểm lại toàn bộ điều kiện và chỗ |
| Tính người được mời là đã xác nhận hoặc cấp chỗ đang giữ cho người khác | Vừa sai sĩ số vừa có nguy cơ hai quyền trên chỗ cuối | Đếm riêng xác nhận, giữ chỗ và hạn mời; chỉ chuyển khi nhận hợp lệ, chấm dứt giữ tương ứng |
| Chuyển thẳng sang lớp thứ Tư vì còn hai chỗ | Chưa đủ lịch, điều kiện và sự đồng ý; tạo đăng ký chưa được cho phép | Giữ lớp 02 là đề xuất; xác minh lịch cụ thể, điều kiện và chỗ hiện tại, lấy đồng ý trước xác nhận |
| Cộng khoản hoàn vào mọi lần rút, hoặc coi 4,8 đã đạt | Lẫn các ca học vụ riêng hoặc bỏ qua ngưỡng 5,0 của đúng ca | Chỉ tính hoàn 100% cho ca được xác nhận rút đúng hạn; dùng 4,8 chưa đạt và 5,2 đạt sau hiệu lực phúc khảo |
| Cộng lại tín chỉ chuyển đổi hoặc dùng CSDL tự bù nhóm tự chọn | Tổng bị trùng và có thể kết luận tốt nghiệp khi thiếu căn cứ | Giữ 6 đã gồm chuyển đổi, thiếu 9 − 6 = 3; yêu cầu ánh xạ nhóm hợp lệ trước khi dùng CSDL, không kết luận toàn chương trình |

## Bài thực hành

Sáu bài là sáu bộ kiểm tra độc lập theo `hoc-phan-csdl`; không cộng chỗ, tiền, điểm hoặc kết quả giữa các bài. Chỉ dùng mã và dữ kiện được nêu, ghi rõ thông tin chưa được cấp thay vì tự bổ sung quy tắc HV-2026.1.

### Bài 1. Lập hồ sơ và diễn tiến ca A

Đầu vào là riêng ca A ở mục 4.1: SV0241/CT2024 và SV0242/CT2025 đã đủ tiên quyết, không nợ, không trùng lịch; lớp CSDL-261-01 có 40 chỗ và 39 xác nhận, thứ tự 501 rồi 502, SV0241 rút 10:00 và mời đầu hàng chờ trong 30 phút.

Yêu cầu:

1. Lập hai hồ sơ xét HP101, nêu chương trình, loại căn cứ và thời điểm kiểm tra của mỗi người.
2. Vẽ hoặc lập bảng từ khởi tạo qua 501, 502 đến lời mời SV0242; tách số xác nhận khỏi chỗ giữ.
3. Nêu điều kiện để lời mời kết thúc bằng xác nhận và xử lý kết luận nếu nhận đúng 10:30, không tự quy định người tiếp theo.

### Bài 2. Đọc hiệu lực trong ca B

Khởi tạo lại ca B: lớp 01 có 39/40 xác nhận, hai người không nợ; SV0242/CT2025 nộp 08:55, HP101 tương đương chỉ có hiệu lực 09:00, được nộp lại 09:01. Không cho lịch hay chỗ của các yêu cầu khác giữa hai lần nộp.

Yêu cầu: viết lý do cho yêu cầu 08:55, quyền giữ chỗ hoặc vào chờ lúc đó và ý nghĩa sự kiện 09:00. Liệt kê dữ liệu phải đọc lại ở 09:01 và kết luận nào chưa thể bảo đảm; không dùng thứ tự 502 từ ca A.

### Bài 3. Xác minh lớp thay thế trong ca C

Khởi tạo riêng ca C theo mục 4.3: tại bước mời SV0242, buổi thực hành thứ Ba 08:00–10:00 trùng môn đang có thứ Ba 09:00–11:00; lớp CSDL-261-02 còn hai chỗ vào thứ Tư. Trường yêu cầu xác minh lại và có đồng ý trước khi chuyển.

Yêu cầu: chỉ ra khoảng trùng, kết luận về xác nhận lớp 01, phân biệt đề xuất lớp 02 với đăng ký chắc chắn. Lập danh sách dữ kiện và bằng chứng còn cần trước khi xác nhận lớp 02; không tự thêm cách bỏ qua hoặc giữ vị trí hàng chờ.

### Bài 4. Đọc ca rút đúng hạn

Đây là ca học phí riêng: CSDL 3 tín chỉ, 450.000 đồng/tín chỉ, đã xác nhận rút đúng hạn, hoàn 100%; trả chỗ và thu hồi quyền học. Không có ngày hạn rút, phương thức hoặc xác nhận đã chi tiền.

Yêu cầu: tính học phí và quyền được hoàn, nêu hai thay đổi học vụ không thuộc tài chính; phân biệt kết quả tính với giao dịch hoàn thực tế. Chỉ ra vì sao không gán khoản này cho lần rút ở ca A.

### Bài 5. Đọc hoãn, thi bù và phúc khảo

Dùng ca thi riêng: đạt học phần từ 5,0; hoãn được duyệt chưa tiêu lần thi; kết quả 4,8 được phúc khảo thành 5,2. Thi bù do hoãn khác thi lại; dữ liệu không cho số lần tối đa, quy đổi điểm chữ hay tổng tín chỉ đã học.

Yêu cầu: phân loại bản ghi hoãn, lần thi thực tế/thi bù và phúc khảo; xác định sự kiện đổi điểm, trạng thái trước/sau và hồ sơ cần cập nhật. Nêu vì sao chưa thể tính GPA mới hoặc tự đặt quy tắc tính lần thi.

### Bài 6. Thiết kế bộ kiểm tra khởi tạo và giới hạn suy luận

Ca nhóm tự chọn riêng yêu cầu 9 tín chỉ, đã được tính 6, gồm cả chuyển đổi được công nhận; không cho quan hệ CSDL với nhóm đó. Cùng lúc, người nghiệm thu muốn chạy lại A rồi B rồi C trên bộ giả lập của mục 4.

Yêu cầu:

1. Tính còn thiếu và giải thích vì sao không cộng tín chỉ chuyển đổi lần nữa hoặc tự bù bằng CSDL.
2. Lập bảng kiểm soát khởi tạo cho A, B, C; nêu dữ liệu bắt buộc phải làm mới khi chạy B sau A.
3. Viết ít nhất ba tiêu chí Given–When–Then cho tính độc lập, lời mời khác xác nhận và dữ liệu thiếu trước chuyển lớp.
4. Chọn ba kết luận không thể khẳng định từ nguồn: ngày hạn rút, tổng điểm tích lũy/GPA và điều kiện tốt nghiệp toàn chương trình. Nêu loại căn cứ cần bổ sung tương ứng, không tạo con số thay thế.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

### Đáp án Bài 1. Ca A và hồ sơ chương trình

Hai hồ sơ lần lượt dùng SV0241/CT2024 với kết quả đạt HP101, SV0242/CT2025 với công nhận tương đương đã duyệt và có hiệu lực. Ca A đã xác nhận điều kiện tại lúc nộp; khi nhận lời mời vẫn phải kiểm tra lại theo đúng thời điểm. Không lấy mốc 09:00 của ca B gắn vào hai hồ sơ này.

**Ca A**

| Bước | Kết quả nghiệp vụ | Đã xác nhận ở lớp 01 | Chỗ đang giữ theo lời mời |
|---|---|---:|---:|
| Khởi tạo | Còn một chỗ | 39 | 0 |
| Xử lý 501 | SV0241 nhận chỗ thứ 40 | 40 | 0 |
| Xử lý 502 | SV0242 vào danh sách chờ | 40 | 0 |
| SV0241 rút lúc 10:00, phát lời mời | Trả chỗ và mời người chờ đầu là SV0242 | 39 | 1 |
| SV0242 nhận hợp lệ trước 10:30 | Xác nhận đăng ký và kết thúc giữ chỗ | 40 | 0 |

Dòng cuối chỉ xảy ra **nếu SV0242 nhận trong hạn và còn đủ điều kiện**. Nếu chưa nhận thì không báo 40 xác nhận. Theo cửa sổ được cấp, nhận lúc 10:30 không còn là “trước 10:30”. Bộ ca không cung cấp quy trình tiếp theo cho trường hợp hết hạn, nên không tự điền một người khác vào chỗ.

Các dòng là các mốc ổn định để kiểm tra nghiệp vụ, không hàm ý mọi thay đổi được ghi đồng thời trong một thao tác kỹ thuật.

### Đáp án Bài 2. Ca B

08:55 đứng trước 09:00, nên công nhận chưa có hiệu lực khi SV0242 nộp yêu cầu đầu. Yêu cầu đó không được giữ chỗ, không tự vào hàng chờ. Đến 09:01, yêu cầu nộp lại được xét mới theo thời điểm 09:01, sử dụng công nhận đã có hiệu lực và kiểm tra lại chỗ, lịch, tình trạng nợ cùng các điều kiện áp dụng.

Không lấy thứ tự 502 từ ca A gán cho lần nộp lại của ca B. Cũng không khẳng định chắc chắn được chỗ lúc 09:01 nếu chưa biết trạng thái lớp tại thời điểm đó.

### Đáp án Bài 3. Ca C

Khoảng trùng là **thứ Ba, 09:00–10:00**. Không được xác nhận SV0242 vào lớp 01 trong tình trạng đã cho. Lớp 02 thứ Tư còn 2 chỗ là phương án để đề xuất, không phải quyền đăng ký được chuyển tự động.

Trước khi xác nhận lớp 02 cần có lịch cụ thể, kiểm tra lại điều kiện theo CT2025/HV-2026.1, công nhận HP101 còn hợp lệ, tình trạng nợ, khả năng nhận chỗ và sự đồng ý của SV0242. Không kết luận lớp 02 chắc chắn không trùng chỉ dựa vào ngày thứ Tư.

### Đáp án Bài 4. Ca học phí riêng

```text
Học phí CSDL = 3 tín chỉ × 450.000 đồng/tín chỉ
             = 1.350.000 đồng

Khoản được hoàn = 1.350.000 đồng × 100%
                = 1.350.000 đồng
```

Rút đúng hạn đồng thời trả chỗ và thu hồi quyền học của đăng ký tương ứng. Không cộng khoản này vào một ca đăng ký khác hoặc khẳng định giao dịch ngân hàng đã hoàn tất khi mới biết quyền được hoàn.

### Đáp án Bài 5. Thi và phúc khảo

- 4,8 < 5,0: chưa đạt theo ngưỡng của bộ ca.
- 5,2 ≥ 5,0: đạt sau khi kết quả phúc khảo có hiệu lực.
- Hoãn được duyệt chưa tiêu lần thi. Bản ghi hoãn không phải một kết quả thi trượt.
- Thi bù khác thi lại; phải giữ được căn cứ tổ chức và quan hệ với lần thi/việc hoãn liên quan, không suy ra cùng một cách tính lần thi.
- Phúc khảo làm thay đổi kết quả chính thức trong dữ kiện đã cho. Cần giữ dấu vết 4,8 → 5,2 và cập nhật trạng thái đạt, quyền học lại cùng dữ liệu điểm tích lũy chịu ảnh hưởng. Không tiếp tục để hệ thống bắt buộc học lại vì kết quả cũ 4,8; các quyền học cải thiện khác, nếu có, cần quy định bổ sung.
- Chưa đủ dữ liệu để tính một con số điểm trung bình hoặc điểm tích lũy mới. Cần biết thang điểm, quy tắc tính và các học phần liên quan của chương trình áp dụng.

### Đáp án Bài 6. Nhóm tự chọn và bộ kiểm tra độc lập

```text
Tín chỉ còn thiếu = 9 - 6 = 3 tín chỉ
```

6 tín chỉ đã bao gồm phần chuyển đổi được công nhận. Cộng thêm phần đó lần nữa sẽ đếm trùng. Chỉ có thể dùng CSDL để bù thiếu nếu có căn cứ CSDL được tính vào đúng nhóm của chương trình áp dụng và kết quả được công nhận hợp lệ. Bộ ca chưa cho căn cứ này.

**Đối chiếu thêm tính độc lập và giới hạn suy luận:**

| Nhận định | Đánh giá |
|---|---|
| Ca B bắt đầu từ 40 xác nhận vì ca A đã cấp chỗ cho SV0241 | Sai: phải khởi tạo lại 39 |
| SV0242 luôn đủ điều kiện vì ca A nói đủ điều kiện | Sai: ca B có mốc hiệu lực riêng |
| Công nhận lúc 09:00 cho phép giữ chỗ từ 08:55 | Sai theo dữ kiện ca B |
| Học phần và lớp học phần là hai tên của cùng một đối tượng | Sai: nội dung học thuật khác lần tổ chức lớp |
| Người đang được mời đã là một đăng ký xác nhận | Sai |
| Có lớp thứ Tư thì có thể tự chuyển cho sinh viên | Sai: cần kiểm tra lại và đồng ý |
| 5,2 là đạt theo ngưỡng của ca này | Đúng |
| Thi bù chắc chắn bị tính như thi lại | Không có căn cứ; hai loại phải được phân biệt |
| Còn thiếu 3 tín chỉ tự chọn | Đúng |
| Thêm CSDL là chắc chắn đủ điều kiện tốt nghiệp | Không đủ dữ liệu |

**Bổ sung Đáp án Bài 6 về thiết kế bộ kiểm tra:**

| Phần phải khởi tạo lại | Ca A | Ca B | Ca C |
|---|---|---|---|
| Phạm vi và trạng thái lớp 01 đầu ca | Minh Sơn, HV-2026.1, kỳ 2026-1, UTC+7; 39/40 xác nhận | Cùng phạm vi, 39/40 mới, không sao kết quả A | Cùng phạm vi, 39/40 mới; dữ kiện tại bước mời thuộc C riêng |
| Điều kiện HP101 và lịch | Hai người đủ điều kiện, không trùng lịch | Công nhận SV0242 chỉ từ 09:00; chưa tự gán lịch của A | Dùng lịch trùng thứ Ba của ca C; lớp 02 cần xác minh |
| Yêu cầu, lời mời và kết quả lần chạy | Theo 501 rồi 502, rút 10:00, cửa sổ nhận trước 10:30 | 08:55 và 09:01, không kế thừa thứ tự 502 hay lời mời của A | Không mang vị trí chờ/lời mời đang giữ từ A hoặc B vào ca |
| Dữ kiện học phí, thi và nhóm tự chọn | Không cộng từ ca học vụ riêng | Không cộng từ ca học vụ riêng | Không cộng từ ca học vụ riêng |

Các tiêu chí mẫu: **Given** đã kết thúc A với 40 xác nhận, **When** bắt đầu B, **Then** bộ đầu vào B phải lại có 39 và hiệu lực HP101 từ 09:00. **Given** A vừa mời lúc 10:00, **When** lập sĩ số, **Then** ghi 39 xác nhận/1 giữ, không gọi SV0242 đã có quyền học. **Given** ca C chỉ biết lớp 02 thứ Tư còn hai chỗ, **When** xem xét chuyển, **Then** không xác nhận cho đến khi đã xác minh đủ và có đồng ý. Các tiêu chí này kiểm chứng hành vi được cấp, không tạo quy tắc mới.

Ngày hạn rút cần văn bản chính sách và mốc áp dụng của ca; GPA cần các kết quả, thang điểm và quy tắc chọn/tính; tốt nghiệp cần toàn bộ yêu cầu chương trình và các điều kiện cùng quy trình có thẩm quyền. Bộ nguồn chưa đủ ba nhóm căn cứ đó.

</details>

## Câu hỏi tự kiểm tra

1. Khóa tuyển sinh, chương trình áp dụng và phiên bản học vụ khác nhau ở vai trò nào trong một quyết định?
2. Vì sao cùng đăng ký CSDL-261-01 không làm SV0241 và SV0242 dùng cùng một căn cứ HP101?
3. “Chỗ đang giữ” khác “đăng ký đã xác nhận” và khác “chỗ tự do” như thế nào?
4. Công nhận bắt đầu hiệu lực ở 09:00 có sửa kết quả của yêu cầu 08:55 không? Vì sao phải giữ hai lần xét riêng?
5. Vì sao quyền được hoàn tiền, giao dịch hoàn tiền và quyền học phải được đối chiếu riêng?
6. Những dữ kiện nào khiến 5,2 được kết luận đạt nhưng chưa thể dùng nó để khẳng định đủ điều kiện tốt nghiệp?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Khóa là bối cảnh tuyển sinh; chương trình là bộ yêu cầu gán cho người học; phiên bản HV là chính sách được dùng. Không thay một định danh bằng định danh khác hoặc suy cả nội dung chỉ từ năm.
2. Lớp là lần tổ chức học phần, còn điều kiện gắn với chương trình của từng người. CT2024 yêu cầu đạt HP101; CT2025 chấp nhận tương đương được phê duyệt và có hiệu lực trong phạm vi dữ kiện này.
3. Chỗ giữ chưa làm phát sinh xác nhận hay quyền học nhưng cũng không được cấp lại đồng thời. Chỗ tự do không đang thuộc một xác nhận hoặc quyền giữ hợp lệ; tách ba khái niệm mới đếm đúng sức chứa và sĩ số.
4. Không. Tại 08:55 công nhận chưa hiệu lực, yêu cầu không được giữ chỗ hay tự vào chờ. 09:01 là lần nộp lại cần kiểm điều kiện mới, không phải sửa lịch sử hoặc phục hồi ưu tiên.
5. Công thức hoàn xác định nghĩa vụ/giá trị theo chính sách; giao dịch phản ánh thực hiện chi trả; quyền học thuộc đăng ký. Rút đúng hạn tác động cả ba nhưng một con số được hoàn không chứng minh tiền đã về hoặc quyền đã được thu hồi đúng.
6. Ngưỡng 5,0 của ca cho phép kết luận kết quả học phần sau phúc khảo có hiệu lực là đạt. Chưa có toàn bộ kết quả, quy tắc tích lũy, ánh xạ nhóm và điều kiện khác của chương trình nên không suy ra GPA hay tốt nghiệp.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Gắn mọi phiếu với Minh Sơn, HV-2026.1, kỳ 2026-1 và UTC+7.
- [ ] Liên kết SV0241 với CT2024 và SV0242 với CT2025, không dùng năm thay nội dung chương trình.
- [ ] Tách học phần, lớp học phần, lần đăng ký, lượt mời, bản hoãn và lần thi thực tế.
- [ ] Khởi tạo lại 39/40 xác nhận cho từng ca A, B, C; không mang kết quả hoặc ưu tiên sang ca khác.
- [ ] Ca A cấp đúng cho 501 trước 502; không có hai quyền trên chỗ cuối.
- [ ] Sau bước rút/mời A, sĩ số là 39 và chỗ giữ là 1; nhận chỉ hợp lệ trước 10:30 nếu vẫn đủ điều kiện.
- [ ] Ca B không giữ chỗ/không tự vào chờ lúc 08:55; xét mới lúc 09:01 mà không hứa còn chỗ.
- [ ] Ca C phát hiện trùng 09:00–10:00 thứ Ba; lớp 02 chỉ được xác nhận sau kiểm tra và đồng ý.
- [ ] Chỉ ca rút đúng hạn riêng được tính hoàn 1.350.000 đồng; không báo đã chi tiền khi thiếu bằng chứng.
- [ ] Hoãn được duyệt không tiêu lần thi; 4,8 → 5,2 được lưu dấu vết và cập nhật tác động đúng phạm vi.
- [ ] Nhóm tự chọn còn thiếu 3, không cộng lại tín chỉ chuyển đổi hoặc tự dùng CSDL bù nhóm.
- [ ] Các kết luận thiếu ngày hạn, quy tắc điểm hoặc điều kiện tốt nghiệp được ghi rõ giới hạn, không bịa dữ liệu.

## 8. Kết luận nghiệp vụ

Một bộ dữ liệu đào tạo tốt không chỉ có mã sinh viên và điểm. Nó phải cho biết **chương trình nào áp dụng cho ai, chính sách nào được dùng, quyết định dựa vào dữ liệu ở thời điểm nào và kết quả tác động đến những hồ sơ nào**.

Với Trường Minh Sơn, các điểm kiểm chứng xuyên suốt là: không lẫn CT2024 với CT2025; không cấp trùng chỗ cuối; không coi lời mời là xác nhận; không dùng công nhận chưa có hiệu lực; không tự chuyển lớp khi trùng lịch; không gộp thi bù với thi lại; không giữ kết quả trượt cũ sau phúc khảo; và không đếm tín chỉ chuyển đổi hai lần.

Khi một kết luận cần ngày hạn, lịch chi tiết, quy tắc quy đổi hoặc điều kiện tốt nghiệp chưa được cấp, hãy ghi rõ dữ kiện còn thiếu. Không biến phần thiếu thành một quy định tưởng tượng của HV-2026.1.

## Tài liệu tham khảo

Bộ dữ liệu `hoc-phan-csdl` là nguồn duy nhất cho các mã, con số, mốc và quy tắc giả lập của bài. Các tài liệu dưới đây cung cấp khung để đọc, kiểm chứng và thiết kế hồ sơ; không chứng minh HV-2026.1 là quy chế thật và không thay đổi dữ kiện đã cấp. Khi áp dụng thực tế phải đối chiếu hiệu lực, chuyển tiếp và quy định của cơ sở cho đúng khóa; không mặc định quy đổi tín chỉ trong ca sang ECTS.

1. **Bộ Giáo dục và Đào tạo, Thông tư 56/2026/TT-BGDĐT, Ban hành Quy chế đào tạo trình độ đại học.** Tra khung đào tạo, đánh giá, công nhận kết quả và trách nhiệm cụ thể hóa quy chế để xác định tài liệu áp dụng trước khi xây bộ dữ liệu của cơ sở. [Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/?classid=1&docid=219044&orggroupid=4&pageid=27160).
2. **European Commission, ECTS Users’ Guide 2015.** Tra nguyên tắc tích lũy, công nhận và minh bạch thông tin kết quả để phân biệt tín chỉ đã được công nhận với việc hoàn thành nhóm yêu cầu đích; không lấy hướng dẫn này thay ngưỡng đạt hoặc quy định đăng ký của Minh Sơn giả lập. [European Education Area](https://education.ec.europa.eu/document/ects-users-guide-2015).
3. **W3C, PROV-DM: The PROV Data Model.** Tra quan hệ giữa dữ liệu nguồn, hoạt động xử lý, thời gian và người chịu trách nhiệm khi thiết kế dấu vết từng lần xét; dùng làm tham khảo mô hình thông tin, không bắt buộc bài phải triển khai RDF hay một cơ sở dữ liệu cụ thể. [Đặc tả W3C](https://www.w3.org/TR/prov-dm/).
