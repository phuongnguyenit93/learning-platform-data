# Duy trì yêu cầu khi phạm vi hoặc giải pháp thay đổi

## 1. Mục tiêu: giữ được điều đang cần, điều đã quyết định và điều thực sự được dùng

Một nhóm chuyển từ xác minh thủ công sang dịch vụ tự động nhưng chỉ sửa sơ đồ kỹ thuật. Tài liệu vẫn nói nhân viên xác minh; API coi có tệp là đủ; ca kiểm thử dùng dữ liệu cũ; báo cáo lại tính mốc chờ từ lúc tải tệp. Từng tài liệu có thể đọc trôi chảy, nhưng cả bộ không còn mô tả cùng một giải pháp.

Duy trì yêu cầu là giữ cho nội dung, nguồn, phạm vi, phiên bản, trạng thái và liên kết của yêu cầu phản ánh đúng hiểu biết và quyết định đang áp dụng. Công việc này tiếp tục khi thêm người dùng, đổi kênh, thay nhà cung cấp, sửa cách thực hiện hoặc loại một phần phạm vi. Nó không chỉ là đổi ngày trên tài liệu.

Sau bài này, bạn có thể:

- phân loại thay đổi và chỉ rõ điều giữ nguyên, điều thay đổi, điều chưa rõ;
- giữ danh tính, phiên bản, nguồn và hiệu lực của yêu cầu;
- phân tích tác động đến quy trình, dữ liệu, giao diện, ca kiểm tra và vận hành;
- cập nhật bộ yêu cầu nhất quán với giải pháp và kế hoạch chuyển tiếp;
- xử lý yêu cầu bị hoãn, thay thế hoặc loại khỏi phạm vi mà không mất lịch sử;
- kiểm tra bằng chứng trước và sau thay đổi, kể cả hồ sơ đang mở;
- đo chờ/sai cấp mà không trộn các định nghĩa hoặc phiên bản không tương đương.

**Quy ước:** các đơn vị, mã, phiên bản, trạng thái, phương án, ca và số liệu bổ sung trong bài đều là **giả lập hoặc đề xuất học tập**. Bài không ghi nhận thay đổi hay kiểm thử thực tế. Các dữ kiện bắt buộc được nêu ở mục 4. Khi áp dụng tại tổ chức, cần dùng nguồn, quyền và bằng chứng đã xác minh.

## 2. Duy trì những gì trong một yêu cầu?

### 2.1. Nội dung là một phần của hồ sơ yêu cầu

Một yêu cầu cần được đọc trong bối cảnh:

| Thành phần | Câu hỏi phải trả lời khi thay đổi |
|---|---|
| Mục đích và nguồn | vì sao có yêu cầu; nguồn/nhu cầu đó còn hiệu lực không? |
| Nội dung và điều kiện | ai làm gì, với dữ kiện nào, kết quả nào, ngoại lệ nào? |
| Phạm vi | đơn vị, người dùng, loại hồ sơ, kênh, hệ thống và phần loại trừ nào? |
| Tiêu chí chấp nhận/phương pháp kiểm chứng | làm sao biết hành vi phù hợp; chuẩn có đổi không? |
| Phiên bản và hiệu lực | bản nào dùng cho trường hợp nào, từ mốc nào? |
| Trạng thái và quyết định | đang đề xuất, đã được lựa chọn, hoãn, thay thế hay ngừng áp dụng? |
| Phụ thuộc và liên kết | yêu cầu cha/con, mô hình, hợp đồng, triển khai, ca và số đo nào liên quan? |
| Trách nhiệm | ai xác nhận nghĩa/nguồn; ai thực hiện; ai quyết định phạm vi áp dụng? |
| Bằng chứng và lịch sử | điều gì đã được kiểm chứng, trên bản nào; vì sao từng thay đổi? |

Không phải hạng mục nào cũng cần một biểu mẫu dài. Có thể dùng công cụ hiện có, với độ chi tiết phù hợp tác động. Điều cần giữ là truy được các câu hỏi quan trọng, không sao chép nhiều bản rồi để mỗi nhóm dùng một nghĩa.

