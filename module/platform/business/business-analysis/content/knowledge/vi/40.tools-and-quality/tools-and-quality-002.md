# Tổ chức kho tài liệu, glossary và danh mục quy tắc dùng chung

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Thiết kế một kho tài liệu để người dùng tìm đúng bản đang áp dụng, không chỉ tìm được một tệp có tên gần đúng.
- Tạo glossary có định nghĩa, phạm vi và chủ sở hữu rõ ràng.
- Lập danh mục quy tắc nghiệp vụ có mã ổn định, phiên bản, nguồn và liên kết kiểm chứng.
- Kiểm soát thay đổi khi một thuật ngữ hoặc quy tắc được dùng trong nhiều yêu cầu, mô hình và hệ thống.

Trong công việc Business Analysis, kết quả khảo sát thường đi qua nhiều hình thức: ghi chép phỏng vấn, quy trình BPMN, bảng quyết định DMN, đặc tả yêu cầu, truy vấn đối soát và kịch bản nghiệm thu. Nếu mỗi tài liệu tự định nghĩa lại “phiếu hợp lệ” hay tự ghi một ngưỡng duyệt, nhóm có thể triển khai những hành vi khác nhau dù đều nói rằng mình làm theo tài liệu.

Chất lượng kho tài liệu được thể hiện qua khả năng trả lời bốn câu hỏi: **đang nói đến khái niệm nào, quy tắc nào có hiệu lực, ai có quyền xác nhận và thay đổi đó ảnh hưởng đến đâu?**

## 1. Ba thành phần có vai trò khác nhau

| Thành phần | Câu hỏi chính | Nội dung tiêu biểu |
|---|---|---|
| Kho tài liệu | Tài liệu nào tồn tại, nằm ở đâu, bản nào đang dùng? | Chỉ mục, phân loại, trạng thái, quyền truy cập, baseline |
| Glossary, tức bảng thuật ngữ | Từ này có nghĩa gì trong phạm vi nào? | Thuật ngữ chuẩn, từ đồng nghĩa, định nghĩa, ví dụ, chủ sở hữu |
| Danh mục quy tắc nghiệp vụ | Trong điều kiện nào thì phải làm gì hoặc được phép làm gì? | Điều kiện, kết quả, ngoại lệ, thứ tự áp dụng, nguồn, phiên bản |

Ba thành phần liên kết với nhau nhưng không thay thế nhau.

- Glossary giải thích “số tiền đề nghị” là đại lượng nào; quy tắc xác định giá trị nào của đại lượng đó được chấp nhận.
- Quy trình chỉ ra hoạt động kiểm tra chứng từ diễn ra ở đâu; danh mục quy tắc chỉ ra khi nào cần trả phiếu để bổ sung.
- Đặc tả hệ thống giải thích cách nhập và kiểm tra dữ liệu; danh mục quy tắc giữ ý nghĩa nghiệp vụ để các hệ thống cùng tham chiếu.
- Kịch bản nghiệm thu chứng minh kết quả mong đợi; không phải nơi duy nhất lưu chính sách duyệt.

Một lỗi phổ biến là dùng tên tệp như bằng chứng về hiệu lực. Tệp “quy-trinh-final-v3-moi-nhat” vẫn có thể là bản chưa được duyệt. Hiệu lực cần được quản lý bằng metadata và quyết định phê duyệt, không suy từ tên gọi.

## 2. Thiết kế kho theo cách người dùng tìm việc

### 2.1. Chọn cách phân loại chính

Có thể phân loại theo miền nghiệp vụ, sản phẩm, quy trình hoặc dự án. Với kho dùng lâu dài, nên tách tài sản nghiệp vụ có thể tái sử dụng khỏi tài liệu tạm của một đợt thay đổi.

Ví dụ cấu trúc minh họa:

```text
Kho-BA/
  00-chi-muc/
    danh-muc-tai-lieu
    huong-dan-su-dung-kho
  10-nghiep-vu-dung-chung/
    glossary/
    business-rules/
    metric-dictionary/
  20-quy-trinh/
    de-nghi-chi/
      hien-trang/
      muc-tieu/
  30-thay-doi/
    CR-017/
      khao-sat/
      yeu-cau/
      quyet-dinh/
      nghiem-thu/
  90-ban-phat-hanh/
    baseline-BL-EXP-01/
```

Đây là ví dụ tổ chức logic, không bắt buộc phải dùng thư mục vật lý. Một wiki hoặc công cụ quản lý yêu cầu có thể biểu diễn cùng cấu trúc bằng trang, nhãn và quan hệ.

Không cần thêm nhiều tầng thư mục nếu chỉ có vài tài liệu. Một chỉ mục tốt cùng các bộ lọc thường hữu ích hơn một cây thư mục sâu mà chỉ người tạo ra nó hiểu.

