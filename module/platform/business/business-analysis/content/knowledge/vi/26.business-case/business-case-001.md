# Cấu trúc business case từ vấn đề đến kiến nghị đầu tư

## 1. Business case giúp quyết định điều gì?

Business case, hay luận chứng kinh doanh, giải thích vì sao một hành động đáng được thực hiện khi cân lợi ích với chi phí, công sức, rủi ro và khả năng duy trì giải pháp. Nó có thể đề nghị đầu tư, thử nghiệm, mở rộng, điều chỉnh hoặc dừng một hướng; không chỉ là tài liệu xin tiền mua phần mềm.

IIBA định nghĩa business case theo sự biện minh cho một cách hành động dựa trên lợi ích của giải pháp so với nguồn lực và những điều phải chấp nhận để có, sử dụng giải pháp đó. Xem [IIBA BABOK glossary](https://www.iiba.org/career-resources/a-business-analysis-professionals-foundation-for-success/babok/glossary/).

Sau bài học, bạn có thể:

- nối vấn đề có bằng chứng với mục tiêu và kết quả mong muốn;
- mô tả các phương án đủ khác nhau, gồm mốc hiện trạng;
- phân biệt lợi ích kỳ vọng, lợi ích đo được, công suất được giải phóng và tiết kiệm tiền;
- trình bày chi phí vòng đời, khả năng chi trả và nguồn lực thực hiện;
- đưa rủi ro, bất định, điều kiện và kế hoạch đo vào cùng lập luận;
- viết kiến nghị đầu tư đúng bước, đúng phạm vi và có điều kiện kiểm tra được.

Tất cả dữ liệu, mục tiêu, phương án và ngân sách minh họa trong bài là **giả lập hoặc đề xuất học tập**. Không có khảo sát, thử nghiệm hoặc phê duyệt thực tế được thực hiện trong quá trình soạn bài. Khi dùng cấu trúc này tại doanh nghiệp, cần thay dữ liệu minh họa bằng nguồn được xác minh và ghi đúng trạng thái xác nhận.

### 1.1. Phân biệt với những tài liệu gần nhau

| Tài liệu | Câu hỏi chính | Quan hệ với business case |
|---|---|---|
| Business case | vì sao nên dành nguồn lực cho hành động này thay vì các lựa chọn khác? | tổng hợp lập luận để quyết định |
| Đặc tả yêu cầu | cần có hành vi, dữ liệu và chất lượng nào? | cung cấp phạm vi và điều kiện đáp ứng |
| Nghiên cứu khả thi | có thể thực hiện trong điều kiện xét không? | cung cấp bằng chứng về khả thi và giới hạn |
| Kế hoạch dự án | ai làm gì, theo lịch và nguồn lực nào? | cung cấp đường thực hiện, không tự chứng minh đáng đầu tư |
| Báo giá | bên cung cấp đề nghị phạm vi, giá và điều kiện gì? | một đầu vào chi phí/thương mại, chưa phải tổng luận chứng |
| Hồ sơ quyết định | người có quyền đã chấp nhận, sửa hay bác điều gì? | ghi kết luận thực tế đối với đề xuất |

Một yêu cầu chi tiết chưa trả lời vì sao giải pháp đáng đầu tư. Một kế hoạch có lịch đẹp chưa chứng minh lợi ích đủ hoặc có người tiếp nhận vận hành. Một business case đầy đủ cũng chưa tự cấp quyền ký hợp đồng hoặc phát hành phần mềm.

### 1.2. Mức chi tiết theo quyết định đang cần

Đề xuất 30 triệu để làm rõ một giả định cần thông tin khác với đề xuất cam kết 2 tỷ cho toàn hệ thống. Tài liệu nên đủ để người nhận hiểu lựa chọn, tác động và giới hạn ở bước đó. Không cần chờ thiết kế hoàn chỉnh mới viết, nhưng không giả vờ có độ chính xác chưa đạt.

Business case cần được cập nhật khi mục tiêu, phạm vi, chi phí, lợi ích hoặc khả năng thực hiện thay đổi đáng kể. Giữ các phiên bản và lý do, thay vì sửa bản cũ như thể nhóm đã biết mọi dữ kiện từ đầu.

## 2. Chuỗi lập luận từ vấn đề tới đầu tư

Một cấu trúc dùng được phải nối các phần, không chỉ có đủ tên mục:

```mermaid
flowchart LR
    P[Vấn đề hoặc cơ hội có căn cứ] --> B[Hiện trạng và đường cơ sở]
    B --> O[Mục tiêu và kết quả cần đạt]
    O --> A[Các phương án cùng phạm vi]
    A --> V[Lợi ích, chi phí, rủi ro và bất định]
    V --> F[Khả năng chi trả và thực hiện]
    F --> R[Kiến nghị hành động cùng điều kiện]
    R --> M[Đo và xem lại sau quyết định]
    M --> B
```

Ví dụ một lập luận đứt đoạn: có lỗi chọn cấp, nên mua công cụ mới, công cụ mới được cho là tiết kiệm 50% thời gian. Chưa có liên kết chứng minh nguyên nhân, phương án khác, cơ chế tiết kiệm hoặc cách đo.

Một lập luận có thể kiểm tra được: có các ca sai cấp theo định nghĩa rõ; giả thuyết nguyên nhân là logic biên và cách áp dụng khác nhau giữa các kênh; có những cơ chế khắc phục; chọn một bước kiểm chứng có phạm vi; ước lượng chi phí, giá trị và điều kiện; đo để biết giả thuyết có đúng không.

### 2.1. Cấu trúc tài liệu đề xuất

| Phần | Câu hỏi phải trả lời | Đầu ra cụ thể |
|---|---|---|
| Tóm tắt và quyết định đề nghị | cần người nhận cho phép điều gì? | hành động, phạm vi, nguồn lực, điều kiện |
| Vấn đề/cơ hội và hiện trạng | tại sao cần xem xét thay đổi? | dữ kiện, đường cơ sở, hệ quả và giới hạn |
| Mục tiêu và phạm vi | kết quả nào có giá trị, cho ai? | tiêu chí, đối tượng, phần ngoài phạm vi |
| Phương án | có những cách thực tế nào để đạt kết quả? | hiện trạng và các lựa chọn so được |
| Lợi ích và chi phí | giá trị kỳ vọng đổi lấy nguồn lực gì? | hồ sơ lợi ích, tổng vòng đời, dòng chi và giả định |
| Rủi ro và bất định | điều gì làm kết quả khác dự kiến? | nguyên nhân, tác động, cách xử lý và độ nhạy |
| Khả thi cung ứng/chi trả/thực hiện | có thể có, trả và vận hành giải pháp không? | phụ thuộc, nguồn lực, nguồn tiền và trách nhiệm |
| Kiến nghị và lộ trình | nên làm bước nào, khi nào đi tiếp? | phương án, lý do, đánh đổi và các điểm quyết định |
| Đo và quản lý lợi ích | ai xác nhận kết quả, bằng dữ liệu nào? | định nghĩa đo, chủ sở hữu và điều kiện xem lại |
| Phụ lục căn cứ | có thể kiểm tra hoặc tái hiện lập luận không? | dữ liệu, phép tính, ca thử, nhận xét và phiên bản |

Bản tóm tắt đứng đầu tài liệu nhưng thường hoàn thiện sau khi phân tích các phần khác. Nó phải tự đủ để người đọc biết đề xuất chính và điều kiện quan trọng, không giấu một vấn đề có thể đảo lựa chọn ở phụ lục.

### 2.2. Dùng Five Case Model như một cách kiểm tra độ đầy đủ

Một khung tham khảo là Five Case Model trong hướng dẫn HM Treasury: năm góc nhìn strategic, economic, commercial, financial và management. Chúng lần lượt xem lý do/mục tiêu, giá trị tương đối của các lựa chọn, khả năng cung ứng/thỏa thuận, khả năng chi trả và tổ chức thực hiện. Đây là các góc nhìn liên kết của cùng đề xuất, không phải năm tài liệu độc lập. Xem [GOV.UK — Guidance on developing business cases](https://www.gov.uk/government/publications/guidance-on-developing-business-cases/guidance-on-developing-business-cases-for-projects-and-programmes).

Đây là phương pháp tham khảo từ khu vực công Anh và Wales, không phải quy định mặc nhiên cho mọi doanh nghiệp. Có thể dùng tên mục nội bộ khác, miễn các câu hỏi cần thiết vẫn được trả lời. Một đề xuất nhỏ có thể ngắn; đề xuất phức tạp cần bằng chứng sâu hơn ở phần có thể làm đổi quyết định.

## 3. Mở bằng quyết định đề nghị, không mở bằng tên sản phẩm

Một đề nghị đầu tư cần có:

```text
Đề xuất [hành động] với [phương án/phiên bản] cho [phạm vi].
Nguồn lực đang đề nghị: [tiền phải chi] và [công sức nội bộ].
Mục đích của bước này: [kết quả hoặc câu hỏi cần kiểm chứng].
Trước khi đi tiếp: [điều kiện, bằng chứng và người xác nhận].
Phần chưa được quyết định: [các cam kết hoặc phạm vi sau].
```

Ví dụ yếu: “Xin ngân sách làm hệ thống duyệt phiếu hiện đại”. Chưa biết nhu cầu, phạm vi hoặc bằng chứng giá trị.

Ví dụ phù hợp hơn cho dữ liệu học tập: “Đề xuất dành nguồn lực giai đoạn đầu để xác minh và thử cấu hình tiếp nhận/định tuyến ở một đơn vị. Giai đoạn này cần 18 triệu tiền chi và 12 triệu công sức nội bộ quy đổi. Kết quả cần có là bằng chứng đúng quy tắc qua các kênh pilot, nguồn dữ liệu đủ nghĩa và đường đo có thể đối soát. Chưa đề nghị cam kết toàn bộ 36 tháng hoặc triển khai rộng.”

Đây là một **kiến nghị giả lập**, không phải ngân sách đã được cấp. Trước khi đưa hồ sơ thật để quyết định, cần có phạm vi công việc và ước lượng được các bên thực hiện xác nhận, cùng người có quyền đối với từng loại cam kết.

## 4. Xây dựng phần vấn đề và đường cơ sở

### 4.1. Quy tắc nền của tình huống phiếu

Dữ kiện giả lập bắt buộc:

1. Trước tiên kiểm tra số tiền là số nguyên dương theo đơn vị đồng.
2. Tiền hợp lệ nhưng phiếu thiếu chứng từ thì trả bổ sung trước khi chọn cấp duyệt.
3. Phiếu hợp lệ và đủ chứng từ: trưởng bộ phận duyệt dưới `20000000` đồng; giám đốc duyệt từ `20000000` đồng.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Đúng `20000000` thuộc giám đốc. Không làm tròn tiền lẻ để phiếu sai trở thành hợp lệ. Chọn cấp không có nghĩa đã phê duyệt cuối cùng, đã gán người cụ thể hoặc đã thanh toán.

Bài đề xuất thêm: chứng từ chưa biết thì cần xác minh, chưa chọn cấp. `FULL` nghĩa đã được xác minh đủ, không chỉ có tệp tải lên. Cách xử lý dữ liệu chưa biết cần được chuyên gia xác nhận khi dùng thật.

### 4.2. Đường cơ sở giả lập có mẫu số rõ

Tạo thêm ảnh chụp một tháng để luyện viết luận chứng. Toàn bộ số liệu sau là giả lập và đã được quy định đủ để tính, không phải kết quả khảo sát:

| Nhóm trong 400 phiếu duy nhất | Số phiếu | Quan sát giả lập |
|---|---:|---|
| Tiền không hợp lệ | 40 | phải xử lý ở bước tiền trước khi chọn cấp |
| Tiền hợp lệ nhưng thiếu chứng từ | 60 | 15 phiếu trong nhóm này bị chuyển tới cấp duyệt trái điều kiện |
| Tiền hợp lệ và đủ chứng từ | 300 | 30 phiếu bị chọn sai cấp lần đầu |
| Tổng | 400 | ba nhóm không chồng lấn tại ảnh chụp đang xét |

Tỷ lệ sai cấp lần đầu của tập đủ điều kiện là:

```text
30 / 300 × 100% = 10%
```

15 phiếu thiếu chứng từ bị chuyển đi là lỗi tiếp nhận riêng; không thêm vào mẫu số 300 hoặc cộng với 30 rồi gọi là tỷ lệ sai cấp theo định nghĩa trên. Nếu cần chỉ số tổng vi phạm trên 400 phiếu, phải đặt tên và định nghĩa riêng.

Ảnh chụp này chỉ mô tả một tập giả lập. Chưa chứng minh đại diện cho các tháng sau, mùa cao điểm, mọi bộ phận hoặc tất cả loại phiếu. Dữ liệu thật cần có thời kỳ, khóa chống đếm trùng, nguồn, trạng thái và độ bao phủ log.

### 4.3. Phát biểu vấn đề không chứa sẵn giải pháp

Mẫu phát biểu:

> Trong tập giả lập 400 phiếu của một tháng, 30/300 phiếu đủ điều kiện bị định tuyến sai cấp lần đầu; 15/60 phiếu tiền hợp lệ nhưng thiếu chứng từ vẫn bị chuyển đi. Nhóm chưa có cơ chế tiếp nhận và dấu vết được áp dụng nhất quán để ngăn, tìm và xử lý các sai lệch này. Cần xác minh nguyên nhân ở quy tắc, dữ liệu, hệ thống và thao tác trước khi chọn phạm vi đầu tư.

Không gọi vấn đề là “chưa có engine DMN”. Đó là một công nghệ có thể được cân nhắc, chưa phải bằng chứng rằng nó là nguyên nhân hoặc giải pháp cần thiết. BA cần phân biệt:

- điều quan sát được: phiếu sai cấp hoặc thiếu chứng từ vẫn đi tiếp;
- hệ quả cần xác minh: công sức chuyển lại, bổ sung, chờ và khó truy vết;
- giả thuyết nguyên nhân: hiểu sai điểm biên, trạng thái chứng từ sai nghĩa, kênh bỏ qua kiểm tra hoặc phân công chưa rõ;
- dữ kiện còn thiếu: quy mô lặp lại, công sức thật, khả năng công cụ và nguồn lực.

### 4.4. Nếu không hành động thì sao?

Mốc hiện trạng không phải lúc nào cũng đứng yên. Có thể tiếp tục có công việc sửa lại, phát sinh nhiều phiếu hoặc thay đổi nhân sự. Chỉ đưa diễn biến có căn cứ vào kịch bản; nếu chưa biết, giữ giả định rõ ràng.

Trong ví dụ, có thể dùng giả định kế hoạch “cơ cấu và mức sử dụng tương tự tháng cơ sở” để ước lượng ban đầu. Đây không phải dự báo chắc chắn. Không phóng một tháng giả lập ra ba năm rồi gọi là thiệt hại đã chứng minh.

## 5. Mục tiêu, phạm vi và cơ chế tạo giá trị

### 5.1. Mục tiêu khác đầu ra sản phẩm

| Loại | Ví dụ |
|---|---|
| Hoạt động | cấu hình kiểm tra, làm rõ danh mục, đào tạo |
| Đầu ra | có bản quy tắc, trường trạng thái, màn hình và log |
| Kết quả sử dụng | phiếu chưa đủ điều kiện bị chặn, cấp đúng và có dữ liệu đối soát |
| Lợi ích | ít làm lại, nhận biết nơi chờ, sử dụng công suất hiệu quả hơn |

“Có dashboard” là đầu ra. “Người phụ trách nhận diện được hồ sơ đang chờ theo mốc đáng tin để xử lý” là kết quả. “Giảm thời gian chờ” là lợi ích cần đo; dashboard không tự làm công việc duyệt nhanh hơn.

### 5.2. Mục tiêu và điều kiện kiểm tra đề xuất

Trong bài, các mục tiêu số dưới đây chỉ là **giả thuyết để lập kế hoạch**, chưa phải cam kết hoặc kết quả đã đạt:

- trước khi dùng cơ chế mới, toàn bộ ca bắt buộc trong bộ chấp nhận phải khớp chuẩn tiền → chứng từ → cấp;
- có thể thu và đối soát cấp lần đầu cùng mốc chờ, báo rõ log thiếu;
- trong kịch bản vận hành tương đương, xem xét mục tiêu giảm sai cấp từ 30 xuống 6 trên 300 phiếu đủ điều kiện mỗi tháng, tức từ 10% xuống 2%;
- không phát sinh việc chọn cấp cho phiếu thiếu chứng từ theo quy tắc; các vi phạm thực tế phải được ghi riêng, điều tra và xử lý;
- sau pilot, đánh giá công sức và thời gian với cùng định nghĩa trước khi xin mở rộng.

Mục tiêu 2% phục vụ ước lượng lợi ích, không cho phép cố ý định tuyến sai một số phiếu. Quy tắc chức năng vẫn yêu cầu đúng cấp cho mọi phiếu đủ điều kiện. Ngưỡng quản trị để tiếp tục/mở rộng cần người có quyền xác nhận dựa trên mức ảnh hưởng, dữ liệu và thực tế pilot.

### 5.3. Phạm vi ban đầu và giới hạn

Phạm vi đề xuất: một đơn vị, các kênh nhận được xác định, xử lý tiếp nhận/chứng từ/chọn cấp, dấu vết và báo cáo cần đo. Phần ngoài phạm vi: thay ngưỡng 20 triệu, phê duyệt cuối cùng tự động, thanh toán, quyền ký thay hoặc triển khai toàn tổ chức.

Phân công người xác minh chứng từ và người nhận việc vẫn cần được xác nhận. Phần mềm không tự tạo quyền hoặc trách nhiệm. Phiếu đang chờ bổ sung, đã ở hàng đợi và đã xử lý cần có cách chuyển tiếp riêng khi thay cách làm.

### 5.4. Chuỗi nhân quả đề xuất

```text
quy tắc rõ + dữ liệu đúng nghĩa + kiểm tra tại mọi kênh
→ phiếu sai tiền/thiếu chứng từ không bị chuyển đi
→ giảm công việc trả lại, sửa và chuyển cấp
→ giải phóng một phần thời gian xử lý
```

Các mắt xích cần điều kiện: người dùng áp dụng, nguồn dữ liệu đáng tin, hệ thống dùng kết quả đúng và có người xử lý công việc còn lại. Giảm thao tác kỹ thuật không tự giảm chờ nếu hàng đợi duyệt đang thiếu người hoặc chưa phân công.

## 6. Đưa các phương án thực tế vào luận chứng

### 6.1. Có lựa chọn thay vì chỉ một danh mục mua sắm

Một business case cần xem các cách đáp ứng cùng nhu cầu. Không cần số lượng cố định cho mọi bài; cần đủ khác biệt có ý nghĩa và lý do giữ/loại rõ ràng. Mốc hiện trạng giúp biết hệ quả không thay đổi, chưa tự là phương án đáp ứng khi vẫn vi phạm quy tắc.

Tập phương án giả lập:

| Mã | Cơ chế | Điều cần có để đáp ứng cùng phạm vi | Bất định quan trọng |
|---|---|---|---|
| O0 | giữ cách làm hiện tại | mốc đối chứng, còn lỗi đã nêu | diễn biến lưu lượng và công sức làm lại |
| O1 | chuẩn hóa bước tiếp nhận do người kiểm tra, dùng công cụ ghi nhận phù hợp | người được giao, hướng dẫn/ca biên, mọi kênh đi qua kiểm tra, mốc và lịch sử | năng lực xử lý lưu lượng, chất lượng ghi vết và độ bền vận hành |
| O2 | cấu hình hệ thống hiện có và bổ sung đường ghi nhận | dữ liệu đúng nghĩa, điều kiện chặn, log, phân quyền và người duy trì | khả năng thực hiện qua form/API và ý nghĩa mốc log |
| O3 | bổ sung thành phần quyết định/tích hợp riêng | adapter, hợp đồng kết quả, xử lý lỗi, log, vận hành dịch vụ và quy trình gọi | công sức tích hợp, nguồn lực và lợi ích dùng chung |

O1 không bị coi là phương án yếu chỉ vì có bước thủ công. Nó có thể phù hợp trong một phạm vi nếu có bằng chứng năng lực và chi phí. O2 không tự đơn giản vì được gọi là cấu hình; nếu cần thêm thành phần phải mô tả. O3 không tự tốt hơn vì dùng DMN hoặc một dịch vụ mới.

### 6.2. So sánh trước hết bằng điều kiện bắt buộc

Mọi phương án cần bảo đảm tiền nguyên dương được kiểm tra trước, thiếu chứng từ chưa chọn cấp, đúng 20 triệu là giám đốc khi đủ điều kiện và có đường đo cần thiết. Nếu chưa có bằng chứng, ghi “cần xác minh”, không tự cho điểm đạt.

Một màn hình chặn đúng chưa chứng minh API cùng làm đúng. Một cơ chế chọn cấp đúng chưa chứng minh người nhận công việc đã được phân công. Một log cập nhật bản ghi chưa chứng minh đó là lúc bắt đầu xử lý.

Tổng điểm, chi phí thấp hoặc lịch sớm không bù điều kiện bắt buộc. Nếu một hướng chỉ đáp ứng phần phạm vi, phải mô tả như thành phần hoặc biến thể, không giữ nhãn giải pháp đầy đủ.

### 6.3. Bảng chi phí chỉ dùng để so đúng cùng giả định

Kỳ xét giả lập là 36 tháng từ cùng t0 bắt đầu chuẩn bị; đơn vị triệu đồng, cùng mặt bằng giá, chưa chiết khấu. Phạm vi gồm tiếp nhận, chứng từ, chọn cấp, ghi vết và báo cáo tại một đơn vị với kế hoạch mức dùng tương tự đường cơ sở. Đây là **ước lượng lập kế hoạch**, không phải báo giá hay tổng đã chi.

| Thành phần nguồn lực trong kỳ | O1 | O2 | O3 |
|---|---:|---:|---:|
| Thiết lập, dữ liệu, hướng dẫn/đào tạo và chuyển tiếp ban đầu | 20 | 90 | 160 |
| Vận hành, nội bộ và thay đổi trong phạm vi mỗi năm | 36 | 24 | 18 |
| Kết thúc/xuất dữ liệu/chuyển giao tại cuối tháng 36 | 4 | 8 | 12 |
| Tổng theo giả định | `20 + 3×36 + 4 = 132` | `90 + 3×24 + 8 = 170` | `160 + 3×18 + 12 = 226` |

Các khoản năm 1–3 là tổng chi đã dự kiến theo từng năm từ t0, gồm cả hoạt động hỗ trợ/duy trì trong thời kỳ chuẩn bị tương ứng; không mặc nhiên là ba năm vận hành sau ngày go-live. Nếu đổi mốc hoặc kỳ, tính lại lịch khoản chi.

Bảng giả định các nhóm không trùng nhau và gói đạt cùng phạm vi sau khi hoàn thiện. Những giả định này cần người thực hiện xác nhận trước quyết định đầu tư toàn bộ. Chi phí O0 chưa được lượng hóa đủ, nên không gọi tổng của nó bằng 0. Công sức hiện hành và hệ quả lỗi vẫn tồn tại dù chưa có ngân sách mua mới.

O1 thấp hơn O2 38 triệu trong bộ số. O2 thấp hơn O3 56 triệu. Chưa được suy O1 tốt nhất hoặc O2 hiệu quả tài chính chỉ từ các chênh lệch: còn mức đáp ứng, chất lượng bằng chứng, năng lực, lịch và rủi ro cần xét.

### 6.4. Vai trò của bảng xếp hạng

Nếu dùng thang điểm và trọng số, giữ nguồn điểm, neo thang, lý do trọng số và độ nhạy. Không cộng trực tiếp triệu đồng, tuần và tỷ lệ thành một tổng. Không lựa trọng số sau khi xem bên nào thắng để hợp thức hóa lựa chọn.

Với hồ sơ ví dụ đang thiếu khả năng hệ thống và dữ liệu năng lực, chưa có căn cứ làm một xếp hạng cuối cho đầu tư 36 tháng. Có thể đề xuất bước khám phá hoặc pilot hữu hạn để giảm phần chưa biết quan trọng, kèm chi phí và điều kiện của chính bước đó.

## 7. Lập hồ sơ lợi ích không đếm đôi

### 7.1. Ba loại lợi ích cần giữ riêng

| Loại | Ví dụ | Điều kiện để ghi nhận |
|---|---|---|
| Tiết kiệm chi tiền | giảm được khoản thuê ngoài hoặc giờ tăng ca thực trả | có dòng chi được giảm, ai xác nhận và khi nào |
| Công suất được giải phóng | bớt thao tác chuyển lại, có thời gian cho việc khác | đo giờ, xác định người sử dụng công suất và khả năng thực hiện |
| Chất lượng/khả năng kiểm soát | ít định tuyến sai, có dấu vết và nhìn được nơi chờ | chỉ số, bằng chứng và người xác nhận kết quả |

Một giờ làm được giải phóng có thể có giá trị kinh tế nhưng chưa tự giảm quỹ lương. Nếu nhân sự vẫn làm đầy đủ thời gian và không giảm một khoản chi thật, không gọi đó là tiết kiệm tiền mặt.

Giảm lỗi có thể tạo cả lợi ích chất lượng và giảm công sức. Có thể báo hai mặt, nhưng không quy một sự kiện lỗi thành hai khoản tiền trùng nhau rồi cộng toàn bộ. Nếu đã tính giờ sửa lỗi, không cộng lần nữa chính giờ đó trong “tăng năng suất” bằng tiền.

### 7.2. Mẫu hồ sơ lợi ích

```text
benefitId, người/nhóm hưởng lợi:
Mục tiêu và cơ chế tạo lợi ích:
Đường cơ sở, phạm vi và thời kỳ:
Mức kỳ vọng, giả định và ngày dự kiến bắt đầu:
Loại: chi tiền / công suất / chất lượng / khác
Cách đo, tử số, mẫu số và nguồn:
Nguồn quy đổi thành tiền nếu có:
Người sở hữu, người xác nhận:
Phụ thuộc để hiện thực hóa:
Rủi ro, độ chắc và dấu hiệu cần xem lại:
Quan hệ với lợi ích khác để tránh tính trùng:
```

Chủ sở hữu lợi ích cần có khả năng tác động hoặc điều phối việc hiện thực hóa, chẳng hạn chủ quy trình. BA lập và kiểm tra hồ sơ không tự sở hữu mọi kết quả. Người cung cấp phần mềm cũng chưa thể một mình cam kết chờ giảm khi phần chờ thuộc đội xử lý của tổ chức.

### 7.3. Tính giả thuyết công suất từ dữ liệu học tập

Dùng đường cơ sở ở mục 4 và thêm các giả định lập kế hoạch:

- cơ cấu tháng điển hình vẫn là 300 phiếu hợp lệ đủ chứng từ, với 30 ca sai cấp trước thay đổi;
- mục tiêu giả định là còn 6 ca sai cấp, tương đương 2% trên cùng mẫu số;
- mỗi ca chuyển lại tránh được tiết kiệm 20 phút thao tác chủ động, đã định nghĩa tách khỏi thời gian chờ;
- tránh được 15 ca chuyển sai vì thiếu chứng từ; mỗi ca bớt 12 phút thao tác trả/nhận không cần thiết;
- công sức chuẩn bị/bổ sung chứng từ thật vẫn phải làm, không được tính là bị loại bỏ.

Hai nhóm đủ chứng từ và thiếu chứng từ không chồng nhau trong phạm vi đang xét. Công sức tránh được theo giả thuyết:

```text
Nhóm sai cấp: (30 − 6) × 20 / 60 = 8 giờ/tháng
Nhóm thiếu chứng từ bị chuyển đi: 15 × 12 / 60 = 3 giờ/tháng
Tổng: 11 giờ/tháng
Nếu giữ đủ 12 tháng: 132 giờ/năm
```

Nếu đơn giá công sức quy đổi giả lập là 200000 đồng/giờ, giá trị công suất là:

```text
132 × 200000 = 26400000 đồng/năm = 26.4 triệu/năm
```

Đây là **giá trị quy đổi của công suất kỳ vọng**, chưa phải khoản tiết kiệm ngân sách. Chưa có bằng chứng thật về 20/12 phút, khả năng đạt mục tiêu, mức dùng ổn định hay việc sử dụng thời gian giải phóng. Những dữ kiện đó cần được đo và xác nhận.

Thời gian thao tác 20 phút không phải toàn thời gian phiếu nằm chờ. Không nhân cả giờ chờ của người nộp với lương người duyệt nếu không có mô hình và căn cứ. Chờ giảm có thể là lợi ích khác cần đo, chưa quy tiền trong ví dụ.

### 7.4. Bằng chứng hiện có có đủ luận chứng toàn bộ đầu tư không?

Nếu giữ nguyên giả thuyết 26.4 triệu/năm trong ba năm, tối đa đơn giản là `79.2` triệu công suất quy đổi, trước khi điều chỉnh giai đoạn triển khai và mức sử dụng. Con số này thấp hơn tổng nguồn lực O2 là 170 triệu, và chưa có khoản tiết kiệm chi tiền đã được xác nhận.

Vì vậy **chưa đủ căn cứ để nói O2 tự hoàn vốn hoặc tạo lợi nhuận từ lợi ích đã lượng hóa**. Không tính ROI tiền mặt bằng cách lấy 79.2 trừ 170 rồi gọi là hiệu quả tài chính đầy đủ: hai đại lượng còn khác loại và lịch, các lợi ích khác chưa được đo, và công suất chưa chắc được sử dụng.

Kết luận này không tự loại mọi đầu tư. Tổ chức có thể coi việc xử lý đúng điều kiện và có dấu vết là kết quả bắt buộc, rồi chọn cách đáp ứng có chi phí/khả thi phù hợp. Khi đó phải nói rõ cơ sở lựa chọn: đáp ứng nhu cầu bắt buộc với đánh đổi chấp nhận được, không phải một lời hứa tiết kiệm tiền chưa có bằng chứng.

### 7.5. Phụ thuộc của lợi ích

Những điều có thể làm lợi ích không xảy ra:

- các kênh gửi phiếu không cùng áp dụng kiểm tra;
- `FULL` chỉ là tệp đã tải lên, chưa xác minh;
- người dùng tiếp tục chuyển ngoài quy trình;
- log bị ghi đè khi sửa cấp;
- công việc tránh được chuyển thành công sức đối soát lớn hơn ở bước khác;
- nguồn lực xử lý vẫn nghẽn hoặc chưa có ai sử dụng thời gian giải phóng;
- lưu lượng và cơ cấu tháng sau khác giả định.

Đưa các điều này vào yêu cầu, rủi ro và kế hoạch đo. Không dừng ở một cột “lợi ích dự kiến” không có người và điều kiện thực hiện.

## 8. Tách tổng chi phí, khả năng chi trả và nguồn tài trợ

### 8.1. O2 dùng 170 triệu nguồn lực, không đồng nghĩa chi tiền 170 triệu

Phân rã giả lập của O2:

| Nhóm | Chi tiền bên ngoài | Công sức nội bộ quy đổi | Tổng nguồn lực |
|---|---:|---:|---:|
| Thiết lập/chuyển tiếp ban đầu | 60 | 30 | 90 |
| Vận hành/thay đổi năm 1 | 18 | 6 | 24 |
| Vận hành/thay đổi năm 2 | 18 | 6 | 24 |
| Vận hành/thay đổi năm 3 | 18 | 6 | 24 |
| Kết thúc/chuyển giao cuối kỳ | 5 | 3 | 8 |
| Tổng | **119** | **51** | **170** |

Khoản 51 triệu phản ánh nguồn lực có giá trị kinh tế theo quy ước, chưa là toàn bộ tiền tổ chức phải trả thêm. Ngược lại, gọi nội bộ là “miễn phí” cũng sai: họ có giới hạn thời gian và có thể phải hoãn việc khác.

Nguồn chi, lịch thanh toán và mức công sức phải được xác nhận để biết có thực hiện được không. Một phương án có giá trị cao vẫn có thể chưa phù hợp khả năng chi trả trong kỳ. Bài chưa cung cấp nguồn tiền hoặc quyết định phân bổ, nên ghi chưa xác nhận chứ không tự đặt “ngân sách có sẵn”.

### 8.2. Phân kỳ đầu tư với giới hạn rõ

Đề xuất giả lập giai đoạn đầu của O2:

| Khoản | Chi tiền | Nội bộ quy đổi | Tổng |
|---|---:|---:|---:|
| Giai đoạn 1: xác minh và chuẩn bị/thử pilot có giới hạn | 18 | 12 | 30 |
| Phần thiết lập/chuyển tiếp còn lại, chỉ xét nếu bước trước đủ căn cứ | 42 | 18 | 60 |
| Tổng ban đầu như bảng O2 | 60 | 30 | 90 |

30 triệu **đã nằm trong** 90 triệu ban đầu, không cộng thêm thành 200 triệu tổng vòng đời. Đề nghị giai đoạn 1 không đồng nghĩa đã chấp nhận phần còn lại 60 triệu hoặc 80 triệu vận hành/kết thúc sau đó.

Giai đoạn đầu cần có kế hoạch công việc và bằng chứng ước lượng của chính nó. Nếu chưa có điều đó trong hồ sơ thật, bước tiếp theo là hoàn thiện phạm vi/ước lượng để người có quyền xem xét; không dùng số 30 triệu như chuẩn cho mọi POC.

### 8.3. Bảng nguồn và lịch chi trong hồ sơ thật

Cần ghi theo kỳ phù hợp:

- tiền phải chi, người/đơn vị chi và nguồn dự kiến;
- nguồn đó đã xác nhận, đang đề nghị hay chưa xác định;
- công sức nội bộ cần đặt lịch và người cho phép phân bổ;
- nghĩa vụ dài hạn nếu ký hoặc kích hoạt một dịch vụ;
- chi phí thoát, xuất dữ liệu và duy trì khi chưa hoàn tất chuyển đổi;
- khoản dự phòng và nguyên tắc dùng nếu được xác lập.

Không tự chọn tỷ lệ dự phòng hoặc chiết khấu rồi coi là chuẩn tổ chức. Nếu cần phân tích giá trị hiện tại, dòng tiền và tỷ lệ phải cùng đơn vị kỳ, nhất quán giá danh nghĩa/thực và được xác nhận theo cơ chế áp dụng. Bài chỉ minh họa cấu trúc, không khuyến nghị đầu tư tài chính.

## 9. Rủi ro, bất định và độ nhạy là một phần lập luận

### 9.1. Viết rủi ro có nguyên nhân và hành động

| Mã | Nguyên nhân/điều có thể xảy ra | Tác động tới luận chứng | Việc đề xuất và bằng chứng |
|---|---|---|---|
| R1 | API hoặc nhập hàng loạt bỏ qua kiểm tra | phương án không đáp ứng quy tắc, lợi ích không xảy ra | thử toàn luồng từng kênh pilot, giữ đầu vào/kết quả/tác vụ |
| R2 | trạng thái chứng từ sai nghĩa | phiếu chưa đủ vẫn được chọn cấp | xác nhận hợp đồng và nguồn `FULL`, thêm trạng thái chưa rõ |
| R3 | công cụ không giữ mốc/cấp lần đầu | không đo được giá trị hoặc nguyên nhân lỗi | thử ca sửa/chuyển cấp, đối soát log gốc |
| R4 | nội bộ chưa có công suất nhận việc | lịch và chi phí thực hiện khác giả định | xác nhận người nhận, thời gian và công việc phải đánh đổi |
| R5 | mức dùng hoặc loại phiếu tăng | cần cấu hình/hạ tầng/hỗ trợ mới | kịch bản tăng trưởng, ngưỡng xem lại và ước lượng cập nhật |
| R6 | lợi ích công suất thấp hơn giả thuyết | luận chứng kinh tế yếu hơn | đo phút thao tác và mức giảm làm lại, báo khoảng |

Rủi ro không phải cứ liệt kê là đã xử lý. Cần người sở hữu, hành động, thời điểm và cách thấy hành động có tác dụng. Một vấn đề đã xảy ra và một điều chưa rõ cần khảo sát cũng phải được ghi đúng trạng thái, không gom hết thành rủi ro tương lai.

### 9.2. Kiểm tra giả định làm thay đổi kết luận

Một phân tích độ nhạy hữu ích xem điều có thể đảo lựa chọn hoặc làm bước đầu tư không còn đáng làm:

- nếu O2 cần thêm trên 38 triệu để đạt cùng phạm vi, chênh tổng với O1 sẽ thay đổi thêm; cần đánh giá lại cả mức đáp ứng và chi phí, không chỉ giá;
- nếu công suất tránh được chỉ 5.5 giờ/tháng thay vì 11, giá trị quy đổi còn một nửa trong cùng đơn giá;
- nếu vận hành không dùng được log, mục tiêu học của pilot chưa đạt dù logic chọn cấp đúng;
- nếu nhiều đơn vị cần dùng chung được xác nhận, lợi thế của O3 có thể đáng khảo sát lại;
- nếu thời gian xác minh nguồn kéo dài, cả lịch giá trị và công sức có thể tăng.

Không gán xác suất từ một khoảng đơn thuần. Nếu x là khoản riêng của O2 chưa tính, `170 + x` chỉ là công thức; x phải có công việc và nguồn ước lượng, không được thêm tùy ý để làm lựa chọn khác thắng. Khi giả định chung đổi, xem ảnh hưởng của mọi phương án cùng phạm vi.

### 9.3. Điều chưa biết có thể trở thành mục tiêu của giai đoạn đầu

Giai đoạn 1 được đề xuất để kiểm tra: O2 có thực hiện đúng quy tắc qua các kênh pilot, cung cấp log có nghĩa và được người vận hành nhận trách nhiệm hay không. Đây là các câu hỏi có thể làm đổi khuyến nghị.

Nếu chỉ thiếu một số chi tiết không ảnh hưởng lựa chọn, không cần kéo dài khám phá vô hạn. Nếu thiếu điều kiện cốt lõi, không gọi là “chi tiết kỹ thuật làm sau” rồi xin cam kết toàn bộ. Ghi rõ bằng chứng nào đủ để xét bước tiếp.

## 10. Chứng minh đường thực hiện và tiếp nhận vận hành

### 10.1. Khả thi cung ứng, chi trả và thực hiện là các câu hỏi riêng

Một phương án có thể hấp dẫn về lợi ích nhưng chưa có bên cung cấp được thành phần cần thiết. Nó cũng có thể khả thi kỹ thuật nhưng chưa có nguồn chi hoặc người vận hành. Hồ sơ cần trả lời:

| Góc nhìn | Nội dung cần có |
|---|---|
| Cung ứng | tự làm, cấu hình, thuê hỗ trợ hay kết hợp; thành phần, trách nhiệm, điều kiện sử dụng và bằng chứng khả năng |
| Chi trả | lịch chi tiền, nguồn, trạng thái xác nhận và công suất nội bộ |
| Thực hiện | công việc, phụ thuộc, người nhận, lịch có căn cứ và điều kiện chuyển bước |
| Vận hành | người tiếp nhận, hỗ trợ, quản trị quy tắc, log và xử lý sự cố |
| Chuyển tiếp | dữ liệu cũ, hồ sơ đang mở, cùng tồn tại và điều kiện ngừng cách cũ |

Không mặc định phải mua từ một nhà cung cấp. Cấu hình nội bộ cũng có phụ thuộc vào kỹ năng, quyền sử dụng và lịch thay đổi. Thuê ngoài cũng chưa chuyển toàn bộ trách nhiệm với dữ liệu, chính sách và lợi ích sang người bán.

### 10.2. Lộ trình đề xuất theo bằng chứng

| Bước | Kết quả cần tạo | Điều kiện để xét đi tiếp |
|---|---|---|
| Chuẩn bị giai đoạn 1 | phạm vi, người nhận, hợp đồng dữ liệu, ca chuẩn và ước lượng công việc | người có quyền chấp nhận nguồn lực của bước này |
| Xác minh O2 trong môi trường thử | tiền/chứng từ/ngưỡng đúng qua mọi kênh pilot, đầu ra và tác vụ phù hợp | mọi ca bắt buộc được xác nhận, lỗi kỹ thuật không bị giả làm kết quả nghiệp vụ |
| Pilot có giới hạn nếu đủ điều kiện | dữ liệu sử dụng, log, công sức, vấn đề và bằng chứng vận hành | quy tắc, phân công, xử lý lỗi và đo được chốt trước kích hoạt |
| Đánh giá lại business case | chi phí cập nhật, kết quả thực, giả định và lựa chọn còn phù hợp | người có quyền xét phần thiết lập còn lại, vận hành hoặc hướng thay thế |
| Mở rộng trong phạm vi được duyệt | người/nguồn/kênh mới cùng đáp ứng | có bằng chứng cho phạm vi mới, không suy toàn tổ chức từ một pilot |

Bảng không ấn định mọi dự án phải có cùng các cổng quản trị. Đây là thiết kế đề xuất để giới hạn mức cam kết theo bằng chứng của tình huống. Nếu tổ chức đã có cơ chế khác phù hợp, dùng cơ chế đó và giữ rõ đối tượng quyết định.

### 10.3. Điều kiện trước khi xử lý hồ sơ bằng cơ chế mới

Cần xác nhận:

- đầu vào tiền theo đồng, số nguyên dương, không có chuyển kiểu hoặc làm tròn ngầm trái hợp đồng;
- danh mục và trạng thái chứng từ có nghĩa rõ, có người xác minh;
- phiếu chưa đủ điều kiện không có cấp/tác vụ duyệt được tạo qua kênh pilot;
- đủ điều kiện thì ngưỡng đúng, gồm ca đúng 20 triệu;
- người giữ vai trò được chỉ định hợp lệ, có cách tiếp nhận vấn đề;
- log giữ cấp lần đầu, vào hàng đợi, bắt đầu xử lý và trạng thái chưa rõ;
- hồ sơ đang mở được xử lý theo cách chuyển tiếp đã chốt;
- người có quyền quyết định bước đó đã xem bằng chứng theo phạm vi.

Nếu điều kiện chức năng bắt buộc chưa đạt, không dùng một tỷ lệ tổng ca đạt để cho phép bỏ qua. “Có điều kiện” phải chỉ ra điều kiện hoàn tất trước hành động nào; không có nghĩa được vận hành ngay rồi làm rõ sau.

### 10.4. Bàn giao không chỉ là tệp cấu hình

Hồ sơ vận hành cần nguồn quy tắc, mô hình/cấu hình, ca chuẩn, phiên bản, dữ liệu, hướng dẫn, người sở hữu và vấn đề mở. Cần biết khi ngưỡng hoặc nguồn dữ liệu đổi thì ai đánh giá tác động và ai được quyền phê duyệt.

Ngưỡng 20 triệu trong bài giữ nguyên. Nếu tương lai có chính sách mới, phải phân tích mốc hiệu lực, hồ sơ gửi lại và cấp lịch sử; không lấy bản mới để chấm một cấp cũ là sai mà không xét chính sách áp dụng khi đó.

## 11. Kế hoạch đo lợi ích và điều kiện xem lại

### 11.1. Thời gian chờ cần mốc đúng nghĩa

Định nghĩa đề xuất:

```text
Chờ đã kết thúc = bắt đầu xử lý tại cấp duyệt − vào hàng đợi cấp duyệt
Tuổi hàng đợi đang mở = mốc báo cáo − vào hàng đợi cấp duyệt
```

Hàng đợi cấp duyệt bắt đầu sau khi phiếu đã hợp lệ và đủ chứng từ. Phê duyệt xong khác bắt đầu xử lý. Nếu cần đo chờ ở tiếp nhận hoặc bổ sung, dùng chỉ số riêng có mốc rõ.

Hai ca giả lập độc lập với tập 400 phiếu:

| Ca | Vào hàng đợi | Bắt đầu xử lý | Mốc báo cáo | Kết quả |
|---|---|---|---|---|
| W1 | 08:00 | 08:30 | 11:00 | chờ đã kết thúc 30 phút |
| W2 | 08:10 | chưa bắt đầu, trạng thái mở đã xác nhận | 11:00 | tuổi mở 170 phút; chờ đã kết thúc chưa có |

Không gán W2 bằng 0 để tính trung bình chờ đã kết thúc. Cũng không trộn 170 với 30 như hai giá trị cùng loại. Nếu chỉ thiếu timestamp và chưa biết trạng thái, chưa đủ căn cứ gọi đang mở; cần báo dữ liệu chưa xác định.

### 11.2. Sai cấp lần đầu và lỗi tiếp nhận

Định nghĩa:

```text
Tỷ lệ sai cấp lần đầu =
  số phiếu tiền hợp lệ, đủ chứng từ bị chọn sai cấp ngay lần đầu
  / số phiếu tiền hợp lệ, đủ chứng từ đã định tuyến lần đầu × 100%
```

Tập đường cơ sở giả lập có `30/300 = 10%`. Kịch bản mục tiêu là `6/300 = 2%`. Chênh lệch là **8 điểm phần trăm**; nếu tính mức giảm tương đối theo giả thuyết là `(10% − 2%) / 10% = 80%`. Hai cách diễn đạt khác nhau, và cả hai vẫn là kỳ vọng, chưa phải kết quả đo sau thay đổi.

Phiếu thiếu chứng từ bị chọn cấp là vi phạm tiếp nhận riêng. Sửa lại cấp không xóa lần đầu. Thiếu log cấp lần đầu không tự là đúng; báo độ bao phủ và tỷ lệ quan sát được với mẫu số rõ. Nếu mẫu số bằng không, báo chưa có dữ liệu đo, không ghi 0%.

### 11.3. Ai sở hữu phép đo và bằng chứng lợi ích?

| Nội dung | Vai trò xác nhận đề xuất | Bằng chứng |
|---|---|---|
| quy tắc và ca chuẩn | chuyên gia nghiệp vụ, người được giao quyền với nguồn | nguồn, phạm vi, kết quả mong đợi và phiên bản |
| mốc chờ/cấp lần đầu | chủ quy trình và vận hành | cách ghi, log gốc, ca chuyển lại, trạng thái mở |
| dữ liệu và phép tổng hợp | đầu mối dữ liệu cùng người rà soát | khóa phiếu, bộ lọc, tử/mẫu số, log thiếu |
| giờ thao tác tránh được | người sở hữu lợi ích và người làm việc | quan sát thời gian có phạm vi, nhóm trước/sau không chồng |
| tiết kiệm chi tiền nếu có | đầu mối được giao theo dõi chi phí | khoản chi thực giảm, thời điểm và người xác nhận |
| sử dụng công suất giải phóng | chủ đơn vị/quy trình | công việc được tiếp nhận và thời gian thực dùng |

Các vai trò cần gắn người giữ và xác nhận nhận trách nhiệm trong hồ sơ thật. Không tự giao kết quả cho BA hoặc một nhóm chưa có quyền dữ liệu/vận hành.

### 11.4. So sánh trước/sau cần kiểm tra bối cảnh

Xác định cùng phạm vi, kỳ đo, loại phiếu, kênh, nhóm tiền và định nghĩa. Xem thay đổi về người xử lý, lưu lượng, mức hỗ trợ pilot và chất lượng dữ liệu. Một nhóm được theo sát có thể làm tốt hơn mà chưa chứng minh cơ chế sẽ giữ được khi mở rộng.

Nếu chi phí hoặc lợi ích khác giả thuyết, cập nhật business case. Nếu dữ liệu đo chưa đủ, báo chưa kết luận thay vì công bố một mức giảm. Nếu xuất hiện lỗi tiền/chứng từ nghiêm trọng trong phạm vi, xử lý theo cơ chế vận hành có quyền và đánh giá lại điều kiện, không chờ hết kỳ báo cáo mới xem.

## 12. Ví dụ bản tóm tắt business case

Bản dưới là **mẫu giả lập để xem cấu trúc**, chưa phải hồ sơ sẵn sàng đầu tư thật.

> **Quyết định đề nghị:** xem xét dành nguồn lực giai đoạn 1 trị giá 30 triệu đồng cho O2, gồm 18 triệu chi tiền và 12 triệu công sức nội bộ quy đổi, để xác minh và thử phạm vi tiếp nhận/định tuyến tại một đơn vị. Khoản này nằm trong 90 triệu ban đầu của kịch bản O2, không cộng thêm vào tổng vòng đời 170 triệu. Chưa đề nghị chấp nhận toàn bộ cam kết 36 tháng.
>
> **Vấn đề:** tập giả lập một tháng có 30/300 phiếu đủ điều kiện sai cấp lần đầu và 15/60 phiếu tiền hợp lệ nhưng thiếu chứng từ vẫn bị chuyển đi. Cần bảo đảm kiểm tra số nguyên dương trước, trả bổ sung trước chọn cấp và áp đúng ngưỡng 20 triệu, đồng thời có dấu vết đo.
>
> **Lựa chọn:** đã xác định O1 kiểm tra có người với công cụ ghi vết, O2 cấu hình/bổ sung nền tảng hiện có và O3 thành phần tích hợp riêng. Ước lượng tổng 36 tháng lần lượt là 132, 170 và 226 triệu theo cùng phạm vi giả định. Chưa có đủ bằng chứng khả năng để xếp hạng đầu tư toàn bộ.
>
> **Lý do đề xuất bước O2:** kiểm tra xem khả năng sẵn có có đáp ứng đúng điều kiện, mọi kênh pilot và log cần thiết không trước khi xét xây thêm thành phần. O1 vẫn được giữ để so năng lực và công sức; O3 được xem lại nếu có bằng chứng O2 không đáp ứng hoặc nhu cầu dùng chung trở nên rõ. Đây là lý do chọn bước giảm bất định, không phải khẳng định O2 đã tối ưu.
>
> **Giá trị và giới hạn:** kịch bản lợi ích tạo 11 giờ công suất/tháng, quy đổi 26.4 triệu/năm ở đơn giá giả lập; chưa phải tiết kiệm chi tiền. Ngay cả giả định giữ trọn ba năm cũng chưa đủ chứng minh tự hoàn vốn tổng nguồn lực O2. Giá trị chất lượng/kiểm soát và mức công sức thực cần được xác nhận.
>
> **Điều kiện đi tiếp:** có nguồn dữ liệu đúng nghĩa, toàn bộ ca bắt buộc đúng qua kênh pilot, không tạo tác vụ cho phiếu bị chặn, log đối soát được và người vận hành nhận trách nhiệm. Sau pilot, cập nhật chi phí, lợi ích, phương án và khả năng chi trả trước khi xin phần đầu tư còn lại. Nếu điều kiện không đáp ứng, sửa, đổi biến thể hoặc dừng hướng theo quyết định được giao.

Bản tóm tắt thể hiện một đề xuất cụ thể cùng giới hạn. Nó không che O1 có ước lượng thấp hơn hoặc lợi ích tài chính còn yếu. Người nhận có thể chấp nhận, yêu cầu thêm căn cứ, chọn hướng khác hoặc bác việc đầu tư giai đoạn đó.

Trong hồ sơ thật cần có bảng công việc, nguồn ước lượng 30 triệu, người nhận nguồn lực và quyền quyết định. Viết một business case rõ không tự thay cho các bằng chứng đó.

## 13. Giữ dữ liệu các tình huống độc lập

### 13.1. Hoàn tiền: đặt đúng vấn đề và lợi ích

Dữ kiện riêng: đơn `900000` đồng, hai lần hoàn gốc R1 `300000`, R2 `200000`; R2 gửi lại cùng mã. Giả định hai lần gốc đã ghi nhận thành công, không có khoản khác trong phạm vi. Số dư đúng sau hai lần là `400000`, bản gửi lại không tạo khoản hoàn thứ ba.

Một business case cho chống lặp cần số ca, tần suất, tổn thất hoặc công sức đối soát có căn cứ; không lấy một yêu cầu trùng 200000 rồi tự nhân mọi đơn hàng để gọi là lợi ích tránh mất tiền. Cần khóa ổn định, lịch sử và trạng thái ghi nhận, cùng cơ chế thực thi không xử lý lặp khi có đồng thời nếu đó là phạm vi cần đáp ứng.

Giá trị kỳ vọng có thể gồm tránh giao dịch lặp và giảm đối soát, nhưng cần phân biệt tiền thực đã mất, khoản đang có nguy cơ và giờ thao tác. Không lấy ngưỡng duyệt phiếu 20 triệu làm chính sách hoàn tiền vì dữ kiện không cung cấp điều đó.

### 13.2. Fit-Gap và nhà cung cấp

Bài Fit-Gap dùng hai CRM giả lập CRM_A/CRM_B. Business case phải truy từ nhu cầu tới mức phù hợp, chênh lệch, bằng chứng còn `UNKNOWN`, chi phí lấp gap và khả năng tạo giá trị. Không tự gán tính năng hoặc báo giá sản phẩm thật.

Bài lựa chọn nhà cung cấp dùng ba hồ sơ khác: NCC_1, NCC_2, NCC_3. Loại bên chưa chứng minh đủ điều kiện trước khi chấm. Giá thấp hoặc điểm demo cao không bù điều kiện. Nếu NCC_2 chưa chứng minh đủ, giữ không chấm/không xếp hạng trong vòng hiện tại, không cho điểm 0 rồi đưa vào tổng.

Hai CRM, ba hồ sơ và O1–O3 của phiếu là các tập độc lập. Không lấy chi phí 132/170/226 hoặc kết luận đủ điều kiện từ tập này điền sang tập kia. Kỹ thuật lập luận có thể dùng lại, dữ kiện phải giữ đúng phạm vi.

### 13.3. API giao hàng: đầu tư gắn với khả năng đối soát

Đối soát theo cặp mã vận đơn–mã sự kiện. Giả định minh họa WB001 kỳ vọng E1, E2, E3 theo thứ tự nghiệp vụ, nhưng nhận E1, E3, E3 gửi lại rồi E2. E3 lặp không tăng sự kiện duy nhất hoặc được xử lý lần hai. E2 chưa có sau E3 có thể đến muộn; khi đến thì đối soát theo hợp đồng, không lấy dòng nhận cuối làm trạng thái mới nhất.

Luận chứng đầu tư cần biết tần suất trùng/đến muộn/thất lạc, tác động và công sức khôi phục. Muốn nghi thất lạc phải có nguồn kỳ vọng và mốc chờ đã thống nhất. Bản ghi đã nhận thiếu `eventId` khác với một sự kiện hoàn toàn chưa nhận.

Các phương án có thể khác nhau về lưu lịch sử, vùng chờ, phát lại, cảnh báo và người xử lý đối soát. Chi phí không chỉ là phí API. Lợi ích không chỉ là số sự kiện đi qua; cần kết quả trạng thái đúng và không áp tác động lặp. Bài không tuyên bố một nền tảng cụ thể đã đáp ứng các điều đó.

## 14. Bài tập

### Bài 1 — Nối cấu trúc với quyết định

Một đề xuất chỉ viết: “Cần mua hệ thống mới để tăng hiệu quả; ngân sách 170 triệu”. Chỉ ra các phần còn thiếu. Viết lại câu quyết định đề nghị cho giai đoạn 1 của O2, gồm chi tiền, công sức, phạm vi và phần chưa được cam kết.

Nêu vì sao business case không thay đặc tả yêu cầu hoặc quyết định phê duyệt thực tế.

### Bài 2 — Đọc đúng đường cơ sở

Dùng 400 phiếu giả lập: 40 sai tiền, 60 tiền hợp lệ thiếu chứng từ, 300 đủ điều kiện; 15 phiếu thiếu chứng từ vẫn bị chuyển đi và 30 phiếu đủ điều kiện sai cấp lần đầu.

1. Tính tỷ lệ sai cấp theo định nghĩa.
2. Có được dùng 45/400 và gọi bằng cùng tên không?
3. Nêu kết quả cần có cho `20000000/FULL`, `20000000/MISSING`, `12500000.50/FULL` và `-100/MISSING`.
4. Nêu dữ kiện phải có trước khi ngoại suy một tháng thành ba năm.

### Bài 3 — Lợi ích, chi phí và công suất

Theo giả thuyết, sai cấp từ 30 xuống 6, bớt 20 phút/ca; tránh 15 ca chuyển phiếu thiếu chứng từ, bớt 12 phút/ca. Đơn giá công sức là 200000 đồng/giờ.

1. Tính giờ/tháng, giờ/năm và giá trị quy đổi/năm.
2. Giải thích vì sao không gọi đó là tiết kiệm ngân sách đã xác nhận.
3. Tính tổng O1/O2/O3 theo bảng 36 tháng.
4. Nêu vì sao chưa đủ căn cứ nói O2 hoàn vốn từ lợi ích này.
5. Tính thay đổi 10% xuống 2% bằng điểm phần trăm và phần trăm giảm tương đối.

### Bài 4 — Khả năng chi trả và đầu tư theo giai đoạn

Dùng phân rã O2:

1. Tính tổng chi tiền và tổng công sức nội bộ quy đổi.
2. Giải thích 30 triệu giai đoạn 1 có cộng thêm vào tổng 170 không.
3. Viết ba điều kiện có bằng chứng để xét bước tiếp.
4. Nếu O2 không giữ được cấp lần đầu qua API, có thể coi dashboard đẹp là đủ để tiếp tục mở rộng không?
5. Nếu có kết quả pilot thuận lợi, vì sao vẫn cần cập nhật khả năng chi trả và phân công trước cam kết tiếp?

### Bài 5 — Đo và giữ phạm vi dữ kiện

1. W1 vào hàng đợi 08:00, bắt đầu 08:30; W2 vào 08:10, còn mở đã xác nhận lúc 11:00. Tính các giá trị có thể tính và nêu giá trị chưa có.
2. Đơn `900000`, hoàn `300000`, `200000`, bản thứ hai gửi trùng: số dư đúng, khóa cần đối soát và hai giả định lợi ích cần kiểm tra là gì?
3. NCC_2 chưa chứng minh đủ điều kiện nhưng rẻ nhất: xử lý trong bảng chấm thế nào?
4. Với E1, E3, E3, E2, dữ kiện nào cần để nghi thất lạc thay vì chỉ ghi đến muộn/chưa nhận?
5. Nêu hai điều có thể khiến business case phải xem lại và người/vai trò cần tham gia.

## 15. Tự đối chiếu đáp án

### Đáp án Bài 1

Còn thiếu vấn đề có nguồn, hiện trạng, mục tiêu/phạm vi, lựa chọn khác, lợi ích, chi phí vòng đời/dòng chi, nguồn lực, rủi ro, điều kiện và kế hoạch đo. “Hiệu quả” chưa nói điều gì thay đổi hoặc ai hưởng lợi.

Một câu phù hợp: đề xuất xem xét 30 triệu nguồn lực cho giai đoạn 1 O2, gồm 18 triệu chi tiền và 12 triệu nội bộ quy đổi, để xác minh và thử tại một đơn vị với quy tắc hiện hành. Khoản nằm trong 90 triệu ban đầu, chưa cam kết tổng 36 tháng 170 triệu hay triển khai toàn tổ chức; cần bằng chứng phạm vi/ước lượng trước quyết định thật.

Business case trả lời vì sao và nên dành nguồn lực cho bước nào. Đặc tả trả lời cần hành vi/dữ liệu/chất lượng gì. Người có quyền vẫn phải quyết định thực tế; bản kiến nghị không tự là phê duyệt.

### Đáp án Bài 2

Tỷ lệ sai cấp của phiếu đủ điều kiện là `30/300 = 10%`. Có thể tạo chỉ số khác là 45 vi phạm đã nêu trên 400 phiếu, nhưng phải định nghĩa riêng; không gọi nó bằng cùng tên vì trộn lỗi tiếp nhận với sai cấp và đổi mẫu số.

`20000000/FULL` chọn giám đốc. `20000000/MISSING` trả bổ sung, chưa chọn cấp. `12500000.50/FULL` sai tiền không nguyên, không làm tròn. `-100/MISSING` xử lý sai tiền trước, chưa dùng nhánh chứng từ để chọn cấp.

Ngoại suy cần căn cứ về mức dùng, cơ cấu, thời kỳ đại diện, nguồn, khóa phiếu, log đầy đủ, mùa vụ và giả định thay đổi; cũng cần lịch triển khai và mức sử dụng phương án. Một tập giả lập không chứng minh các dữ kiện đó ngoài đời.

### Đáp án Bài 3

Sai cấp tránh được 24 ca, cho `24×20/60 = 8` giờ/tháng. Nhóm thiếu chứng từ cho `15×12/60 = 3` giờ. Tổng 11 giờ/tháng, 132 giờ/năm nếu giữ đủ 12 tháng; quy đổi 26.4 triệu/năm.

Đây là công suất kỳ vọng, chưa phải khoản chi lương/tăng ca/thuê ngoài giảm thực. Cần đo thời gian, số ca và cách sử dụng giờ giải phóng. Không tính lại cùng giờ đó thành một khoản lợi ích khác.

O1 = 132, O2 = 170, O3 = 226 triệu theo giả định. Ba năm đủ mức công suất chỉ cho giá trị quy đổi đơn giản 79.2 triệu, chưa điều chỉnh lịch/mức dùng, thấp hơn 170 và khác với tiết kiệm tiền. Chưa đủ để nói tự hoàn vốn, chưa có mô hình dòng lợi ích phù hợp hoặc các lợi ích khác đã xác nhận.

10% xuống 2% là giảm 8 điểm phần trăm hoặc giảm tương đối 80%. Trong bài đó là mục tiêu giả định, không phải kết quả đạt sau thay đổi và không cho phép cố ý sai 2%.

### Đáp án Bài 4

Chi tiền O2 là `60 + 3×18 + 5 = 119` triệu. Công sức nội bộ quy đổi là `30 + 3×6 + 3 = 51` triệu. Tổng nguồn lực là 170. Giai đoạn 1 gồm 18/12 = 30 đã nằm trong 60/30 = 90 ban đầu, không cộng lại thành 200.

Các điều kiện có thể gồm: ca bắt buộc đúng qua mọi kênh pilot, nguồn `FULL` có nghĩa đã xác minh đủ, log giữ cấp lần đầu/mốc chờ và người vận hành nhận trách nhiệm. Mỗi điều kiện cần phiên bản, ca/dữ liệu, người xác nhận và hành động nếu chưa đạt.

Dashboard không bù thiếu log qua API. Phải sửa, bổ sung thành phần hoặc đánh giá lại phạm vi trước khi tuyên bố đo được/mở rộng. Pilot thuận lợi vẫn chưa tạo ngân sách hoặc công suất cho giai đoạn sau; cập nhật tổng chi, nghĩa vụ, người nhận việc, phạm vi và rủi ro để người có quyền xem xét.

### Đáp án Bài 5

W1 chờ đã kết thúc 30 phút. W2 có tuổi hàng đợi mở 170 phút tại 11:00; chờ đã kết thúc chưa có. Không nhập 0 hoặc 170 vào cùng chỉ số chờ hoàn tất với W1.

Hoàn tiền sau hai lần gốc là `400000`; bản R2 trùng không giảm thêm. Đối soát khóa yêu cầu theo đúng đơn hàng/phạm vi, trạng thái đã ghi nhận và số lần tác động. Cần biết tần suất/tác động trùng thực tế và cơ chế có tránh xử lý lặp kể cả điều kiện lỗi/đồng thời cần xét không; chưa được ngoại suy một bản trùng thành lợi ích toàn bộ lưu lượng.

NCC_2 bị loại trước chấm trong vòng hiện tại; tổng/hạng không áp dụng, không phải điểm 0 hoặc được bù bởi giá thấp. Nếu quy trình cho bổ sung, xác nhận đủ điều kiện trước khi chấm. Ba hồ sơ độc lập với hai CRM và O1–O3.

API cần danh sách kỳ vọng, cặp mã vận đơn–mã sự kiện, ảnh chụp nhận và mốc chờ đã thống nhất để nghi thất lạc. E3 đến trước E2 chưa đủ kết luận mất. E3 gửi lại không xử lý lần hai; E2 đến sau khép khoảng trống theo hợp đồng nghiệp vụ.

Điều kiện xem lại có thể là chi phí/nguồn lực vượt giả định, nhu cầu mở rộng khác, không đo được lợi ích hoặc chính sách/nguồn dữ liệu đổi. Chủ sở hữu cùng BA, nguồn dữ liệu, vận hành, người ước lượng và người có thẩm quyền tương ứng cần cập nhật căn cứ, không tự giữ quyết định cũ bất kể bối cảnh.

## 16. Những lỗi làm business case mất giá trị quyết định

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Mở bằng danh mục mua sắm | chưa có lý do thay đổi | bắt đầu từ vấn đề, nguồn và mục tiêu |
| Không có phương án đối chứng | lựa chọn trông như đã chốt | giữ hiện trạng và các cách đáp ứng khác có nghĩa |
| Lợi ích không có chủ và phép đo | không biết ai xác nhận hoặc hiện thực hóa | lập hồ sơ lợi ích, nguồn và trách nhiệm |
| Giờ tiết kiệm được coi là tiền ngân sách | lợi ích tài chính bị phóng đại | tách công suất, chi tiền và chất lượng |
| Chỉ tính license/đầu tư ban đầu | bỏ vận hành, chuyển tiếp và kết thúc | lập tổng vòng đời cùng phạm vi/kỳ |
| Cộng giai đoạn 1 thêm vào tổng đã gồm nó | đếm trùng chi phí | giữ phân rã và quan hệ khoản tổng–khoản con |
| Giảm tỷ lệ tương đối với điểm phần trăm bị trộn | mức cải thiện bị hiểu sai | ghi công thức và mẫu số |
| Chưa có nguồn tiền nhưng ghi đã khả thi tài chính | người quyết định hiểu sai mức cam kết | ghi trạng thái nguồn và lịch chi |
| Có điểm số nên bỏ ca bắt buộc sai | giá trị/chi phí che vi phạm chức năng | sàng lọc điều kiện trước tổng hợp |
| Go-live được gọi là đã tạo giá trị | thiếu kết quả sử dụng và đo | định nghĩa mốc và bằng chứng |
| Điều kiện chỉ là “làm cho tốt” | không kiểm tra hoặc giao việc được | gắn tiêu chí, bằng chứng, người xác nhận và mốc |
| Business case chỉ viết một lần | đầu tư tiếp khi giả định không còn đúng | cập nhật phiên bản và dấu hiệu xem lại |

Business case thuyết phục bằng chuỗi căn cứ có thể kiểm tra: vấn đề nào đáng giải, lựa chọn nào đáp ứng, giá trị nào có thể tạo, nguồn lực nào phải bỏ và bước nào nên được cho phép lúc này. Phần chưa biết cần được nêu rõ để quyết định phản ánh đúng mức bằng chứng đang có.