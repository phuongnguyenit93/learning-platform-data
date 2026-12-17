# Quản lý phiên bản mô hình và thay đổi tài liệu có kiểm soát

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt mã định danh, bản sửa đổi, trạng thái phê duyệt và thời điểm có hiệu lực của tài liệu BA.
- Đóng một bộ yêu cầu, mô hình BPMN, quyết định DMN và tiêu chí nghiệm thu thành đường cơ sở nhất quán.
- Xử lý một yêu cầu thay đổi từ đề xuất, phân tích tác động, rà soát đến phát hành mà không làm mất lịch sử.
- Chỉ ra phiên bản nào đã được duyệt, phiên bản nào đang áp dụng và bằng chứng nào chứng minh điều đó.
- Đối chiếu kết quả vận hành theo đúng phiên bản thay vì kết luận từ một tệp có tên “mới nhất”.

Trong BUSINESS_ANALYSIS, quản lý phiên bản không chỉ là giữ tài liệu gọn gàng. Đây là cách bảo đảm những người khảo sát nhu cầu, thiết kế giải pháp, phát triển, kiểm thử và vận hành đang hiểu cùng một quy tắc.

## 1. Một tệp “final” chưa đủ để làm căn cứ

Giả sử BA gửi sơ đồ quy trình phê duyệt chi phí qua ba kênh. Nhóm phát triển nhận bản PDF, chủ quy trình nhận liên kết có thể sửa, còn nhóm kiểm thử dùng ảnh chụp màn hình tuần trước. Cả ba đều gọi bản của mình là “bản cuối”.

Một người sửa ngưỡng trong bảng quyết định, người khác chỉ đổi nhãn trong sơ đồ. Không ai biết yêu cầu nào đã cho phép thay đổi, những kiểm thử nào phải chạy lại, hay tệp nào là căn cứ nghiệm thu. Vấn đề xuất hiện ngay cả khi mọi người đều làm việc thiện chí.

Một cơ chế kiểm soát tốt phải trả lời được năm câu hỏi:

1. Đối tượng nào thay đổi?
2. Trước và sau khác nhau về ý nghĩa nghiệp vụ ra sao?
3. Ai có thẩm quyền chấp thuận, dựa trên bằng chứng nào?
4. Những tài liệu và hệ thống liên quan nào bị tác động?
5. Từ thời điểm nào dùng bản mới, còn bản cũ được giữ ở đâu?

Tên tệp, ngày sửa gần nhất hoặc tin nhắn “đã xem” không trả lời đủ những câu hỏi này.

## 2. Các khái niệm cần tách riêng

| Khái niệm | Ý nghĩa | Ví dụ trong bài |
|---|---|---|
| Mã định danh ổn định | Nhận diện một đối tượng qua nhiều lần sửa | `BR-APP-03`: quy tắc chọn cấp duyệt |
| Bản sửa đổi, revision | Một ảnh chụp nội dung cụ thể của đối tượng | `DMN-APP@r8` |
| Trạng thái vòng đời | Nội dung đang soạn, đang được xem xét hay đã được duyệt | Nháp, đang rà soát, đã duyệt, ngừng áp dụng |
| Đường cơ sở, baseline | Tập hợp các revision đã chốt để cùng làm căn cứ | `BL-APP-01` |
| Gói phát hành | Bộ tài liệu được công bố cho một mục đích và đối tượng dùng cụ thể | `DOC-APP-1.1` |
| Thời điểm có hiệu lực | Mốc bắt đầu áp dụng theo quyết định đã được duyệt | Thời điểm T được ghi trong kế hoạch chuyển đổi |
| Nhật ký thay đổi | Lịch sử lý do, phạm vi, quyết định và người chịu trách nhiệm | `CR-017` liên kết với các revision bị sửa |

Một revision có thể đã được duyệt nhưng chưa có hiệu lực. Tài liệu có hiệu lực cũng chưa chắc đã được triển khai đúng trong hệ thống. BA cần theo dõi riêng việc phê duyệt tài liệu, phát hành tài liệu và triển khai thay đổi.

### 2.1. Quy ước phiên bản phải được thống nhất trước

Nhóm có thể dùng số tăng dần như `r1, r2, r3`, hoặc tên gói như `1.0, 1.1, 2.0`. Không có ý nghĩa nghiệp vụ tự động nào gắn với các con số đó.

Ví dụ một quy ước nội bộ:

