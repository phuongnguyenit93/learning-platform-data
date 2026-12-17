# Chuyển nhu cầu và khoảng trống thành tập phương án khả thi

## 1. Mục tiêu và đầu ra của khám phá giải pháp

Sau bài này, bạn có thể:

- diễn đạt nhu cầu theo kết quả mong muốn thay vì tên sản phẩm hoặc màn hình;
- biến khoảng trống hiện tại–tương lai thành năng lực cần có và tiêu chí kiểm tra được;
- hình thành những phương án khác nhau về cách đáp ứng nhu cầu;
- mô tả mỗi phương án đủ đầy để so sánh công bằng;
- sàng lọc theo ràng buộc bắt buộc, dữ kiện khả thi và giả định còn mở;
- bàn giao một tập phương án có truy vết, bằng chứng và bước xác minh tiếp theo.

Đầu ra của bài là **một tập phương án đủ rõ và có căn cứ để tiếp tục đánh giá**, chưa phải quyết định mua sản phẩm hay triển khai. Một phương án khả thi sơ bộ cần có cách tạo ra kết quả mong muốn, có đường thực hiện trong bối cảnh tổ chức và không trái ràng buộc đã biết. Những phần chưa chứng minh được phải được ghi thành điều kiện cần xác minh.

Khám phá giải pháp không kết thúc ở một danh sách ý tưởng. “Làm app”, “dùng workflow” và “đào tạo lại” chưa đủ để biết ai làm việc gì, dữ liệu ở đâu, khoảng trống nào được lấp và điều gì vẫn còn thiếu.

