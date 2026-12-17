# Chọn bộ hồ sơ bàn giao cho nghiệp vụ, kỹ thuật và kiểm thử

## 1. Mục tiêu: người nhận làm được việc tiếp theo

Một bộ hồ sơ có thể có đủ tên BRD, SRS, BPMN, DMN và biên bản, nhưng người nhận vẫn chưa biết FULL nghĩa là có tệp hay đã xác minh đủ. Một bộ khác chỉ có vài mục trong công cụ chung, nhưng nguồn, quy tắc, dữ liệu, ví dụ và phần chưa rõ đều được nối rõ ràng. Số lượng file không quyết định hồ sơ đã đủ dùng.

Chọn hồ sơ bàn giao là chọn **nội dung, mức chi tiết, hình thức và liên kết** để người nhận thực hiện hoặc quyết định bước tiếp. Cần giữ hiểu biết chung giữa nghiệp vụ, kỹ thuật và kiểm thử, đồng thời trình bày theo công việc của từng bên. Bàn giao không có nghĩa gửi xong thì BA hết tham gia, cũng không phải đợi một tài liệu lớn hoàn chỉnh mới bắt đầu cộng tác.

Sau bài này, bạn có thể:

- xác định người nhận, bước tiếp và bằng chứng cho thấy hồ sơ dùng được;
- chọn phần lõi dùng chung và nội dung bổ sung theo phạm vi/rủi ro;
- tránh thiếu điều kiện quan trọng hoặc tạo nhiều tài liệu lặp không được duy trì;
- lập mục lục có nguồn, ID, phiên bản, trạng thái, người phụ trách và liên kết;
- chuẩn bị góc nhìn cho nghiệp vụ, kỹ thuật và QA mà không thay nghĩa quy tắc;
- xử lý câu hỏi mở, chuyển tiếp hồ sơ và thay đổi sau bàn giao;
- phân biệt hồ sơ đã gửi, nội dung đủ rõ, quyết định có quyền và thực thi đã đạt.

**Quy ước:** các mã, bộ hồ sơ, đơn vị, vai trò, phiên bản, hợp đồng, ca và số liệu bổ sung trong bài đều là **giả lập hoặc đề xuất học tập**. Bài không ghi nhận một bộ hồ sơ đã được bàn giao hay kiểm thử thật. Dữ kiện bắt buộc của luồng phiếu nằm ở mục 4. Các ca hoàn tiền, CRM, nhà cung cấp và API giao hàng là độc lập, không cộng số liệu hoặc ghép hồ sơ.

## 2. Bắt đầu từ người nhận và việc họ cần làm

### 2.1. “Gửi cho ai?” chưa đủ, phải biết “để làm gì?”

| Người/góc nhìn | Việc cần làm tiếp | Câu hỏi hồ sơ phải giúp trả lời |
|---|---|---|
| Nghiệp vụ/chủ sở hữu quy tắc | xác nhận nhu cầu, nghĩa, điều kiện và trách nhiệm | đang giải quyết việc gì, quy tắc nào có nguồn, ngoại lệ và người nhận việc nào? |
| Người dùng/vận hành | thực hiện công việc, nhận trạng thái, xử lý tình huống | khi nào phải làm gì, hồ sơ ở đâu, ai hỗ trợ, phần ngoài phạm vi xử lý ra sao? |
| Kỹ thuật/bên tích hợp | chọn thiết kế, xây/tích hợp và vận hành phần được giao | dữ kiện/đầu ra/hợp đồng là gì, ai cung cấp, lỗi/gửi lại được xử lý thế nào? |
| QA/người nghiệm thu | xác định chuẩn, thiết kế và thực hiện kiểm tra | yêu cầu/điều kiện nào cần kiểm chứng, expected từ đâu, quan sát gì và ở bản nào? |
| Người quyết định phạm vi/áp dụng | chọn bước tiếp trong quyền | phương án/bản/phạm vi nào, bằng chứng và điều kiện nào còn thiếu? |

Một người có thể giữ nhiều góc nhìn. Không suy người tham gia nghiệp vụ là người có quyền quyết định mọi phần. QA không tự tạo chính sách, kỹ thuật không tự quyết nghĩa FULL và BA không tự có quyền mở kênh chỉ vì tạo hồ sơ.