### 2.2. Tạo chỉ mục làm cửa vào

Chỉ mục không chép lại toàn bộ nội dung. Nó giúp chọn đúng tài liệu và biết mức độ tin cậy của tài liệu đó.

| Trường | Ý nghĩa |
|---|---|
| Mã tài liệu | Định danh ổn định, ví dụ DOC-EXP-004 |
| Tên và loại | Quy trình, đặc tả, glossary, quyết định, biên bản |
| Miền và phạm vi | Đề nghị chi nội bộ, không bao gồm hoàn tiền khách hàng |
| Chủ sở hữu | Vai trò chịu trách nhiệm về tính đúng của nội dung |
| Người duy trì | Người hoặc nhóm thực hiện cập nhật |
| Trạng thái | Nháp, đang rà soát, đã duyệt, đã thay thế, ngừng áp dụng |
| Phiên bản và hiệu lực | Bản nào, từ khi nào, điều kiện áp dụng nào |
| Vị trí chuẩn | Liên kết đến bản được quản lý |
| Quan hệ | Thay thế bản nào, thuộc baseline nào, dùng quy tắc nào |
| Phân loại truy cập | Ai được đọc, đề xuất sửa, sửa và phê duyệt |

Một tài liệu “đã duyệt” có thể chỉ có hiệu lực trong tương lai. Một tài liệu “đã thay thế” vẫn cần được tìm lại để giải thích giao dịch cũ. Vì vậy, **trạng thái phê duyệt**, **khoảng hiệu lực** và **tình trạng thay thế** không nên bị gộp thành một nhãn mơ hồ.

### 2.3. Phân biệt mã, tên và vị trí

- **Mã** nhận diện đối tượng: BR-EXP-004.
- **Tên** giúp người đọc hiểu nhanh: Chọn cấp duyệt cho phiếu đủ điều kiện.
- **Vị trí** cho biết nơi lưu: một trang hoặc tệp cụ thể.

Đổi tên hoặc chuyển thư mục không nên làm đổi mã nghiệp vụ. Không tái sử dụng mã của quy tắc đã ngừng áp dụng cho một quy tắc khác. Khi liên kết bị đổi, cập nhật chỉ mục hoặc duy trì đường dẫn chuyển tiếp nếu công cụ hỗ trợ.

Trong kho lớn, thêm tiền tố miền giúp tránh trùng nghĩa. “Đã duyệt” của phiếu chi và “đã duyệt” của hồ sơ nhà cung cấp không đương nhiên là cùng một trạng thái.

## 3. Tạo glossary có thể dùng để ra quyết định

### 3.1. Một định nghĩa tốt phải phân biệt được

Định nghĩa cần giúp hai người phân loại cùng một trường hợp theo cùng cách. Tránh:

> Phiếu hợp lệ là phiếu có thông tin hợp lệ.

Câu này không đưa ra tiêu chí nào. Trong tình huống giả lập xuyên suốt bài, quy tắc yêu cầu kiểm tra số tiền trước, sau đó mới kiểm tra chứng từ. Vì vậy nên đặt tên chính xác như “phiếu hợp lệ về số tiền”, thay vì dùng “hợp lệ” cho mọi điều kiện.

Mẫu glossary:

| Trường | Ví dụ minh họa |
|---|---|
| Mã thuật ngữ | TERM-EXP-001 |
| Thuật ngữ chuẩn | Số tiền đề nghị |
| Định nghĩa | Số tiền trên phiếu đề nghị chi đang được xét |
| Phạm vi | Đề nghị chi nội bộ trong tình huống học tập |
| Đơn vị và biểu diễn | Đồng Việt Nam; số nguyên trong dữ liệu bài tập |
| Tên đồng nghĩa | Giá trị đề nghị chi |
| Từ dễ nhầm | Số tiền đã được duyệt, số tiền đã thanh toán |
| Ví dụ và phản ví dụ | 19.999.999 đồng là giá trị nguyên; 100,5 đồng không phải số nguyên |
| Chủ sở hữu nội dung | Vai trò phụ trách nghiệp vụ tài chính |
| Quan hệ | BR-EXP-001, trường dữ liệu amount_vnd |
| Trạng thái, phiên bản | Nháp v1 để rà soát trong bài tập |

Quy tắc “phải là số nguyên dương” thuộc danh mục quy tắc, không nên chỉ ẩn trong ô định nghĩa. Định nghĩa xác định đại lượng; quy tắc xác định tập giá trị được phép.

### 3.2. Chuẩn hóa những từ dễ gây lỗi

Bảng thuật ngữ tối thiểu cho tình huống đề nghị chi:

| Mã | Thuật ngữ chuẩn | Định nghĩa trong tình huống |
|---|---|---|
| TERM-EXP-001 | Số tiền đề nghị | Giá trị của phiếu đang xét, tính bằng đồng Việt Nam |
| TERM-EXP-002 | Phiếu hợp lệ về số tiền | Phiếu có số tiền đề nghị là số nguyên lớn hơn 0 |
| TERM-EXP-003 | Phiếu đủ chứng từ | Phiếu đã đáp ứng danh sách chứng từ bắt buộc do nghiệp vụ xác nhận |
| TERM-EXP-004 | Trả bổ sung chứng từ | Kết quả yêu cầu người gửi bổ sung; chưa chọn cấp duyệt |
| TERM-EXP-005 | Cấp duyệt được chọn | Vai trò được phân công xét duyệt sau khi phiếu qua hai kiểm tra đầu vào |
| TERM-EXP-006 | Duyệt phiếu | Quyết định chấp thuận của người có thẩm quyền; khác với việc chọn người duyệt |

Danh sách chứng từ cụ thể chưa được cung cấp. Trong bài tập, dùng cờ “đủ/thiếu chứng từ” đã được xác định sẵn. Khi làm dự án thật, BA phải liên kết đến danh sách chứng từ được chủ sở hữu nghiệp vụ xác nhận, không tự suy rằng chỉ cần có một tệp đính kèm là đủ.

Nhận diện được khác biệt giữa “chọn cấp duyệt” và “đã được duyệt” giúp tránh một lỗi thiết kế quan trọng: hệ thống phân công cho giám đốc không có nghĩa là giám đốc đã chấp thuận phiếu.

### 3.3. Quản lý đồng nghĩa và khác nghĩa

Có ba trường hợp thường gặp:

1. **Hai tên, một nghĩa:** “giá trị đề nghị chi” và “số tiền đề nghị”. Giữ một tên chuẩn, các tên còn lại là bí danh tìm kiếm.
2. **Một tên, nhiều nghĩa:** “khách hàng hoạt động” có thể được Sales và Finance xác định khác nhau. Ghi rõ phạm vi và điều kiện, không ép gộp khi nghiệp vụ thực sự khác.
3. **Khái niệm mới chỉ gần giống:** một dự án thêm “phiếu sẵn sàng trình duyệt”. Nếu nghĩa là vừa hợp lệ về số tiền vừa đủ chứng từ, phải định nghĩa rõ quan hệ; không âm thầm thay định nghĩa của “phiếu hợp lệ về số tiền”.

Khi chưa thống nhất được, đánh dấu “đang tranh luận”, ghi các cách hiểu và người cần quyết định. Đừng công bố một định nghĩa tạm như thể đã được toàn bộ tổ chức chấp nhận.

Glossary nghiệp vụ cũng không thay thế từ điển dữ liệu. Glossary nói “cấp duyệt được chọn” nghĩa là gì; từ điển dữ liệu có thể mô tả cột lưu cấp duyệt, kiểu dữ liệu, giá trị rỗng và mã enum. Hai tài sản cần liên kết, không nhập làm một.

## 4. Lập danh mục quy tắc nghiệp vụ dùng chung

### 4.1. Quy tắc phải có đủ điều kiện và kết quả

Một quy tắc tốt trả lời được:

- Áp dụng cho đối tượng và phạm vi nào?
- Điều kiện nào cần đúng?
- Kết quả hoặc ràng buộc là gì?
- Kiểm tra trước hay sau điều gì?
- Có ngoại lệ được xác nhận nào không?
- Ai sở hữu và căn cứ vào đâu?
- Bằng cách nào biết hệ thống thực hiện đúng?

Mẫu một mục quy tắc:

```yaml
id: BR-EXP-003
name: Chọn trưởng bộ phận cho phiếu dưới ngưỡng
scope: Phiếu đề nghị chi nội bộ trong bài tập
version: 1
status: Draft
owner_role: Chủ sở hữu chính sách đề nghị chi
statement: >
  Nếu phiếu hợp lệ về số tiền, đủ chứng từ và có số tiền
  dưới 20.000.000 đồng, chọn trưởng bộ phận làm cấp duyệt.
preconditions:
  - BR-EXP-001 đạt
  - Đủ chứng từ theo TERM-EXP-003
result: Chọn cấp duyệt là trưởng bộ phận
source: Dữ kiện giả lập của bài học
exceptions: Không có ngoại lệ được cung cấp trong bài tập
depends_on:
  - BR-EXP-001
  - BR-EXP-002
used_by:
  - REQ-EXP-ROUTE
verified_by:
  - TC-EXP-03
```

Mẫu trên là nội dung minh họa, không phải định dạng bắt buộc của công cụ. Nếu công cụ không có trường quan hệ, có thể dùng bảng liên kết.