- Revision tăng mỗi khi lưu một bản cần truy vết.
- Gói `1.1` bổ sung diễn giải hoặc sửa lỗi nhưng vẫn giữ chính sách nghiệp vụ đã duyệt.
- Gói `2.0` chứa thay đổi chính sách cần đánh giá tương thích và kế hoạch chuyển đổi riêng.

Đây chỉ là quy ước minh họa, không phải chuẩn bắt buộc. Một thay đổi ngắn một ký tự như `<` thành `<=` vẫn có thể đổi người được quyền duyệt. Không phân loại rủi ro chỉ dựa vào số phiên bản hay số dòng sửa.

### 2.2. Không đổi mã chỉ để làm lịch sử trông sạch hơn

Khi sửa lời diễn đạt nhưng vẫn nói về cùng một yêu cầu, giữ mã yêu cầu và tăng revision. Khi tách một yêu cầu thành hai, ghi quan hệ “thay thế”, “tách từ” hoặc “được dẫn xuất từ”. Không xóa mã cũ rồi dùng lại nó cho ý nghĩa khác.

Với phần tử mô hình, giữ mã ổn định khi công cụ hỗ trợ. Nếu phải tái tạo phần tử và mã kỹ thuật đổi, lưu ánh xạ cũ–mới để các liên kết đến quy tắc và kiểm thử không bị mất.

## 3. Quản lý một bộ bằng chứng, không quản lý từng tệp rời

Một gói tài liệu BA thường gồm:

- Nhu cầu và mục tiêu thay đổi.
- Yêu cầu nghiệp vụ, yêu cầu chức năng và các ràng buộc liên quan.
- Mô hình quy trình BPMN và mô hình quyết định DMN.
- Từ điển dữ liệu, định nghĩa trạng thái và hợp đồng giao tiếp khi có liên quan.
- Tiêu chí chấp nhận, bộ kiểm thử và bằng chứng nghiệm thu.
- Biên bản quyết định, phân tích tác động và kế hoạch áp dụng.

Không cần tăng revision của mọi tài liệu mỗi khi một tài liệu đổi. Tuy nhiên, phải kiểm tra các phụ thuộc và công bố rõ những revision nào đi cùng nhau.

### 3.1. Ví dụ sổ đăng ký của một đường cơ sở

| Đối tượng | Revision được chốt | Vai trò | Phụ thuộc chính |
|---|---|---|---|
| `REQ-APP` | r4 | Yêu cầu phê duyệt chi phí | Mục tiêu kiểm soát chi phí |
| `BPMN-APP` | r6 | Luồng xử lý và điểm chuyển trách nhiệm | `REQ-APP@r4` |
| `DMN-APP` | r8 | Quyết định kiểm tra và phân tuyến | `REQ-APP@r4` |
| `TEST-APP` | r3 | Dữ liệu và kết quả mong đợi | `BPMN-APP@r6`, `DMN-APP@r8` |
| `METRIC-APP` | r2 | Định nghĩa thời gian chờ và sai cấp | Các mốc sự kiện trong quy trình |

`BL-APP-01` phải trỏ đến những revision cụ thể này. Nếu chỉ trỏ đến liên kết “current”, nội dung đích có thể đổi sau khi đã phê duyệt.

Sổ đăng ký nên bổ sung: chủ sở hữu, người rà soát, căn cứ phê duyệt, vị trí bản nguồn, vị trí bản đọc, phạm vi áp dụng và thời điểm có hiệu lực. Một mã băm hoặc mã revision của kho lưu trữ giúp kiểm tra tính toàn vẹn; nó không tự chứng minh tài liệu đã được nghiệp vụ chấp thuận.

### 3.2. Bản nguồn và bản đọc phải khớp

Bản nguồn mô hình phục vụ chỉnh sửa; PDF hoặc ảnh phục vụ người đọc không có công cụ mô hình hóa. Cần biết bản xuất được tạo từ revision nguồn nào.

Một lỗi phổ biến là duyệt PDF r6 nhưng tiếp tục sửa bản nguồn r7 rồi xuất đè PDF ở cùng liên kết. Lịch sử phê duyệt khi đó không còn chỉ ra nội dung đã được duyệt.

Cách xử lý:

- Giữ bản đã duyệt ở vị trí chỉ đọc hoặc bằng revision bất biến.
- Ghi mã revision nguồn trong thông tin của bản xuất.
- Khi phát hành, kiểm tra sơ đồ, bảng quyết định và chú giải trong bản đọc không bị cắt hoặc thiếu.
- Đánh dấu bản cũ là ngừng áp dụng và trỏ đến bản thay thế, nhưng giữ được lịch sử truy cập theo quyền phù hợp.