IIBA mô tả Define Design Options là hoạt động khám phá các cách đáp ứng nhu cầu và phân bổ yêu cầu vào thành phần giải pháp; cách tiếp cận có thể gồm tự xây, mua hoặc kết hợp. Tài liệu cũng khuyến khích tránh chốt thiết kế quá sớm. Xem [IIBA — Define Design Options](https://www.iiba.org/contentassets/be4de45e850d4d30b78e8c4d7ca0c967/all-task-cards-req-analysis-and-design-def.pdf).

## 2. Phân biệt nhu cầu, khoảng trống, năng lực và phương án

### 2.1. Bốn khái niệm nối với nhau

| Khái niệm | Câu hỏi trả lời | Ví dụ trong tình huống giả lập |
|---|---|---|
| Nhu cầu | vì sao tổ chức cần thay đổi, kết quả nào có giá trị? | tiếp nhận phiếu đúng điều kiện, chọn đúng cấp và nhìn được nơi chờ |
| Khoảng trống | hiện trạng thiếu hoặc khác điều gì so với trạng thái cần có? | có phiếu thiếu chứng từ vẫn được đưa tới cấp duyệt |
| Năng lực cần có | tổ chức phải làm được việc gì để lấp khoảng trống? | xác định đủ/thiếu chứng từ trước khi chọn cấp |
| Phương án | bằng cách nào, với con người, quy trình, dữ liệu và công cụ nào? | kiểm tra tiếp nhận có hướng dẫn và ghi vết; hoặc cấu hình kiểm tra trong hệ thống hiện có |

Một năng lực có thể được thực hiện bằng nhiều cách. Một phương án thường cần phối hợp nhiều năng lực. Ví dụ kiểm tra chứng từ bằng phần mềm vẫn cần người xác định danh mục, nguồn quy tắc và hành động khi chưa thể xác minh.

### 2.2. Yêu cầu của người dùng có thể chứa sẵn thiết kế

Người dùng nói: “Cần thêm một màn hình chọn người duyệt”. Đây có thể là một đề xuất giải pháp, chưa phải toàn bộ nhu cầu.

BA cần làm rõ:

- tình huống nào khiến người dùng phải chọn lại;
- vấn đề là không biết cấp, không tìm được người đang giữ vai trò hay phân quyền chưa rõ;
- có bao nhiêu phiếu gặp vấn đề trong phạm vi nào;
- khi kết quả đúng thì người dùng và quy trình sẽ khác ra sao;
- phần nào là quy tắc bắt buộc, phần nào là cách làm quen thuộc hiện nay.

Nếu nguyên nhân là dùng `>` thay vì `>=` ở đúng ngưỡng, một màn hình mới chưa chắc giải quyết. Nếu cấp đã đúng nhưng chưa có người nhận việc được chỉ định, sửa bảng ngưỡng cũng chưa đủ.

Không cần bác bỏ yêu cầu màn hình. Hãy giữ nó như một ý tưởng, truy về nhu cầu và so sánh với những cách khác có thể đạt cùng kết quả.

### 2.3. Khoảng trống phải có phạm vi và căn cứ

Mẫu đề xuất:

```text
Mã khoảng trống:
Hiện trạng quan sát hoặc dữ kiện đã biết:
Trạng thái cần có và căn cứ:
Đối tượng, phạm vi, thời kỳ:
Hệ quả đối với người dùng hoặc mục tiêu:
Bằng chứng hiện có:
Nguyên nhân đã xác nhận:
Giả thuyết nguyên nhân còn phải kiểm tra:
Người xác nhận và câu hỏi đang mở:
```

“Quy trình chưa tối ưu” quá chung để sinh phương án. “Trong tập ca giả lập, phiếu đủ chứng từ đúng 20 triệu bị đưa đến trưởng bộ phận thay vì giám đốc” chỉ ra một chênh lệch kiểm tra được. Nhưng chênh lệch đó chưa chứng minh nguyên nhân là phần mềm, người nhập hay cấu hình phiên bản; cần tách quan sát với suy đoán.

## 3. Tình huống xuyên suốt: tiếp nhận và định tuyến phiếu

### 3.1. Quy tắc không được làm mất khi khám phá phương án

Dữ kiện giả lập của bài:

1. Trước tiên kiểm tra số tiền là số nguyên dương, đơn vị đồng.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại bổ sung trước khi chọn cấp duyệt.
3. Chỉ với phiếu hợp lệ và đủ chứng từ: trưởng bộ phận duyệt dưới `20000000` đồng, giám đốc duyệt từ `20000000` đồng.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Đúng `20000000` thuộc giám đốc. Không làm tròn số tiền lẻ để biến đầu vào sai thành hợp lệ. Chọn cấp không tự là phê duyệt cuối cùng, gán một cá nhân, thanh toán hoặc ủy quyền.

Để tình huống tự chứa, bài đề xuất xử lý trạng thái chứng từ chưa biết bằng “cần xác minh, chưa chọn cấp”. `FULL` được hiểu là đã xác minh đủ, không chỉ có tệp tải lên. Cách xử lý dữ liệu chưa biết cần được chuyên gia xác nhận khi áp dụng thật.

### 3.2. Quan sát giả lập cho việc khám phá

Các dữ kiện sau được tạo thêm để luyện tập, không phải khảo sát doanh nghiệp thực tế:

- Một phiếu số tiền lẻ đi qua bước tiếp nhận vì người kiểm tra chỉ nhìn số lớn hơn không.
- Một phiếu `12000000` thiếu chứng từ vẫn được gửi đến trưởng bộ phận, rồi bị trả lại.
- Một phiếu đủ chứng từ đúng `20000000` bị đưa đến trưởng bộ phận.
- Có người xử lý không phân biệt lúc nhận vào hàng đợi, lúc bắt đầu xử lý và lúc phê duyệt xong.
- Chưa có dữ kiện trong bài về khả năng cấu hình của hệ thống hiện có, ngân sách, năng lực đội triển khai hoặc sản phẩm thị trường.

Bốn quan sát đầu làm cơ sở cho khoảng trống giả lập. Quan sát cuối giới hạn điều có thể kết luận: có thể hình thành phương án và kế hoạch xác minh, chưa thể tuyên bố một nền tảng cụ thể chắc chắn đáp ứng hoặc chốt thời gian/chi phí.

### 3.3. Danh mục khoảng trống

| Mã | Khoảng trống trong tình huống | Hệ quả có thể xảy ra | Điều chưa được chứng minh |
|---|---|---|---|
| G1 | kiểm tra tiền chưa bảo đảm nguyên dương trước các bước sau | phiếu sai dữ liệu đi tiếp | lỗi nằm ở hướng dẫn, thao tác, form hay logic? |
| G2 | thiếu chứng từ chưa chặn trước chọn cấp | công việc duyệt phát sinh không đúng điều kiện | trạng thái chứng từ do ai xác minh và truyền đi thế nào? |
| G3 | đúng điểm biên 20 triệu bị chọn sai cấp | phải chuyển lại, sai cấp lần đầu | lỗi toán tử, ánh xạ hay cách áp dụng thủ công? |
| G4 | thiếu định nghĩa và dấu vết mốc chờ/cấp lần đầu | không đo hoặc so sánh đáng tin cậy | log đang có đủ đến đâu, nguồn nào có thể bổ sung? |

Không đặt tên G3 là “thiếu decision engine”, vì như vậy đã gán một cách giải quyết vào khoảng trống. Một cơ chế thủ công có kiểm tra hoặc cấu hình hệ thống đúng cũng có thể xử lý điểm biên trong một bối cảnh phù hợp.

### 3.4. Nhu cầu và kết quả mong muốn

Mô tả nhu cầu đề xuất:

> Người tiếp nhận và người xử lý cần phân biệt phiếu chưa hợp lệ, phiếu cần bổ sung và phiếu đủ điều kiện; chỉ định tuyến phiếu đủ điều kiện tới đúng cấp, đồng thời có dữ liệu để nhận biết thời gian chờ và sai cấp lần đầu.

Tiêu chí kết quả nền tảng:

- các ca sai tiền không có cấp duyệt được chọn;
- ca tiền hợp lệ nhưng thiếu chứng từ có hành động bổ sung, chưa chọn cấp;
- ca đủ điều kiện ở dưới, đúng và trên ngưỡng có cấp đúng;
- biết phiên bản quy tắc và dữ kiện dùng cho kết quả;
- có mốc và trạng thái đủ để đo chờ, cấp lần đầu và phần log còn thiếu.

Chưa có mục tiêu giảm chờ theo phần trăm hoặc thời hạn phản hồi trong dữ kiện. Có thể đề nghị cùng người sở hữu quy trình xác lập mục tiêu sau khi đo đường cơ sở; không tự điền con số rồi xem đó là cam kết.

## 4. Chuyển khoảng trống thành năng lực và yêu cầu

### 4.1. Năng lực được mô tả độc lập với công cụ

| Mã | Năng lực cần có | Khoảng trống được hỗ trợ | Ví dụ tiêu chí chấp nhận |
|---|---|---|---|
| C1 | kiểm tra kiểu, đơn vị và số nguyên dương | G1 | `0`, số âm, số lẻ và dữ liệu không hiểu được không đi tiếp |
| C2 | xác định và xử lý trạng thái chứng từ | G2 | thiếu thì bổ sung, chưa rõ thì xác minh, chưa chọn cấp |
| C3 | áp dụng đúng ngưỡng với đầu vào đủ điều kiện | G3 | `19999999` trưởng bộ phận; `20000000`, `20000001` giám đốc |
| C4 | phân công và lưu trách nhiệm xử lý | G2, G3 | biết cấp đích và đầu mối đang chịu trách nhiệm theo phân công hợp lệ |
| C5 | ghi lại kết quả, phiên bản và cấp lần đầu | G3, G4 | sửa cấp không xóa dấu vết định tuyến ban đầu |
| C6 | ghi và đối soát mốc chờ, trạng thái mở | G4 | phiếu còn mở không bị tính chờ đã kết thúc bằng không |
| C7 | duy trì quy tắc và xử lý thay đổi | G1–G4 | có chủ sở hữu, ca chuẩn và cách xác nhận sửa đổi |

Các năng lực có quan hệ. C3 chỉ được áp dụng sau C1 và C2; C5/C6 cần được thiết kế cùng thao tác xử lý, không chờ đến cuối rồi cố suy từ các timestamp không đúng nghĩa.

### 4.2. Phân biệt yêu cầu giải pháp và yêu cầu chuyển tiếp

Yêu cầu giải pháp nói điều tổ chức cần làm được ở trạng thái đích. Yêu cầu chuyển tiếp giúp từ trạng thái hiện hành sang đó, ví dụ:

- thống nhất danh mục và người xác minh chứng từ;
- làm rõ người giữ vai trò nhận phiếu;
- chuẩn hóa dữ liệu hoặc cách ghi mốc;
- đào tạo và cập nhật hướng dẫn;
- xử lý các phiếu đang chờ khi cách làm thay đổi;
- đưa quy tắc và bộ ca vào nơi được quản lý.

Đào tạo có thể là thành phần của mọi phương án. Nó không tự là một phương án đầy đủ nếu vẫn thiếu dữ liệu cần thiết hoặc không có cách ngăn phiếu chưa đủ điều kiện được chuyển đi.

### 4.3. Truy vết nhiều–nhiều

Một cấu trúc truy vết đề xuất:

```mermaid
flowchart LR
    N[Nhu cầu xử lý đúng điều kiện và nhìn được nơi chờ] --> G[Khoảng trống G1–G4 có căn cứ]
    G --> C[Năng lực C1–C7]
    C --> O1[Phương án quy trình có kiểm soát]
    C --> O2[Phương án cấu hình hệ thống hiện có]
    C --> O3[Phương án xây hoặc tích hợp thành phần riêng]
    O1 --> E[Bằng chứng khả thi và bộ ca]
    O2 --> E
    O3 --> E
    E --> S[Tập phương án đủ điều kiện đánh giá tiếp]
```

Sơ đồ thể hiện một chuỗi tư duy, không phải quy trình tự động. Trong thực tế có vòng lặp: một phương án có thể làm lộ khoảng trống dữ liệu mới, khiến yêu cầu cần được làm rõ thêm.

Một phương án chỉ lấp G3 mà bỏ G1/G2 không tự đáp ứng nhu cầu toàn bộ. Có thể giữ nó như thành phần hoặc phương án cho phạm vi hẹp đã công bố, nhưng không mô tả nó như giải pháp hoàn chỉnh cho tiếp nhận và định tuyến.

## 5. Mở rộng không gian phương án

### 5.1. Sinh phương án theo các trục khác nhau

| Trục | Câu hỏi gợi ý |
|---|---|
| Quy trình | đổi thứ tự, điểm kiểm tra hoặc cách bàn giao nào để giảm chuyển sai? |
| Con người | ai đủ năng lực xác minh, ai nhận việc, cần hướng dẫn hoặc phân công gì? |
| Dữ liệu | dữ kiện nào thiếu, phải chuẩn hóa hoặc thu từ nguồn khác? |
| Quy tắc/quản trị | logic có rõ, chủ sở hữu và cách đổi quy tắc có đủ không? |
| Công nghệ | khả năng sẵn có có cấu hình được không; cần mở rộng, tự xây hay mua? |
| Lộ trình | có thể cải thiện trước một phần và thử nghiệm phần chưa rõ không? |

Đây là các trục để tìm ý tưởng, không phải sáu phương án độc lập bắt buộc. Một giải pháp dùng công nghệ vẫn cần quy trình, dữ liệu và người duy trì. Một giải pháp quy trình có thể cần công cụ ghi vết sẵn có để đáp ứng đo lường.

### 5.2. Cần khác nhau về cơ chế tạo kết quả

“App màu xanh”, “app màu trắng” và “app có dashboard” có thể chỉ là biến thể của một thiết kế. Những phương án đáng so sánh nên có khác biệt đáng kể về cách lấp khoảng trống, phân bổ trách nhiệm, mức phụ thuộc hoặc cách vận hành.

Ví dụ:

- tổ chức kiểm tra tiếp nhận và ghi vết bằng cơ chế thủ công có hướng dẫn;
- cấu hình các điều kiện và hàng đợi trong hệ thống đã có;
- giữ hệ thống xử lý nhưng bổ sung thành phần quyết định và tích hợp;
- thay nền tảng quản lý hồ sơ trong một phạm vi được xác định.

Không cố tạo đủ ba phương án bằng cách đưa vào hai cách hiển nhiên vi phạm yêu cầu. Có thể cuối cùng chỉ còn một hướng đáng tiếp tục, nhưng cần bằng chứng vì sao các hướng khác không phù hợp.

### 5.3. Giữ hiện trạng làm mốc so sánh

Một mô tả hiện trạng hoặc “chưa thay đổi” giúp biết chi phí, lỗi và giới hạn nếu không hành động. Nó không tự là phương án chấp nhận được khi đang vi phạm một điều kiện bắt buộc.

Trong tình huống, giữ nguyên cách làm đã để phiếu sai tiền hoặc thiếu chứng từ đi tiếp không đáp ứng nhu cầu. Có thể giữ làm mốc, đồng thời ghi rõ hậu quả và điều kiện khiến cách làm đó không đủ. Không đưa mốc hiện trạng vào danh sách “khả thi” chỉ vì không cần đầu tư mới.

## 6. Mô tả mỗi phương án như một gói giải pháp

### 6.1. Mẫu thẻ phương án

```text
Mã và tên phương án:
Nhu cầu, khoảng trống và phạm vi được đáp ứng:
Cơ chế hoạt động từ tiếp nhận tới xử lý và đo lường:
Các thành phần con người / quy trình / dữ liệu / công cụ / quản trị:
Bước hoặc kết quả còn do con người thực hiện:
Nguồn dữ liệu, đơn vị và trạng thái đầu vào:
Điều kiện bắt buộc phải giữ:
Cách xử lý dữ liệu thiếu, sai và công việc đang mở:
Bên vận hành, chủ sở hữu và phụ thuộc:
Điểm chưa đáp ứng hoặc nằm ngoài phạm vi:
Lợi ích kỳ vọng và bằng chứng/giả thuyết:
Nhóm chi phí thực hiện, chuyển tiếp và duy trì:
Ràng buộc và bằng chứng khả thi:
Giả định, câu hỏi và thử nghiệm cần làm:
Trạng thái sàng lọc và lý do:
```

Mức chi tiết chỉ cần đủ cho quyết định tiếp theo. Chưa cần thiết kế bảng cơ sở dữ liệu hoặc chọn engine nếu điều còn chưa biết là hệ thống hiện có có hỗ trợ điều kiện tiếp nhận không.

### 6.2. Mô tả công bằng

Các phương án phải cùng một phạm vi hoặc công bố rõ chênh lệch. Nếu phương án thủ công tính cả nhân lực vận hành nhưng phương án phần mềm chỉ tính phí mua ban đầu, so sánh sẽ lệch.

Với mỗi hướng, xem:

- khả năng đáp ứng đầy đủ C1–C7;
- công việc cần có trước khi dùng;
- lỗi và ngoại lệ được nhận diện thế nào;
- ai duy trì khi quy tắc thay đổi;
- chi phí thiết lập, vận hành, hỗ trợ, tích hợp, đào tạo và chuyển đổi;
- điểm phụ thuộc và giới hạn bằng chứng.

Chưa có số liệu chi phí hoặc năng lực thực tế trong bài, nên chỉ mô tả nhóm chi phí và dữ kiện cần thu. Không gán “rẻ nhất”, “nhanh nhất” hoặc một số ngày cụ thể khi chưa có căn cứ.

## 7. Tập phương án đề xuất cho tình huống phiếu

Các hướng dưới đây đều là phương án khám phá. Bài chưa có dữ kiện để chứng nhận một hướng đã khả thi trong một tổ chức cụ thể.

### 7.1. O1 — Tổ chức lại bước tiếp nhận và ghi vết bằng công cụ sẵn có

**Cơ chế:** chỉ định đầu mối tiếp nhận; dùng hướng dẫn kiểm tra tiền, danh mục chứng từ và bảng ngưỡng có phiên bản; không bàn giao cho cấp duyệt khi chưa qua tiếp nhận. Dùng sổ hoặc biểu mẫu ghi nhận có kiểm soát để giữ trạng thái, cấp lần đầu và mốc thời gian.

| Thành phần | Thiết kế đề xuất |
|---|---|
| Tiền | người tiếp nhận kiểm tra giá trị theo đồng, phải nguyên dương; trường hợp thiếu/sai được trả sửa |
| Chứng từ | đầu mối xác minh theo danh mục; thiếu thì trả bổ sung, chưa rõ thì xác minh |
| Cấp | chỉ tra bảng ngưỡng khi tiếp nhận đạt, ghi cấp và quy tắc áp dụng |
| Theo dõi | ghi nhận lúc vào hàng đợi, bắt đầu xử lý, trạng thái mở và sửa cấp |
| Quản trị | có người duy trì hướng dẫn, mẫu ghi và các ca biên |

**Điều kiện cần chứng minh:** có người được phân công đủ năng lực và thời gian; công cụ ghi nhận hỗ trợ truy vết, tránh mất lịch sử; mọi kênh gửi phiếu đi qua bước tiếp nhận; số lượng và độ phức tạp công việc phù hợp với cách kiểm tra này.

**Giới hạn:** dựa nhiều vào thao tác và kỷ luật vận hành; nếu lưu lượng vượt khả năng, thời gian chờ tiếp nhận có thể tăng. Không khẳng định O1 ít tốn kém chỉ vì không mua phần mềm; phải tính nhân lực, đối soát và duy trì.

**Phạm vi khả thi sơ bộ:** chưa loại được về cơ chế, nhưng cần dữ liệu công việc, thử với người sử dụng và xác minh công cụ ghi vết. Một checklist không có người kiểm tra và điểm bàn giao thực tế chưa phải O1 hoàn chỉnh.

### 7.2. O2 — Cấu hình điều kiện và hàng đợi trong hệ thống hiện có

**Cơ chế:** tận dụng khả năng của nền tảng đang dùng để kiểm tra đầu vào, quản lý trạng thái chứng từ, chỉ chọn cấp sau khi đủ điều kiện và ghi log xử lý.

| Thành phần | Thiết kế đề xuất |
|---|---|
| Tiền | kiểm tra nguyên dương theo đồng trong mọi kênh được nhận |
| Chứng từ | có trạng thái đủ/thiếu/chưa rõ và thao tác xác minh có trách nhiệm |
| Cấp | cấu hình ngưỡng và điều kiện gọi, không chỉ cấu hình ô danh sách cấp |
| Theo dõi | lưu cấp lần đầu và mốc có nghĩa nghiệp vụ, không chỉ thời điểm sửa bản ghi |
| Quản trị | chủ sở hữu cấu hình, phiên bản quy tắc và ca chấp nhận |

**Điều kiện cần chứng minh:** hệ thống thật sự hỗ trợ các kiểm tra cần thiết, luồng trạng thái, log và phân quyền trong phiên bản/quyền sử dụng hiện có. Cần kiểm tra kênh API hoặc nhập hàng loạt nếu tồn tại; kiểm tra trên form không chứng minh mọi luồng đều được chặn.

**Giới hạn:** một trường “số tiền” có thể chỉ kiểm tra số, chưa kiểm tra nguyên dương; một log “đã cập nhật” có thể không có mốc bắt đầu xử lý. Nếu phải viết thêm mã hoặc dịch vụ, phạm vi đó cần được ghi vào phương án hoặc chuyển thành biến thể khác, không gọi toàn bộ là cấu hình đơn giản.

**Phạm vi khả thi sơ bộ:** chờ kiểm tra khả năng và giới hạn của nền tảng. Bài không gán tính năng cho một sản phẩm thực tế hoặc giả định giấy phép đã có.

### 7.3. O3 — Bổ sung thành phần quyết định và tích hợp với luồng hiện có

**Cơ chế:** giữ phần quản lý hồ sơ phù hợp đang có; xây hoặc tích hợp một thành phần kiểm tra tiếp nhận/chọn cấp có hợp đồng rõ. Ứng dụng gọi thành phần với dữ liệu chuẩn hóa rồi thực hiện hành động theo kết quả.

Đầu ra đề xuất có thể gồm:

```text
resultCode: INVALID_AMOUNT / DOCS_MISSING / DOCS_UNKNOWN / ROUTABLE
nextAction: FIX_AMOUNT / RETURN_FOR_DOCS / VERIFY_DOCS / ROUTE
targetLevel: null / DEPARTMENT_HEAD / DIRECTOR
ruleVersion:
```

Mã này là thiết kế minh họa. Bất kỳ cách triển khai nào cũng phải giữ ý nghĩa tiền → chứng từ → cấp. Nếu `DOCS_MISSING` nhưng vẫn có `targetLevel`, hợp đồng chưa bảo đảm chặn định tuyến.

**Thành phần bổ sung:** adapter đầu vào, logic quyết định, cơ chế gọi và xử lý lỗi, thay đổi ứng dụng để dùng đúng kết quả, log, ca chuẩn, người duy trì và hỗ trợ. DMN có thể là một lựa chọn biểu diễn logic; không có yêu cầu trong dữ kiện rằng bắt buộc dùng engine DMN mới.

**Điều kiện cần chứng minh:** hệ thống có điểm tích hợp phù hợp, dữ liệu tiền/chứng từ sẵn sàng, có người xây và vận hành, có cách quản lý phiên bản và không phát sinh tác vụ khi quyết định chưa đánh giá được. Cũng cần đánh giá hiệu năng, khả năng quan sát và trách nhiệm khi một thành phần lỗi.

**Giới hạn:** logic chọn cấp đúng không tự giải quyết phân công người nhận việc, xác minh chứng từ hoặc tải xử lý. Lời gọi thành công không chứng minh quy trình đã dùng kết quả đúng.

**Phạm vi khả thi sơ bộ:** cần khảo sát tích hợp và thử hợp đồng; chưa thể chốt xây mới hoặc chọn sản phẩm thành phần khi chưa có dữ kiện đó.

### 7.4. O4 — Thay nền tảng quản lý hồ sơ trong phạm vi xác định

**Cơ chế:** khảo sát một nền tảng có thể hỗ trợ toàn luồng tiếp nhận, chứng từ, định tuyến và theo dõi, kết hợp chuyển dữ liệu, cấu hình quy tắc và thay cách vận hành.

**Điều kiện cần chứng minh:** khả năng thực hiện toàn bộ C1–C7, khả năng tích hợp và chuyển dữ liệu, điều kiện sử dụng, người triển khai, hỗ trợ vận hành và cách xử lý hồ sơ đang mở. Cần xác định phần nào có sẵn, phải cấu hình, phải mở rộng hoặc vẫn thủ công.

**Giới hạn:** phạm vi chuyển đổi có thể lớn hơn nhu cầu ban đầu. Phí nền tảng không bao gồm mặc nhiên tích hợp, làm sạch dữ liệu, đào tạo, hỗ trợ và thay đổi quy trình. Không chọn hướng thay hệ thống chỉ vì một lỗi ngưỡng có thể sửa ở chỗ khác.

**Phạm vi khả thi sơ bộ:** chưa có bằng chứng thị trường hoặc điều kiện tổ chức trong bài. Giữ như hướng cần khảo sát nếu có lý do phù hợp; không gọi nó là phương án đã đủ điều kiện hoặc gắn với một nhà cung cấp cụ thể.

### 7.5. Tổ hợp và lộ trình phải tạo thành một phương án mới rõ ràng

Có thể dùng O1 để làm rõ quy tắc và đo đường cơ sở trước khi xem O2/O3. Có thể kết hợp kiểm tra tự động với xác minh chứng từ bởi con người. Cách kết hợp cần ghi thành gói riêng:

- năng lực nào do người, cấu hình hoặc thành phần tích hợp thực hiện;
- thời điểm chuyển trách nhiệm và dữ liệu giữa các phần;
- việc nào tạm thời, việc nào giữ lâu dài;
- cơ chế bàn giao, log và xử lý lỗi;
- chi phí dùng chung và chi phí tăng thêm.

Không cộng lợi ích của O1 và O2 như hai lợi ích độc lập nếu cả hai cùng ngăn một ca sai cấp. Không để một bước tạm thời trở thành việc vận hành lâu dài không có người sở hữu. Nếu cùng phạm vi được làm hai lần, cần giải thích giá trị và cách tránh mâu thuẫn.

## 8. Sàng lọc tính khả thi trước khi so sánh ưu tiên

### 8.1. Điều kiện bắt buộc khác tiêu chí ưu tiên

Điều kiện bắt buộc trả lời phương án có được phép hoặc đủ điều kiện đi tiếp không. Tiêu chí ưu tiên giúp so sánh giữa những phương án đã đáp ứng điều kiện đó hoặc có cách chứng minh rõ ràng.

| Điều kiện bắt buộc trong tình huống | Bằng chứng có thể cần |
|---|---|
| Kiểm tra tiền nguyên dương trước các bước sau | mô tả cơ chế và các ca sai tiền bị chặn |
| Thiếu chứng từ trả bổ sung trước chọn cấp | thử ca dưới và đúng/từ ngưỡng, không có cấp hoặc tác vụ duyệt |
| Đúng cấp khi đủ điều kiện | ca `19999999`, `20000000`, `20000001` |
| Có đường đo chờ và sai cấp | định nghĩa mốc, dữ liệu, cấp lần đầu, người ghi và cách đối soát |
| Có người chịu trách nhiệm vận hành/duy trì | vai trò và khả năng tiếp nhận đã được xác nhận |
| Phù hợp ràng buộc tổ chức đã chốt | xác nhận về nguồn lực, thời gian, dữ liệu và điều kiện áp dụng cụ thể |

Hai hàng cuối là điều kiện cần được làm rõ thêm trong khám phá, không phải các ràng buộc thực tế đã có sẵn trong dữ kiện bài. Không tự bịa ngân sách, deadline hay quy định để loại một hướng mình không thích.

Sau đó có thể dùng tiêu chí ưu tiên như công sức chuyển đổi, khả năng thay quy tắc, trải nghiệm, khả năng mở rộng hoặc chi phí vòng đời. Tiêu chí và mức quan trọng phải gắn mục tiêu; một tổng điểm đẹp không bù được việc thiếu chứng từ vẫn bị chọn cấp.

### 8.2. Các chiều khả thi

| Chiều | Câu hỏi cần trả lời |
|---|---|
| Nghiệp vụ/vận hành | người dùng có thực hiện được, phân công và ngoại lệ có rõ không? |
| Kỹ thuật/tích hợp | có thể thực hiện trong môi trường hiện tại, mọi kênh có cùng điều kiện không? |
| Dữ liệu | có đúng đơn vị, đầy đủ, kịp thời và giữ được căn cứ xác minh không? |
| Nguồn lực/thời gian | ai làm, phụ thuộc gì, có thể đáp ứng mốc thật đã xác lập không? |
| Kinh tế | nhóm chi phí nào, lợi ích nào có thể kiểm chứng, có phù hợp giới hạn thật không? |
| Chuyển tiếp | hồ sơ đang mở, dữ liệu cũ, đào tạo và giai đoạn cùng tồn tại được xử lý thế nào? |
| Quyền hạn/điều kiện áp dụng | ai cho phép thay cách làm, truy cập và sử dụng dữ liệu có điều kiện gì? |
| Duy trì | ai sửa quy tắc, hỗ trợ lỗi, giám sát và tiếp nhận bàn giao? |

Khả thi là kết luận trong một bối cảnh và với bằng chứng nhất định. Một phương án được nhóm này vận hành tốt có thể chưa phù hợp nhóm khác vì lưu lượng hoặc năng lực khác.

### 8.3. Trạng thái sàng lọc đề xuất

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| Đủ căn cứ sơ bộ để đánh giá tiếp | đáp ứng điều kiện đã xét, giả định quan trọng có bằng chứng trong phạm vi | so sánh giá trị, chi phí và rủi ro sâu hơn |
| Có điều kiện | cơ chế hợp lý nhưng phụ thuộc cần chứng minh cụ thể | thử hoặc khảo sát phần đó, chưa gọi là đã đạt |
| Chưa đủ thông tin | thiếu dữ liệu có thể thay đổi kết luận | xác định câu hỏi, người cung cấp và cách kiểm tra |
| Loại khỏi phạm vi hiện tại | vi phạm điều kiện bắt buộc hoặc có bằng chứng không thể đáp ứng bối cảnh | lưu lý do và điều gì phải đổi mới được xem lại |

Không dùng một thang “khả thi 80%” khi chưa có định nghĩa và bằng chứng cho con số. Tách mức hấp dẫn của ý tưởng khỏi mức chắc chắn rằng nó thực hiện được.

### 8.4. Kết quả sàng lọc trung thực với dữ liệu bài

Vì bài chưa cung cấp nguồn lực hoặc khả năng nền tảng, kết luận hợp lý ban đầu là:

| Hướng | Trạng thái hiện tại trong bài | Dữ kiện quan trọng cần lấy tiếp |
|---|---|---|
| Giữ nguyên hiện trạng | mốc so sánh, không đáp ứng các ca đã nêu | hậu quả tiếp tục và phạm vi lỗi cần đo |
| O1 | có điều kiện | năng lực tiếp nhận, lưu lượng, khả năng ghi vết và tuân thủ mọi kênh |
| O2 | chưa đủ thông tin | khả năng cấu hình thực tế, log và giới hạn nền tảng |
| O3 | chưa đủ thông tin | giao diện tích hợp, dữ liệu, người xây/vận hành và chi phí vòng đời |
| O4 | chưa đủ thông tin | mức đáp ứng, chuyển đổi, điều kiện sử dụng và nguồn lực |

Đây chưa phải danh sách phương án đã chứng minh khả thi. Nó là tập ứng viên có điều kiện để biến thành danh sách có căn cứ qua bước xác minh. Khi không đủ dữ liệu, đầu ra tốt là chỉ ra phép kiểm tra cần làm; không tự chọn O2 vì nghe ít thay đổi hơn hoặc O3 vì thích mô hình hóa.

### 8.5. Ví dụ thu hẹp tập theo bằng chứng bổ sung giả lập

Để luyện cách ra kết luận, giả sử thu được hai dữ kiện bổ sung sau **chỉ trong một nhánh bài tập giả lập**:

- Một bản demo có cùng điều kiện đã chứng minh cấu hình hiện tại không lưu cấp lần đầu và không cho bổ sung mốc bắt đầu xử lý bằng cấu hình; nền tảng chỉ hỗ trợ mốc cập nhật cuối.
- Một thử nghiệm quy trình cho O1 chứng minh người thử có thể thực hiện ca chặn và ghi đủ dữ liệu trong phạm vi mẫu nhỏ, nhưng chưa đo khả năng đáp ứng lưu lượng thật.

Kết luận:

- O2 thuần cấu hình chưa đáp ứng toàn bộ nhu cầu đo. Nếu không có thành phần bù hợp lệ, loại biến thể đó khỏi tập đáp ứng toàn phạm vi. Có thể tạo O2 mở rộng hoặc O2+O1, mô tả lại công việc và chi phí; không ghi O2 cũ đã đạt.
- O1 có thêm bằng chứng về thao tác, vẫn còn điều kiện về lưu lượng và vận hành. Không gọi nó đã đủ khả thi ở quy mô thật.
- Chưa có dữ kiện mới cho O3/O4 nên không đổi trạng thái chỉ vì một hướng khác bị loại.

Nhánh bổ sung này không phải kết quả khảo sát hay demo đã thực hiện trong quá trình soạn bài.

## 9. Biến giả định quan trọng thành việc xác minh

### 9.1. Ưu tiên điều có thể làm phương án không còn phù hợp

Không cần thử mọi chi tiết ngay. Ưu tiên giả định mà nếu sai sẽ khiến phương án không đáp ứng điều kiện bắt buộc hoặc cần thiết kế lại đáng kể.

| Phương án | Giả định cần kiểm tra | Cách kiểm tra đề xuất | Kết quả ảnh hưởng quyết định |
|---|---|---|---|
| O1 | bước tiếp nhận không trở thành nơi chờ quá tải | quan sát, đo công việc và thử theo phạm vi lưu lượng đại diện | giữ, điều chỉnh phân công hoặc loại khả năng dùng ở quy mô đó |
| O2 | cấu hình chặn được cả form và API | chạy cùng ca qua các kênh có thật | giữ hướng cấu hình hoặc cần thành phần khác |
| O2 | log đủ cấp lần đầu và mốc bắt đầu | đối chiếu bản ghi và cách báo cáo với ca có chuyển cấp | đạt đường đo hoặc bộc lộ khoảng trống |
| O3 | nguồn có trạng thái chứng từ đã xác minh | kiểm tra hợp đồng và dữ liệu mẫu với chủ nguồn | đủ đầu vào hoặc cần thêm bước xác minh |
| O3 | ứng dụng dùng kết quả không tạo tác vụ khi bị chặn | thử hợp đồng đầu ra và luồng tích hợp | thành phần đúng riêng lẻ hoặc toàn luồng đáp ứng |
| O4 | nền tảng có thể dùng mà không mất dấu vết hồ sơ cũ | thử chuyển và xem lại một tập hồ sơ có lịch sử | tiếp tục khảo sát hoặc cần thay cách chuyển |

“Người dùng thích” và “có thể làm được” là hai câu hỏi. Một buổi xem giao diện có thể kiểm tra hiểu biết thao tác, chưa chứng minh log, chống lặp hay độ chịu tải.

### 9.2. Mẫu thử nghiệm khám phá

```text
Phương án và giả định:
Tại sao giả định ảnh hưởng việc đi tiếp:
Câu hỏi cần trả lời:
Phạm vi dữ liệu/người/kênh:
Cách thử và trạng thái ban đầu:
Kết quả mong đợi, nguồn xác nhận:
Bằng chứng cần giữ:
Tiêu chí giữ / sửa / loại / cần thêm thông tin:
Người thực hiện và người xác nhận:
Giới hạn suy rộng từ thử nghiệm:
```

Ví dụ cần thử O2: phiếu `20000000`, chứng từ `MISSING`, đi qua cả form và API của phạm vi đang xét. Kết quả mong đợi là trả bổ sung, cấp rỗng và không tạo tác vụ duyệt. Ca `FULL` đúng ngưỡng phải đến giám đốc. Ca số tiền lẻ phải bị chặn ở tiền. Kiểm tra riêng đủ trường đầu ra và hành động tạo công việc.

Đây là thiết kế thử nghiệm, không phải tuyên bố những ca đã chạy. Nếu chỉ được thử trên bản demo khác cấu hình hoặc không có API thật, ghi giới hạn đó; chưa được suy toàn bộ hệ thống triển khai sẽ giống demo.

### 9.3. Cập nhật phương án sau khi có dữ kiện

Một phương án không phải lời hứa phải bảo vệ bằng mọi giá. Có thể:

- giữ cơ chế và bổ sung bằng chứng;
- sửa thành phần hoặc thu hẹp phạm vi với lý do rõ;
- tạo một biến thể mới và giữ lịch sử biến thể cũ;
- kết hợp với một phần giải pháp khác;
- loại và ghi điều kiện để xem lại.

Nếu phải thêm một nhóm vận hành mới hoặc một thành phần tích hợp lớn, hãy cập nhật tên/phạm vi/chi phí của phương án. Không giữ mô tả “chỉ cấu hình” sau khi nó đã trở thành dự án xây thêm phần mềm.

## 10. Gắn tập phương án với cách đo kết quả

### 10.1. Định nghĩa đo là một phần nhu cầu

Các phương án phải có cách thu dữ liệu tương đương về ý nghĩa, dù một hướng ghi thủ công và hướng khác dùng log tự động.

Định nghĩa đề xuất:

```text
Chờ đã kết thúc = bắt đầu xử lý − vào hàng đợi cấp duyệt
Tuổi hàng đợi đang mở = mốc báo cáo − vào hàng đợi cấp duyệt
```

Hàng đợi cấp duyệt bắt đầu khi phiếu đã hợp lệ và đủ chứng từ. Phê duyệt xong khác bắt đầu xử lý. Thời gian chờ tiếp nhận/bổ sung có thể cần đo riêng nếu mục tiêu yêu cầu, không trộn vào chỉ số này mà không đổi định nghĩa.

Ví dụ giả lập cùng ngày, cùng múi giờ:

| Ca | Vào hàng đợi | Bắt đầu xử lý | Trạng thái tại 11:00 | Cách ghi kết quả |
|---|---|---|---|---|
| Q1 | 08:00 | 08:30 | đã bắt đầu | chờ đã kết thúc `30` phút |
| Q2 | 08:10 | chưa có | đang mở đã xác nhận | tuổi mở `170` phút; chờ đã kết thúc chưa có |

Timestamp vắng chưa đủ để kết luận đang mở nếu chính trạng thái cũng chưa được đối soát. Không gán Q2 chờ `0` để tính trung bình. Phương án chỉ lưu ngày hoàn tất có thể chưa đủ cho mốc đo đã đề xuất.

### 10.2. Đo tỷ lệ sai cấp với đúng mẫu số

Định nghĩa đề xuất:

```text
Tỷ lệ sai cấp lần đầu =
  số phiếu hợp lệ, đủ chứng từ định tuyến sai ngay lần đầu
  / số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu × 100%
```

Một tập đo giả lập riêng có bốn phiếu đủ điều kiện, một phiếu đúng `20000000` bị đưa đến trưởng bộ phận. Tỷ lệ là `1 / 4 × 100% = 25%`. Dù chuyển lại giám đốc sau đó, lần định tuyến đầu vẫn sai để phục vụ đo lường.

Phiếu `12000000` thiếu chứng từ bị chọn cấp là vi phạm tiếp nhận khác; không thêm vào mẫu số bốn phiếu đủ điều kiện. Nếu cấp lần đầu bị thiếu log, chưa được coi là đúng. Báo phần chưa xác định và độ bao phủ, không sửa dữ liệu thực tế thành cấp kỳ vọng để làm đẹp chỉ số.

### 10.3. Giá trị kỳ vọng cần một đường giải thích

Ví dụ giả thuyết cho O2: kiểm tra tự động đúng điều kiện có thể giảm lỗi tiếp nhận hoặc sai ngưỡng. Giả thuyết cho O1: chuẩn hóa bước kiểm tra và người chịu trách nhiệm có thể giảm bỏ sót. Cả hai vẫn cần đo trước/sau với cùng định nghĩa và điều kiện phù hợp.

Không có dữ liệu trước/sau trong bài nên chưa thể hứa giảm chờ `50%` hoặc sai cấp `90%`. Chọn đúng cấp cũng không tự giảm chờ nếu hàng đợi đúng đang thiếu người xử lý. Một dashboard có thể làm rõ nơi chờ nhưng không tự xử lý nguyên nhân chờ.

IIBA phân biệt định nghĩa phương án với bước đánh giá giá trị, chi phí và đánh đổi để khuyến nghị. Tập phương án trong bài chuẩn bị đầu vào cho đánh giá đó; chưa thay thế nó. Xem [IIBA — Analyze Potential Value and Recommend Solution](https://www.iiba.org/contentassets/1c864876dc7e4316b0900171d65f9789/task-card-analyze-potential-value.pdf).

## 11. Áp dụng chuỗi tư duy vào các tình huống độc lập

### 11.1. Hoàn tiền: nhu cầu là ghi nhận đúng, không chỉ thêm nút

Dữ liệu giả lập: đơn `900000` đồng, hoàn R1 `300000`, R2 `200000`; yêu cầu R2 được gửi trùng với cùng mã. Giả định hai lần hoàn gốc đã được ghi nhận thành công, không có giao dịch khác trong phạm vi đối soát. Số dư sau hai lần là `400000`, bản gửi lại R2 không tạo khoản hoàn thứ ba.

| Bước tư duy | Cách diễn đạt đề xuất |
|---|---|
| Nhu cầu | nhận và xử lý yêu cầu hoàn đúng, không tạo tiền hoàn lặp |
| Khoảng trống cần kiểm tra | cùng một yêu cầu gửi lại có thể được xem như yêu cầu mới |
| Năng lực | định danh yêu cầu, truy xuất trạng thái đã xử lý và ghi nhận có kiểm soát |
| Hướng phương án | cải thiện bước đối soát trước xử lý; dùng khả năng chống lặp của hệ thống hiện có; hoặc bổ sung cơ chế tích hợp phù hợp |
| Dữ kiện phải chứng minh | khóa ổn định, trạng thái ghi nhận, lịch sử đủ và cách xử lý hai yêu cầu đồng thời |

Một cảnh báo trên giao diện chưa chắc chặn API hoặc hai thao tác đến cùng lúc. Phương án cần cơ chế thực thi phù hợp với yêu cầu không xử lý lặp; FEEL có thể phân loại dữ liệu, nhưng không tự cung cấp khóa giao dịch. Hai khoản cùng tiền cũng chưa chứng minh trùng, phải dùng hợp đồng định danh.

Bài này độc lập với phiếu duyệt. Không lấy ngưỡng 20 triệu làm điều kiện hoàn tiền vì dữ kiện không cung cấp chính sách đó.

### 11.2. Fit-Gap: hai phương án CRM, không tự suy tính năng

Bài Fit-Gap dùng hai phương án CRM giả lập `CRM_A` và `CRM_B`. Nhu cầu và yêu cầu cần được mô tả trước, sau đó mới ghi mỗi phương án có thể đáp ứng thế nào và bằng chứng còn thiếu.

Ví dụ với một yêu cầu quản lý lịch sử tương tác, có thể có các trạng thái đánh giá `FIT`, `GAP`, `UNKNOWN`. `UNKNOWN` nghĩa chưa đủ bằng chứng, khác với đã chứng minh không đáp ứng. Nếu một phương án cần mở rộng để lấp gap, mô tả nó như phương án có thành phần mở rộng, công việc và chi phí tương ứng.

Hai CRM khác tên chưa bảo đảm hai cách đáp ứng khác nhau có ý nghĩa. Cần so cơ chế lấp các gap và phụ thuộc trong cùng phạm vi; không tự gán tính năng, giá hoặc khả năng tích hợp cho một thương hiệu. Bài không lựa chọn sản phẩm thực tế.

### 11.3. Lựa chọn nhà cung cấp: ba hồ sơ khác với hai CRM

Dùng ba hồ sơ nhà cung cấp giả lập độc lập: NCC_1, NCC_2, NCC_3. Giả sử NCC_1 và NCC_3 đã chứng minh đủ điều kiện tham gia, NCC_2 chưa chứng minh đủ. Trong vòng đánh giá hiện tại, loại NCC_2 trước khi chấm điểm; chỉ NCC_1 và NCC_3 đi vào so sánh điểm.

Điều kiện được chấm khác với mức ưu tiên sau chấm. Không gán NCC_2 điểm `0` rồi cho vào xếp hạng vì chưa chấm không phải đã chấm thấp. Nếu sau này được phép bổ sung bằng chứng và xem lại, giữ lý do loại cùng điều kiện được đánh giá lại.

Không lấy dữ kiện Fit-Gap CRM_A/CRM_B để điền ba hồ sơ này. Kỹ thuật sàng lọc có thể tương tự, nhưng tập lựa chọn, điều kiện và dữ liệu là riêng.

### 11.4. API giao hàng: tìm phương án từ độ tin cậy của dữ liệu

Dữ liệu API có thể đến sai thứ tự, gửi trùng hoặc thất lạc. Đối soát cần theo mã vận đơn và mã sự kiện. Giả định minh họa: vận đơn WB001 kỳ vọng E1, E2, E3 theo thứ tự nghiệp vụ; thực nhận E1, E3, gửi lại E3 rồi E2.

- Nhu cầu: giữ trạng thái giao hàng có căn cứ và không xử lý lặp một sự kiện.
- Khoảng trống: lấy dòng nhận sau cùng làm trạng thái mới nhất, hoặc không nhận diện bản gửi trùng.
- Năng lực: nhận diện cặp mã vận đơn–mã sự kiện, đối soát thứ tự nghiệp vụ, giữ sự kiện đến sớm và nhận biết phần chưa nhận.
- Hướng phương án: sửa xử lý trong bên nhận hiện có; bổ sung tầng tiếp nhận/đối soát; hoặc dùng khả năng phát lại, truy vấn và quản lý sự kiện của các thành phần sẵn có nếu đã có bằng chứng đáp ứng.

Sau E3 mà chưa nhận E2, chưa đủ căn cứ kết luận thất lạc; E2 có thể đến muộn. Bản gửi lại E3 không tăng số sự kiện duy nhất. Muốn đánh dấu nghi thất lạc cần nguồn kỳ vọng và mốc chờ đã thống nhất. Nếu chưa có hai dữ kiện đó, phải ghi khoảng trống thay vì tự tạo một thời hạn.

Một phương án chỉ đổi giao diện trạng thái không lấp được gap về thứ tự và trùng. Một lớp trung gian cũng chưa tự giải quyết nếu không có hợp đồng mã sự kiện, người vận hành và dữ liệu khôi phục. Khám phá phải nối lựa chọn kiến trúc với năng lực cần chứng minh.

## 12. Bàn giao một tập phương án có thể đánh giá tiếp

### 12.1. Gói hồ sơ tối thiểu

| Thành phần | Người nhận cần hiểu được điều gì? |
|---|---|
| Nhu cầu và kết quả | vì sao thay đổi và kết quả nào đáng đạt |
| Hiện trạng/khoảng trống | dữ kiện, phạm vi, nguồn và điều còn là giả thuyết |
| Năng lực/yêu cầu ưu tiên | điều bắt buộc, điều có thể đánh đổi và quan hệ |
| Mốc hiện trạng | hậu quả và công việc nếu không thay đổi |
| Thẻ phương án | cơ chế đầy đủ, phạm vi và phần chưa đáp ứng |
| Truy vết | phương án nào đáp ứng gap nào, ở đâu còn trống |
| Sàng lọc | trạng thái, lý do, bằng chứng và điều kiện xem lại |
| Giả định quan trọng | câu hỏi, cách kiểm tra và người xác nhận |
| Giá trị/chi phí sơ bộ | cơ chế tạo giá trị, nhóm chi phí và mức chắc chắn |
| Chuyển tiếp/vận hành | ai nhận trách nhiệm, hồ sơ đang mở và dữ liệu cần xử lý |
| Bước tiếp theo | quyết định nào cần đưa ra và bằng chứng nào còn phải thu |

Đối với tình huống phiếu, tập ban đầu có thể giữ O1–O4 ở các mức chưa chắc chắn khác nhau. Đầu ra kế tiếp được đề xuất là xác minh năng lực tiếp nhận của O1, khả năng cấu hình/log của O2 và điều kiện tích hợp của O3; khảo sát O4 nếu có căn cứ phạm vi thay nền tảng. Đây là một định hướng khám phá theo giả định bài, không phải khuyến nghị mua hoặc chốt thứ tự đầu tư.

### 12.2. Khi nào có thể dừng mở thêm ý tưởng?

Không có một số lượng phương án đúng cho mọi bài. Có thể tạm dừng mở rộng khi:

- các khoảng trống quan trọng đã có ít nhất một cơ chế đáp ứng hợp lý hoặc được nêu rõ chưa có cách;
- các hướng khác nhau đáng kể đã được xem xét trong bối cảnh;
- mỗi ứng viên đủ rõ để kiểm tra điều kiện và so sánh tiếp;
- những hướng bị loại có lý do thay vì bị bỏ quên;
- phần chưa biết có việc xác minh cụ thể;
- có người và phạm vi quyết định tiếp theo rõ ràng.

Nếu không có hướng nào đáp ứng điều kiện bắt buộc, quay lại phạm vi, dữ kiện và ràng buộc cùng người có quyền. Không làm nhẹ điều kiện tiền/chứng từ hoặc hạ chuẩn bằng chứng để ép có một “phương án thắng”. Nếu giới hạn nguồn lực hoặc thời gian cần thay đổi, đó là một lựa chọn phải được xác nhận, không phải điều BA tự bỏ qua.

## 13. Bài tập

### Bài 1 — Bỏ thiết kế ra khỏi phát biểu nhu cầu

Người dùng nói: “Cần mua một hệ thống mới có nút chọn giám đốc vì phiếu hay đi nhầm”. Viết lại thành:

1. nhu cầu theo kết quả;
2. một phát biểu khoảng trống có phạm vi và căn cứ cần thu;
3. ít nhất ba câu hỏi để tách lỗi cấp, lỗi người nhận và thiếu chứng từ;
4. hai cơ chế khác nhau có thể được đưa vào khám phá.

Không khẳng định nguyên nhân hoặc tính năng của hệ thống khi chưa có bằng chứng.

### Bài 2 — Truy từ khoảng trống tới phương án

Chọn G1, G2 và G4 trong tình huống phiếu. Với mỗi gap, ghi:

- năng lực cần có;
- một ca cho thấy gap được lấp;
- thành phần thực hiện trong O1 và O2;
- giả định quan trọng cần xác minh.

Nêu vì sao phương án chỉ sửa bảng ngưỡng chưa giải quyết toàn nhu cầu.

### Bài 3 — Sàng lọc theo bằng chứng bổ sung giả lập

Dùng nhánh bổ sung mục 8.5: cấu hình hiện tại không có cách lưu cấp lần đầu/mốc bắt đầu xử lý; O1 thử được thao tác ở mẫu nhỏ nhưng chưa kiểm tra lưu lượng.

1. kết luận trạng thái O2 thuần cấu hình trong phạm vi đầy đủ;
2. đề xuất một biến thể nếu muốn giữ hướng dùng hệ thống hiện có;
3. kết luận điều O1 đã và chưa chứng minh;
4. nêu vì sao chưa được tuyên bố O1 rẻ nhất hoặc chắc chắn đáp ứng quy mô thật.

### Bài 4 — Thiết kế một thử nghiệm phân biệt phương án

Viết một thử nghiệm cho O2 hoặc O3, có các ca:

- `amount = 20000000`, `docsStatus = MISSING`;
- `amount = 20000000`, `docsStatus = FULL`;
- `amount = 12500000.50`, `docsStatus = FULL`.

Ghi đầu vào, kết quả mong đợi, hành động không được phát sinh, kênh cần xét, bằng chứng và giới hạn. Nêu kết quả nào khiến phương án phải bổ sung thành phần hoặc bị loại khỏi phạm vi hiện tại.

### Bài 5 — Đo giá trị và không gộp các tình huống

1. Tính Q1 chờ từ 08:00 tới 08:30, Q2 còn mở từ 08:10 tới 11:00; nêu hai giá trị có cùng nghĩa không.
2. Tính tỷ lệ sai cấp của tập riêng bốn phiếu đủ điều kiện, một phiếu sai lần đầu. Xử lý phiếu thiếu chứng từ bị chọn cấp như thế nào?
3. Với đơn `900000`, hoàn `300000` và `200000`, bản R2 gửi lại: năng lực nào phải có và số dư đúng là bao nhiêu?
4. Nêu vì sao chưa chứng minh đủ điều kiện của NCC_2 phải được xử lý trước chấm và vì sao dữ kiện đó không lấy từ hai CRM.
5. Với E1, E3, E3, E2, nêu một giả định quan trọng cần kiểm tra trước khi chọn phương án đối soát API.

## 14. Tự đối chiếu đáp án

### Đáp án Bài 1

Một nhu cầu phù hợp là tiếp nhận phiếu đúng điều kiện và định tuyến phiếu đủ điều kiện tới đúng cấp, có dấu vết để kiểm tra sai lệch. “Mua hệ thống” và “nút chọn giám đốc” được giữ như ý tưởng cần đánh giá.

Một gap cần xác minh có thể là: trong một phạm vi và thời kỳ xác định, có phiếu đủ chứng từ đúng `20000000` bị đưa đến trưởng bộ phận. Cần mã phiếu, đầu vào, nguồn quy tắc, cấp lần đầu và phiên bản/cách xử lý; không ghi đó là quan sát thật nếu chưa thu dữ liệu.

Câu hỏi có thể gồm: tiền đúng kiểu và đơn vị chưa; chứng từ đã xác minh đủ chưa; cấp sai hay đúng cấp nhưng sai người giữ vai trò; lỗi xuất hiện qua kênh nào; ai đã đổi cấp và theo quy tắc nào. Hai hướng ban đầu có thể là tổ chức lại kiểm tra tiếp nhận với ghi vết, và cấu hình điều kiện trong hệ thống hiện có. Chưa có đủ dữ kiện để chọn một hướng.

### Đáp án Bài 2

| Gap | Năng lực/ca kiểm tra | O1 | O2 | Giả định cần xác minh |
|---|---|---|---|---|
| G1 | kiểm tra nguyên dương; số lẻ không đi tiếp | người tiếp nhận theo hướng dẫn | kiểm tra tại các kênh nhận | người kiểm tra có thể thực hiện; nền tảng có đúng phép kiểm tra |
| G2 | xác minh chứng từ; thiếu thì trả bổ sung, cấp rỗng | điểm kiểm tra trước bàn giao | trạng thái và điều kiện chuyển bước | có danh mục, người xác minh và cách giữ trạng thái |
| G4 | lưu mốc và cấp lần đầu; ca chuyển lại vẫn giữ lịch sử | mẫu ghi có kiểm soát, đối soát | log đúng nghĩa và báo cáo | có nguồn mốc, quyền ghi, lịch sử và người duy trì |

Sửa bảng ngưỡng chủ yếu hỗ trợ G3. Nó chưa giải quyết kiểm tra tiền, chứng từ, người chịu trách nhiệm hoặc đường đo; phải bổ sung phần phù hợp mới đáp ứng toàn nhu cầu.

### Đáp án Bài 3

O2 thuần cấu hình không đáp ứng toàn phạm vi đo với dữ kiện bổ sung. Có thể loại biến thể đó khỏi tập đầy đủ hoặc tạo O2 mở rộng bằng cách ghi/đối soát bổ sung hay tích hợp log phù hợp; cần mô tả lại công việc, trách nhiệm và chi phí của biến thể, không tiếp tục gọi bản cũ là đã đạt.

O1 có bằng chứng thao tác trên mẫu nhỏ, chưa chứng minh đáp ứng lưu lượng, chi phí và vận hành lâu dài. Cần đo số việc, thời gian, sai sót, khả năng phân công và duy trì. Chưa có số liệu để nói rẻ nhất, nhanh nhất hoặc đủ quy mô thật. O3/O4 không được coi là tốt lên hay đã khả thi chỉ vì O2 bị giới hạn.

### Đáp án Bài 4

Thử nghiệm cần gửi đúng số theo đồng và trạng thái chứng từ đã định nghĩa qua các kênh thực tế trong phạm vi, không chỉ xem màn hình.

| Ca | Kết quả mong đợi |
|---|---|
| `20000000`, `MISSING` | trả bổ sung; cấp rỗng; không có tác vụ duyệt được tạo |
| `20000000`, `FULL` | đủ điều kiện, cấp giám đốc |
| `12500000.50`, `FULL` | sai tiền, cấp rỗng; không làm tròn để đi tiếp |

Giữ đầu vào thực gửi, phiên bản/cấu hình, đầu ra đầy đủ, log và bằng chứng tác vụ có hoặc không phát sinh. Nếu API không bị chặn, đầu ra vẫn rò rỉ cấp hoặc không ghi được dữ liệu đo bắt buộc, phương án cần bổ sung thành phần hoặc không đáp ứng phạm vi hiện tại. Nếu chỉ thử demo không có API thật, chưa kết luận cho các kênh chưa kiểm tra.

### Đáp án Bài 5

Q1 chờ đã kết thúc `30` phút. Q2 có tuổi hàng đợi đang mở `170` phút tại 11:00; chưa có thời gian chờ đã kết thúc. Không gộp hai loại thành một trung bình hoặc gán Q2 bằng không.

Tỷ lệ sai cấp của tập riêng là `1 / 4 = 25%`. Phiếu thiếu chứng từ bị chọn cấp là lỗi tiếp nhận riêng, không đưa vào mẫu số phiếu đủ điều kiện. Sửa cấp về sau không xóa lần đầu.

Hoàn tiền cần định danh, lịch sử trạng thái và cơ chế không ghi nhận lặp; số dư sau hai lần hoàn gốc là `400000`, bản R2 trùng không giảm thêm. Không suy chính sách hoàn từ ngưỡng duyệt phiếu.

NCC_2 chưa được phép vào vòng chấm nên phải bị loại trước khi so điểm trong vòng hiện tại. Ba hồ sơ là tập độc lập, khác với hai phương án CRM và không có căn cứ lấy điểm/bằng chứng CRM để thay thế.

Đối soát API cần kiểm tra khóa cặp vận đơn–sự kiện ổn định, thứ tự nghiệp vụ và nguồn kỳ vọng/mốc chờ. Cùng E3 gửi lại phải nhận diện được; E2 chưa nhận sau E3 có thể đến muộn, chưa tự là thất lạc. Chọn ít nhất một giả định và giải thích nếu sai thì phương án đối soát phải đổi gì.

## 15. Những lỗi thường gặp khi hình thành phương án

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Đặt khoảng trống là “chưa có sản phẩm X” | chốt cách giải trước nhu cầu | diễn đạt chênh lệch và năng lực cần có |
| Coi mọi nguyên nhân giả định là sự thật | giải nhầm vấn đề | tách quan sát, giả thuyết và việc xác minh |
| Ba phương án chỉ khác giao diện | không tạo lựa chọn về cơ chế | xem quy trình, dữ liệu, công cụ và cách vận hành |
| Chỉ tính phần mềm của phương án công nghệ | bỏ quên người, dữ liệu và chuyển tiếp | mô tả gói đầy đủ cùng phạm vi |
| Cho điểm cao để bù điều kiện bắt buộc chưa đạt | phương án hấp dẫn nhưng không đáp ứng nhu cầu | sàng lọc trước, so ưu tiên sau |
| Gọi chưa biết là đã khả thi | người quyết định hiểu sai mức chắc chắn | giữ trạng thái có điều kiện/chưa đủ thông tin |
| Không mua mới nên coi là miễn phí | bỏ chi phí thao tác và duy trì | tính công việc vòng đời của mọi hướng |
| Gộp lợi ích các thành phần trùng nhau | giá trị kỳ vọng bị phóng đại | truy từng lợi ích tới kết quả và giả định |
| Chỉ thử một màn hình | bỏ luồng API, dữ liệu và hành động phía sau | xác định kênh, đầu vào, log và phạm vi chưa thử |
| Ép có phương án thắng khi không hướng nào đủ | hạ điều kiện mà không được phép | quay lại dữ kiện, phạm vi và người có quyền |

Tập phương án có giá trị khi từng hướng giải thích được nó lấp khoảng trống nào, làm bằng cách nào và cần bằng chứng gì để đi tiếp. Trách nhiệm của BA là làm rõ các lựa chọn cùng điều kiện của chúng để quyết định sau đó có căn cứ.