“Không có ngoại lệ được cung cấp” chỉ mô tả dữ kiện hiện có. Trong một dự án thực, không được tự đổi nó thành kết luận “nghiệp vụ tuyệt đối không có ngoại lệ”.

### 4.2. Tách các quy tắc có trách nhiệm riêng

Dữ kiện giả lập:

- Số tiền phải là số nguyên dương.
- Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung trước khi chọn cấp duyệt.
- Với phiếu hợp lệ và đủ chứng từ, trưởng bộ phận duyệt dưới 20 triệu đồng, giám đốc duyệt từ 20 triệu đồng.

Danh mục minh họa:

| Mã | Điều kiện | Kết quả | Thứ tự và quan hệ |
|---|---|---|---|
| BR-EXP-001 | Số tiền không phải số nguyên dương | Không cho chuyển sang chọn cấp duyệt; yêu cầu sửa số tiền | Kiểm tra đầu tiên |
| BR-EXP-002 | Số tiền hợp lệ và thiếu chứng từ | Trả bổ sung chứng từ; chưa chọn cấp duyệt | Sau khi qua BR-EXP-001 |
| BR-EXP-003 | Số tiền hợp lệ, đủ chứng từ và dưới 20.000.000 đồng | Chọn trưởng bộ phận | Sau hai kiểm tra đầu vào |
| BR-EXP-004 | Số tiền hợp lệ, đủ chứng từ và từ 20.000.000 đồng | Chọn giám đốc | Sau hai kiểm tra đầu vào |

“Yêu cầu sửa số tiền” ở đây là cách biểu đạt kết quả kiểm tra không đạt trong bài học; hình thức giao diện hoặc trạng thái lưu trữ cụ thể cần được đặc tả riêng khi triển khai.

Có hai ranh giới dễ bị bỏ sót:

- **20.000.000 đồng thuộc giám đốc**, không thuộc trưởng bộ phận.
- **25.000.000 đồng nhưng thiếu chứng từ vẫn phải trả bổ sung**, không chọn giám đốc ngay.

Đừng chỉ lưu hai hàng phân cấp duyệt rồi để từng hệ thống tự hiểu khi nào được gọi bảng đó. Danh mục cần thể hiện các điều kiện đầu vào và quan hệ phụ thuộc, dù chúng được triển khai bằng kiểm tra riêng.

### 4.3. Liên kết với BPMN, DMN và yêu cầu

Một chuỗi truy vết có thể là:

```text
Nguồn dữ kiện
  → BR-EXP-001..004
  → Quy trình BPMN: kiểm tra và phân công
  → Quyết định DMN: xác định kết quả xử lý
  → REQ-EXP-ROUTE: hệ thống thực thi quyết định
  → TC-EXP-01..07: bằng chứng kiểm thử
  → Chỉ số sau thay đổi: thời gian chờ, tỷ lệ sai cấp
```

BPMN thể hiện các bước và nhánh. DMN biểu diễn logic quyết định. Danh mục quy tắc cho biết ý nghĩa, nguồn, người sở hữu và lịch sử của logic đó.

Nếu một bảng DMN là nơi chỉnh sửa chính thức của logic, danh mục nên trỏ đến bảng và phiên bản đã duyệt. Không tạo thêm một bảng quy tắc có thể chỉnh sửa độc lập ở nơi khác. Có thể xuất bản bản đọc để người dùng tra cứu, nhưng phải ghi đó là bản dẫn xuất và liên kết về bản chuẩn.

Ngược lại, nếu danh mục là nơi biên soạn quy tắc, khi cập nhật cần kiểm tra các mô hình và cấu hình thực thi liên quan. “Cùng mã quy tắc” chưa đủ nếu mô hình đang dùng phiên bản cũ.

## 5. Dùng chung mà không tạo nhiều bản sự thật

### 5.1. Chọn nơi chịu trách nhiệm cho từng loại nội dung

Một nguồn chuẩn không có nghĩa là mọi thứ nằm trong một tệp khổng lồ. Nó có nghĩa là với mỗi đối tượng, nhóm biết nơi nào được quyền thay đổi nội dung đó.

| Đối tượng | Nơi quản lý chuẩn minh họa | Nơi sử dụng |
|---|---|---|
| Định nghĩa thuật ngữ | Glossary | Đặc tả, hướng dẫn, báo cáo |
| Chính sách và điều kiện duyệt | Danh mục quy tắc hoặc mô hình quyết định được chỉ định | Workflow, DMN, kiểm thử |
| Luồng hoạt động | Mô hình quy trình | Đào tạo, thiết kế vận hành |
| Cấu trúc trường dữ liệu | Từ điển dữ liệu hoặc hợp đồng dữ liệu | API, SQL, tích hợp |
| Cách tính chỉ số | Từ điển chỉ số | Dashboard, đánh giá sau thay đổi |
| Quyết định thay đổi | Nhật ký quyết định | Phân tích tác động, giải thích lịch sử |