## 4. Quy trình thay đổi có kiểm soát

Một quy trình vừa đủ dùng có thể gồm bảy bước. Dự án nhỏ có thể để một người kiêm nhiều vai trò, nhưng vẫn cần phân biệt người đề xuất, người rà soát và người có quyền chấp thuận.

### Bước 1: Ghi nhận yêu cầu thay đổi

Một phiếu thay đổi nên có:

| Trường | Câu hỏi cần trả lời |
|---|---|
| Mã và người đề xuất | Có thể trao đổi và truy vết với ai? |
| Vấn đề và bằng chứng | Lỗi, nhu cầu mới hay điểm chưa rõ nào đang xảy ra? |
| Đường cơ sở hiện tại | Đang đề nghị thay bản nào? |
| Phạm vi đề xuất | Nội dung nào đổi, nội dung nào giữ nguyên? |
| Mức khẩn cấp và rủi ro | Vì sao cần xử lý lúc này? |
| Tiêu chí chấp nhận | Dấu hiệu nào chứng minh thay đổi giải quyết đúng vấn đề? |

Không ghi yêu cầu thay đổi chỉ bằng câu “cập nhật theo họp”. Cần giữ quyết định cụ thể, các phương án đã cân nhắc và điểm còn mở.

### Bước 2: Phân tích tác động trước khi sửa

BA đi theo chuỗi:

```text
Lý do thay đổi
  → yêu cầu bị tác động
  → bước quy trình / quyết định / dữ liệu
  → giao diện và hệ thống liên quan
  → tiêu chí chấp nhận / kiểm thử
  → vận hành / hướng dẫn / đo lường
```

Đặc biệt hỏi:

- Ai được thêm hoặc mất quyền thực hiện?
- Có đổi thứ tự kiểm tra, điều kiện biên hoặc nhánh ngoại lệ không?
- Dữ liệu hiện có có đủ để xử lý theo bản mới không?
- Có thay đổi trách nhiệm giữa các hệ thống không?
- Những trường hợp đang xử lý dở sẽ dùng bản nào?
- Việc đo kết quả trước và sau còn so sánh được không?

Khi chưa biết câu trả lời, ghi người phụ trách và hạn làm rõ. Không biến giả định chưa được duyệt thành yêu cầu chính thức.

### Bước 3: Soạn trong vùng làm việc riêng

Mỗi thay đổi có một nhánh, bản sao làm việc hoặc vùng nháp riêng, tùy công cụ. Vùng này phải chỉ rõ đang tách từ baseline nào và phục vụ phiếu thay đổi nào.

Không sửa trực tiếp bản đang có hiệu lực rồi thông báo sau. Bản nháp có thể được chia sẻ để lấy ý kiến, nhưng cần nhãn đủ rõ để người đọc không dùng nó làm căn cứ nghiệm thu.

### Bước 4: Rà soát khác biệt và giải quyết xung đột

Rà soát cả thay đổi hình thức lẫn ý nghĩa nghiệp vụ:

- Đổi vị trí một hộp có thể chỉ làm sơ đồ dễ đọc hơn.
- Đổi đích một luồng hoặc thứ tự kiểm tra có thể đổi kết quả.
- Đổi điều kiện biên trong bảng quyết định tác động trực tiếp đến phân quyền.
- Đổi tên dữ liệu có thể làm gãy liên kết dù nội dung nhìn gần giống.

Hai người sửa hai tệp khác nhau vẫn có thể xung đột về ý nghĩa. Ví dụ sơ đồ chuyển phiếu tới người duyệt trước, còn bảng quyết định yêu cầu bổ sung chứng từ trước. Công cụ hợp nhất tệp không tự giải quyết được mâu thuẫn này.

### Bước 5: Xác minh và phê duyệt đúng phạm vi

Người rà soát kiểm tra tính nhất quán, khả năng kiểm thử và sự phù hợp với yêu cầu. Người có thẩm quyền chấp thuận quyết định nghiệp vụ thuộc phạm vi của mình.

Một dấu “approved” chung chung chưa đủ. Bằng chứng cần gắn với mã thay đổi, các revision cụ thể và điều kiện kèm theo. Nếu tài liệu bị sửa về ý nghĩa sau khi đã duyệt, cần rà soát và duyệt lại phần bị tác động.

Phân biệt:

- **Chấp thuận nội dung:** đồng ý yêu cầu và quy tắc.
- **Xác nhận kiểm thử:** đã thực hiện các kiểm tra với kết quả được ghi nhận.
- **Cho phép áp dụng:** đồng ý đưa thay đổi vào phạm vi vận hành đã xác định.