NASA mô tả quản lý yêu cầu gồm duy trì nguồn, truy vết, đánh giá tác động và giữ tính nhất quán giữa yêu cầu với các mô tả giải pháp trong vòng đời. Bài tham khảo nguyên tắc này; không áp các hội đồng hoặc mốc đánh giá riêng của NASA như quy định cho một nhóm nghiệp vụ. Xem [NASA — Requirements Management](https://www.nasa.gov/reference/6-2-requirements-management/).

### 2.2. Yêu cầu và phương án thực hiện có thể đổi khác nhau

“Chỉ phiếu đủ chứng từ được chọn cấp” diễn đạt điều kiện nghiệp vụ. “Nhân viên tiếp nhận kiểm tra danh mục trên màn hình” là một cách thực hiện có thể đang nằm trong quy trình. Nếu chuyển sang một dịch vụ xác minh, điều kiện nghiệp vụ có thể giữ nguyên trong khi trách nhiệm, dữ kiện, ngoại lệ và bằng chứng thay đổi.

Không gọi mọi yêu cầu kỹ thuật là không quan trọng. Một hợp đồng tích hợp hoặc điều kiện lưu vết có thể là cần thiết để thực hiện yêu cầu cấp trên. Cần ghi nó được suy ra từ đâu, lý do và người xác nhận, thay vì biến lựa chọn kỹ thuật hiện tại thành chính sách bất biến.

### 2.3. Duy trì để quyết định, không chỉ để lưu kho

Bộ yêu cầu nên cho người xây, người kiểm tra và vận hành biết bản nào cần dùng. Bản lịch sử vẫn cần cho đối soát nhưng phải có trạng thái rõ. Bản mới được soạn chưa tự thay bản đang áp dụng; bản đã được chấp nhận về nội dung chưa tự chứng minh đã triển khai đạt.

## 3. Phân loại thay đổi trước khi sửa nội dung

| Loại thay đổi | Ví dụ giả lập | Việc cần xem |
|---|---|---|
| Phạm vi | thêm đơn vị B, loại phiếu hoặc API | khác biệt, điều kiện của phần thêm, luồng ngoài phạm vi và năng lực |
| Giải pháp | thay người xác minh bằng dịch vụ | nghĩa dữ kiện, độ tin cậy, lỗi, trách nhiệm, kiểm chứng và vận hành |
| Chính sách/quy tắc | đề nghị đổi ngưỡng hoặc điều kiện duyệt | nguồn có quyền, hiệu lực, ngoại lệ, hồ sơ chuyển tiếp; không tự đổi theo thiết kế |
| Làm rõ | diễn đạt rõ FULL là đã xác minh đủ | chuẩn đã có hay quyết định mới; tác động nếu hệ thống đang hiểu khác |
| Sửa lỗi so với chuẩn | đúng 20 triệu đang chọn sai cấp | khắc phục thực thi và phần ảnh hưởng; không đổi expected để hợp thức hóa lỗi |
| Đo lường | đổi định nghĩa mốc chờ hoặc mẫu số | khả năng so sánh lịch sử, dữ liệu gốc, phiên bản báo cáo và cách diễn giải |
| Ưu tiên/kế hoạch | hoãn dashboard, đổi thứ tự item | phạm vi dùng và nghĩa vụ còn phải có; không đồng nghĩa loại quy tắc |

Một thay đổi có thể thuộc nhiều loại. Thêm API vừa mở phạm vi vừa thay cách tiếp nhận; thay nguồn chứng từ có thể làm đổi phép xác định tập đủ điều kiện và số đo. Cần phân tích theo kết quả thực, không theo nhãn “chỉ sửa nhỏ”.

Phân loại giúp chọn việc cần làm, không tự quyết định mức phê duyệt cho mọi trường hợp. Dùng quyền đã được giao và cơ chế của tổ chức. Các sửa đổi thường lệ trong phạm vi được giao không cần tạo một cổng xin phép mới; thay chính sách hoặc mở phạm vi ngoài quyền cần đúng người có trách nhiệm quyết định.

## 4. Tình huống xuyên suốt: luồng phiếu có phạm vi thay đổi

### 4.1. Những dữ kiện phải giữ

Dữ kiện giả lập được giao:

1. Trước tiên kiểm tra số tiền là số nguyên dương theo đơn vị đồng.
2. Nếu tiền hợp lệ nhưng thiếu chứng từ, trả lại bổ sung trước khi chọn cấp.
3. Với phiếu hợp lệ và đủ chứng từ: trưởng bộ phận duyệt dưới `20000000` đồng; giám đốc duyệt từ `20000000` đồng.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Đúng 20 triệu thuộc giám đốc. Không làm tròn phần lẻ để đi tiếp. Chọn cấp chưa có nghĩa đã chọn cá nhân, phê duyệt xong hoặc thanh toán.

Trong bài, `FULL` nghĩa đã xác minh đủ theo danh mục áp dụng; có tệp không tự là FULL. `MISSING` nghĩa thiếu. Với `UNKNOWN`, giá trị rỗng hoặc lỗi nguồn, bài **đề xuất** giữ để xác minh và chưa chọn cấp; cách xử lý cần xác nhận khi áp dụng vì dữ kiện ban đầu chưa quy định đầy đủ nhánh đó.

### 4.2. Phạm vi và yêu cầu tham chiếu giả lập

Giả lập phạm vi ban đầu là đơn vị A, một loại phiếu, biểu mẫu nội bộ và người được phân công xác minh. Mã baseline `BL-A@1` chỉ là một tập phiên bản tham chiếu cho tình huống học, không là tài liệu thật.

| Mã giả lập | Ý định/hành vi | Nguồn/căn cứ trong bài |
|---|---|---|
| R-MONEY | kiểm tra nguyên dương trước chứng từ/cấp | dữ kiện mục 4.1, ý 1 |
| R-DOC | tiền hợp lệ thiếu chứng từ trả bổ sung, chưa chọn cấp | ý 2; tác vụ phải nhất quán với chưa chọn cấp |
| R-LEVEL | phiếu đủ điều kiện chọn đúng cấp ở biên 20 triệu | ý 3 |
| R-ASSIGN | ánh xạ cấp sang người nhận việc của đơn vị | yêu cầu suy ra đề xuất để có hành trình vận hành, cần xác nhận |
| R-TRACE | giữ dữ kiện, kết quả, cấp lần đầu, phiên bản và mốc cần đo | suy ra từ khả năng đối soát/đo; chi tiết cần xác nhận |
| R-MEASURE | đo chờ và sai cấp với định nghĩa/tập rõ | ý 4; mốc/mẫu số cụ thể là đề xuất cần xác nhận |

Tách nguồn đã cho khỏi phần suy ra giúp không biến mọi chi tiết thiết kế thành dữ kiện có sẵn. Yêu cầu suy ra có thể cần thiết; phải có lý do và người xác nhận tương ứng.

### 4.3. Ba đề xuất thay đổi độc lập

| Mã giả lập | Đề xuất | Điều không được suy ra tự động |
|---|---|---|
| CR-01 | thêm đơn vị B và API cho loại phiếu đã chọn | B có cùng danh mục/vai trò với A; API được bỏ kiểm tra tiền/chứng từ |
| CR-02 | thay một phần xác minh thủ công bằng dịch vụ | trường có tệp đủ nghĩa xác minh; lỗi dịch vụ được coi FULL |
| CR-03 | một người đề nghị “đúng 20 triệu vẫn trưởng bộ phận cho tiện” | đó là chính sách đã được cho phép hoặc phải sửa ca theo đề nghị |

CR-01/CR-02 có thể được xem cùng nhau nếu có lý do, nhưng cần ghi thay đổi nào tạo tác động nào. CR-03 mâu thuẫn dữ kiện bài, nên chưa được dùng để đổi R-LEVEL. Không có nguồn có quyền thay ngưỡng trong bài; mọi ca vẫn giữ quy tắc dưới/từ 20 triệu.

## 5. Danh tính, phiên bản, trạng thái và hiệu lực

### 5.1. Giữ mã ổn định, lưu nội dung theo phiên bản

Đề xuất `R-DOC@1` và `R-DOC@2` là hai bản của cùng một yêu cầu nếu vẫn giữ danh tính và ý định đó. Nếu tách/gộp yêu cầu, dùng quan hệ `split-from`, `merged-from` hoặc `replaces` có nghĩa theo công cụ; không tái sử dụng một mã cũ cho nội dung khác không liên quan.

Một bản ghi thay đổi cần biết:

```text
mã yêu cầu và phiên bản cũ/mới:
phần nội dung/thuộc tính đổi:
phần giữ nguyên:
nguồn và lý do:
phạm vi/hiệu lực dự kiến hoặc đã quyết định:
liên kết tới đề xuất, quyết định và yêu cầu thay thế nếu có:
trạng thái và người chịu trách nhiệm:
```

Không cần số phiên bản yêu cầu, hợp đồng API và bản dựng phần mềm giống nhau. Cần bảng liên kết chỉ rõ tổ hợp nào được dùng và được kiểm tra. Tăng phiên bản tài liệu không chứng minh code đã đổi; triển khai code mới không tự có nghĩa chính sách mới có hiệu lực.

### 5.2. Tách bốn trục trạng thái

| Trục | Ví dụ trạng thái đề xuất | Vì sao cần tách |
|---|---|---|
| Yêu cầu | draft, được xác nhận, hoãn, thay thế, ngừng áp dụng | cho biết nội dung/hiệu lực |
| Đề xuất thay đổi | đang phân tích, được chọn, không chọn, rút, cần thêm bằng chứng | cho biết quyết định về thay đổi |
| Thực hiện | chưa xây, đang làm, đã tích hợp, đã triển khai phạm vi X | cho biết sản phẩm đang ở đâu |
| Kiểm chứng | chưa có ca, chưa chạy, bị chặn, không khớp, đạt trong phạm vi X | cho biết bằng chứng |

Tên trạng thái là đề xuất; điều quan trọng là không gom mọi trục vào một từ Done. “Đã chọn CR-02” chưa có nghĩa dịch vụ đã hoạt động. “Test PASS” chưa có nghĩa mọi hồ sơ chuyển tiếp đã được xử lý hoặc mục tiêu giá trị đã đạt.

### 5.3. Hiệu lực phải gắn với quy tắc lựa chọn phiên bản

Ngày sửa file, ngày quyết định và ngày áp dụng có thể khác nhau. Mốc áp dụng có thể dựa trên thời điểm nhận mới, thời điểm gửi lại hoặc một mốc nghiệp vụ khác, nhưng phải được người có trách nhiệm xác nhận. Không mặc định mọi hồ sơ chạy bản mới nhất tại lúc bấm xử lý.

Cần ghi múi giờ, điều kiện phạm vi và cách xử lý mốc chưa rõ khi chúng ảnh hưởng lựa chọn. Nếu chưa có quyết định hiệu lực, chưa dùng bản draft làm chuẩn cho hồ sơ thật. Thời điểm triển khai kỹ thuật cũng không tự trả lời hồ sơ cũ dùng quy tắc nào.

Quản lý cấu hình giúp phân biệt phiên bản và giữ thông tin sản phẩm nhất quán với cấu hình đang áp dụng. Bài dùng nguyên tắc nhận diện/lịch sử này ở mức phù hợp yêu cầu nghiệp vụ, không áp toàn bộ cơ chế quản lý cấu hình NASA. Xem [NASA — Configuration Management](https://www.nasa.gov/reference/6-5-configuration-management/).
## 6. Một vòng duy trì yêu cầu từ phát hiện tới bằng chứng

Sơ đồ dưới là khái niệm tổ chức công việc, không phải BPMN thực thi đầy đủ:

```mermaid
flowchart LR
    A[Phát hiện hoặc đề xuất thay đổi] --> B[Chốt bản đang xét và phân loại]
    B --> C[Truy tác động và câu hỏi còn mở]
    C --> D[So lựa chọn và quyết định trong quyền]
    D --> E[Cập nhật yêu cầu và các liên kết]
    E --> F[Kiểm tra và chuẩn bị chuyển tiếp]
    F --> G[Áp dụng đúng phạm vi, phiên bản]
    G --> H[Đối soát, đo và duy trì]
    C --> I[Làm rõ thêm]
    I --> C
    D --> J[Hoãn, không chọn hoặc thu hẹp]
    H --> A
```

### 6.1. Ghi nhận thay đổi đủ để phân tích

Không chỉ ghi “thêm API” hoặc “đổi dịch vụ”. Mẫu đề xuất:

```text
changeId:
Vấn đề/kết quả cần đạt, người chịu tác động:
Nguồn/người đề xuất và phạm vi quyền đã biết:
Bản yêu cầu/phạm vi/giải pháp hiện tại:
Điều đề nghị thêm, đổi, bỏ và điều giữ nguyên:
Đơn vị, kênh, loại hồ sơ, dữ liệu và thời kỳ liên quan:
Căn cứ, giả định và điều chưa rõ:
Ảnh hưởng nếu làm và nếu không làm:
Liên kết cần phân tích, nguồn lực/phụ thuộc:
Lựa chọn và đề xuất, gồm chuyển tiếp/khôi phục:
Quyết định, lý do, người có quyền và điều kiện:
Hành động, người nhận và bằng chứng đóng việc:
```

Độ chi tiết theo tác động. Một sửa lỗi diễn đạt không đổi nghĩa có thể cần ghi ngắn. Một đổi hợp đồng tác động nhiều bên cần mô tả sâu hơn. Không tạo biểu mẫu lớn để tránh làm rõ chính câu hỏi quan trọng.

### 6.2. Chốt bản đang được dùng làm căn cứ

Xác định trước yêu cầu nào, phạm vi nào, mô hình/hợp đồng/bản dựng nào đang được so. Nếu A đang dùng xác minh thủ công, còn B mới là draft tích hợp, đừng viết một bản “hiện tại” gộp cả hai rồi phân tích như đã triển khai hết.

Khi có nhiều nhánh sửa cùng yêu cầu, cần so nội dung và nghĩa, không chỉ hợp nhất được văn bản là xong. Ví dụ một nhánh thêm API, nhánh kia đổi tên FULL; hợp nhất kỹ thuật thành công vẫn có thể để adapter dùng nghĩa cũ. Ghi người nhận việc giải mâu thuẫn và ca cần kiểm tra.

### 6.3. Truy ảnh hưởng từ nguồn tới vận hành

Với CR-01/CR-02, đi theo các nhóm:

| Nhóm ảnh hưởng | Câu hỏi cụ thể |
|---|---|
| Nhu cầu và phạm vi | ai được thêm; nhu cầu nào mất/đổi; phần loại trừ có luồng chịu trách nhiệm không? |
| Quy tắc và thuật ngữ | nguyên dương, thiếu/đủ, điều kiện chọn cấp và ngoại lệ có giữ nghĩa không? |
| Quy trình và trách nhiệm | ai xác minh, ai nhận lỗi, ai nhận việc duyệt tại A/B? |
| Dữ liệu và hợp đồng | trường nào biểu diễn tiền/đơn vị/trạng thái; định danh, gửi lại, phiên bản và lỗi ra sao? |
| Thực thi/tích hợp | biểu mẫu/API gọi luồng nào; có đường bỏ kiểm tra hoặc tạo việc trùng không? |
| Kiểm chứng | expected nào giữ nguyên; ca nào thêm/sửa; bằng chứng cũ còn phù hợp tới đâu? |
| Đo lường | hàng đợi bắt đầu ở đâu; cấp lần đầu/tập đủ điều kiện có đổi không? |
| Chuyển tiếp | hồ sơ đang mở, trả bổ sung, thông điệp/tác vụ đã nhận dùng cơ chế nào? |
| Năng lực và kế hoạch | công sức, thời gian chờ phụ thuộc, quyền, hỗ trợ và công suất có thay đổi không? |
| Khôi phục | nếu nguồn/phiên bản lỗi, làm sao giữ hồ sơ, đối soát và xử lý tác động? |

Ma trận truy vết giúp tìm nhanh liên kết nhưng không đảm bảo đủ. Nếu chưa có link từ dữ kiện FULL tới báo cáo tập đủ điều kiện, báo cáo vẫn có thể bị ảnh hưởng. Cần cùng người hiểu nghiệp vụ, thực thi và dữ liệu kiểm tra các liên quan còn thiếu rồi bổ sung.

### 6.4. So lựa chọn mà không tự thay quy tắc

Với CR-02, các ứng viên **đề xuất** có thể là:

- dùng dịch vụ nếu đầu ra thật sự chứng minh đã xác minh đủ, có hợp đồng, trách nhiệm và hành vi lỗi phù hợp;
- tự động hóa một phần nhưng giữ người xác minh các nhánh chưa đủ dữ kiện, với công suất/quyền/ghi vết;
- tiếp tục cách hiện tại trong phạm vi đang đáp ứng, bổ sung nguồn hoặc thử thêm trước đổi;
- thu hẹp phần mở rộng nếu chưa có đường xử lý đúng, đồng thời có luồng cho hồ sơ ngoài phần mới.

Không mặc định phải xây mọi lựa chọn. Xem lợi ích, công sức, bất định, phụ thuộc, vận hành và rủi ro không thay đổi. Một bước thủ công là một thành phần có người và chi phí, không phải khoảng trống được ghi “tạm thời” rồi bỏ trách nhiệm.

Một quyết định có thể chọn, chọn một phần, hoãn, không chọn hoặc cần thêm bằng chứng. Ghi điều kiện và lý do. Với phần đã được giao quyền, tiếp tục hoàn tất cập nhật/kiểm tra cần thiết; không tự mở một vòng xin phép cho mọi sửa liên kết. Với chính sách hoặc phạm vi vượt quyền, phải có đúng người quyết định; BA không tự lấp chỗ thiếu quyền bằng một nhãn “đã thống nhất”.

### 6.5. Cập nhật bộ liên quan như một thay đổi nhất quán

Các mục có thể cần cập nhật:

1. Nguồn, thuật ngữ và phạm vi yêu cầu.
2. BPMN/luồng, bảng quyết định/DMN và trách nhiệm.
3. Hợp đồng API, danh mục trạng thái, dữ kiện, lỗi và định danh.
4. Story/backlog, tiêu chí chấp nhận và phụ thuộc.
5. Ca, dữ liệu chuẩn, lớp kiểm tra và phiên bản expected.
6. Mốc/log, cách đối soát, truy vấn và định nghĩa báo cáo.
7. Hướng dẫn, hỗ trợ và kế hoạch chuyển tiếp.
8. Bản ghi quyết định, lịch sử, liên kết và nơi tra bản đang áp dụng.

Không phải mục nào cũng đổi nội dung. Có thể ghi “đã xem, giữ nguyên vì …” khi có căn cứ. Thông tin đó khác với bỏ qua chưa phân tích. Một nguồn chuẩn cần có nơi tham chiếu rõ; nếu các tài liệu lặp lại quy tắc, phải biết cách đồng bộ hoặc thay bằng liên kết để tránh lệch.

## 7. Minh họa trước–sau cho thay đổi phạm vi và giải pháp

### 7.1. Bảng cập nhật đề xuất

Giả sử nhóm đang chuẩn bị phương án CR-01/CR-02 để xem xét. Bảng này là **thiết kế giả lập**, không ghi đã được cho phép hay đã triển khai.

| Hạng mục | Trước | Nội dung cần duy trì cho phương án sau |
|---|---|---|
| Phạm vi | A, một loại phiếu, biểu mẫu | chỉ thêm B/API trong phần đã xác định; ghi danh mục, vai trò và phần loại trừ của từng nơi |
| R-MONEY | nguyên dương trước | giữ nguyên ý định; kiểm tra hợp đồng kiểu/đơn vị và thực thi qua API, không chỉ biểu mẫu |
| R-DOC | người xác minh, thiếu trả bổ sung | giữ điều kiện; chỉ thay cơ chế nếu dữ kiện đủ nghĩa; thêm lỗi/chưa rõ và trách nhiệm còn lại |
| R-LEVEL | dưới/từ 20 triệu khi đủ điều kiện | giữ ngưỡng; kiểm tra mọi đường gọi và ánh xạ vai trò A/B |
| R-ASSIGN | người nhận tại A | thêm ánh xạ/phạm vi quyền tại B, dự phòng theo quy định nếu có; không tự cho người A xử lý B |
| R-TRACE | dấu vết biểu mẫu/thủ công | nối lần nhận API, dữ kiện nguồn, kết quả xác minh, cấp lần đầu, bản/luồng và tác vụ |
| R-MEASURE | định nghĩa đã chọn cho A | xác minh mốc/tập tương đương; tách kênh/bản và giới hạn so sánh nếu khác |
| Hỗ trợ/chuyển tiếp | cơ chế tại A | bổ sung lỗi dịch vụ, gửi lại, hồ sơ cũ/mới và đầu mối bên nguồn/đích |

Một câu “yêu cầu không đổi vì chỉ đổi công nghệ” bỏ qua những chi tiết cần để bảo toàn hành vi. Ngược lại, không cần viết lại ngưỡng thành quy tắc mới nếu nó giữ nguyên; cần giữ nguồn, ca và liên kết đến các kênh mới.

### 7.2. Một yêu cầu được duy trì có thể viết thế nào?

Ví dụ nội dung **đề xuất** cho R-DOC ở phạm vi mới:

> Sau khi số tiền đã qua kiểm tra nguyên dương, hệ thống dùng kết quả xác minh chứng từ theo danh mục và phiên bản áp dụng cho đơn vị/loại phiếu. Nếu thiếu, trả bổ sung và chưa chọn cấp/tạo tác vụ duyệt. Kết quả đủ phải có nguồn xác minh và dấu vết theo hợp đồng. Với kết quả chưa rõ hoặc nguồn lỗi, xử lý theo nhánh đã được xác nhận, chưa chọn cấp mặc định.

Phần thiếu/trước cấp có nguồn từ dữ kiện bài. Phạm vi danh mục, nguồn/dấu vết và nhánh chưa rõ là chi tiết đề xuất phải được xác nhận. Không trình bày tất cả như dữ kiện đã có. Có thể tách thành các yêu cầu chi tiết nếu công cụ và cách kiểm chứng cần, giữ quan hệ với R-DOC.

Tiêu chí thêm cho thay đổi có thể gồm:

- cùng dữ kiện đủ nghĩa qua biểu mẫu/API cho cùng kết quả nghiệp vụ;
- có tệp nhưng chưa xác minh không tự đi thẳng vào cấp;
- lỗi/thiếu trạng thái không rơi vào FULL mặc định;
- gửi lại không tạo thêm tác vụ ngoài ý muốn theo hợp đồng định danh;
- tác vụ/người nhận và log phù hợp đơn vị A/B;
- lịch sử thể hiện cơ chế/bản đã áp dụng khi nhận hồ sơ.

Các ca đó cần actual/bằng chứng ở hệ thống phù hợp. Một prototype hoặc mô hình được đồng ý chưa chứng minh các tiêu chí đã đạt.

### 7.3. Bộ ca giữ nguyên và bộ ca bổ sung

| Ca | Expected từ dữ kiện bài hoặc đề xuất đã gắn nhãn | Vai trò trong thay đổi |
|---|---|---|
| 0/FULL | sai tiền, chưa có cấp | giữ nguyên, kiểm tra qua kênh thuộc phạm vi |
| -100/MISSING | sai tiền trước, chưa có cấp | giữ thứ tự, không chỉ xem kết quả cuối rỗng |
| 12500000.50/FULL | tiền lẻ không hợp lệ, không làm tròn, chưa có cấp | giữ hợp đồng tiền |
| 12000000/MISSING | bổ sung, cấp rỗng, chưa tạo việc duyệt | giữ chứng từ trước cấp |
| 20000000/MISSING | bổ sung, chưa chọn giám đốc | phản ví dụ cho đường chỉ xét ngưỡng |
| 19999999/FULL | trưởng bộ phận | giữ biên dưới |
| 20000000/FULL và 20000001/FULL | giám đốc | giữ đúng biên từ 20 triệu |
| có tệp nhưng chưa xác minh | chưa tự kết luận FULL; xử lý theo nguồn/nhánh được xác nhận | bổ sung để kiểm tra cơ chế mới |
| nguồn xác minh lỗi/UNKNOWN | theo đề xuất giữ để xác minh, chưa chọn cấp; cần xác nhận | bổ sung lỗi/phụ thuộc |
| cùng yêu cầu gửi lại qua kênh đã chọn | không tạo tác vụ mới ngoài ý muốn theo hợp đồng | bổ sung định danh và vận hành |
| đủ điều kiện tại B | cấp đúng và người nhận thuộc phạm vi quyền được xác nhận | bổ sung tổ chức |

Ca đúng trong một hàm không tự chứng minh dữ kiện nguồn, adapter, thứ tự, tác vụ và log xuyên luồng. Khi tác vụ bất đồng bộ, phải thống nhất khóa quan sát và điều kiện/thời hạn đối soát phù hợp; nhìn ngay sau phản hồi chưa đủ chứng minh không tạo việc. Bài không tự đặt một số giây chung.

### 7.4. Hoãn hoặc loại một phần phải giữ nghĩa rõ

Ví dụ CR-01 chỉ chọn thêm B qua biểu mẫu, còn API hoãn. Cần ghi phạm vi được chọn và lý do; cập nhật các item/ca/hướng dẫn để không ai tưởng API đã hỗ trợ. Nếu API hiện hành vẫn phục vụ công việc, phải có luồng và người chịu trách nhiệm trong thời gian đó.

Nếu dashboard nâng cao bị loại khỏi đợt này, yêu cầu đo chờ/sai cấp chưa tự bị loại. Có thể giữ báo cáo tối thiểu phù hợp; dữ kiện mốc cần thiết vẫn phải được thu. “Hoãn giao diện” khác “không cần dữ liệu”.

Yêu cầu hết nhu cầu có thể chuyển ngừng áp dụng theo quyết định có căn cứ, liên kết tới lý do/thay thế. Không xóa dấu vết để người sau không biết ca/hành vi cũ tồn tại vì sao. Nếu giải pháp cũ vẫn đang xử lý một nhóm hồ sơ chuyển tiếp, yêu cầu cũ có thể còn áp dụng cho nhóm đó dù không dùng cho hồ sơ mới.

## 8. Chuyển tiếp hồ sơ và dữ liệu khi hai cách làm cùng tồn tại

### 8.1. Chốt đơn vị chuyển tiếp

Cần biết đang chuyển yêu cầu, người dùng, hồ sơ, tác vụ hay dữ liệu. Một bản yêu cầu thay thế không tự di chuyển công việc đang mở. Lập danh sách/phương thức nhận diện đủ để kiểm tra lại số và trạng thái, thay vì chỉ thông báo “từ mai dùng bản mới”.

Bảng chuyển tiếp **đề xuất**:

| Nhóm hồ sơ | Quyết định cần có | Dữ kiện cần giữ |
|---|---|---|
| mới thuộc phạm vi sau | cơ chế/bản nào nhận từ mốc được xác nhận | mã, đơn vị/kênh, lần nhận, nguồn và bản áp dụng |
| đang chờ xác minh | tiếp tục ở đâu, ai nhận, kết quả xác minh có còn đủ nghĩa không | danh mục, phiên bản, người/nguồn, trạng thái chưa rõ |
| đã trả bổ sung | gửi lại gắn mã/lần nào, đánh giá theo dữ kiện và bản nào | lịch sử, tài liệu/dữ kiện thay đổi, kết quả mới |
| đủ điều kiện đang chờ cấp | giữ/chuyển hàng đợi theo quyết định nào | cấp lần đầu, mốc vào hàng đợi, người nhận, lý do chuyển |
| đang được xử lý | ai chịu trách nhiệm và bàn giao ra sao | tác vụ còn mở, trạng thái, người nhận bàn giao |
| đã kết thúc | tra lịch sử và bằng chứng theo bản nào | dữ kiện áp dụng, quyết định, tác vụ và mốc |
| ngoài phần mới | luồng tiếp nhận có trách nhiệm nào | nhận diện, bàn giao và cách tránh mất/trùng |

Chọn bản theo thời điểm gửi lại có thể khác chọn theo lần tiếp nhận đầu. Cần giải thích hệ quả và người có trách nhiệm xác nhận, không tự chọn bản mới nhất. Ngưỡng bài vẫn là 20 triệu ở mọi phiên bản, nhưng cơ chế xác minh/định danh có thể khác và vẫn cần chuyển tiếp rõ.

### 8.2. Đánh giá lại khác ghi đè lịch sử

Nếu người nộp thay đổi tiền khi bổ sung, cần đánh giá tiền trước, rồi chứng từ, rồi cấp theo dữ kiện/bản áp dụng. Giữ dấu vết cũ và lý do thay đổi. Đổi cấp do dữ kiện hợp lệ thay đổi không tự là lỗi; sai cấp trên cùng dữ kiện phải được nhận diện riêng.

Nếu muốn chạy lại hàng loạt hồ sơ để đối soát, cần chốt đó là tính toán so sánh hay thực thi tạo tác vụ. Chế độ chỉ tính không nên bị hiểu là đã cập nhật công việc thật. Chạy lại thực thi cần bảo vệ định danh/tác động và xử lý trong quyền được giao, tránh tạo tác vụ hai lần.

Không điền timestamp thiếu bằng ngày triển khai rồi coi đó là thời điểm nghiệp vụ thật. Nếu có thể khôi phục từ nguồn đáng tin, ghi nguồn/cách khôi phục; nếu không, giữ chưa rõ và báo giới hạn. Không xóa cấp lần đầu để số liệu mới đẹp hơn.

### 8.3. Khôi phục phải xét tác động đã tạo

Quay lại mã/cấu hình cũ có thể ngăn lỗi mới nhưng không tự thu hồi tác vụ, thông báo hoặc sửa trạng thái đã phát sinh. Cần xác định hồ sơ/bản/kênh/thời kỳ bị ảnh hưởng, đối soát kết quả thực và có người quyết định cách sửa/bàn giao theo quyền.

Không tự xóa lịch sử hoặc phát lại mọi thông điệp. Khi có nguồn ngoài hệ thống, kiểm tra cả kết quả và trách nhiệm bên đó. Có thể giữ một phần ở cơ chế hiện tại trong khi sửa phần lỗi nếu có phương án vận hành phù hợp; chưa mở rộng khác với tự động tắt mọi xử lý.

Chỉ kết thúc cơ chế cũ khi hồ sơ còn mở, luồng ngoài phạm vi, lịch sử và hỗ trợ đã có phương án. Giữ chi phí cùng tồn tại và điều kiện kết thúc trong kế hoạch để không vận hành hai cách vô thời hạn vì thiếu người nhận việc cuối.
## 9. Bằng chứng và phép đo sau thay đổi

### 9.1. Tách cập nhật xong khỏi thực thi đúng

Một bảng theo dõi **đề xuất** có thể dùng các cột:

```text
changeId / quyết định / phạm vi:
requirementId@version và nguồn:
model / contract / implementation reference:
testCaseId@version và khía cạnh kiểm tra:
runId / build / environment / dữ liệu / thời điểm:
expected có căn cứ / actual / evidence:
trạng thái, giới hạn, vấn đề và người nhận:
```

Có link tới test chưa chứng minh test đã đủ nghĩa; test đã chạy chưa chứng minh expected đúng; PASS bản cũ chưa tự chứng minh bản mới. Bằng chứng cũ có thể dùng lại khi có phân tích khác biệt và căn cứ phù hợp, không phải bắt mọi thứ chạy lại máy móc. Phần thay đổi hoặc rủi ro chưa được giải quyết cần kiểm tra bổ sung đúng chỗ.

Đặc biệt, không sửa expected đúng 20 triệu thành trưởng bộ phận chỉ vì actual đang trả như vậy. Đó là làm mất chuẩn, không phải duy trì yêu cầu. Giữ kết quả không khớp, xác định phạm vi và xử lý thực thi/nguồn theo căn cứ.

### 9.2. Giữ định nghĩa chờ khi cơ chế xử lý đổi

Định nghĩa **đề xuất**:

```text
Chờ đã kết thúc = bắt đầu xử lý tại cấp duyệt − vào hàng đợi cấp duyệt
Tuổi mở tại báo cáo = mốc báo cáo − vào hàng đợi cấp duyệt
```

Mốc vào hàng đợi cấp duyệt nằm sau tiền/chứng từ đạt. Bắt đầu xử lý khác phê duyệt xong. Nếu dịch vụ tự động nhanh hơn nhưng hồ sơ vẫn chưa đủ điều kiện, không lấy lúc tải tệp làm mốc cấp duyệt chỉ để có dữ liệu sớm.

Ví dụ giả lập độc lập, cùng ngày/múi giờ:

| Ca | Dữ kiện | Kết quả có thể báo |
|---|---|---|
| W1 | vào hàng đợi 08:00, bắt đầu 08:30 | chờ đã kết thúc 30 phút |
| W2 | vào 08:10, xác nhận còn chờ tại 11:00 | tuổi mở 170 phút, chưa có chờ đã kết thúc |
| W3 | thiếu mốc bắt đầu, trạng thái cũng chưa rõ | cần xác minh, chưa tự gọi đang chờ hoặc chờ 0 |

Không trộn tuổi mở với chờ đã kết thúc hoặc ghi W2 bằng 0 trong trung bình. Báo số đã bắt đầu, còn mở, chưa rõ và thời điểm/tập đo. Nếu đổi định nghĩa mốc, đặt phiên bản phép đo và xem có thể tính lại lịch sử từ nguồn hay phải báo hai giai đoạn khác nghĩa.

### 9.3. Sai cấp lần đầu và dữ liệu thiếu

Định nghĩa **đề xuất**:

```text
Tỷ lệ sai cấp lần đầu =
  phiếu tiền hợp lệ, đủ chứng từ chọn sai cấp lần đầu
  / phiếu tiền hợp lệ, đủ chứng từ đã định tuyến lần đầu × 100%
```

Sửa cấp sau không xóa lần đầu. Thay dữ kiện hợp lệ cần lịch sử để phân biệt với lỗi trên cùng dữ kiện. Phiếu sai tiền/thiếu chứng từ vẫn chọn cấp là vi phạm tiếp nhận riêng, không nằm trong mẫu số đủ điều kiện này nhưng phải báo nếu có.

Ví dụ **hoàn toàn giả lập**, không phải kết quả CR-01/CR-02 đã chạy: có 80 phiếu duy nhất tại lần tiếp nhận đang xét; 10 sai tiền bị chặn, 20 tiền hợp lệ thiếu chứng từ trả bổ sung và 50 hợp lệ đủ chứng từ. Trong 50, có 48 log cấp lần đầu: 47 đúng, 1 sai; 2 phiếu thiếu log chưa xác định cấp thực.

```text
Sai cấp quan sát được = 1/48 × 100% ≈ 2.08%
Bao phủ log cấp lần đầu = 48/50 × 100% = 96%
Tỷ lệ sai cấp toàn bộ 50 = chưa xác định từ dữ liệu hiện có
```

96% là kết quả phép tính, không là ngưỡng chấp nhận. Không dùng 1/50 như hai phiếu thiếu log đều đúng, không chia lỗi này cho tổng 80. Mẫu số 0 là chưa có dữ liệu phù hợp, không tự là 0%.

Một ca sai và hai log thiếu cần đối soát, xác định nguyên nhân/phần ảnh hưởng và xử lý trước khi dùng dữ liệu đó để kết luận toàn tập. Nhiều ca chặn đúng không bù cho vi phạm bắt buộc. Không mặc định được mở rộng vì tỷ lệ nhìn nhỏ.

### 9.4. So sánh trước–sau theo định nghĩa và phạm vi tương đương

Khi thêm B hoặc API, cơ cấu phiếu và mức hỗ trợ có thể đổi. Gộp tất cả rồi nói chờ giảm có thể che việc một nhóm chậm hơn hoặc cách ghi mốc khác. Giữ phiên bản, đơn vị/kênh, loại phiếu và yếu tố cần phân tích trong dữ liệu, với mức phù hợp mục đích/quyền.

Muốn nói thay đổi tạo cải thiện, cần đường cơ sở/đối chứng phù hợp, cùng định nghĩa và xem nhân sự, lưu lượng, cơ cấu hồ sơ, hỗ trợ. Nếu không đủ căn cứ, báo điều quan sát cùng giới hạn và giả thuyết nguyên nhân. Ngày go-live, số tài khoản hoặc số yêu cầu được cập nhật không tự chứng minh giá trị.

### 9.5. Thông tin cho người chịu tác động

Một thông báo thay đổi cần giúp người nhận thực hiện đúng:

- phạm vi, phiên bản và mốc áp dụng đã được quyết định;
- hành vi/việc của họ thay đổi gì, điều gì giữ nguyên;
- cách nhận diện hồ sơ đang mở/ngoài phạm vi;
- nơi tra bản đang áp dụng và bản lịch sử;
- lỗi/chưa rõ thì liên hệ/ghi nhận ở đâu;
- nhiệm vụ họ cần hoàn tất và điều kiện xem lại.

Không chỉ gửi một file mới không có khác biệt. Đồng thời, không cần phát tán mọi chi tiết triển khai cho mọi người; người nộp cần hiểu hành động/trạng thái, còn bên tích hợp cần hợp đồng, lỗi và phiên bản liên quan. Phần thông tin thay đổi cũng cần được cập nhật nếu phạm vi được chọn khác với đề xuất ban đầu.

## 10. Duy trì yêu cầu trong các tình huống độc lập

Các ca dưới đây độc lập với nhau và với luồng phiếu. Các mã, thay đổi và cách thiết kế bổ sung là giả lập/đề xuất. Không cộng các số liệu vào báo cáo phiếu hoặc ghép hai phương án CRM với ba hồ sơ nhà cung cấp.

### 10.1. Hoàn tiền: đổi kênh không đổi ý định hoàn

Đơn hàng `900000` đồng có hai lần hoàn `300000` và `200000`, yêu cầu thứ hai gửi trùng. Kết quả mong đợi là đã hoàn `500000`, còn `400000`; gửi trùng không tạo lần hoàn thứ ba.

Nếu thêm kênh hoàn hoặc đổi dịch vụ, duy trì yêu cầu nhận diện cùng ý định và kết quả. Cần xem phạm vi khóa, nội dung, trạng thái chưa rõ, đối soát và trách nhiệm giữa các bên. Cùng số tiền chưa đủ nhận diện trùng; cùng mã khác nội dung cần cách xử lý được xác nhận.

Ca cũ với một lần gọi thành công chưa chứng minh kênh mới chống trùng. Bổ sung replay/mất phản hồi và đồng thời nếu thuộc phạm vi; quan sát giao dịch ghi tiền thật ở nguồn đối soát phù hợp, không chỉ số dư hiển thị. Nếu tái xử lý dữ liệu hoặc chuyển nhà cung cấp, không tự cấp mã ý định mới cho yêu cầu cũ rồi ghi tiền lần hai. Đây là phân tích học tập, không thực hiện hoàn tiền thật.

### 10.2. Fit-Gap: giữ cùng nhu cầu khi đổi phương án CRM

Bài Fit-Gap so sánh **hai phương án CRM**, có thể đặt tên giả lập CRM-A/CRM-B. Nếu phương án hoặc phiên bản thay đổi, giữ mã/ý định nhu cầu và xem lại nhận định fit/gap, cấu hình, mở rộng, chi phí và bằng chứng liên quan.

Không sửa tiêu chí theo khả năng của phương án đang thích rồi báo nó đáp ứng như cũ. Nếu nhu cầu thật đổi, ghi nguồn/quyết định và tác động tới cả hai phương án để phép so vẫn có nghĩa. Kết quả demo ở phiên bản cũ không tự chứng minh bản mới; bằng chứng có thể dùng lại khi có căn cứ về phần không đổi.

Chưa có dữ liệu đáp ứng/chi phí thì chưa chọn bên thắng. Loại một nhu cầu khỏi phạm vi đợt này khác với chứng minh nó không còn cần; giữ lý do và khả năng xử lý về sau nếu có.

### 10.3. Nhà cung cấp: đổi hồ sơ không bỏ bước đủ điều kiện

Bài lựa chọn có **ba hồ sơ riêng, độc lập với Fit-Gap**. Bên chưa chứng minh đủ điều kiện bị loại trước chấm điểm. Giả lập NCC-1/NCC-3 đã chứng minh đủ, NCC-2 chưa chứng minh một điều kiện.

Nếu có bằng chứng bổ sung hoặc phiên bản hồ sơ mới, cần xét lại theo cơ chế được cho phép, ghi lần xét/nguồn/hiệu lực/kết luận và tập được chấm. Không sửa im lặng kết quả cũ, không cho điểm tốt bù điều kiện chưa chứng minh. Trong trạng thái giả lập ban đầu, chỉ NCC-1/NCC-3 vào chấm; chưa có điểm/trọng số nên chưa xếp hai bên đó.

Một thay đổi tiêu chí đủ điều kiện cần nguồn và quyền tương ứng, với cách áp dụng nhất quán cho các hồ sơ. Chưa chứng minh một lần không có nghĩa mãi mãi không thể đáp ứng; nó là kết luận của lần xét trong phạm vi đã biết.

### 10.4. API giao hàng: đổi nguồn không làm mất ngữ nghĩa sự kiện

Đối soát sự kiện sai thứ tự, trùng hoặc thất lạc theo mã vận đơn và mã sự kiện. Giả lập nguồn xác nhận thứ tự nghiệp vụ `E1 → E2 → E3` cho `WB001`, nhưng đích nhận `E1, E3, E3, E2`.

Có bốn lần nhận, ba khóa duy nhất `(mã vận đơn, mã sự kiện)`; E3 trùng, E2 muộn. Khi đổi nguồn/API, duy trì yêu cầu về định danh, ngữ nghĩa, thứ tự, áp dụng trạng thái và đối soát. Không suy thứ tự từ tên mã hoặc mạng nhận, không tự cập nhật lùi vì sự kiện cũ đến sau. Cùng khóa khác nội dung cần xử lý xung đột theo hợp đồng.

Ca và hợp đồng phải nêu tập kỳ vọng, thời hạn chờ/đối soát và trách nhiệm nguồn–đích. Chưa thấy E2 ngay sau E3 chưa đủ gọi mất; sau chuỗi E2 đã đến. Mã sự kiện rỗng trong một bản nhận khác với sự kiện không đến.

Nếu di chuyển lịch sử sang hệ thống mới, giữ đủ khóa/liên kết và dấu vết để không tạo tác động lần hai khi replay. Bằng chứng một nguồn/vận đơn không tự chứng minh nguồn mới hoặc mọi trường hợp. Có thể lưu bốn lần nhận phục vụ điều tra đồng thời giữ một tác động cho cùng sự kiện theo thiết kế đã được xác nhận.

## 11. Bài tập thực hành

Làm các đề sau trước khi đọc phần tự đối chiếu ở mục 12. Mọi cấu hình bổ sung là giả lập; chưa có thay đổi hay kiểm thử thực tế được cho phép bởi bài.

### Bài 1 — Phân loại và giữ điều kiện

Giả lập có các ghi chú:

1. “Thêm đơn vị B và API.”
2. “Dịch vụ mới trả hasAttachment nên dùng true làm FULL.”
3. “Đổi đúng 20 triệu sang trưởng bộ phận cho tiện.”
4. “Chỉ đổi công nghệ nên yêu cầu, ca và log không cần xem lại.”
5. “Hoãn dashboard nghĩa là hoãn cả đo chờ/sai cấp.”
6. “Bản tài liệu mới nhất áp ngay cho mọi hồ sơ cũ.”

Với từng câu, nêu loại thay đổi/giả định, điều đã có căn cứ và điều chưa được phép suy ra. Viết việc cần làm tiếp và vai trò cần tham gia. Không tự tạo nguồn thay ngưỡng của bài.

### Bài 2 — Viết một bản duy trì yêu cầu

Phạm vi giả lập ban đầu: A, biểu mẫu, một loại phiếu, người xác minh. Phương án sau: thêm B/API và thử dịch vụ xác minh; chưa có bằng chứng danh mục/vai trò B tương đương A, dịch vụ hiện chỉ có trường có tệp.

Hãy viết:

- một bản ghi CR ngắn có kết quả, phạm vi, thay đổi/giữ nguyên, bất định và lựa chọn;
- cập nhật đề xuất cho R-DOC và liên kết tới R-MONEY/R-LEVEL/R-ASSIGN/R-TRACE/R-MEASURE;
- trạng thái của bản yêu cầu, quyết định, thực hiện và kiểm chứng; không gộp vào Done;
- ít nhất hai lựa chọn hợp lệ nếu dịch vụ chưa đủ nghĩa, cùng điều kiện sử dụng;
- những tài liệu/hợp đồng/ca/hướng dẫn cần cập nhật và phần còn chặn.

Nêu rõ chi tiết nào là đề xuất cần xác nhận. Có thể tiếp tục phần độc lập nhưng chưa dùng FULL mặc định để chọn cấp.

### Bài 3 — Kế hoạch chuyển tiếp

Trước mốc áp dụng mới chưa được chốt, có các nhóm hồ sơ: mới, chờ xác minh, trả bổ sung, đủ điều kiện đang chờ, đang xử lý, đã kết thúc và ngoài phần mới.

Lập bảng cho từng nhóm gồm cơ chế/bản áp dụng cần quyết định, người chịu trách nhiệm, dữ kiện/lịch sử cần giữ và cách đối soát. Nêu các câu hỏi về mốc chọn phiên bản, gửi lại và định danh. Giải thích vì sao không tự reset mốc chờ, cấp lần đầu hoặc phát lại mọi thông điệp.

Nếu phát hiện tác vụ sai sau triển khai, nêu việc cần thêm ngoài quay lại mã. Không tự xóa dữ liệu hoặc kết luận phải tắt mọi phần không liên quan.

### Bài 4 — Bằng chứng và số đo

Một tập giả lập độc lập có 80 phiếu: 10 sai tiền chặn, 20 tiền hợp lệ thiếu chứng từ trả bổ sung, 50 hợp lệ đủ chứng từ. Trong 50 có 48 log cấp lần đầu: 47 đúng, 1 sai; 2 thiếu log chưa xác định cấp.

Ví dụ chờ riêng cùng ngày/múi giờ: W1 vào 08:00, bắt đầu 08:30; W2 vào 08:10, xác nhận vẫn chờ tại 11:00; W3 thiếu mốc bắt đầu và chưa rõ trạng thái.

Hãy:

1. Tính sai cấp quan sát được, bao phủ log và nêu mẫu số; tỷ lệ toàn 50 đã biết chưa?
2. Nêu các đại lượng chờ có thể báo; phản bác cách điền 0 cho W2/W3.
3. Đề xuất việc đối soát/kiểm tra và bằng chứng còn cần trước kết luận mở phạm vi.
4. Nếu nguồn mốc hoặc nghĩa FULL đổi giữa hai phiên bản, nêu điều kiện so sánh báo cáo trước–sau.
5. Giải thích vì sao PASS bản cũ hoặc tài liệu đã cập nhật chưa chứng minh thực thi mới đạt.

### Bài 5 — Duy trì yêu cầu ở các ca độc lập

| Ca | Dữ kiện | Thay đổi giả lập cần phân tích |
|---|---|---|
| Hoàn tiền | đơn 900000, hoàn 300000 và 200000, yêu cầu thứ hai gửi trùng | thêm kênh/đổi dịch vụ hoàn |
| Fit-Gap | hai CRM, chưa có dữ liệu đáp ứng/chi phí | một phương án thay phiên bản |
| Nhà cung cấp | ba hồ sơ riêng; giả lập hai đủ bằng chứng và một chưa chứng minh | có hồ sơ bổ sung, muốn sửa kết quả xét cũ |
| API giao hàng | WB001 nhận E1, E3, E3, E2; nguồn giả lập xác nhận E1 → E2 → E3 | đổi nguồn và chuyển lịch sử |

Với từng ca, nêu ý định/quy tắc phải giữ, yêu cầu/liên kết/ca cần cập nhật, bằng chứng có thể còn thiếu và cách giữ lịch sử. Nêu một kết luận vượt dữ kiện không được đưa ra. Không ghép hai CRM với ba hồ sơ nhà cung cấp.
## 12. Tự đối chiếu

### Bài 1

| Ghi chú | Tự đối chiếu |
|---|---|
| Thêm B/API | đổi phạm vi và cách tiếp nhận; cần nhu cầu, khác biệt, hợp đồng, vai trò, hỗ trợ và chuyển tiếp. Không mặc định B giống A hoặc API được bỏ điều kiện. |
| hasAttachment=true là FULL | giả định về nghĩa dữ kiện chưa có căn cứ. Cần nghiệp vụ/bên nguồn xác nhận danh mục, cơ chế xác minh, trạng thái và lỗi; chưa dùng để chọn cấp thật. |
| Đổi đúng 20 triệu | đề nghị đổi chính sách, mâu thuẫn dữ kiện bài. Chưa có nguồn/quyền cho phép nên R-LEVEL và expected vẫn giám đốc khi đủ điều kiện. |
| Chỉ đổi công nghệ | có thể giữ ý định nghiệp vụ nhưng dữ kiện, ngoại lệ, trách nhiệm và bằng chứng vẫn cần phân tích; không tự miễn cập nhật/kiểm tra. |
| Hoãn dashboard = hoãn đo | sai quan hệ. Có thể hoãn trình bày nâng cao nếu báo cáo tối thiểu đủ; dữ liệu cần cho chờ/sai cấp vẫn phải được thu và kiểm chứng. |
| Bản mới nhất áp mọi hồ sơ | thiếu quyết định hiệu lực/chuyển tiếp. Cần mốc nghiệp vụ, phạm vi, trạng thái hồ sơ và trách nhiệm; không dùng ngày sửa file thay điều kiện áp dụng. |

BA làm rõ nguồn, nghĩa và ảnh hưởng; nghiệp vụ/bên nguồn xác nhận phần thuộc trách nhiệm; kỹ thuật/QA xem hợp đồng/thực thi/bằng chứng; vận hành xác nhận người/hồ sơ/năng lực. Người được giao quyền quyết định phạm vi/chính sách/áp dụng, không suy từ chức danh hoặc việc tham gia cuộc họp.

### Bài 2

Một CR ngắn có thể ghi mục tiêu phục vụ B/API cho loại phiếu đã chọn, giữ quy tắc tiền/chứng từ/ngưỡng, thử cách xác minh mới, nhưng chưa có dữ kiện đủ về B và dịch vụ. Phân tích tác động tới vai trò, danh mục, hợp đồng, log, gửi lại, lỗi và hồ sơ đang mở; nêu các lựa chọn thay vì tự ghi “đã triển khai”.

R-DOC nên giữ thiếu chứng từ trả bổ sung sau tiền hợp lệ và trước cấp. Chi tiết về nguồn xác minh, phiên bản danh mục, trạng thái chưa rõ/lỗi và ghi vết phải được ghi là đề xuất cần xác nhận. Nó liên quan tới:

- R-MONEY vì đầu vào/đơn vị/thứ tự vẫn phải đúng qua API;
- R-LEVEL vì chỉ áp ngưỡng sau đủ điều kiện, biên 20 triệu giữ nguyên;
- R-ASSIGN vì thêm người/vai trò B có quyền phù hợp;
- R-TRACE vì phải đối soát nguồn/dữ kiện/bản/cấp lần đầu/tác vụ;
- R-MEASURE vì tập đủ điều kiện và mốc có thể phụ thuộc kết quả xác minh.

Hai lựa chọn hợp lệ để xem xét là bổ sung nguồn/dịch vụ đủ nghĩa rồi kiểm chứng, hoặc giữ bước người xác minh phù hợp cho phần chưa tự động hóa. Có thể tiếp tục cách hiện tại/thu hẹp phần mở nếu có quyết định và đường xử lý ngoài phần mới. Lựa chọn thủ công cần công suất, quyền, người nhận và ghi vết; không tự là biện pháp đầy đủ chỉ vì được gọi tạm thời.

Bản R-DOC mới có thể còn draft, CR đang phân tích, thực hiện chưa xây và kiểm chứng chưa chạy. Sau quyết định, từng trục đổi theo bằng chứng riêng. Cập nhật mô hình/thuật ngữ/hợp đồng, story/phụ thuộc, ca/expected, log/báo cáo và hướng dẫn/chuyển tiếp. Phần phụ thuộc nghĩa FULL chưa được dùng bằng giả định, nhưng phần độc lập trong môi trường phù hợp có thể tiếp tục.

### Bài 3

Một lời giải phù hợp cần giữ cả bảy nhóm hồ sơ, không chỉ hồ sơ mới. Với mỗi nhóm, chỉ rõ quyết định còn cần thay vì tự chọn “bản mới nhất”:

| Nhóm | Điểm cần có |
|---|---|
| mới | mốc/phạm vi nhận và bản/cơ chế được chọn; mã/lần nhận/nguồn |
| chờ xác minh | người/nguồn tiếp tục kiểm tra, danh mục và trạng thái chưa rõ |
| trả bổ sung | liên kết lần nộp, dữ kiện thay đổi, quy tắc đánh giá lại và bản áp dụng |
| đủ điều kiện đang chờ | cấp lần đầu, mốc hàng đợi, người nhận và quyết định giữ/chuyển |
| đang xử lý | nhiệm vụ còn mở, trách nhiệm và bàn giao có người nhận |
| đã kết thúc | tra lịch sử/dữ kiện/phiên bản/bằng chứng, chưa tự chạy lại tạo hành động |
| ngoài phần mới | luồng có trách nhiệm và đối soát không mất/trùng |

Cần hỏi mốc chọn phiên bản theo lần nhận, gửi lại hay mốc khác; múi giờ/hiệu lực; giữ/đổi mã ra sao; ai xử lý trường hợp thiếu dữ kiện. Những điều đó do nghiệp vụ/vận hành và bên có trách nhiệm quyết định theo phạm vi, không suy từ phiên bản phần mềm.

Reset mốc chờ/cấp lần đầu làm mất bằng chứng và sai phép đo. Phát lại thông điệp có thể tạo tác động lặp; cần phân biệt tính toán so sánh với thực thi, có cơ chế định danh/đối soát. Khi đã tạo tác vụ sai, cần xác định phần ảnh hưởng, trạng thái thực, người nhận và cách khắc phục trong quyền. Quay lại mã không tự thu hồi tác vụ/thông báo hoặc khôi phục dữ liệu; không tự xóa lịch sử hay tắt mọi phần không liên quan.

### Bài 4

Sai cấp quan sát được là `1/48 × 100% ≈ 2.08%` trên tập đủ log; bao phủ log là `48/50 × 100% = 96%` trên tập đủ điều kiện. Hai phiếu còn lại chưa rõ, chưa có tỷ lệ toàn 50. Không dùng 1/50 hoặc 1/80 cho chỉ số này. 10/20 ca thuộc kết quả tiếp nhận riêng; vi phạm tiếp nhận nếu có vẫn phải báo.

W1 có chờ đã kết thúc 30 phút. W2 có tuổi mở 170 phút tại 11:00, chờ đã kết thúc chưa có. W3 cần xác minh, không tự coi mở hay chờ 0. Báo số lượng/trạng thái và phạm vi thời gian, không trộn các đại lượng.

Cần đối soát hai log thiếu, xác minh ca sai và phần ảnh hưởng, sửa/kiểm tra phần liên quan theo căn cứ. Không tự coi tỷ lệ nhỏ là được phép sai hoặc khẳng định nguyên nhân. Quyết định mở phạm vi cần cả điều kiện bắt buộc, bằng chứng phù hợp và năng lực phần mới, chưa thể suy chỉ từ một phần trăm.

Nếu định nghĩa mốc hoặc nghĩa FULL đổi, cần xác nhận tính tương đương, tách bản/kênh/đơn vị hoặc tính lại từ dữ liệu gốc có căn cứ; nếu không thể thì báo giới hạn, không bù log bằng suy đoán. So sánh trước–sau còn cần xem lưu lượng, cơ cấu phiếu, nhân sự và hỗ trợ. PASS cũ chỉ áp phạm vi đã kiểm tra, trừ khi có căn cứ tái sử dụng; tài liệu mới chỉ cho biết nội dung cập nhật, chưa chứng minh thực thi.

### Bài 5

| Ca | Tự đối chiếu |
|---|---|
| Hoàn tiền | giữ ý định hai lần hợp lệ tổng 500000, còn 400000; replay yêu cầu thứ hai không ghi tiền lần ba. Đổi kênh/dịch vụ cần giữ khóa/nội dung/kết quả/lịch sử, ca mất phản hồi/gửi lại và bằng chứng chỉ một tác động. Không cấp ý định mới khi chuyển dữ liệu rồi hoàn thêm; chưa có bằng chứng nguồn giao dịch thì chưa kết luận chỉ từ giao diện. |
| Fit-Gap | chỉ hai CRM, giữ nhu cầu/tiêu chí và nguồn. Phiên bản phương án mới cần xem lại fit/gap, cấu hình/mở rộng/chi phí/bằng chứng; nếu nhu cầu đổi thì cập nhật có căn cứ cho phép so tương ứng. Chưa có dữ liệu thì chưa chọn bên thắng, không sửa tiêu chí chỉ để một bên đáp ứng. |
| Nhà cung cấp | ba hồ sơ độc lập; bên chưa chứng minh bị loại trước chấm, điểm không bù. Bổ sung được xét lại theo cơ chế được cho phép, giữ lần xét/bằng chứng/hiệu lực/kết luận/tập chấm. Không ghi đè lịch sử; chưa có điểm/trọng số thì chưa xếp hai bên đủ ban đầu. |
| API giao hàng | 4 lần nhận, 3 khóa duy nhất, E3 trùng/E2 muộn theo giả định nguồn. Đổi nguồn cần hợp đồng mã/ngữ nghĩa/thứ tự/kỳ vọng/thời hạn và đối soát; di chuyển lịch sử giữ liên kết để replay không tạo tác động lần hai. Chưa thấy E2 ngay chưa đủ gọi mất; sau chuỗi E2 đã đến. Không suy thứ tự từ mạng hoặc coi một vận đơn chứng minh mọi nguồn. |

## 13. Những lỗi khiến bộ yêu cầu mất tính nhất quán

| Lỗi | Điều chỉnh đề xuất |
|---|---|
| Chỉ sửa mô tả mà không xem nguồn/phạm vi | kiểm tra ý định, dữ kiện, quyền và phần áp dụng trước khi cập nhật |
| Đổi giải pháp được xem là không ảnh hưởng yêu cầu | truy trách nhiệm, dữ liệu, lỗi, hợp đồng, kiểm chứng và vận hành |
| Đề nghị của một người trở thành chính sách | giữ nguồn/quyền, trạng thái draft và quyết định; không đổi ngưỡng bài |
| Tái sử dụng mã cũ cho nội dung khác | giữ danh tính, phiên bản và quan hệ tách/gộp/thay thế rõ |
| Gộp mọi trạng thái vào Done | tách yêu cầu, đề xuất, thực hiện và bằng chứng |
| Ngày sửa file được dùng làm ngày hiệu lực | chốt mốc nghiệp vụ/phạm vi và cách áp dụng hồ sơ đang mở |
| Chỉ tìm ảnh hưởng trên liên kết sẵn có | cùng các chuyên môn tìm quan hệ thiếu, kiểm tra hợp đồng/thực thi/dữ liệu |
| Có tệp/lỗi nguồn được coi đủ | giữ nghĩa FULL và nhánh chưa rõ/lỗi được xác nhận, chưa chọn mặc định |
| Hoãn giao diện kéo theo bỏ dữ liệu đo | giữ dữ liệu và báo cáo tối thiểu cần cho mục tiêu |
| Chạy lại tạo tác vụ được coi như tính so sánh | tách chế độ, định danh, tác động và quyền xử lý |
| Bằng chứng cũ được đổi nhãn bản mới | phân tích khác biệt, quyết định dùng lại hoặc kiểm tra bổ sung có căn cứ |
| Thiếu log được điền thành đúng/mốc giả | đối soát nguồn đáng tin hoặc giữ chưa rõ và giới hạn báo cáo |
| Quay lại mã được coi là khôi phục mọi tác động | đối soát hồ sơ/tác vụ/dữ liệu và khắc phục có trách nhiệm |
| Xóa yêu cầu hoãn/thay thế | giữ lịch sử, lý do, hiệu lực và liên kết thay thế; đóng cơ chế cũ có điều kiện |

Duy trì yêu cầu giúp các bên dùng đúng nội dung cho đúng phạm vi và thời kỳ, đồng thời biết kết quả nào đã được kiểm chứng. Khi thay đổi xảy ra, BA giữ mối nối từ nguồn và ý định tới lựa chọn, phiên bản, thực thi, hồ sơ chuyển tiếp và bằng chứng để bộ yêu cầu tiếp tục phục vụ công việc thực tế.