Khi cần ghi lại ngưỡng duyệt trong đặc tả để tiện đọc, đánh dấu rõ nó tham chiếu BR-EXP-003/004 phiên bản nào. Bản sao để đọc không được trở thành nơi sửa chính sách thứ hai.

### 5.2. Giữ đường truy vết hai chiều

Từ một quy tắc phải tìm được các nơi sử dụng; từ một yêu cầu phải tìm được các quy tắc chi phối nó.

| Đối tượng nguồn | Quan hệ | Đối tượng đích |
|---|---|---|
| TERM-EXP-002 | được dùng trong | BR-EXP-001..004 |
| BR-EXP-003 v1 | được thực thi bởi | REQ-EXP-ROUTE v1 |
| BR-EXP-004 v1 | được kiểm tra bởi | TC-EXP-04 |
| DOC-EXP-PROCESS v1 | thuộc | BL-EXP-01 |
| BL-EXP-01 | chứa đúng phiên bản | Bộ glossary, quy tắc, mô hình, yêu cầu và kiểm thử của đợt |

Baseline là tập hợp các phiên bản được đóng băng để cùng được xem xét hoặc phát hành. Nó không chỉ là một thư mục “bản cuối”. Manifest của baseline cần ghi đúng mã và phiên bản từng tài sản.

Liên kết “bản mới nhất” hữu ích cho tra cứu hiện tại. Liên kết theo phiên bản là thứ cần dùng để tái hiện một đợt nghiệm thu cũ. Có thể duy trì cả hai, nhưng phải làm rõ mục đích.

## 6. Quản trị thay đổi và trách nhiệm

### 6.1. Phân vai tối thiểu

| Vai trò | Trách nhiệm |
|---|---|
| Chủ sở hữu nghiệp vụ | Xác nhận ý nghĩa thuật ngữ và chính sách trong phạm vi được giao |
| Người duy trì kho | Giữ cấu trúc, metadata, liên kết và quy ước nhất quán |
| BA phụ trách thay đổi | Thu thập bằng chứng, phát hiện mâu thuẫn, phân tích tác động và đề xuất cập nhật |
| Nhóm thực thi | Xác nhận khả năng triển khai và cập nhật thiết kế, cấu hình hoặc mã liên quan |
| Nhóm kiểm thử/nghiệm thu | Xác nhận tiêu chí kiểm tra và bằng chứng đáp ứng |
| Người có thẩm quyền phê duyệt | Phê duyệt thay đổi theo cơ chế của tổ chức |

Một người có thể đảm nhận nhiều vai trò trong nhóm nhỏ. Điều quan trọng là không mặc định người gõ nội dung có quyền quyết định chính sách.

### 6.2. Luồng cập nhật một quy tắc dùng chung

1. **Ghi yêu cầu thay đổi:** vấn đề gì, nguồn nào, cần quyết định điều gì.
2. **Tìm đối tượng hiện có:** ưu tiên sửa đúng quy tắc thay vì tạo một mã mới trùng nghĩa.
3. **Phân tích tác động:** tra các thuật ngữ, yêu cầu, hệ thống, dữ liệu, chỉ số và bài kiểm tra đang tham chiếu.
4. **Soạn bản đề xuất:** ghi khác biệt, lý do, phạm vi và thời điểm dự kiến có hiệu lực.
5. **Rà soát và phê duyệt:** đúng người có thẩm quyền; lưu quyết định và điều kiện đi kèm.
6. **Đồng bộ và kiểm tra:** cập nhật tài sản phụ thuộc, chạy kiểm thử phù hợp, tạo baseline.
7. **Công bố và theo dõi:** nêu bản thay thế, nơi tra cứu chuẩn, đối tượng bị ảnh hưởng và kết quả sau áp dụng.

Ví dụ giả định để phân tích tác động: có đề xuất đổi ngưỡng duyệt từ 20 triệu sang một ngưỡng khác. Đây **chưa phải thay đổi có hiệu lực**. BA cần xem BR-EXP-003/004, bảng DMN, yêu cầu phân công, giá trị cấu hình, bộ kiểm thử biên, hướng dẫn sử dụng và logic xác định sai cấp trong báo cáo.

Chỉ sửa số trong một tài liệu sẽ để lại mâu thuẫn giữa thiết kế và vận hành. Tự động thay mọi chuỗi “20 triệu” cũng không an toàn vì một số tài liệu là bằng chứng lịch sử cần giữ nguyên.