Một người có thể kiêm các vai trò nếu cơ chế quản trị cho phép; không suy rằng một chữ ký tự động bao hàm cả ba.

### Bước 6: Chốt gói và công bố

Gói phát hành có danh sách revision, tóm tắt thay đổi, căn cứ phê duyệt, thời điểm có hiệu lực và hướng dẫn chuyển đổi. Kiểm tra người dùng đích có quyền đọc và biết bản nào cần dùng.

Thông báo “có bản mới” phải đi kèm ý nghĩa thực hành: ai bị ảnh hưởng, phải làm khác điều gì, từ khi nào và tra cứu ở đâu. Việc công bố tài liệu không thay thế bước triển khai và xác minh hệ thống.

### Bước 7: Theo dõi, đóng thay đổi và giữ lịch sử

Sau khi áp dụng, đối chiếu kết quả với tiêu chí chấp nhận, theo dõi lỗi và chỉ số liên quan. Đóng phiếu thay đổi khi các điều kiện đã được đáp ứng hoặc có quyết định xử lý phần còn lại.

Nếu phải khôi phục bản cũ, tạo một quyết định khôi phục có kiểm soát. Không xóa gói lỗi, nhật ký thực thi hay biên bản duyệt để làm như thay đổi chưa từng xảy ra.

## 5. Ví dụ xuyên suốt: bảo vệ quy tắc phê duyệt chi phí

### 5.1. Những quy tắc không được tự ý thay đổi

Trong tình huống giả lập của bài học:

1. Trước tiên kiểm tra số tiền là số nguyên dương.
2. Nếu số tiền hợp lệ nhưng thiếu chứng từ, trả lại để bổ sung trước khi chọn cấp duyệt.
3. Với phiếu hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ 20.000.000 đồng: giám đốc duyệt.

Dòng kiểm tra logic có thể diễn đạt như sau:

```text
Nếu số tiền không phải số nguyên dương:
    Báo lỗi số tiền; chưa chọn cấp duyệt.
Ngược lại, nếu thiếu chứng từ:
    Trả lại để bổ sung; chưa chọn cấp duyệt.
Ngược lại, nếu số tiền < 20.000.000 đồng:
    Chọn trưởng bộ phận.
Ngược lại:
    Chọn giám đốc.
```

Đây là diễn giải logic nghiệp vụ, không phải mã DMN thực thi. Khi thể hiện bằng BPMN hoặc DMN, cần giữ nguyên thứ tự kiểm tra và kết quả trên.

### 5.2. Một đề xuất thay đổi hợp lệ

Đường cơ sở `BL-APP-01` đã chứa các quy tắc đúng, nhưng tài liệu hướng dẫn có câu viết tắt “chọn người duyệt theo số tiền”. Bộ kiểm thử chưa thể hiện rõ việc không được phân tuyến khi thiếu chứng từ.

Phiếu `CR-017` đề nghị:

> Làm rõ thứ tự kiểm tra, liên kết quy tắc với phần tử mô hình và bổ sung kiểm thử điều kiện biên. Không đổi ngưỡng, không đổi cấp duyệt và không cho phép bỏ qua chứng từ.

Phân loại của nhóm trong ví dụ: làm rõ tài liệu và tăng độ bao phủ kiểm thử. Nếu phát hiện hệ thống hiện tại xử lý khác quy tắc, cần ghi nhận lỗi triển khai và kế hoạch sửa tương ứng; việc sửa tài liệu không tự sửa được hệ thống.

### 5.3. Phân tích tác động tối thiểu

| Nội dung | Tác động cần kiểm tra | Bằng chứng cần có |
|---|---|---|
| `BR-APP-01`: số nguyên dương | Nhánh lỗi phải kết thúc trước khi phân tuyến | Kiểm thử 0, số âm, số thập phân |
| `BR-APP-02`: đủ chứng từ | Phiếu hợp lệ nhưng thiếu chứng từ chưa có cấp duyệt | Kiểm thử thiếu chứng từ ở cả hai phía ngưỡng |
| `BR-APP-03`: cấp duyệt | 20.000.000 thuộc giám đốc, không thuộc trưởng bộ phận | Kiểm thử dưới ngưỡng, đúng ngưỡng, trên ngưỡng |
| BPMN | Vị trí kiểm tra và trách nhiệm trả bổ sung | So sánh nhánh trước/sau, rà soát cùng chủ quy trình |
| DMN | Điều kiện và đầu ra không mâu thuẫn với BPMN | Rà soát quy tắc và kết quả mong đợi |
| Hướng dẫn vận hành | Không còn câu rút gọn gây hiểu sai | Bản đọc khớp với bản nguồn đã duyệt |
| Đo lường | Phân biệt phiếu chờ duyệt với phiếu chờ bổ sung | Định nghĩa mốc thời gian, bộ lọc và mã phiên bản |