IIBA nhấn mạnh truyền đạt thông tin phân tích đúng lúc, theo hình thức/thuật ngữ phù hợp để các bên có hiểu biết chung. Bài dùng nguyên tắc này để chọn nội dung và cách trình bày theo người nhận. Xem [IIBA — Communicate Business Analysis Information](https://www.iiba.org/contentassets/c7acae5a90d447dea6c0567a393b9028/all-task-cards-elicitation-and-collaboration.pdf#page=4).

### 2.2. Cùng nội dung chuẩn, các góc nhìn khác nhau

Đề xuất giữ một nguồn quy tắc chính rồi trình bày các góc nhìn dẫn về nó. Nghiệp vụ có thể đọc hành trình và bảng ví dụ; kỹ thuật đọc hợp đồng và ranh giới; QA đọc điều kiện, expected và quan sát. Không viết lại ba ngưỡng riêng trong ba file rồi để mỗi nơi đổi một kiểu.

Một góc nhìn có thể lược chi tiết không phục vụ người nhận, nhưng không được làm mất điều kiện. Câu “từ 20 triệu là giám đốc” trong slide phải còn gắn điều kiện tiền hợp lệ/đủ chứng từ; nếu lược khiến người đọc chọn cấp cho phiếu thiếu thì không còn cùng nghĩa.

```text
Nhu cầu, nguồn và quy tắc dùng chung
├─ góc nhìn nghiệp vụ: hành trình, ví dụ, trách nhiệm
├─ góc nhìn kỹ thuật: dữ liệu, hợp đồng, trạng thái và ranh giới
└─ góc nhìn kiểm thử: nghĩa vụ, expected, ca và bằng chứng cần
```

Sơ đồ là cách tổ chức thông tin đề xuất, không phải ba bộ yêu cầu tách rời. Các bên có thể đọc chéo; người xây cần biết lý do, người nghiệp vụ cần hiểu giới hạn, QA cần nguồn độc lập.

### 2.3. Chọn mức chi tiết theo bước tiếp

Một hồ sơ để học với prototype có thể còn giả định về thực thi, nếu ghi rõ phần mô phỏng và câu hỏi. Hồ sơ để tích hợp thật cần nghĩa dữ kiện, hợp đồng, lỗi và trách nhiệm đủ rõ. Hồ sơ để cho phép áp dụng cần chính bản/phạm vi và bằng chứng phù hợp cơ chế quản trị.

Không dùng cùng một danh sách bắt buộc cho mọi bước. Cũng không lấy “Agile” hoặc “chỉ là MVP” làm lý do để bỏ tiền/chứng từ/cấp trong phần công việc thật được nhận. Có thể giảm đơn vị, loại hoặc kênh; phần vẫn nhận cần hành trình đủ điều kiện.

## 3. Chọn bộ nội dung, không sưu tập tên tài liệu

### 3.1. Phần lõi dùng chung đề xuất

| Nội dung lõi | Đủ để người nhận biết | Có thể nằm ở đâu |
|---|---|---|
| Nhu cầu, mục tiêu và phạm vi | ai cần làm việc gì, kết quả, phần loại trừ | một trang tổng quan hoặc item có liên kết |
| Nguồn và quyết định | quy tắc/giả định nào có căn cứ, bản/hiệu lực/quyền gì | danh mục nguồn/quyết định và vị trí cụ thể |
| Hành vi và dữ kiện có nghĩa | điều kiện, luồng, đầu ra, ngoại lệ, từ vựng | yêu cầu, mô hình, bảng hoặc hợp đồng đủ dùng |
| Ví dụ và tiêu chí chấp nhận | hành vi đúng/sai phân biệt được, expected có nguồn | bảng ca, ví dụ dùng chung hoặc mô tả cấu trúc |
| Trách nhiệm và ranh giới | ai cung cấp/nhận dữ kiện, tạo tác vụ và xử lý lỗi | luồng, bảng trách nhiệm/hợp đồng |
| Truy vết và trạng thái | quan hệ nguồn–yêu cầu–mô hình–ca, phần đã/chưa có | chỉ mục và liên kết trong công cụ |
| Câu hỏi/rủi ro còn mở | thiếu gì, chặn bước nào, ai theo dõi và bằng chứng cần | nhật ký có người nhận |
| Phiên bản/cách cập nhật | bộ nào đang xét, có thay đổi gì, tìm bản áp dụng ở đâu | manifest/mục lục và lịch sử |

“Có thể nằm ở đâu” là gợi ý. Không bắt mọi nội dung thành một file riêng, cũng không chép trùng nội dung đã có nguồn duy trì tốt. Một liên kết cần tới đúng bản/vị trí và người nhận mở được; một URL chung không chứng minh phần cụ thể được cung cấp.

### 3.2. Nội dung tăng thêm theo đặc điểm phạm vi

| Đặc điểm | Nội dung cần cân nhắc thêm | Vì sao |
|---|---|---|
| Nhiều người/bước bàn giao | quy trình/BPMN, vai trò, trạng thái và trách nhiệm | tránh hồ sơ/tác vụ không có người nhận |
| Nhiều điều kiện/quy tắc | bảng quyết định/DMN, nguồn và ví dụ biên | thấy chồng/thiếu điều kiện và chuẩn kết quả |
| API/sự kiện/nhập hàng loạt | hợp đồng kiểu/đơn vị, lỗi, định danh/gửi lại, trách nhiệm và đối soát | cùng logic riêng lẻ chưa chứng minh dữ kiện và tác động xuyên kênh |
| Tiền/trạng thái có tác động khó khôi phục | quy tắc tổng/số dư, lịch sử, nhất quán và ca trùng/đồng thời nếu thuộc phạm vi | phản hồi đúng chưa chứng minh tác động đúng |
| Nguồn mới hoặc dữ kiện mơ hồ | từ điển, ánh xạ, nguồn chuẩn, giả định và việc xác minh | tránh cùng tên trường nhưng khác nghĩa |
| Đổi hệ thống/phạm vi có hồ sơ cũ | bản áp dụng, chuyển tiếp, tra lịch sử và khôi phục | bản mới không tự xử lý công việc đang mở |
| Mục tiêu đo kết quả | định nghĩa mốc/tập, log, khóa, báo cáo và đường cơ sở phù hợp | không thể dựng lại dữ liệu chưa từng ghi bằng dashboard |
| Nhiều phương án/nhà cung cấp | tiêu chí, bằng chứng, khoảng trống, điều kiện và quyết định | tránh nhận định không có nguồn hoặc so không cùng chuẩn |

Đây là cách chọn theo nghĩa vụ/rủi ro, không là yêu cầu tự tạo mọi UML/BPMN/DMN hoặc tài liệu kiến trúc. Nếu một mô hình bảng/luồng đã biểu đạt đủ cho mục đích, không cần thêm sơ đồ khác chỉ để đủ tên. Nếu tổ chức có mẫu/hợp đồng bắt buộc thật, ghi nguồn đó và đáp ứng trong phạm vi.

### 3.3. Một thẻ chọn hồ sơ

Mẫu **đề xuất** trước bàn giao:

```text
packageId, phiên bản và bước tiếp:
người nhận/góc nhìn, công việc hoặc quyết định cần làm:
phạm vi sản phẩm, đơn vị, loại hồ sơ, kênh và phần loại trừ:
nguồn/quyết định hiện có và phần còn draft:
nội dung bắt buộc cho bước tiếp, lý do:
nội dung không cần hoặc để sau, căn cứ và điều kiện:
đối tượng/phiên bản/vị trí, người duy trì:
câu hỏi còn mở, người theo dõi, phần bị chặn:
cách người nhận kiểm tra hiểu và dùng được:
cách cập nhật, trách nhiệm và trạng thái bàn giao:
```

Hãy thử một người nhận cụ thể: “Từ bộ này, họ có thể giải thích kết quả 20000000/MISSING và biết tìm nguồn/bằng chứng ở đâu không?”. Nếu vẫn phải đoán, thêm/sửa nội dung thiếu. Nếu một tài liệu không phục vụ câu hỏi hoặc nghĩa vụ nào, xem có cần hay chỉ tạo công việc duy trì.

## 4. Tình huống chọn hồ sơ cho luồng phiếu

### 4.1. Dữ kiện bắt buộc

Dữ kiện giả lập được giao:

1. Kiểm tra số tiền là số nguyên dương theo đơn vị đồng trước tiên.
2. Nếu tiền hợp lệ nhưng thiếu chứng từ, trả lại bổ sung trước khi chọn cấp.
3. Với phiếu hợp lệ và đủ chứng từ: trưởng bộ phận duyệt dưới `20000000` đồng, giám đốc duyệt từ `20000000` đồng.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Đúng 20 triệu thuộc giám đốc. Không làm tròn phần lẻ để đi tiếp. Chọn cấp khác chỉ định cá nhân, phê duyệt xong hoặc thanh toán.

Trong bài, FULL nghĩa đã xác minh đủ theo danh mục áp dụng, không chỉ có tệp; MISSING nghĩa thiếu. UNKNOWN/rỗng/lỗi nguồn chưa được dữ kiện gốc quy định đầy đủ. Bài **đề xuất** giữ để xác minh và chưa chọn cấp, nhưng cách cụ thể cần người có trách nhiệm xác nhận khi áp dụng.

### 4.2. Phạm vi giả lập để chọn hồ sơ

Giả lập nhóm chuẩn bị một loại phiếu tại đơn vị A, có biểu mẫu và API. Chưa có tên người giữ vai trò, danh mục chứng từ, hợp đồng dữ liệu và quyết định hiệu lực thật. Nghiệp vụ cần xác nhận cách vận hành; kỹ thuật cần thiết kế/tích hợp; QA cần chuẩn và phạm vi kiểm tra.

Bộ `PKG-P@draft-1` là hồ sơ **đề xuất để phối hợp**, không là bản được cho phép mở cho khách hoặc bản đã kiểm chứng. Các mục chưa rõ phải được giữ để nhóm biết bước nào chưa được dùng bằng giả định.

Không có yêu cầu đổi ngưỡng hoặc bỏ điều kiện chứng từ. Nếu API chỉ trả hasAttachment, cần làm rõ nguồn kết quả xác minh; chưa tự ánh xạ true thành FULL để hồ sơ trông hoàn chỉnh.
## 5. Chỉ mục để biết bộ hồ sơ gồm những bản nào

### 5.1. Mục lục mẫu PKG-P

Các mã dưới đây là **đề xuất nhóm nội dung**, không phải tên file có thật hoặc danh sách bắt buộc cho mọi dự án. Có thể gộp nhiều nhóm trong một công cụ, nhưng cần giữ liên kết và người duy trì.

| Mã | Nội dung | Người dùng chính và việc tiếp | Trạng thái giả lập cần thể hiện |
|---|---|---|---|
| P00 | tổng quan, phạm vi, nguồn, quyết định và chỉ mục | cả ba bên biết mục tiêu, bản đang xét và phần loại trừ | bộ đang phối hợp, chưa là quyền triển khai |
| P01 | quy tắc, thuật ngữ, ví dụ/biên dùng chung | nghiệp vụ xác nhận nghĩa; kỹ thuật/QA có chuẩn độc lập | quy tắc mục 4.1 có nguồn; chi tiết FULL/hợp đồng thực cần xác nhận |
| P02 | hành trình, bổ sung/gửi lại, trạng thái và trách nhiệm | nghiệp vụ/vận hành/kỹ thuật biết đường đi và người nhận | danh mục, phân công, nhánh lỗi và chuyển tiếp còn câu hỏi |
| P03 | dữ liệu, hợp đồng biểu mẫu/API, nguồn và ranh giới hệ thống | kỹ thuật/bên tích hợp xây đúng nghĩa; QA chọn dữ liệu/lỗi | hợp đồng là đề xuất chưa được chứng minh; không dùng hasAttachment như FULL |
| P04 | yêu cầu/tiêu chí/ca, truy vết và bằng chứng cần | QA thiết kế, nghiệp vụ hiểu nghiệm thu, kỹ thuật hiểu nghĩa vụ | ca thiết kế, chưa có actual hoặc PASS |
| P05 | mốc/tập đo, log/đối soát và ví dụ báo cáo | dữ liệu/vận hành/QA tính và kiểm tra lại | mục tiêu đo có nguồn; định nghĩa chi tiết cần xác nhận |
| P06 | áp dụng, hồ sơ mở, hỗ trợ và khôi phục | vận hành/người thực hiện biết cơ chế cũ/mới và tác động | chưa có mốc hiệu lực/người thật; không tự chọn bản mới nhất |
| P07 | câu hỏi/phát hiện, lựa chọn, thay đổi và người nhận | mọi bên biết việc còn mở, phần bị chặn và cách cập nhật | mỗi mục có nguồn/người theo vai trò và điều kiện xem lại |

Chỉ mục thực tế cần dẫn tới đúng đối tượng/phiên bản/vị trí và có thể mở với quyền phù hợp công việc. Tránh để tên “P03” thay nội dung chưa tồn tại. Nếu chưa có hợp đồng, ghi chưa có và người/việc cần làm; không tạo một liên kết giả rồi báo đủ hồ sơ.

### 5.2. Nhận diện bản và trạng thái theo từng phần

Một manifest **đề xuất** có thể ghi:

```text
packageId@version, mục đích/bước tiếp và phạm vi:
artifactId → phiên bản/vị trí cụ thể → người duy trì
nguồn/quyết định áp dụng và trạng thái hiệu lực:
bản nào dùng cho biểu mẫu/API, mô hình/ca nào tương ứng:
nội dung đã xác nhận, nội dung draft và câu hỏi còn mở:
thay đổi so với gói trước, lý do và liên kết:
người nhận và trách nhiệm cập nhật:
```

Không cần mọi tài liệu có số phiên bản bằng nhau. P01@2 và P03@1.4 có thể cùng thuộc một bộ nếu được xác định là phù hợp; cần biết tổ hợp đó dùng cho bản/phạm vi nào. Không dùng “mới nhất” như liên kết duy nhất cho một bằng chứng lịch sử, vì nội dung đích có thể đổi sau.

Tách trạng thái nội dung, quyết định, thực hiện và kiểm chứng. Một mục được xác nhận về nghĩa chưa phải API đã xây; một gói được người nhận mở được chưa phải đã hiểu hoặc có quyền triển khai. Gói draft vẫn có thể bàn giao để học/làm rõ, với giới hạn dùng đúng.

### 5.3. Nguồn chính và bản xuất

Nếu cần slide cho nghiệp vụ hoặc PDF cho một bên tích hợp, ghi đó là góc nhìn/bản xuất của nguồn nào và phiên bản nào. Biết ai cập nhật hoặc đánh dấu bản cũ sau thay đổi. Không để slide giữ ngưỡng “đến 20 triệu” trong khi P01 đã sửa thành “dưới”.

Nếu dùng công cụ không cùng truy cập, chọn cách chia sẻ được người nhận dùng, giữ ID/phiên bản/phần loại trừ và đường phản hồi. Chỉ gửi thứ phù hợp nhiệm vụ; mẫu dữ liệu nên đủ nghĩa và nhận diện là giả lập khi dùng để minh họa. Không đánh đồng việc nhận một bản xuất với việc đã có nguồn/bằng chứng mới.

## 6. Góc nhìn nghiệp vụ: hành trình, quy tắc và trách nhiệm

### 6.1. Những nội dung nghiệp vụ cần đọc và xác nhận

Với PKG-P, nghiệp vụ cần biết mục tiêu, phạm vi loại phiếu/kênh, nguồn điều kiện và đường công việc. Các câu hỏi trọng yếu:

- điều gì là tiền hợp lệ, chứng từ đủ/thiếu và ai xác minh;
- người nộp nhận kết quả gì, bổ sung rồi gửi lại thế nào;
- khi nào phiếu mới được chọn cấp và đúng biên thuộc ai;
- cấp được ánh xạ tới người có quyền/được giao ở A thế nào;
- ai nhận hồ sơ chưa rõ/lỗi, ai hỗ trợ và đối soát;
- mốc nào đo đoạn chờ nào, dữ liệu nào giữ cho lần chọn cấp đầu;
- trường hợp ngoài phần mới/hồ sơ đang mở được ai xử lý.

Không cần nghiệp vụ đọc mọi chi tiết transport hoặc cấu hình triển khai để xác nhận ý nghĩa. Nhưng nếu một lựa chọn kỹ thuật thay trách nhiệm hoặc làm dữ kiện không còn đủ nghĩa, tác động đó phải được diễn đạt để họ xem, không giấu dưới câu “đây là kỹ thuật”.

### 6.2. Một sơ đồ khái niệm đủ để đối thoại

```mermaid
flowchart TD
    A[Tiếp nhận phiếu trong phạm vi] --> B{Tiền nguyên dương?}
    B -->|Không| C[Sai tiền, chưa chọn cấp]
    B -->|Có| D{Kết quả xác minh chứng từ}
    D -->|Thiếu| E[Trả bổ sung, chưa chọn cấp]
    D -->|Đã xác minh đủ| F{Tiền dưới 20000000?}
    D -->|Chưa rõ hoặc lỗi nguồn| G[Giữ để xác minh theo đề xuất cần xác nhận]
    F -->|Có| H[Trưởng bộ phận]
    F -->|Không| I[Giám đốc]
    H --> J[Người nhận theo phân công và hàng đợi]
    I --> J
    C --> K[Dấu vết kết quả]
    E --> K
    G --> K
    J --> K
```

Sơ đồ là mô hình khái niệm, không phải BPMN/DMN thực thi. Nhánh chưa rõ/lỗi là đề xuất cần xác nhận. Đường gửi lại và trách nhiệm cụ thể phải được mô tả trong P02; không bị bỏ vì hình gọn. Nếu dùng BPMN chi tiết hơn, cần biểu đạt đúng người/sự kiện/bàn giao, không chỉ đổi ký hiệu của cùng một hình.

Tác vụ ở J chưa có nghĩa phê duyệt xong. Cần nguồn phân công/quyền để người nhận thực sự có thể xử lý. Ngưỡng không trả lời tên người hoặc cơ chế thay thế khi họ vắng.

### 6.3. Ví dụ đọc được cho mọi bên

| Dữ kiện | Kết quả chuẩn theo bài hoặc đề xuất gắn nhãn |
|---|---|
| -100/MISSING | sai tiền trước, chưa có cấp |
| 12500000.50/FULL | không nguyên đồng, không làm tròn, chưa có cấp |
| 12000000/MISSING | bổ sung, cấp rỗng, chưa tạo việc duyệt |
| 20000000/MISSING | bổ sung, chưa chọn giám đốc |
| 19999999/FULL | trưởng bộ phận |
| 20000000/FULL và 20000001/FULL | giám đốc |
| có tệp nhưng chưa xác minh đủ | chưa tự là FULL; cần nguồn/cách xác minh |
| 12000000/UNKNOWN | theo đề xuất giữ để xác minh, chưa cấp; chuẩn cụ thể cần xác nhận |

Một bộ ví dụ có nguồn giúp người nghiệp vụ xác nhận nghĩa, kỹ thuật hiểu điều kiện và QA tạo kiểm tra. Đây là expected thiết kế, chưa có actual. Không được yêu cầu nghiệp vụ xác nhận mọi chi tiết chưa có như thể chúng đã là dữ kiện của bài.

## 7. Góc nhìn kỹ thuật: hợp đồng và ranh giới đủ rõ để thực hiện

### 7.1. Dữ kiện có nghĩa trước khi chọn cấu trúc lưu trữ

Từ cùng quy tắc P01, P03 cần làm rõ các đối tượng **đề xuất**:

| Dữ kiện | Nghĩa cần thống nhất | Câu hỏi còn phải trả lời |
|---|---|---|
| mã phiếu/lần nộp/yêu cầu | nối đúng ý định và lịch sử | phạm vi duy nhất, gửi lại giữ mã gì, cùng mã khác nội dung xử lý thế nào? |
| số tiền theo đồng | nguyên dương trước các bước tiếp | kiểu dữ liệu, miền/giới hạn và báo thiếu/sai theo hợp đồng, không làm tròn |
| trạng thái chứng từ | thiếu hoặc đã xác minh đủ theo danh mục | nguồn/người xác minh, phiên bản, dữ kiện cũ hoặc lỗi được nhận diện ra sao? |
| kết quả tiếp nhận | sai tiền, bổ sung, đủ điều kiện hoặc nhánh chưa rõ được xác nhận | mã/thông điệp, điều được/không được tạo và cách người gọi phân biệt lỗi kỹ thuật |
| cấp/vai trò/người nhận | ba khái niệm liên quan nhưng khác nhau | ánh xạ A, quyền, thời điểm thay đổi và trách nhiệm bàn giao |
| mốc và phiên bản | ghi lại điều đã áp dụng, phục vụ đối soát | nguồn sự kiện, múi giờ, khóa nối, không ghi đè cấp lần đầu/mốc cũ |

Không có một schema đầy đủ sẵn trong dữ kiện bài. Bảng này giúp người xây biết cần xác nhận gì; không tự quy định database, engine DMN hoặc kiểu serialization cho mọi hệ thống. Kỹ thuật có thể chọn cấu trúc phù hợp trong quyền thiết kế, nhưng nghĩa nghiệp vụ/đầu ra phải giữ.

### 7.2. Hợp đồng hành vi của kênh

Với API, cần thống nhất ít nhất những phần ảnh hưởng kết quả:

- dữ kiện nào do người gọi gửi, dữ kiện nào phải lấy/xác minh từ nguồn đáng tin theo thiết kế;
- kiểm tra tiền, chứng từ và chọn cấp được áp dụng ở đâu để mọi đường thuộc phạm vi giữ đúng thứ tự;
- phản hồi nghiệp vụ, dữ kiện chưa rõ và lỗi kỹ thuật khác nhau thế nào;
- kết quả bổ sung/sai tiền có cấp rỗng và không tạo tác vụ duyệt trái điều kiện;
- định danh/gửi lại, cùng nội dung/khác nội dung, trạng thái xử lý chưa rõ và tác động phải tránh lặp;
- trách nhiệm giữa tiếp nhận, xác minh, chọn cấp, tạo tác vụ và báo cáo;
- phiên bản, thời điểm áp dụng, tương thích và chuyển tiếp nếu có nhiều kênh/bản.

Không chỉ ghi “API dùng chung bảng ngưỡng nên giống biểu mẫu”. Adapter có thể đổi kiểu/đơn vị, ánh xạ hasAttachment sai nghĩa hoặc tạo tác vụ trước khi đủ. Một mô hình quyết định được dùng chung chưa chứng minh các đường gọi đều đúng.

Nếu người gọi tự gửi FULL, hợp đồng phải làm rõ nó có phải nguồn xác minh được chấp nhận hay chỉ là dữ kiện chưa được xác nhận. Bài không trao quyền cho bất cứ người gọi nào tự chứng nhận đủ bằng một trường. Nếu chưa có nguồn/cơ chế phù hợp, ghi phần phụ thuộc chưa dùng, lựa chọn bổ sung nguồn/người xác minh và người cần quyết định.

### 7.3. Lựa chọn thiết kế và câu hỏi cần trả lại

Không để mỗi câu hỏi kỹ thuật đều phải do BA quyết. Người xây có thể chọn thiết kế trong quyền, nêu ảnh hưởng, rủi ro và cách kiểm chứng. Các quyết định ảnh hưởng nghĩa dữ kiện, quy tắc, quyền, vận hành hoặc hợp đồng nhiều bên cần đúng nguồn/chủ thể tương ứng.

P03 có thể liên kết quyết định kỹ thuật, prototype/POC và phần chưa rõ. Mock cho phép xây/thử theo hợp đồng dự kiến; nó chưa chứng minh nguồn thật hoặc trạng thái lỗi thực. Không gọi nhánh dựa trên mock đã đủ cho hồ sơ thật.

Với tác động bất đồng bộ, nêu nơi quan sát, khóa và điều kiện/thời hạn đối soát theo hợp đồng. Không tự đặt số giây chung hoặc suy không có tác vụ từ việc chưa thấy ngay sau phản hồi. Người vận hành/QA cần thông tin đó để phân biệt đang chờ, đã lỗi và chưa đủ bằng chứng.

## 8. Góc nhìn QA: chuẩn, phạm vi và bằng chứng

### 8.1. Tiêu chí chấp nhận khác kết quả kiểm thử

P04 cần cho QA biết hành vi nào được mong đợi và nguồn nào làm chuẩn. Nó có thể chứa ca thiết kế trước khi có phần mềm, nhưng phải ghi chưa chạy/chưa có actual. Không điền PASS vì nghiệp vụ đã đồng ý bảng ví dụ.

Một dạng bảng **đề xuất**:

```text
requirementId@version → source/decision → khía cạnh cần kiểm chứng
testCaseId@version → bối cảnh/dữ kiện → expected và điều không được xảy ra
lớp kiểm tra/quan sát → dữ liệu/môi trường cần → câu hỏi/phụ thuộc
khi thực hiện: runId/build/kênh/time → actual/evidence → kết luận/giới hạn
```

Ca có thể kiểm tra nhiều yêu cầu và một yêu cầu có thể cần nhiều ca/lớp. Giữ các khía cạnh để không coi “có ID test” là đủ bao phủ. Test expected sai vẫn có thể xanh; chuẩn phải độc lập với actual và có nguồn/phiên bản rõ.

### 8.2. Những ca và tầng cần cân nhắc cho PKG-P

| Khía cạnh | Ca/quan sát đề xuất | Kết luận phải giới hạn |
|---|---|---|
| Tiền nguyên dương trước | 0, âm kèm thiếu chứng từ, tiền lẻ, thiếu theo hợp đồng | kết quả/loại lỗi/dấu vết phải đủ chứng minh nghĩa vụ; cấp rỗng riêng lẻ chưa luôn phân biệt thứ tự |
| Chứng từ trước cấp | 12000000/MISSING và 20000000/MISSING | phản hồi, cấp và tác vụ nhất quán; nhãn giao diện chưa đủ |
| Ngưỡng | 19999999, 20000000, 20000001 với FULL có nghĩa rõ | test hàm chỉ chứng minh hàm trong điều kiện đã chạy |
| Nguồn/adapter | có tệp nhưng chưa đủ/chưa kiểm tra, lỗi/UNKNOWN | chuẩn nhánh chưa rõ cần xác nhận, không tự coi đủ |
| Gửi lại/trạng thái | cùng yêu cầu theo hợp đồng, thay dữ kiện, lỗi phản hồi nếu thuộc phạm vi | không tạo tác động trùng; giữ liên kết/lịch sử theo thiết kế |
| Tác vụ/người nhận | phiếu đủ điều kiện và ánh xạ đúng A; phiếu chưa đủ không tạo việc duyệt | nguồn phân công/quyền và quan sát tác vụ phù hợp |
| Báo cáo | chờ đã kết thúc/còn mở/chưa rõ, sai cấp lần đầu/log thiếu | cần log gốc/khóa/truy vấn, không chỉ phép tính trên bảng giả |

Phạm vi dữ liệu/kênh/tải và yêu cầu chất lượng cần được xác nhận. Không tự gọi bộ này phủ mọi miền hoặc mọi phiên bản. Nếu có ca bị chặn do thiếu chuẩn/nguồn, ghi người nhận và phần ảnh hưởng thay vì gán expected theo chương trình hiện tại.

### 8.3. Nghiệp vụ cùng đọc chuẩn, QA chọn cách kiểm chứng

Nghiệp vụ có thể đọc ca 20000000/MISSING và xác nhận chưa chọn giám đốc; kỹ thuật giúp xác định nơi quan sát tác vụ; QA thiết kế/check dữ liệu và bằng chứng. Cùng chịu trách nhiệm hiểu hành vi, không đẩy tất cả tới QA cuối kỳ.

Kiểm thử sản phẩm, UAT và quyết định cho phép áp dụng có thể dùng chung một phần bằng chứng nhưng có mục đích khác. Cần chốt tiêu chí, đối tượng/bản/phạm vi và quyền của từng phần; nhãn “nghiệm thu” không tự là bằng chứng mọi điều kiện đã đạt hoặc mọi kênh được mở.
## 9. Chọn nội dung đo lường ngay khi mục tiêu cần nó

### 9.1. Hồ sơ chỉ số phải nối được tới dữ liệu gốc

Vì dữ kiện bài yêu cầu đo chờ/sai cấp, P05 không chỉ là ảnh dashboard dự kiến. Cần định nghĩa, tập hồ sơ, mốc, nguồn, khóa đối soát, phần dữ liệu thiếu và ca tính chuẩn. Có thể chưa làm dashboard nâng cao nếu một báo cáo tối thiểu đã đáp ứng công việc; dữ liệu mốc/cấp lần đầu vẫn cần được giữ từ lúc sử dụng.

Bảng chỉ số **đề xuất**:

```text
metricId và câu hỏi/quyết định cần hỗ trợ:
định nghĩa, đơn vị, mẫu số/tập và phần loại trừ:
mốc đầu/cuối, múi giờ, trạng thái còn mở/chưa rõ:
nguồn sự kiện/dữ liệu, khóa và phiên bản áp dụng:
cách xử lý log thiếu, dữ kiện đổi, sửa kết quả và mẫu số 0:
người xác nhận nghĩa, người thu/tính/đối soát:
ví dụ expected, truy vấn/báo cáo nếu có và bằng chứng thực:
giới hạn so sánh/suy rộng và đường cơ sở nếu cần đánh giá cải thiện:
```

Chi tiết này là đề xuất cần xác nhận, không tự có đầy đủ từ câu “đo chờ”. Người nghiệp vụ cần biết chỉ số có giúp ra quyết định; kỹ thuật/dữ liệu cần nguồn mốc/khóa; QA cần tính lại được và phân biệt thiếu dữ liệu với kết quả 0.

### 9.2. Chờ đã kết thúc và tuổi mở

Định nghĩa **đề xuất** cho hàng đợi cấp duyệt:

```text
Chờ đã kết thúc = bắt đầu xử lý tại cấp duyệt − vào hàng đợi cấp duyệt
Tuổi mở tại báo cáo = mốc báo cáo − vào hàng đợi cấp duyệt
```

Hàng đợi cấp duyệt bắt đầu sau tiền/chứng từ đạt. Bắt đầu xử lý khác phê duyệt xong. Chờ tiếp nhận/xác minh/bổ sung cần chỉ số riêng có mốc rõ nếu muốn đo.

Ví dụ **giả lập độc lập**, cùng ngày/múi giờ:

| Ca | Dữ kiện | Kết quả đề xuất |
|---|---|---|
| W1 | vào hàng đợi 08:00, bắt đầu xử lý 08:30 | chờ đã kết thúc 30 phút |
| W2 | vào 08:10, được xác nhận còn chờ tại 11:00 | tuổi mở 170 phút; chưa có chờ đã kết thúc |
| W3 | thiếu mốc bắt đầu và chưa rõ trạng thái | cần xác minh, chưa tự coi mở/chờ 0 |

Không gán W2 bằng 0 trong trung bình chờ đã kết thúc hoặc trộn 170/30 như cùng đại lượng. Hồ sơ bàn giao cần nêu số ca/trạng thái và mốc báo cáo đi cùng chỉ số. Một công thức đúng chưa chứng minh sự kiện beginTime của hệ thống là bắt đầu xử lý; phải xác nhận nghĩa và đối soát mẫu.

### 9.3. Sai cấp lần đầu, log thiếu và lỗi tiếp nhận

Định nghĩa **đề xuất**:

```text
Tỷ lệ sai cấp lần đầu =
  phiếu tiền hợp lệ, đủ chứng từ chọn sai cấp ngay lần đầu
  / phiếu tiền hợp lệ, đủ chứng từ đã định tuyến lần đầu × 100%
```

Sửa sau không xóa lần đầu. Thay dữ kiện hợp lệ cần lịch sử để phân biệt với lỗi trên cùng dữ kiện. Phiếu sai tiền/thiếu chứng từ vẫn chọn cấp là vi phạm tiếp nhận riêng, phải báo nếu có dù ngoài mẫu số đủ điều kiện này. Mẫu số 0 là chưa có dữ liệu phù hợp, không tự 0%.

Tập **hoàn toàn giả lập** có 100 phiếu duy nhất tại lần tiếp nhận đang xét: 10 sai tiền chặn, 20 tiền hợp lệ thiếu chứng từ trả bổ sung, 70 hợp lệ đủ chứng từ. Trong 70 có 68 log cấp lần đầu: 67 đúng và 1 sai; 2 phiếu thiếu log chưa biết cấp thực.

```text
Sai cấp quan sát được = 1/68 × 100% ≈ 1.47%
Bao phủ log cấp lần đầu = 68/70 × 100% ≈ 97.14%
Tỷ lệ sai cấp toàn 70 = chưa xác định từ dữ liệu này
```

Không dùng 1/70 như hai phiếu thiếu log đều đúng, không chia lỗi này cho tổng 100. 97.14% là kết quả phép tính, không phải ngưỡng chấp nhận. Một ca sai và hai log thiếu cần đối soát, xác định nguyên nhân/phần ảnh hưởng và xử lý; nhiều ca khác đúng không bù điều kiện bắt buộc.

P05 phải giữ định nghĩa/expected như trên nếu được xác nhận, còn báo cáo thực cần actual/log/truy vấn/bản/kênh. Không tự lấy tập giả này làm bằng chứng một pilot đã đạt. Muốn nói thay đổi giảm chờ/sai cấp còn cần đường cơ sở/đối chứng phù hợp và xem cơ cấu phiếu, lưu lượng, nhân sự, hỗ trợ cùng yếu tố khác.

## 10. Bàn giao để người nhận có thể tiếp tục cộng tác

### 10.1. Thực hiện một walkthrough theo công việc

Không chỉ giới thiệu số trang. Có thể chọn một ca và cho ba góc nhìn diễn giải:

1. Nghiệp vụ mô tả 20000000/MISSING phải trả bổ sung và người nộp làm gì tiếp.
2. Kỹ thuật chỉ ra dữ kiện/nguồn, kết quả, điều kiện không tạo tác vụ và ranh giới chịu trách nhiệm.
3. QA nêu expected từ nguồn, lớp quan sát, dữ liệu cần và giới hạn kết luận nếu chưa xem tác vụ.
4. Cả nhóm xác định P01–P07 nào trả lời được, câu hỏi nào còn thiếu và ai nhận.

Tiếp tục với 20000000/FULL để làm rõ giám đốc/cá nhân/người nhận, rồi ca tiền âm/lẻ và nguồn chưa rõ. Cách diễn giải lại cho biết hiểu biết còn khác nhau ở đâu; nó chưa thay actual kiểm thử hoặc xác nhận mọi tài liệu đều đúng.

Có thể bàn giao/làm rõ bất đồng bộ nếu nội dung và trao đổi đủ dùng. Khi có điểm khác nhau quan trọng, dùng phiên tập trung vào câu hỏi đó. Không bắt mọi nhóm chờ cùng một cuộc họp nếu việc đã đủ rõ trong quyền.

### 10.2. Điều kiện “dùng được cho bước tiếp”

Các điều kiện **đề xuất**:

- người nhận tìm/mở được đúng bản và biết nội dung chính/nguồn nào;
- họ biết phạm vi, mục đích và điều kiện áp dụng, không dùng draft như bản đã triển khai;
- quy tắc/ví dụ giữ cùng nghĩa, các liên kết cần thiết kiểm tra được;
- dữ kiện/hợp đồng và trách nhiệm đủ cho phần việc họ nhận;
- câu hỏi còn mở có người theo dõi và ảnh hưởng rõ, phần bị chặn chưa được dùng bằng giả định;
- biết thế nào là hoàn thành phần việc và bằng chứng cần;
- biết trả câu hỏi/cập nhật/phát hiện về đâu, ai duy trì hồ sơ.

Không cần hết mọi câu hỏi tương lai để bàn giao một phần học/thiết kế. Nhưng thiếu nghĩa FULL không thể bị ghi “để sau” rồi dùng để chọn cấp thật. Người nhận có thể bắt đầu phần độc lập trong môi trường/phạm vi phù hợp; phần phụ thuộc cần được làm rõ trước bước liên quan.

Nếu có ký nhận theo cơ chế tổ chức, ghi nó xác nhận nhận tài liệu, hiểu nội dung, chấp nhận nghĩa hay cho phép bước nào. Không suy từ ký nhận ra quyền phát hành hoặc thực thi đã đạt. Khi công việc thường lệ đã được giao rõ, tiếp tục trong quyền đó; không tạo thêm cổng xin phép từng cập nhật liên kết/chính tả.

### 10.3. Nhật ký câu hỏi và phát hiện sau bàn giao

Mỗi mục nên ghi **đề xuất**:

```text
issueId / nội dung hoặc quan hệ đang thiếu:
package/artifact@version và vị trí:
nguồn/ví dụ, điều đã biết/chưa rõ:
ảnh hưởng và phần công việc phụ thuộc:
người theo dõi, nguồn/người cần xác nhận hoặc quyết định:
hành động, điểm xem lại và bằng chứng đóng:
liên kết bản sửa/ca/quyết định, trạng thái và giới hạn:
```

Lập trình viên phát hiện nguồn chỉ có hasAttachment là thông tin cần quay lại nghiệp vụ/bên nguồn, hợp đồng, ca và P07. Không tự đổi thành FULL cho xong việc. QA thấy expected biên sai cần giữ nguồn và sửa theo chuẩn; không chép actual thành expected. Người nghiệp vụ đổi danh mục cần có nguồn/hiệu lực và xem ảnh hưởng tới dữ kiện, luồng, ca, báo cáo.

“Đã có câu trả lời” chưa có nghĩa các đối tượng đã cập nhật. “Tác giả báo sửa” chưa bằng đã kiểm tra lại. Khi đóng, nêu đã giải quyết phần nào và còn bước gì, tránh một chữ Done khiến người khác tưởng hệ thống đã được chứng minh đúng.

### 10.4. Cập nhật bộ hồ sơ theo khác biệt

Khi thay đổi được chọn hoặc có phát hiện mới:

1. Nhận diện bản và phần thêm/sửa/bỏ/giữ.
2. Truy từ nguồn/yêu cầu tới mô hình, hợp đồng, ca, log/hướng dẫn và người nhận.
3. Xác nhận những liên quan thiếu trong danh mục; không thấy link chưa chứng minh không ảnh hưởng.
4. Cập nhật nguồn chính, manifest và góc nhìn/bản xuất theo phạm vi; giữ lịch sử.
5. Nêu bằng chứng cũ dùng lại được tới đâu, phần cần kiểm tra bổ sung và người nhận.
6. Thông tin cho đúng bên về việc họ cần làm, không chỉ gửi lại toàn bộ file không có khác biệt.

Không cần mọi số phiên bản tăng đồng loạt hoặc mọi thay đổi kéo theo review toàn bộ. Cần tổ hợp bản tương ứng và lý do giữ/sửa. Nếu có nhiều nhánh sửa, hợp nhất được văn bản chưa chứng minh nghĩa thống nhất; đối chiếu các điều kiện và ca liên quan.

### 10.5. Chuyển tiếp và tác động đã tạo

P06 cần biết hồ sơ mới, đang xác minh, trả bổ sung, đủ điều kiện đang chờ/đang xử lý, đã kết thúc và ngoài phần mới dùng bản/cơ chế nào. Mốc chọn bản là quyết định nghiệp vụ/phạm vi cần xác nhận, không tự dùng ngày sửa file hoặc bản mới nhất cho mọi hồ sơ.

Giữ định danh/lần nộp, dữ kiện áp dụng, cấp lần đầu, mốc và người chịu trách nhiệm. Đổi tiền khi bổ sung cần đánh giá lại tiền rồi chứng từ rồi cấp theo bản/dữ kiện được xác nhận; không xóa lịch sử để khớp kết quả mới. Đổi cấp đúng do dữ kiện mới khác sai cấp trên cùng dữ kiện.

Chạy lại để so sánh khác chạy lại tạo tác vụ. Việc thực thi lại cần cơ chế định danh/đối soát và quyền phù hợp để tránh tác động trùng. Quay lại mã/cấu hình không tự thu hồi tác vụ, thông báo, tiền hoặc dữ liệu đã ghi; người có trách nhiệm cần xác định phần ảnh hưởng và khắc phục theo trạng thái thực. Không tự xóa lịch sử hoặc tắt mọi phần không liên quan.

Chỉ kết thúc một nguồn/cơ chế cũ khi hồ sơ còn mở, luồng ngoài phạm vi, lịch sử và hỗ trợ có phương án. Nếu bộ hồ sơ không nói tới các phần đó mà thay đổi thật có chúng, người nhận chưa đủ thông tin để tự đoán cách chuyển tiếp.

## 11. Chọn hồ sơ trong các ca độc lập

Các ca dưới đây độc lập với PKG-P và với nhau. Mã/cách chọn nội dung bổ sung là **đề xuất giả lập**, không phải bộ hồ sơ đã được bàn giao thật.

### 11.1. Hoàn tiền: ít màn hình vẫn cần quy tắc ý định và bằng chứng tiền

Đơn hàng `900000` đồng có hai lần hoàn `300000` và `200000`, yêu cầu thứ hai gửi trùng. Mong đợi tổng hoàn `500000`, còn `400000`; gửi lại không tạo lần hoàn thứ ba.

Nghiệp vụ cần vòng đời, quy tắc số dư/ý định và ngoại lệ. Kỹ thuật cần định danh mã/nội dung, kết quả đã ghi, trạng thái chưa rõ và trách nhiệm nguồn ghi tiền. QA cần ca gửi lại/mất phản hồi, expected và bằng chứng chỉ một lần ghi tiền cho ý định lặp. Cùng số tiền chưa đủ nhận diện trùng; cùng mã khác nội dung cần hành vi được xác nhận.

Một bộ chỉ có nút hoàn tiền và mô tả phản hồi thành công chưa đủ. Số dư trên màn hình chưa chứng minh nguồn tiền không ghi lần hai. Có thể hoãn tra cứu/cảnh báo nâng cao nếu đối soát/hỗ trợ tối thiểu phù hợp; không mở kênh có replay còn ghi tiền hai lần. Ví dụ không thực hiện hoàn tiền thật.

### 11.2. Fit-Gap: hồ sơ chứng minh nhận định cho đúng hai CRM

Bài Fit-Gap so sánh **hai phương án CRM**, đặt tên giả lập CRM-A/CRM-B. Bộ phối hợp cần cùng tập nhu cầu/tiêu chí, nghĩa fit/gap, phiên bản/cấu hình, nhận định, bằng chứng và khoảng trống/chưa rõ. Nếu có tích hợp, cần tình huống/dữ liệu và cách kiểm chứng, không chỉ bảng tính điểm hoặc slide demo.

Nghiệp vụ xác nhận nhu cầu/giới hạn; kỹ thuật làm rõ cấu hình/mở rộng/tích hợp; người kiểm tra đối chiếu bằng chứng cùng chuẩn. Chưa có dữ liệu đáp ứng/chi phí thì chưa chọn bên thắng. Một hành trình không chứng minh toàn bộ CRM; không sửa nhu cầu theo phương án ưa thích. Hai CRM này độc lập với ba hồ sơ nhà cung cấp ở ca sau.

### 11.3. Nhà cung cấp: bộ điều kiện và bộ điểm có quan hệ nhưng khác bước

Có **ba hồ sơ riêng, độc lập với Fit-Gap**. Bên chưa chứng minh đủ điều kiện phải bị loại trước chấm. Giả lập NCC-1/NCC-3 đã chứng minh đủ, NCC-2 chưa chứng minh một điều kiện.

Bộ hồ sơ cần nguồn điều kiện/bằng chứng/hiệu lực, kết luận từng lần xét, tập được chấm, tiêu chí/trọng số/điểm nếu có, lý do và lịch sử. Nghiệp vụ/chuyên gia xác nhận điều kiện theo quyền; người xây công cụ hiểu thứ tự lọc → chấm; QA có ca chưa chứng minh không được điểm/giá bù.

Ở trạng thái giả lập này chỉ NCC-1/NCC-3 vào chấm; chưa có điểm/trọng số nên chưa xếp hai bên đó. Nếu cho phép bổ sung/xét lại, giữ lần xét và nguồn/kết luận mới, không ghi đè lịch sử. Chưa chứng minh một lần không nghĩa mãi mãi không thể đáp ứng.

### 11.4. API giao hàng: hợp đồng ngữ nghĩa và chuỗi đối soát

Đối soát sự kiện sai thứ tự, trùng hoặc thất lạc theo mã vận đơn và mã sự kiện. Giả lập nguồn xác nhận thứ tự nghiệp vụ `E1 → E2 → E3` cho `WB001`, đích nhận `E1, E3, E3, E2`.

Có bốn lần nhận, ba khóa duy nhất `(mã vận đơn, mã sự kiện)`; E3 trùng, E2 muộn. Bộ hồ sơ cần nghĩa trạng thái/sự kiện, hợp đồng mã/thứ tự/kỳ vọng/thời hạn, lưu vết/áp dụng/đối soát, ranh giới nguồn–đích và ca chuỗi có expected/bằng chứng tác động.

Không suy thứ tự nghiệp vụ từ tên mã hoặc mạng nhận; không cập nhật lùi vì E2 cũ nhận sau. Cùng khóa khác nội dung cần xử lý xung đột. Chưa thấy E2 ngay sau E3 chưa đủ gọi mất; cần tập kỳ vọng và thời hạn đối soát được thỏa thuận. Sau chuỗi E2 đã đến, mã rỗng trong bản nhận khác sự kiện không đến.

Có thể giữ lịch sử bốn lần nhận để điều tra đồng thời chỉ một tác động cho cùng sự kiện theo thiết kế được xác nhận. Đặc tả đúng trên giấy chưa chứng minh actual hoặc mọi nguồn; khi đổi nguồn/chuyển lịch sử cần phiên bản, liên kết và trách nhiệm để không tạo tác động lần hai.
## 12. Bài tập thực hành

Làm các đề trước khi đọc phần tự đối chiếu tại mục 13. Những cấu hình/báo cáo bổ sung đều giả lập. Không cần tạo mọi loại file trong một dự án thật; mục tiêu là chọn nội dung đủ cho bước tiếp và giải thích căn cứ.

### Bài 1 — Chọn theo người nhận, không theo tên file

Giả lập có bộ hồ sơ gồm slide 30 trang, sơ đồ luồng và một bảng ca. Slide nói “từ 20 triệu là giám đốc” không nhắc chứng từ; sơ đồ dùng FULL nhưng chưa có từ điển/nguồn; bảng ca chưa ghi expected hoặc phiên bản. Nhóm cho rằng đã có đủ BRD, BPMN và test list nên có thể bàn giao.

Hãy:

1. Xác định nghiệp vụ, kỹ thuật và QA cần làm gì tiếp từ bộ đó.
2. Chỉ ra thông tin thiếu/sai và tác động tới từng bên, không chỉ yêu cầu thêm tên tài liệu.
3. Đề xuất lõi dùng chung và góc nhìn theo từng người nhận.
4. Chọn một nội dung không nhất thiết phải tạo thành file riêng và một nội dung không được lùi khi mở luồng.
5. Viết một câu kiểm tra người nhận hiểu đúng bằng ví dụ 20000000/MISSING.

Không lấy số trang hoặc một chữ ký nhận làm bằng chứng quy tắc/thực thi đã đúng.

### Bài 2 — Lập chỉ mục PKG-P dùng được

Dùng phạm vi tại mục 4.2. Lập chỉ mục gọn gồm đối tượng/vị trí, phiên bản/trạng thái, người duy trì theo vai trò, người nhận/công việc, nguồn/liên kết và câu hỏi còn mở. Cần bao gồm nhu cầu/phạm vi, quy tắc/luồng, dữ liệu/API, ca, đo và vận hành.

Nêu rõ:

- phần nào có nguồn từ dữ kiện bài, phần nào là đề xuất cần xác nhận;
- nội dung nào có thể gộp hoặc tham chiếu thay sao chép;
- thế nào là một tổ hợp phiên bản phù hợp, có bắt số phiên bản mọi phần bằng nhau không;
- trạng thái nào cho phép bắt đầu học/thiết kế và phần nào chưa được dùng cho hồ sơ thật;
- cách xử lý một slide xuất từ nguồn cũ sau khi nguồn đã thay.

Không dùng mã tài liệu như một liên kết tới nội dung chưa tồn tại hoặc tự điền tên/ngày thiếu dữ kiện.

### Bài 3 — Ba góc nhìn trên cùng một tình huống

Dùng ba ca độc lập: `-100/MISSING`, `20000000/MISSING`, `20000000/FULL`. Với mỗi ca, viết:

```text
nghiệp vụ: hành vi, việc người dùng/người nhận cần làm và nguồn
kỹ thuật: dữ kiện/nguồn/hợp đồng/ranh giới và tác động được hoặc không được có
QA: expected, lớp quan sát, dữ liệu và bằng chứng cần
câu hỏi còn mở, người theo dõi và phần bị chặn
```

Bổ sung một ca hasAttachment=true nhưng chưa xác minh đủ. Phân biệt cấp với cá nhân và phê duyệt xong. Nêu vì sao test hàm hoặc ảnh giao diện chưa đủ cho kết luận toàn luồng, đặc biệt nếu tác vụ bất đồng bộ.

### Bài 4 — Chọn hồ sơ đo để kiểm tra lại được

Tập giả lập 100 phiếu tại lần tiếp nhận đang xét: 10 sai tiền chặn, 20 tiền hợp lệ thiếu chứng từ trả bổ sung, 70 hợp lệ đủ chứng từ. Trong 70 có 68 log cấp lần đầu: 67 đúng/1 sai; 2 thiếu log chưa xác định cấp thực.

Ví dụ chờ riêng cùng ngày/múi giờ: W1 vào 08:00/bắt đầu 08:30; W2 vào 08:10/được xác nhận còn chờ tại 11:00; W3 thiếu cả mốc bắt đầu và trạng thái.

Hãy:

1. Tính sai cấp quan sát được và bao phủ log; tỷ lệ toàn 70 đã biết chưa?
2. Tính các đại lượng chờ phù hợp và nêu phần chưa rõ.
3. Liệt kê nội dung P05 cần để nghiệp vụ, dữ liệu/kỹ thuật và QA dùng được, gồm nguồn mốc/tập/khóa/ca.
4. Phản bác câu “chỉ cần bàn giao dashboard, log để sau và hai ca thiếu coi đúng”.
5. Nêu bằng chứng thực cần ngoài phép tính trên bảng giả và giới hạn kết luận giá trị/mở rộng.

### Bài 5 — Bàn giao rồi có phát hiện/thay đổi

Sau khi gửi PKG-P@draft-1:

- kỹ thuật báo nguồn chỉ có hasAttachment;
- QA thấy expected đúng 20 triệu bị ghi trưởng bộ phận trong một bản xuất;
- nghiệp vụ đề nghị thêm B, chưa có bằng chứng danh mục/vai trò giống A;
- vận hành chưa có cách xử lý hồ sơ trả bổ sung trước mốc mới;
- một người muốn mọi việc tự dùng bản mới nhất và phát lại tác vụ để đồng bộ.

Hãy lập nhật ký có vị trí/bản, nguồn, ảnh hưởng, hành động, người nhận theo vai trò và bằng chứng đóng. Nêu các mục cần cập nhật hoặc giữ, phần có thể tiếp tục độc lập và phần chưa được mở. Giải thích cách thông tin cho người nhận về khác biệt, quản lý bản cũ và xử lý tác động đã tạo mà không tự xóa dữ liệu/reset mốc.

### Bài 6 — Chọn bộ hồ sơ cho các ca độc lập

| Ca | Dữ kiện | Việc cần làm |
|---|---|---|
| Hoàn tiền | đơn 900000, hai lần hoàn 300000/200000, yêu cầu thứ hai gửi trùng | chọn phần chung và góc nhìn nghiệp vụ/kỹ thuật/QA; giữ kết quả và bằng chứng chống ghi thêm |
| Fit-Gap | hai CRM, chưa có dữ liệu đáp ứng/chi phí | chọn nhu cầu/tiêu chí/nhận định/bằng chứng/phần chưa rõ cho phép so có nghĩa |
| Nhà cung cấp | ba hồ sơ riêng, giả lập hai đủ bằng chứng/một chưa chứng minh | chọn bộ điều kiện/bằng chứng/lần xét/tập chấm và ca không cho điểm bù |
| API giao hàng | WB001 nhận E1, E3, E3, E2; nguồn giả lập xác nhận E1 → E2 → E3 | chọn hợp đồng/ngữ nghĩa/khóa/chuỗi/trách nhiệm và bằng chứng đối soát |

Với mỗi ca, nêu một phần có thể giản lược hoặc để sau có điều kiện, một phần không được bỏ trong phạm vi dùng và một kết luận chưa được phép. Giữ hai CRM độc lập với ba hồ sơ nhà cung cấp.

## 13. Tự đối chiếu

### Bài 1

Nghiệp vụ cần xác nhận hành trình/quy tắc/nghĩa và trách nhiệm; kỹ thuật cần dữ kiện/hợp đồng/đầu ra/ngoại lệ/ranh giới để thực hiện; QA cần nguồn, expected, phạm vi và quan sát để thiết kế/kiểm tra. Bộ đang có không đáp ứng chỉ bằng tên file.

Slide thiếu điều kiện tiền/chứng từ, sơ đồ thiếu nghĩa nguồn FULL, bảng ca thiếu chuẩn/phiên bản. Điều đó khiến một bên có thể cho phiếu thiếu từ 20 triệu đi giám đốc, bên khác dùng có tệp thay đủ, QA không có chuẩn độc lập. Sửa cùng một nguồn rồi liên kết/góc nhìn, không viết ba quy tắc riêng.

Lõi có thể là tổng quan/nguồn/quy tắc/thuật ngữ, luồng, dữ kiện/hợp đồng, ví dụ/ca, trách nhiệm, câu hỏi và phiên bản. Một bảng quy tắc/ca hoặc nhật ký có thể ở cùng công cụ, không nhất thiết file riêng. Kiểm tra nguyên dương/chứng từ trước cấp và dữ liệu cần cho mục tiêu đo không được bỏ khi mở luồng tương ứng. Dashboard nâng cao có thể để sau nếu báo cáo tối thiểu đã đủ.

Một câu kiểm tra hiểu: “Với 20000000 hợp lệ nhưng thiếu chứng từ, anh/chị dự kiến hành vi nào, tác vụ nào không được tạo và nguồn/ca ở đâu trong bộ?”. Đáp án đúng là bổ sung, chưa chọn cấp/tạo việc duyệt; lời diễn giải cho thấy hiểu trong phạm vi, chưa chứng minh actual đã chạy đúng.

### Bài 2

Có thể dùng P00–P07 hoặc ít nhóm hơn, miễn bao đủ công việc và liên kết có nghĩa. Mỗi dòng phải có vị trí thật hoặc trạng thái chưa có/cần tạo, không chỉ tên tài liệu. Người duy trì/nhận theo vai trò khi chưa có tên/ngày; không tự có quyền tổ chức chỉ từ chức danh.

Nguồn bài đã cho tiền nguyên dương trước, thiếu bổ sung trước cấp, ngưỡng dưới/từ 20 triệu và mục tiêu đo. Phạm vi A/biểu mẫu/API, danh mục, phân công, hợp đồng, nhánh UNKNOWN/lỗi, mốc/tập chi tiết là giả lập/đề xuất cần xác nhận. Giữ nhãn để không coi toàn bộ gói draft đã có hiệu lực.

Có thể dùng chung nguồn/quy tắc và các góc nhìn/liên kết; bảng quyết định không cần xuất thành ba bản độc lập. Các số phiên bản có thể khác nếu tổ hợp được nhận diện và phù hợp. Gói draft dùng cho học/làm rõ hoặc phần thiết kế đủ căn cứ; phần phụ thuộc nguồn FULL chưa đủ nghĩa chưa được dùng chọn cấp thật.

Bản xuất cũ cần trạng thái/phiên bản và liên kết nguồn mới, biết ai thay/thu hồi khỏi nơi dùng hiện tại theo cơ chế phù hợp. Giữ lịch sử khi cần cho hồ sơ/lần chạy cũ; không để hai bản cùng gọi mới nhất, cũng không xóa để che khác biệt. Đã gửi/mở được/đã hiểu/đã có quyền áp dụng là các trạng thái khác nhau.

### Bài 3

| Ca | Nghĩa dùng chung và phần cần bàn giao |
|---|---|
| -100/MISSING | sai tiền trước, chưa cấp. Nghiệp vụ biết cần sửa tiền; kỹ thuật có hợp đồng/thứ tự/loại kết quả; QA cần dấu vết/kết quả/tác động đủ phân biệt nghĩa vụ, không chỉ cấp rỗng. |
| 20000000/MISSING | bổ sung, chưa cấp/chưa tạo việc duyệt. Cần ai xác minh, hướng dẫn bổ sung/gửi lại, dữ kiện và phản hồi; QA quan sát cả tác vụ theo khóa và điều kiện hoàn tất. |
| 20000000/FULL | giám đốc khi FULL có nghĩa đã xác minh đủ. Cần nguồn đủ/danh mục, ánh xạ vai trò/người nhận có quyền, mốc và cấp lần đầu; chọn cấp chưa là phê duyệt xong. |
| hasAttachment=true, chưa xác minh | chưa tự là FULL. Cần nghiệp vụ/bên nguồn xác nhận nghĩa/cơ chế, kỹ thuật/QA/vận hành xem hợp đồng/nhánh/trách nhiệm; chưa dùng giá trị mặc định để đi cấp. |

Test hàm giúp chứng minh logic trong điều kiện của lần chạy, chưa có nguồn/adapter/kênh/tác vụ. Ảnh bổ sung cũng chưa chứng minh không có việc phía sau. Với bất đồng bộ, cần nơi/khóa/điều kiện/thời hạn quan sát theo hợp đồng, không tự nhìn ngay rồi kết luận. Ca lỗi/bị chặn/chưa xong ghi đúng trạng thái, không gọi nghiệp vụ đã chặn đúng.

Các câu hỏi về loại dữ liệu, mã lỗi, UNKNOWN, định danh và người nhận cần nguồn/trách nhiệm theo phạm vi, không tự có đáp án đầy đủ từ quy tắc bài. Phần độc lập đủ rõ có thể tiếp tục trong môi trường phù hợp; phần bị chặn phải hiện trong P07 và manifest.

### Bài 4

Sai cấp quan sát được `1/68×100%≈1.47%`; bao phủ log `68/70×100%≈97.14%`. Hai phiếu chưa rõ nên chưa có tỷ lệ toàn 70, không dùng 1/70 hoặc 1/100. Hai nhóm 10/20 là kết quả tiếp nhận riêng; vi phạm tiếp nhận nếu có vẫn phải báo. Mẫu số 0 là chưa có dữ liệu phù hợp, không tự 0%.

W1 chờ đã kết thúc 30 phút. W2 tuổi mở 170 phút tại 11:00, chưa có chờ đã kết thúc. W3 chưa rõ, cần xác minh; không tự ghi mở/chờ 0. Không trộn các đại lượng; cần số ca/trạng thái/phạm vi/múi giờ/mốc báo cáo.

P05 cần câu hỏi/quyết định của chỉ số, định nghĩa/tập/mẫu số, mốc và nghĩa sự kiện, nguồn/khóa/phiên bản, cách giữ lần đầu/thay dữ kiện/log thiếu, người xác nhận/thu/tính/đối soát, ca/dữ liệu chuẩn và truy vấn/báo cáo tương ứng. Mốc vào hàng đợi cấp duyệt ở sau tiền/chứng từ đạt; chờ đoạn khác đặt riêng, bắt đầu xử lý khác phê duyệt xong.

Dashboard không tạo lại dữ liệu chưa giữ; có thể hoãn trình bày nâng cao, không hoãn mốc cần thiết. Log thiếu chưa là đúng. Cần đối soát ca sai/hai log thiếu và phần ảnh hưởng, không tự đoán nguyên nhân hoặc cho phép sai vì tỷ lệ nhỏ. Bằng chứng thực gồm dữ kiện/phiên bản/kênh, cấp thực/tác vụ/sự kiện, khóa nối và số tính lại; bảng giả chỉ là expected. Đánh giá cải thiện/mở rộng cần bằng chứng, điều kiện và phạm vi phù hợp, không suy nhân quả từ một tỷ lệ hoặc 97.14% như ngưỡng chuẩn.

### Bài 5

| Phát hiện/đề nghị | Hướng xử lý |
|---|---|
| Nguồn hasAttachment | giữ câu hỏi nghĩa FULL và phần phụ thuộc; nghiệp vụ/bên nguồn xác nhận, xem lựa chọn nguồn/người xác minh đủ nghĩa. Cập nhật P01–P04/P07 cùng log/tập nếu ảnh hưởng. |
| Expected sai trong bản xuất | sửa theo nguồn giám đốc, quản lý phiên bản/nguồn/bản sao và kiểm tra liên quan; không đổi chuẩn theo actual hoặc che lịch sử. |
| Thêm B | là mở phạm vi chưa được gói A tự bao phủ; cần nhu cầu, danh mục, vai trò/quyền, hợp đồng/hỗ trợ và bằng chứng của B. |
| Chưa có chuyển tiếp bổ sung | bổ sung P02/P06/P07 về mã/lần nộp, mốc/bản áp dụng, dữ kiện, người nhận và đối soát. |
| Phát lại mọi tác vụ/reset bản | phân biệt so sánh và thực thi; chưa thực hiện bằng giả định. Cần quyền/định danh/tác động và lịch sử, không tự dùng bản mới nhất hoặc reset mốc/cấp lần đầu. |

Giữ người nhận theo vai trò, vị trí/bản, ảnh hưởng, hành động và bằng chứng đóng. Phần kiểm tra tiền/biên, mô hình độc lập hoặc việc học có thể tiếp tục trong phạm vi phù hợp; phần nguồn chưa đủ/cơ chế mới chưa được chọn không được gọi đã mở. Nếu đã có actual sai, cần đối soát và khắc phục trong quyền theo trạng thái thực; quay lại mã không tự thu hồi tác động.

Thông tin cập nhật nêu thay gì/giữ gì, phiên bản, phần người nhận cần làm và câu hỏi còn mở, không chỉ gửi cả thư mục lại. Có thể dùng lại bằng chứng cũ khi có phân tích khác biệt/căn cứ; không đổi nhãn bản cũ thành mới hoặc yêu cầu mọi sửa chữ lặp toàn bộ quy trình nếu quyền đã cho phép xử lý nhẹ.

### Bài 6

| Ca | Tự đối chiếu |
|---|---|
| Hoàn tiền | giữ hai ý định hợp lệ tổng 500000/còn 400000. Chung là vòng đời/quy tắc/số dư; kỹ thuật cần mã/nội dung/kết quả/lịch sử/nguồn tiền; QA cần replay/mất phản hồi và một lần ghi tiền. Có thể để tra cứu/cảnh báo nâng cao sau nếu tối thiểu đủ, không bỏ chống ghi thêm khi nhận gửi lại; chưa kết luận từ màn hình/HTTP. |
| Fit-Gap | hai CRM cùng nhu cầu/tiêu chí/phiên bản và nhận định có bằng chứng. Có thể giới hạn một hành trình đủ trả lời câu hỏi rồi ghi phần chưa xét; không bỏ nhu cầu quan trọng chỉ để một bên đáp ứng. Chưa có dữ liệu đáp ứng/chi phí thì chưa chọn bên thắng, một demo chưa chứng minh toàn bộ. |
| Nhà cung cấp | ba hồ sơ độc lập; nguồn điều kiện/bằng chứng/lần xét/tập chấm phải rõ trước điểm. Có thể dùng bảng chung thay nhiều file nếu truy được; không để giá/điểm bù điều kiện. Chỉ hai đã chứng minh đủ vào chấm, chưa có điểm/trọng số thì chưa xếp; bổ sung/xét lại giữ lịch sử theo cơ chế cho phép. |
| API giao hàng | 4 lần nhận/3 khóa duy nhất, E3 trùng/E2 muộn theo giả định nguồn. Hồ sơ cần ngữ nghĩa/thứ tự/kỳ vọng/thời hạn, khóa, lưu vết/áp dụng/đối soát và trách nhiệm. Có thể giới hạn một nguồn, không bỏ điều kiện của nguồn đó; chưa thấy E2 ngay chưa đủ gọi mất, sau chuỗi E2 đã đến. Không coi một vận đơn chứng minh mọi nguồn. |

## 14. Những lỗi khiến bàn giao nhiều nhưng người nhận vẫn phải đoán

| Lỗi | Điều chỉnh đề xuất |
|---|---|
| Chọn theo số trang/tên BRD, SRS hoặc sơ đồ | bắt đầu từ người nhận, bước tiếp và nghĩa vụ phải làm được |
| Ba bên có ba bản quy tắc riêng | dùng nguồn chung và các góc nhìn dẫn về đúng bản |
| Chỉ gửi file, không có mục lục/phiên bản | có manifest, vị trí, trạng thái, phạm vi và người duy trì |
| Mã tài liệu thay nội dung chưa có | ghi chưa có/cần làm và người nhận, không tạo cảm giác đủ hồ sơ |
| Có tệp tự thành FULL | giữ nghĩa xác minh, nguồn và nhánh chưa rõ/lỗi được xác nhận |
| Bảng ngưỡng đúng được coi mọi kênh đúng | xem hợp đồng/adapter/thứ tự/tác vụ/log trong phạm vi |
| Tiêu chí/ca thiết kế được điền PASS | giữ expected riêng, actual/evidence/bản/lần chạy riêng |
| Dashboard thay dữ liệu/định nghĩa | giữ mốc/tập/khóa/log/ca và cách đối soát từ đầu |
| Câu hỏi mở không có người nhận/ảnh hưởng | ghi nguồn cần, phần bị chặn, hành động và điều kiện xem lại |
| Ký nhận được coi là mọi quyền đã có | nói rõ nhận/hiểu/xác nhận nghĩa/chọn phạm vi/áp dụng là phần nào |
| Bàn giao là hết cộng tác | có đường trả phát hiện, cập nhật nguồn/liên kết và trách nhiệm duy trì |
| Chỉ sửa nguồn gốc, quên bản xuất | quản lý slide/PDF/trợ giúp và lịch sử theo bản tương ứng |
| Bản mới tự áp mọi hồ sơ, phát lại để đồng bộ | chốt chuyển tiếp/định danh/người nhận, phân biệt so sánh với thực thi |
| Thiếu log thành đúng, ca mở thành chờ 0 | báo số chưa rõ/bao phủ/tuổi mở, đối soát nguồn đáng tin |

Bộ hồ sơ phù hợp cho phép người nhận tiếp tục công việc mà biết nguồn, điều kiện, bản và giới hạn. BA chọn đủ nội dung cho nghiệp vụ, kỹ thuật và kiểm thử, giữ chúng nối với cùng ý định và cập nhật qua phản hồi để bàn giao tạo hiểu biết chung có thể sử dụng.