### 6.3. Xác định chính sách áp dụng cho hồ sơ đang xử lý

Khi quy tắc thay đổi, phải thống nhất mốc chọn phiên bản. Có thể là lúc tạo phiếu, lúc gửi phiếu hoặc lúc phân công duyệt, tùy nghiệp vụ. Không có một lựa chọn đúng cho mọi trường hợp.

Cần trả lời thêm:

- Phiếu đang chờ có bị chuyển sang chính sách mới không?
- Phiếu trả bổ sung rồi gửi lại dùng phiên bản nào?
- Khi cần sửa lại hồ sơ cũ, hệ thống giữ lịch sử ra sao?
- Báo cáo sai cấp sẽ so với quy tắc có hiệu lực tại mốc nào?

Lưu phiên bản quy tắc hoặc đủ dữ kiện để xác định lại phiên bản đã áp dụng giúp giải thích quyết định sau này. Với bài tập trong bài này, chỉ dùng một bộ quy tắc v1 cho toàn bộ dữ liệu, không có chuyển tiếp hiệu lực.

### 6.4. Truy cập và lưu trữ

- Phân quyền đọc, đề xuất sửa, chỉnh sửa và phê duyệt theo nhu cầu công việc.
- Dùng dữ liệu giả lập trong ví dụ; không đưa thông tin thanh toán thật vào glossary.
- Không xóa bản cũ chỉ để người đọc bớt nhầm. Đánh dấu bản đã thay thế và chỉ rõ bản hiện hành.
- Giữ lịch sử thay đổi theo yêu cầu của tổ chức. Thời hạn giữ tài liệu phải được xác nhận, không do BA tự đặt.
- Kiểm tra quyền của liên kết đích. Một chỉ mục mở cho toàn công ty không nên vô tình lộ nội dung hay metadata nhạy cảm của tài liệu bị hạn chế.

## 7. Chất lượng của kho phải kiểm tra được

Một kho nhiều tài liệu không nhất thiết là kho tốt. Có thể rà soát theo các câu hỏi cụ thể:

| Góc kiểm tra | Câu hỏi hoặc dấu hiệu |
|---|---|
| Tìm thấy | Người mới có tìm được bản đang áp dụng mà không hỏi tác giả không? |
| Rõ nghĩa | Một thuật ngữ có phạm vi, ví dụ và người sở hữu không? |
| Đầy đủ | Quy tắc có điều kiện đầu vào, kết quả và nguồn không? |
| Nhất quán | Có hai quy tắc cùng phạm vi đưa ra kết quả trái nhau không? |
| Truy vết | Từ quy tắc có tìm được mô hình và bài kiểm tra liên quan không? |
| Có hiệu lực | Có phân biệt bản đang áp dụng với bản đã duyệt nhưng chưa có hiệu lực không? |
| Có trách nhiệm | Có người giải quyết được câu hỏi và tranh chấp nội dung không? |
| Bảo trì được | Các liên kết, chủ sở hữu và bản dẫn xuất có còn đúng không? |

Một số phép đo hỗ trợ cải tiến kho:

- Tỷ lệ mục đã duyệt thiếu chủ sở hữu.
- Tỷ lệ liên kết bị hỏng trên số liên kết được kiểm tra.
- Tỷ lệ quy tắc trong phạm vi rà soát có ít nhất một liên kết kiểm chứng phù hợp.
- Thời gian người dùng mất để tìm đúng tài liệu trong một tác vụ thử nghiệm.

Có liên kết kiểm thử chưa chứng minh kiểm thử đủ hoặc đã chạy thành công. Cần đọc nội dung và bằng chứng tương ứng trước khi kết luận về chất lượng nghiệp vụ.

### Định nghĩa cả chỉ số nghiệp vụ để tránh hiểu khác nhau

Tình huống đề nghị chi cần đo thời gian chờ và tỷ lệ sai cấp. Những chỉ số này cũng phải được quản lý như tài sản dùng chung.

| Chỉ số | Định nghĩa minh họa cho bài tập | Điều cần thống nhất khi triển khai |
|---|---|---|
| Thời gian chờ duyệt | Thời điểm bắt đầu xét duyệt trừ thời điểm phân công vào hàng chờ duyệt | Múi giờ, phút lịch hay phút làm việc, xử lý phiếu chưa bắt đầu duyệt |
| Tỷ lệ sai cấp | Số lần phân công có cấp thực tế khác cấp kỳ vọng / số lần phân công đủ điều kiện trong phạm vi đo | Phiên bản quy tắc kỳ vọng, khóa nhận diện một lần phân công, xử lý phân công lại |