Một sửa đổi “chỉ về câu chữ” vẫn cần kiểm tra mô hình khi câu chữ đó đang là căn cứ cho hành vi.

### 5.4. Nhật ký thay đổi phải nói được điều gì

Ví dụ bản ghi ngắn:

```text
Thay đổi: CR-017
Xuất phát từ: BL-APP-01
Lý do: hướng dẫn rút gọn có thể khiến người đọc bỏ qua kiểm tra chứng từ.
Phạm vi: làm rõ nhánh kiểm tra; bổ sung liên kết và dữ liệu kiểm thử.
Giữ nguyên: số nguyên dương; chứng từ trước phân tuyến; ngưỡng 20.000.000 đồng.
Đối tượng sửa: REQ-APP, BPMN-APP, DMN-APP, TEST-APP, hướng dẫn vận hành.
Trạng thái: đang rà soát.
Điều kiện phát hành: giải quyết ý kiến; hoàn tất bằng chứng xác minh;
                      có phê duyệt đúng revision và kế hoạch áp dụng.
```

Không ghi “đã kiểm thử” nếu mới soạn dữ liệu kiểm thử. Không ghi “đã triển khai” nếu mới phát hành bộ tài liệu.

## 6. Đọc khác biệt của mô hình như một BA

So sánh văn bản giúp tìm dòng sửa. So sánh mô hình cần thêm một lớp đọc theo nghĩa.

### 6.1. Ba lớp khác biệt

| Lớp | Ví dụ | Cách xem xét |
|---|---|---|
| Trình bày | Đổi màu, vị trí, ngắt dòng | Có làm mất khả năng đọc hay che nhánh quan trọng không? |
| Cấu trúc | Thêm bước, xóa luồng, đổi đối tượng dữ liệu | Có đổi luồng đi, trách nhiệm hay liên kết không? |
| Ngữ nghĩa | Đổi điều kiện, kết quả, ưu tiên, mốc thời gian | Có làm một trường hợp thực tế nhận kết quả khác không? |

Một thay đổi có thể thuộc nhiều lớp. Đổi nhãn “duyệt” thành “kiểm tra hồ sơ” có thể làm rõ ý nghĩa, nhưng cũng có thể thay trách nhiệm nếu người đọc trước đây hiểu đó là quyền quyết định.

### 6.2. Cách rà soát một bản BPMN

Đi qua các đường đi đại diện:

- Trường hợp thông thường.
- Đầu vào không hợp lệ.
- Hồ sơ thiếu.
- Điều kiện đúng biên.
- Quay lại bổ sung hoặc xử lý ngoại lệ nếu nằm trong phạm vi.

Ở mỗi đường đi, kiểm tra ai làm, điều kiện chuyển bước và điểm kết thúc. So sánh với baseline bằng mã phần tử hoặc bảng ánh xạ, không chỉ đặt hai ảnh cạnh nhau.

Trong ví dụ, hãy theo phiếu 25.000.000 đồng thiếu chứng từ. Nếu sơ đồ mới đưa phiếu đến giám đốc trước khi trả bổ sung thì bản sửa đã đổi hành vi, dù các hộp và nhãn gần như không đổi.

### 6.3. Cách rà soát một bản DMN

Đối chiếu:

- Tên, kiểu và đơn vị của đầu vào.
- Điều kiện trên từng dòng, nhất là dấu so sánh ở biên.
- Đầu ra và ý nghĩa của đầu ra.
- Cách xử lý khi nhiều dòng khớp hoặc không có dòng khớp.
- Các phụ thuộc giữa quyết định kiểm tra hợp lệ, kiểm tra chứng từ và chọn cấp.

Không chấp nhận lý do “bảng vẫn cho ra một người duyệt” nếu phiếu đó chưa được phép đi đến quyết định chọn cấp.

## 7. Phiên bản đang áp dụng và các hồ sơ đang xử lý dở

Khi quy tắc thực sự thay đổi, câu hỏi “bản mới áp dụng từ lúc nào?” phải được quyết định trước khi phát hành.

Các cách có thể cân nhắc gồm:

- Giữ hồ sơ đang xử lý theo bản đã gắn với hồ sơ; hồ sơ mới dùng bản mới.
- Chuyển hồ sơ chưa xử lý sang bản mới theo điều kiện đã duyệt.
- Chuyển đổi từng nhóm, có đối soát và ghi nhận ngoại lệ.

Không có phương án mặc định đúng cho mọi tổ chức. Trong bài này, ngưỡng và cấp duyệt không thay đổi. Nếu một bài tập mở rộng đề nghị thay đổi chính sách, người học phải nêu đây là đề xuất mới và xin quyết định về chuyển đổi, không tự suy diễn từ dữ liệu.

Bản ghi xử lý nên cho phép truy ngược được:

- Mã hồ sơ.
- Phiên bản quy tắc hoặc cấu hình thực sự được sử dụng.
- Dữ kiện đầu vào có liên quan tại thời điểm quyết định.
- Kết quả, mốc thời gian và các lần xử lý lại cần thiết.
- Liên hệ giữa phiên bản hệ thống với gói tài liệu đã phê duyệt.

Chỉ lưu phiên bản tài liệu trong hồ sơ chưa đủ nếu hệ thống đang chạy cấu hình khác. Khi cần khôi phục, cũng phải kiểm tra khả năng tương thích dữ liệu và ảnh hưởng đến hồ sơ đã xử lý, không chỉ mở lại bản PDF cũ.

## 8. Đo chất lượng thay đổi theo đúng phiên bản

Tài liệu có kiểm soát giúp giải thích kết quả vận hành. Nếu không biết phiếu chạy theo phiên bản nào, rất khó biết thời gian chờ giảm do thay đổi quy trình hay do nhóm dữ liệu khác nhau.

Với tình huống này, có thể quy định cho một phép đo:

- **Thời gian chờ duyệt:** từ lúc phiếu hợp lệ, đủ chứng từ được đưa vào hàng chờ đến lúc người có thẩm quyền bắt đầu xử lý. Dùng cùng đơn vị, múi giờ và quy tắc giờ làm việc khi so sánh.
- **Tỷ lệ sai cấp trong mẫu đã phân tuyến:** số phiếu hợp lệ, đủ chứng từ được chọn cấp khác quy tắc chia cho tổng số phiếu hợp lệ, đủ chứng từ đã phân tuyến trong mẫu.
- **Vi phạm điều kiện đầu vào:** phiếu sai số tiền hoặc thiếu chứng từ nhưng vẫn được phân tuyến. Theo dõi riêng, không giấu trong mẫu chỉ gồm phiếu đủ điều kiện.

Nếu số phiếu trong mẫu bằng 0, tỷ lệ sai cấp là chưa xác định, không mặc định là 0%. Nếu có nhiều lần phân tuyến trên cùng phiếu, cần quy định đo lần đầu hay từng sự kiện trước khi tính.

Đây là định nghĩa minh họa cần được nhóm thống nhất. Thời gian chờ bổ sung chứng từ là một khoảng khác; không trộn nó vào thời gian chờ duyệt rồi so sánh hai phiên bản như cùng một chỉ số.

Mỗi báo cáo nên ghi cửa sổ quan sát, nhóm hồ sơ, nguồn dữ liệu, phiên bản hệ thống/quy tắc, cách tính và ngoại lệ dữ liệu. Một bản mới có chỉ số tốt hơn chưa tự chứng minh quan hệ nhân quả nếu quy mô, loại phiếu hoặc nhân sự xử lý đã đổi.

## 9. Bài thực hành: lập gói thay đổi có thể truy vết

### 9.1. Đề bài

Bạn quản lý `CR-017` trong ví dụ trên. Đường cơ sở đã duyệt chứa đúng ba nhóm quy tắc ở mục 5.1. Bản nháp hướng dẫn do một đồng nghiệp gửi có câu:

> Chọn trưởng bộ phận nếu số tiền dưới 20 triệu đồng, nếu không thì chọn giám đốc; sau đó kiểm tra chứng từ.

Một nhánh sửa song song khác đề nghị đổi ngưỡng thành 25 triệu đồng nhưng chưa có chấp thuận nghiệp vụ. Hai nội dung này đều chưa phải quy tắc mới được phép áp dụng.

Dữ liệu kiểm thử giả lập, đơn vị tiền là đồng:

| Mã | Số tiền | Chứng từ |
|---|---:|---|
| T01 | 0 | Đủ |
| T02 | -100.000 | Thiếu |
| T03 | 1.000,5 | Đủ |
| T04 | 5.000.000 | Thiếu |
| T05 | 19.999.999 | Đủ |
| T06 | 20.000.000 | Đủ |
| T07 | 20.000.001 | Đủ |
| T08 | 25.000.000 | Thiếu |
| T09 | 1 | Đủ |