Để dễ học, giả định mỗi phiếu trong tập đo chỉ có một lần phân công, dùng thời gian lịch. Phiếu chưa bắt đầu xét duyệt chưa có thời gian chờ hoàn tất; cần theo dõi tuổi hàng chờ riêng, không gán thời gian bằng 0. Phiếu bị chặn vì số tiền hoặc chứng từ được theo dõi bằng chỉ số lỗi đầu vào riêng, không đưa vào mẫu số tỷ lệ sai cấp của ví dụ này.

Đây là định nghĩa chỉ số minh họa, không phải một yêu cầu nghiệp vụ bổ sung cho mọi tổ chức. Việc ghi rõ phạm vi giúp người viết SQL đối soát và người đọc dashboard tính cùng một đại lượng.

## 8. Thực hành: tạo một gói tài liệu có thể bàn giao

### 8.1. Bối cảnh và dữ liệu

Bạn nhận bàn giao một đợt cải tiến quy trình đề nghị chi. Có ba ghi chép rời:

- Ghi chép A: “Trưởng bộ phận duyệt dưới 20 triệu, giám đốc từ 20 triệu.”
- Ghi chép B: “Hợp lệ rồi thì xem có đủ chứng từ không.”
- Ghi chép C: “Thiếu chứng từ thì trả lại trước khi chọn người duyệt.”

Quy tắc xác nhận cho bài tập là:

1. Kiểm tra số tiền phải là số nguyên dương trước.
2. Số tiền hợp lệ nhưng thiếu chứng từ thì trả bổ sung, chưa chọn cấp duyệt.
3. Đủ hai điều kiện đầu vào thì chọn trưởng bộ phận nếu dưới 20.000.000 đồng, giám đốc nếu từ 20.000.000 đồng.

Giả định các giá trị số tiền dưới đây đã được nhập thành dữ liệu số; không xét cách phân tích chuỗi nhập liệu. Cờ chứng từ là kết quả kiểm tra nghiệp vụ đã biết.

| Ca | Số tiền, đồng | Chứng từ |
|---|---:|---|
| P01 | 0 | Thiếu |
| P02 | 100,5 | Đủ |
| P03 | 19.999.999 | Đủ |
| P04 | 20.000.000 | Đủ |
| P05 | 25.000.000 | Thiếu |
| P06 | -1 | Đủ |
| P07 | 20.000.001 | Đủ |

Thông tin vận hành giả lập dưới đây chỉ dùng để kiểm tra định nghĩa chỉ số. Giờ ở cùng một ngày, cùng múi giờ; thời điểm thứ hai là lúc bắt đầu xét duyệt, không phải lúc duyệt xong.

| Phiếu | Cấp đã phân công | Vào hàng chờ | Bắt đầu xét duyệt |
|---|---|---|---|
| P03 | Trưởng bộ phận | 09:00 | 09:12 |
| P04 | Trưởng bộ phận | 09:05 | 09:25 |
| P07 | Giám đốc | 09:10 | 09:18 |

Không có hồ sơ nhà cung cấp, phương án CRM, hoàn tiền hay sự kiện giao hàng trong bài tập này. Các miền nghiệp vụ khác cần danh mục và bộ dữ liệu riêng, không dùng chung chỉ vì cùng có từ “duyệt” hoặc “trạng thái”.

### 8.2. Yêu cầu thực hiện

Trước khi xem phần tự đối chiếu, hãy tạo trên giấy hoặc công cụ của bạn:

1. Chỉ mục tối thiểu gồm glossary, danh mục quy tắc, mô hình quyết định, yêu cầu phân công, bộ kiểm thử và từ điển chỉ số.
2. Ít nhất sáu thuật ngữ giúp phân biệt hợp lệ về số tiền, đủ chứng từ, phân công và duyệt.
3. Bốn mục quy tắc theo dữ kiện xác nhận; thể hiện rõ thứ tự kiểm tra.
4. Bảng liên kết quy tắc với yêu cầu và các ca kiểm tra P01 đến P07.
5. Kết quả kỳ vọng của từng ca và hai chỉ số từ dữ liệu vận hành.
6. Một manifest baseline v1 ghi đúng mã, phiên bản và trạng thái của các tài sản.
7. Danh sách điều cần hỏi nếu sau này thay đổi ngưỡng duyệt khi còn phiếu đang chờ.

Được phép đề xuất vai trò chủ sở hữu cho bài tập, nhưng phải ghi là vai trò dự kiến. Không ghi “đã phê duyệt” khi chưa có bằng chứng. Baseline học tập có thể đóng băng bản nháp để rà soát, không đồng nghĩa đã được phép vận hành.

### 8.3. Tự đối chiếu

**Kết quả quyết định**