Trong bảng, dấu chấm phân cách hàng nghìn và dấu phẩy là dấu thập phân. T03 là số thập phân nên không thỏa điều kiện số nguyên.

Một mẫu quan sát lịch sử độc lập `OBS-A` được lấy từ hệ thống trước thay đổi. Cả bốn phiếu đều có số tiền nguyên dương, đủ chứng từ và mỗi phiếu chỉ có một lần phân tuyến:

| Phiếu | Số tiền | Cấp thực tế được chọn | Thời gian chờ duyệt |
|---|---:|---|---:|
| O01 | 19.000.000 | Trưởng bộ phận | 10 phút |
| O02 | 20.000.000 | Giám đốc | 15 phút |
| O03 | 25.000.000 | Trưởng bộ phận | 20 phút |
| O04 | 1.000.000 | Trưởng bộ phận | 5 phút |

Đây là hai bộ dữ liệu phục vụ hai việc khác nhau. Không cộng mẫu quan sát với các ca kiểm thử để tính tỷ lệ.

### 9.2. Sản phẩm cần nộp

1. Một phiếu thay đổi nêu baseline, phạm vi được phép sửa, phần giữ nguyên và người có quyền quyết định.
2. Bảng khác biệt của yêu cầu, BPMN, DMN và kiểm thử; đánh dấu cả xung đột giữa hai nhánh.
3. Kết quả mong đợi của T01–T09 và liên kết mỗi ca với quy tắc tương ứng.
4. Một danh mục revision dự kiến cho gói tài liệu mới. Có thể giữ revision cũ nếu đối tượng không đổi, nhưng phải ghi đã kiểm tra phụ thuộc.
5. Điều kiện để gói được duyệt, được công bố và được áp dụng. Không giả lập chữ ký hoặc kết quả chạy kiểm thử.
6. Tính thời gian chờ trung bình và tỷ lệ sai cấp của `OBS-A`; ghi giới hạn của kết luận.
7. Một kế hoạch xử lý nếu bản công bố có lỗi: ai quyết định, bản nào được dùng thay thế và lịch sử nào phải giữ.

Tự đặt mã revision cho bài làm, nhưng dùng nhất quán trong toàn bộ bộ hồ sơ. Mã dự kiến phải được phân biệt với mã đã phát hành.

## 10. Tự đối chiếu

### 10.1. Kết quả nghiệp vụ mong đợi

| Mã | Kết quả mong đợi | Quy tắc cần bảo vệ |
|---|---|---|
| T01 | Báo lỗi số tiền; chưa chọn cấp | Số tiền phải dương |
| T02 | Báo lỗi số tiền trước; chưa chọn cấp | Kiểm tra số tiền trước chứng từ |
| T03 | Báo lỗi số tiền; chưa chọn cấp | Số tiền phải nguyên |
| T04 | Trả bổ sung; chưa chọn cấp | Chứng từ trước phân tuyến |
| T05 | Trưởng bộ phận | Dưới 20.000.000 |
| T06 | Giám đốc | Từ 20.000.000, bao gồm đúng ngưỡng |
| T07 | Giám đốc | Trên ngưỡng |
| T08 | Trả bổ sung; chưa chọn cấp | Thiếu chứng từ dù số tiền thuộc khoảng của giám đốc |
| T09 | Trưởng bộ phận | 1 đồng vẫn là số nguyên dương, không tự thêm mức tối thiểu |

Kết quả mong đợi không phải bằng chứng kiểm thử đã chạy. Hồ sơ thực thi cần thêm môi trường, phiên bản được kiểm thử, kết quả thực tế, người thực hiện và lỗi phát hiện nếu có.

### 10.2. Quyết định về hai nhánh sửa

- Không hợp nhất câu hướng dẫn sai thứ tự. Sửa nhánh để số tiền được kiểm tra trước, rồi chứng từ, rồi mới chọn cấp.
- Không hợp nhất ngưỡng 25 triệu đồng trong phạm vi `CR-017`. Đề nghị đó là thay đổi chính sách riêng, cần phân tích và chấp thuận trước khi áp dụng.
- Giữ bằng chứng của các đề xuất và lý do quyết định. Không sửa lịch sử để che nhánh đã bị từ chối.
- Kiểm tra lại cả BPMN và DMN sau khi giải quyết xung đột. Chỉ sửa câu hướng dẫn chưa chứng minh mô hình đã nhất quán.

### 10.3. Kết quả đo của mẫu lịch sử

- Tổng thời gian chờ: (10 + 15 + 20 + 5 = 50) phút.
- Trung bình: (50 / 4 = 12,5) phút mỗi phiếu.
- O03 sai cấp: 25.000.000 đồng phải thuộc giám đốc.
- Tỷ lệ sai cấp: (1 / 4 × 100% = 25%).

Không có phiếu thiếu chứng từ hoặc sai số tiền trong `OBS-A`, nên không thể dùng mẫu này để kết luận hệ thống không vi phạm điều kiện đầu vào. Đây là số liệu trước thay đổi, không chứng minh gói tài liệu mới đã được triển khai hoặc đã cải thiện kết quả.

### 10.4. Một gói phát hành đạt yêu cầu truy vết

Bài làm tốt sẽ cho người khác tìm được:

```text
CR-017
  → quyết định và giới hạn phạm vi
  → revision yêu cầu / BPMN / DMN / kiểm thử
  → bằng chứng rà soát và xác minh
  → phê duyệt đúng revision
  → danh mục gói phát hành
  → kế hoạch có hiệu lực và truyền đạt
  → liên hệ với cấu hình hệ thống thực tế
  → dữ liệu theo dõi sau áp dụng
```

Nếu thiếu mắt xích, nêu rõ điều còn chờ và người chịu trách nhiệm thay vì đánh dấu hoàn tất.

## 11. Các lỗi thường gặp và cách phòng tránh

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Dùng tên “final-final” | Không xác định được căn cứ nghiệm thu | Mã revision và trạng thái rõ ràng |
| Liên kết luôn trỏ đến bản mới nhất | Nội dung được dẫn chiếu đổi sau khi duyệt | Liên kết revision cố định cho bằng chứng |
| Chỉ so sánh hình ảnh | Bỏ sót điều kiện hoặc thứ tự xử lý | Rà soát đường đi và dữ liệu kiểm thử |
| Coi lời nhắn “ok” là duyệt mọi thứ | Không rõ thẩm quyền, phạm vi, phiên bản | Bản ghi quyết định gắn với gói cụ thể |
| Sửa mô hình nhưng quên tiêu chí nghiệm thu | Nhóm kiểm thử xác minh quy tắc cũ | Truy vết từ yêu cầu đến kiểm thử |
| Tự đổi ngưỡng trong lúc làm rõ câu chữ | Thay chính sách ngoài phạm vi | Tách đề xuất và xin quyết định riêng |
| Gộp thay đổi vì các tệp không xung đột | BPMN và DMN mâu thuẫn về nghĩa | Rà soát ngữ nghĩa sau hợp nhất |
| Đánh đồng tài liệu phát hành với hệ thống chạy | Báo hoàn tất khi người dùng vẫn chịu lỗi | Theo dõi riêng tài liệu, triển khai và xác minh |
| Xóa bản lỗi khi khôi phục | Mất căn cứ điều tra và đối soát | Giữ lịch sử, ghi quyết định thay thế |

## 12. Checklist trước khi chốt một thay đổi

- [ ] Đã xác định baseline và lý do thay đổi.
- [ ] Phân biệt rõ nội dung thay đổi với quy tắc giữ nguyên.
- [ ] Đã kiểm tra phụ thuộc giữa yêu cầu, BPMN, DMN, dữ liệu và kiểm thử.
- [ ] Các khác biệt về ý nghĩa và xung đột giữa người sửa đã được giải quyết.
- [ ] Mỗi kết quả xác minh có bằng chứng, không chỉ có kết quả mong đợi.
- [ ] Quyết định phê duyệt trỏ đúng revision và đúng phạm vi thẩm quyền.
- [ ] Bản nguồn, bản đọc và danh mục gói khớp nhau.
- [ ] Mốc có hiệu lực, cách xử lý hồ sơ dở dang và phương án khôi phục đã rõ nếu có liên quan.
- [ ] Người dùng biết bản cần dùng; bản cũ được đánh dấu và giữ lịch sử theo quyền phù hợp.
- [ ] Chỉ số sau áp dụng có định nghĩa, nguồn dữ liệu và phiên bản để đối chiếu.

Quản lý phiên bản có giá trị khi một người không tham dự cuộc họp vẫn có thể lần từ quy tắc đang chạy về yêu cầu, quyết định phê duyệt và bằng chứng kiểm tra. Đó là mức kiểm soát cần hướng tới, thay vì chỉ tăng số phiên bản sau mỗi lần lưu.