| Ca | Kết quả kỳ vọng | Quy tắc cần kiểm chứng |
|---|---|---|
| P01 | Không qua kiểm tra số tiền; chưa xét nhánh thiếu chứng từ | BR-EXP-001 |
| P02 | Không qua kiểm tra số tiền vì không phải số nguyên | BR-EXP-001 |
| P03 | Chọn trưởng bộ phận | BR-EXP-003 |
| P04 | Chọn giám đốc | BR-EXP-004 |
| P05 | Trả bổ sung chứng từ; chưa chọn cấp duyệt | BR-EXP-002 |
| P06 | Không qua kiểm tra số tiền vì là số âm | BR-EXP-001 |
| P07 | Chọn giám đốc | BR-EXP-004 |

P01 kiểm tra được ưu tiên của điều kiện số tiền khi đồng thời thiếu chứng từ. P05 kiểm tra rằng phân cấp theo số tiền không được vượt qua điều kiện chứng từ. P03, P04 và P07 kiểm tra hai phía cùng điểm ranh giới 20 triệu.

**Kết quả đo theo định nghĩa bài tập**

- Thời gian chờ P03: 12 phút; P04: 20 phút; P07: 8 phút.
- Trung bình trên ba phiếu đã bắt đầu xét duyệt: (12 + 20 + 8) / 3 = 13,33 phút, làm tròn hai chữ số thập phân.
- P04 bị phân công sai cấp: kỳ vọng giám đốc nhưng thực tế là trưởng bộ phận.
- Tỷ lệ sai cấp: 1 / 3 = 33,33%. Các phiếu không đủ điều kiện vào nhánh phân công không nằm trong mẫu số này.

**Dấu hiệu một gói bàn giao đạt yêu cầu**

- Không có định nghĩa “phiếu hợp lệ” bao gồm cả chứng từ rồi lại dùng một quy tắc khác hiểu nó chỉ là hợp lệ số tiền.
- Mỗi quy tắc có một mã và nơi quản lý chuẩn; đặc tả tham chiếu rõ phiên bản.
- Baseline chứa cả định nghĩa, logic, kiểm thử và cách đo cần dùng cho đợt đó.
- Người đọc biết ai cần xác nhận danh sách chứng từ thực tế.
- Không nhầm kết quả “chọn giám đốc” với quyết định “giám đốc đã duyệt”.
- Không dùng số liệu nhỏ của bài tập để kết luận hiệu quả triển khai thực tế.
- Đề xuất thay đổi chưa được duyệt không thay thế quy tắc đang áp dụng.

## 9. Các lỗi nên tránh

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Mỗi dự án có glossary riêng và không liên kết | Cùng một từ có nhiều nghĩa không được nhận diện | Có glossary theo miền và ghi rõ phần mở rộng theo dự án |
| Mọi thứ đều ghi “final” | Không biết bản nào thực sự có hiệu lực | Dùng trạng thái, phiên bản và metadata phê duyệt |
| Chép ngưỡng duyệt vào nhiều tài liệu có thể sửa | Các bản lệch nhau sau thay đổi | Chọn nguồn chuẩn, dùng tham chiếu hoặc bản dẫn xuất được kiểm soát |
| Chỉ lưu logic, không lưu nguồn và chủ sở hữu | Không biết ai có thể xác nhận hoặc thay đổi | Bổ sung bằng chứng và vai trò chịu trách nhiệm |
| Lưu mọi quyết định trong chat | Khó tìm lý do và phạm vi quyết định | Đưa quyết định đã xác nhận vào nhật ký, liên kết nguồn trao đổi |
| Đổi định nghĩa nhưng giữ nguyên mọi liên kết | Tài liệu phụ thuộc có thể dùng sai nghĩa mới | Phân tích tác động trước khi công bố |
| Xóa bản cũ để kho “sạch” | Không tái hiện được nghiệm thu hoặc quyết định cũ | Lưu lịch sử, đánh dấu thay thế và chỉ dẫn bản hiện hành |
| Xem người sửa cuối là chủ sở hữu | Gán quyền quyết định sai người | Quản lý người duy trì và người có thẩm quyền riêng |

## Kết luận

Một kho tài liệu hữu ích giúp người khác tiếp tục công việc mà không phụ thuộc vào trí nhớ của người viết. Glossary làm rõ nghĩa; danh mục quy tắc làm rõ điều kiện và hành vi; chỉ mục, phiên bản và liên kết giữ cho chúng được dùng đúng.

Trước khi bàn giao, hãy thử một câu hỏi: **“Nếu quy tắc này đổi ngày mai, tôi có tìm được người cần xác nhận, tất cả nơi cần sửa và bằng chứng phải kiểm tra lại không?”** Nếu chưa, kho tài liệu vẫn còn thiếu một phần giá trị quan trọng của công việc BA.

