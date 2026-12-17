# Nghiệm thu kết quả đã công nhận khi sinh viên chuyển chương trình

> **Trọng tâm bài học:** Đối soát từng kết quả đã công nhận với yêu cầu của chương trình đích áp dụng cho khóa của sinh viên, từ căn cứ học thuật đến dữ liệu sau ghi. **Nguyên tắc cốt lõi:** Công nhận tại chương trình nguồn không tự tạo quyền sử dụng tại chương trình đích; chỉ kết quả có căn cứ đúng phạm vi, đúng phiên bản chính sách và đã được xác nhận mới được dùng theo phạm vi nghiệm thu.

## Mục tiêu học tập

- Phân biệt kết quả nguồn, quyết định công nhận cũ và việc sử dụng kết quả trong phiên bản chương trình đích.
- Lập bảng đối soát theo dòng để kiểm chứng tín chỉ, điểm, phân bổ và hiệu lực của từng căn cứ.
- Phát hiện trùng nguồn, vượt giới hạn và ánh xạ nhóm chưa đủ điều kiện dù tổng tín chỉ có vẻ đúng.
- Thiết kế gói nghiệm thu có dấu vết ghi nhận, chống ghi lặp và tách rõ dòng đã xác nhận với dòng còn chờ.
- Xử lý thay đổi nguồn, học lại và phúc khảo mà không ghi đè lịch sử hoặc tự tạo lớp học phần, lần đăng ký, lần thi.

## 1. Mục đích và ranh giới nghiệp vụ

Một sinh viên chuyển từ chương trình đào tạo A sang chương trình B có thể đã tích lũy kết quả theo nhiều cách: học và thi tại cơ sở đang theo học, chuyển kết quả từ cơ sở khác, hoặc được công nhận trên cơ sở đánh giá học tập trước đó. Những kết quả đã được công nhận cho A không đương nhiên trở thành tín chỉ hoàn thành của B.

**Nghiệm thu trong bài này là bước đối soát và xác nhận việc đưa kết quả đã công nhận vào hồ sơ của chương trình đích**, sau khi có quyết định học thuật phù hợp. Nghiệm thu không thay thế việc đánh giá tương đương, không tự tạo thẩm quyền phê duyệt và không hợp thức hóa một quyết định đã hết phạm vi áp dụng.

Trong phạm vi BUSINESS_DOMAIN_EDUCATION, từ tuyển sinh đến tốt nghiệp, đầu ra cần đạt là:

- Xác định đúng sinh viên, cơ sở đào tạo, chương trình nguồn và chương trình đích.
- Giữ được căn cứ của kết quả gốc và quyết định công nhận trước đó.
- Xác định kết quả nào được kế thừa, kết quả nào phải thẩm định lại, kết quả nào không áp dụng.
- Ghi nhận đúng khối lượng, điểm và yêu cầu chương trình B được đáp ứng.
- Chứng minh kết quả đã ghi vào hệ thống học vụ khớp với quyết định có hiệu lực.
- Để việc đăng ký học tiếp, xét điều kiện học tập và xét tốt nghiệp sử dụng cùng một kết quả đã nghiệm thu.

Các quy tắc và con số trong ví dụ là **chính sách giả định phục vụ học tập**. Khi triển khai thật, phải đối chiếu quy định của đúng cơ sở, đơn vị có thẩm quyền và phiên bản chính sách đang áp dụng; không suy ra một quy tắc chung cho mọi trường.

## 2. Phân biệt các đối tượng trước khi đối soát

| Đối tượng | Ý nghĩa trong tình huống chuyển chương trình | Điều không được đánh đồng |
|---|---|---|
| Học phần | Đơn vị học thuật có mã, nội dung, chuẩn đầu ra, số tín chỉ và phiên bản | Cùng tên không có nghĩa là cùng nội dung hoặc tương đương |
| Lớp học phần | Một lần tổ chức giảng dạy của học phần, gắn kỳ, lịch và danh sách học | Được công nhận học phần không có nghĩa đã tham gia lớp học phần đó |
| Kỳ học | Khoảng thời gian tổ chức hoạt động học vụ | Kỳ sinh viên học kết quả gốc có thể khác kỳ công nhận và kỳ chuyển chương trình |
| Lần đăng ký | Một lần sinh viên đăng ký học một lớp học phần | Một học phần có thể có nhiều lần đăng ký, gồm học lại hoặc cải thiện |
| Lần thi | Một lần đánh giá gắn với lần đăng ký hoặc quy trình đánh giá hợp lệ | Điểm một lần thi chưa chắc là điểm học phần cuối cùng được phép sử dụng |
| Kết quả học phần gốc | Kết quả đã được xác lập từ quá trình học, đánh giá và chốt điểm | Không phải mọi điểm thành phần đều là kết quả dùng để công nhận |
| Quyết định công nhận | Quyết định cho phép sử dụng kết quả gốc trong một phạm vi học thuật | Có hiệu lực cho A chưa chắc có hiệu lực cho B |
| Ghi nhận đáp ứng yêu cầu | Cách kết quả được dùng để hoàn thành một yêu cầu cụ thể của chương trình | Hoàn thành một yêu cầu không tự động cho phép tính thêm tín chỉ lần nữa |

Cần tách ba lớp thông tin:

1. **Bằng chứng học tập:** sinh viên đã học hoặc được đánh giá điều gì, ở đâu, khi nào, kết quả nào đã được chốt.
2. **Quyết định công nhận:** cơ sở nào cho phép dùng bằng chứng đó, với điều kiện và phạm vi gì.
3. **Việc sử dụng trong chương trình:** quyết định đó đang đáp ứng học phần, nhóm tự chọn hay yêu cầu nào của phiên bản chương trình đích.

Nhờ tách ba lớp này, một quyết định có thể được bảo toàn trong lịch sử nhưng không còn được dùng để xét hoàn thành chương trình hiện tại.

### Ví dụ về lần đăng ký và lần thi

Sinh viên có hai lần đăng ký học phần TOAN101 tại cơ sở nguồn. Lần đăng ký thứ nhất không đạt; lần thứ hai có thi chính và thi lại. Bảng điểm chính thức chốt kết quả cuối cùng của lần đăng ký thứ hai là đạt.

Hồ sơ nghiệm thu phải dẫn đến kết quả học phần đã chốt được dùng trong quyết định công nhận, không lấy điểm cao nhất trong mọi lần thi một cách tùy ý. Quy tắc chọn kết quả, nếu có nhiều kết quả hợp lệ, phải thuộc chính sách được viện dẫn. Không được dựng một lần đăng ký hoặc một lần thi giả ở chương trình B chỉ để hệ thống hiển thị tín chỉ.

## 3. Vì sao phải nghiệm thu lại khi chuyển chương trình?

Chương trình A và B có thể khác nhau về:

- Học phần bắt buộc và nhóm tự chọn.
- Phiên bản nội dung học phần, chuẩn đầu ra, điều kiện thực hành.
- Cách phân bổ tín chỉ vào các khối kiến thức.
- Thang điểm, quy tắc tính điểm trung bình và cách biểu diễn kết quả được công nhận.
- Giới hạn tín chỉ được công nhận hoặc yêu cầu phải hoàn thành tại chính cơ sở.
- Thời hạn được sử dụng của một loại kết quả.
- Cơ sở hoặc đơn vị được quyền tiếp nhận kết quả.

Một kết quả từng được chấp nhận cho học phần nhập môn của A có thể chỉ được đưa vào nhóm tự chọn của B. Một học phần được miễn học nhưng không cấp tín chỉ không thể bị biến thành ba tín chỉ tích lũy trong quá trình chuyển dữ liệu.

Cũng cần phân biệt:

- **Chuyển chương trình:** thay đổi chương trình đào tạo của một người học trong phạm vi quyết định chuyển đã ban hành.
- **Chuyển cơ sở:** thay đổi nơi chịu trách nhiệm đào tạo hoặc cấp bằng; có thể phát sinh một quy trình tiếp nhận khác.
- **Chuyển phiên bản chương trình:** vẫn cùng chương trình nhưng dùng cấu trúc yêu cầu khác.

Nếu tình huống có cả ba thay đổi, hồ sơ phải ghi riêng từng thay đổi. Việc hệ thống nguồn và đích dùng chung cơ sở dữ liệu không làm mất yêu cầu thẩm quyền giữa các cơ sở.

## 4. Bộ hồ sơ đủ để nghiệm thu

### 4.1. Định danh và phạm vi

Một hồ sơ tối thiểu cần xác định:

- Mã sinh viên và định danh người học thống nhất, tránh ghép nhầm hồ sơ trùng tên.
- Cơ sở tiếp nhận và đơn vị chịu trách nhiệm chương trình B.
- Mã, phiên bản chương trình A; mã, phiên bản chương trình B.
- Quyết định chuyển chương trình, ngày hiệu lực và phạm vi áp dụng.
- Mốc dữ liệu dùng để đối soát: kết quả đã chốt đến thời điểm nào.
- Mã bộ quy tắc áp dụng cho việc chuyển, quyết định công nhận và nghiệm thu.

Ngày ban hành, ngày hiệu lực và ngày ghi hệ thống là ba thời điểm khác nhau. Chính sách có thể quy định dùng phiên bản tại ngày nộp hồ sơ, ngày ra quyết định hoặc ngày chuyển có hiệu lực. Không mặc định dùng chính sách mới nhất.

### 4.2. Chuỗi căn cứ cho từng dòng kết quả

Mỗi dòng đề nghị tiếp nhận nên truy ngược được theo chuỗi:

> Kết quả học tập gốc → hồ sơ công nhận trước đó → dòng quyết định công nhận → đánh giá khả năng áp dụng cho B → quyết định áp dụng cho B → bút toán ghi nhận → xác nhận nghiệm thu.

Với một kết quả từ cơ sở khác, cần giữ mã cơ sở nguồn, bảng điểm chính thức, mã học phần nguồn, phiên bản hoặc mô tả được dùng để đánh giá, số tín chỉ và thang điểm nguồn. Với kết quả học tại cơ sở hiện tại, cần liên kết đến kết quả học phần đã chốt và các lần đăng ký, lần thi liên quan khi chúng tồn tại.

Không phải loại bằng chứng nào cũng có lớp học phần hoặc lần thi. Ví dụ, một kết quả đánh giá học tập trước đó có thể được xác lập bằng hội đồng đánh giá. Khi đó ghi đúng loại nguồn và căn cứ đánh giá, không ép vào cấu trúc điểm thi thông thường.

### 4.3. Bảng đối soát nghiệp vụ

| Nhóm trường | Nội dung cần có |
|---|---|
| Căn cứ nguồn | Mã kết quả gốc, cơ sở nguồn, phiên bản học phần, số tín chỉ nguồn, trạng thái kết quả |
| Công nhận cũ | Mã quyết định, dòng quyết định, phạm vi chương trình A, điều kiện và hiệu lực |
| Áp dụng đích | Phiên bản chương trình B, học phần hoặc yêu cầu đích, hình thức tiếp nhận |
| Khối lượng | Tín chỉ được công nhận theo quyết định đích, tín chỉ phân bổ, phần không sử dụng và lý do |
| Điểm | Điểm nguồn, điểm quy đổi nếu được phép, cách tính vào điểm trung bình |
| Kiểm soát | Chính sách áp dụng, người thẩm định, người phê duyệt, người kiểm tra ghi nhận |
| Nghiệm thu | Kết quả kiểm tra, sai lệch, bút toán liên quan, ngày xác nhận và người xác nhận |

Một dòng được công nhận sáu tín chỉ ở A không nhất thiết được ghi sáu tín chỉ ở B. Cần lưu cả số lượng cũ và số lượng được phép dùng tại B, thay vì sửa đè số tín chỉ nguồn.

## 5. Phân loại kết quả trước khi ghi nhận

Không xử lý toàn bộ hồ sơ bằng một nút “sao chép tín chỉ”. Từng dòng phải được phân loại:

| Phân loại | Điều kiện nghiệp vụ minh họa | Hành động |
|---|---|---|
| Được kế thừa theo chính sách | Chính sách cho phép dùng lại quyết định cũ trong đúng phạm vi, đủ bằng chứng và còn hiệu lực | Lập dòng áp dụng cho B, giữ tham chiếu quyết định cũ |
| Cần thẩm định lại | B khác chuẩn đầu ra, phiên bản học phần hoặc yêu cầu thực hành | Chờ quyết định của đơn vị có thẩm quyền; chưa tính là hoàn thành |
| Chỉ đáp ứng nhóm tự chọn | Không tương đương học phần bắt buộc nhưng được phép dùng trong một nhóm | Phân bổ vào đúng nhóm, không đánh dấu đạt học phần bắt buộc |
| Cần bổ sung điều kiện | Quyết định yêu cầu học bù, đánh giá bổ sung hoặc nộp bằng chứng | Giữ trạng thái có điều kiện; chỉ hoàn tất khi điều kiện được xác nhận |
| Không áp dụng cho B | Không đủ căn cứ, không đạt điều kiện hoặc bị loại theo chính sách áp dụng | Lưu lý do; không đưa vào tín chỉ hoàn thành của B |
| Chưa xác định được | Thiếu chứng từ hoặc có mâu thuẫn dữ liệu | Tạm dừng dòng liên quan, giao rõ người xử lý |

“Kế thừa” vẫn phải có căn cứ chính sách và dấu vết áp dụng cho B. Nó không có nghĩa là đổi mã chương trình trên quyết định cũ.

## 6. Các quy tắc quan trọng khi nghiệm thu

### 6.1. Đối chiếu theo yêu cầu của phiên bản chương trình đích

Mỗi kết quả cần trả lời hai câu hỏi khác nhau:

1. Nó có được phép sử dụng trong chương trình B không?
2. Nếu có, nó hoàn thành yêu cầu nào và bao nhiêu tín chỉ được tính?

Danh mục học phần và cấu trúc chương trình phải được chốt theo phiên bản đang xét. Nếu B thay đổi trong lúc hồ sơ đang xử lý, phải xác định tiếp tục theo phiên bản đã chốt hay thực hiện đánh giá lại theo quyết định có thẩm quyền. Không âm thầm trỏ sang danh mục mới.

Một kết quả có thể đáp ứng học phần bắt buộc, một phần nhóm tự chọn, hoặc điều kiện kiến thức không cộng tín chỉ. Ba kết quả này phải được biểu diễn khác nhau.

### 6.2. Không tính trùng tín chỉ

Trong cùng một phạm vi xét hoàn thành chương trình B, không được cộng hai lần một phần kết quả nguồn nếu không có quy tắc cho phép rõ ràng.

Các dạng trùng thường gặp:

- Một kết quả đã được công nhận cho A được nhập lại như kết quả chuyển từ cơ sở ngoài.
- Hai quyết định công nhận khác nhau cùng dựa vào một kết quả gốc.
- Một học phần được dùng cho cả học phần bắt buộc và nhóm tự chọn, rồi cộng tín chỉ ở cả hai nơi.
- Sinh viên vừa có kết quả được công nhận vừa học đạt học phần đích nhưng hệ thống cộng cả hai.
- Chạy lại thao tác ghi nhận tạo thêm một dòng tích lũy giống hệt.

Cần kiểm tra trùng ở **cấp nguồn bằng chứng và phần khối lượng được sử dụng**, không chỉ ở mã học phần đích.

Việc cùng một kết quả xuất hiện trong lịch sử A và trong hồ sơ B không tự nó là trùng sai. Sai phát sinh khi kết quả bị cộng nhiều lần trong cùng phạm vi xét hoặc bị dùng vượt quyền phân bổ của quyết định.

### 6.3. Tách tín chỉ nguồn, tín chỉ được công nhận và tín chỉ được tính

Ba con số này có thể khác nhau:

- **Tín chỉ nguồn:** khối lượng trên kết quả gốc.
- **Tín chỉ được công nhận tại B:** khối lượng được quyết định đích chấp thuận sau đối chiếu.
- **Tín chỉ được tính vào yêu cầu:** phần thực sự được sử dụng trong chương trình B sau khi phân bổ và kiểm tra giới hạn.

Không đặt quy tắc chung rằng tín chỉ đích luôn bằng hoặc luôn nhỏ hơn tín chỉ nguồn, vì hệ thống tín chỉ giữa các cơ sở có thể khác nhau. Quan hệ chuyển đổi phải có căn cứ. Tuy nhiên, sau khi đã quyết định được khối lượng sử dụng tại B, tổng phân bổ không được vượt khối lượng đó hoặc vi phạm cách dùng mà quyết định cho phép.

Ví dụ: kết quả nguồn bốn tín chỉ được quyết định công nhận ba tín chỉ cho B. Nếu cả ba đã dùng cho học phần bắt buộc, không được tự đưa thêm một tín chỉ “dư” vào nhóm tự chọn. Phần chênh lệch chỉ được dùng khi có quyết định cho phép cụ thể.

### 6.4. Kiểm tra ánh xạ một-nhiều và nhiều-một

**Một kết quả nguồn đáp ứng nhiều yêu cầu đích:** cần quyết định rõ khối lượng nào được chia cho từng yêu cầu; các yêu cầu có cần cùng được xác nhận trong một nhóm hay không.

**Nhiều kết quả nguồn đáp ứng một học phần đích:** cần kiểm tra đủ tập kết quả bắt buộc, không chỉ một dòng đã đạt. Không công nhận toàn bộ học phần đích nếu một thành phần nguồn còn thiếu hoặc bị thu hồi.

Ví dụ, B yêu cầu “Cơ sở dữ liệu và thực hành” bốn tín chỉ. Hai kết quả nguồn “Cơ sở dữ liệu” ba tín chỉ và “Thực hành cơ sở dữ liệu” một tín chỉ được hội đồng chấp thuận như một nhóm. Hệ thống chỉ ghi hoàn thành học phần đích khi cả hai căn cứ hợp lệ và quyết định nhóm đã có hiệu lực. Không tự lấy điểm trung bình cộng của hai kết quả; cách xác định điểm đích phải được quy định riêng.

### 6.5. Điểm, điểm trung bình và điều kiện học tiếp

Nghiệm thu phải xác nhận riêng:

- Kết quả được hiển thị bằng điểm số, điểm chữ hay ký hiệu công nhận.
- Có được tính vào điểm trung bình tích lũy hay không.
- Nếu có, dùng điểm nào, thang nào và trọng số tín chỉ nào.
- Có được dùng để đáp ứng điều kiện tiên quyết, song hành hoặc điều kiện đăng ký nâng cao hay không.
- Có làm thay đổi việc kiểm tra học phần bắt buộc đã hoàn thành hay không.

Một kết quả không tính vào điểm trung bình vẫn có thể được tính tín chỉ tích lũy, nếu chính sách cho phép. Ngược lại, có điểm hiển thị không đồng nghĩa được tính vào điểm trung bình.

Không tự quy đổi điểm giữa hai thang chỉ bằng phép chia tỷ lệ. Phải dùng bảng hoặc quy tắc quy đổi có thẩm quyền, kèm phiên bản. Khi không đủ căn cứ quy đổi, giữ điểm nguồn và trạng thái chờ hoặc ký hiệu được chính sách cho phép.

### 6.6. Kiểm tra giới hạn theo đúng mẫu số và phạm vi

Nếu cơ sở quy định giới hạn công nhận, hồ sơ phải xác định:

- Những loại công nhận nào được cộng vào giới hạn.
- Mẫu số là tổng tín chỉ chương trình, một khối kiến thức hay một phạm vi khác.
- Cách làm tròn nếu giới hạn được diễn đạt theo tỷ lệ.
- Các trường hợp ngoại lệ và thẩm quyền quyết định.

Không mặc định mọi tín chỉ kế thừa từ A đều thuộc cùng nhóm với tín chỉ từ cơ sở ngoài. Phân loại dựa vào chính sách, không dựa vào nhãn do người nhập đặt.

Khi tổng dự kiến vượt giới hạn, không tự cắt bỏ dòng cuối hoặc tự ưu tiên học phần bắt buộc. Cần phương án phân bổ được phê duyệt hoặc quyết định ngoại lệ hợp lệ.

## 7. Quy trình nghiệm thu từ quyết định đến hồ sơ học vụ

Sơ đồ dưới đây mô tả luồng của tập dòng đang xét. Nhánh kiểm tra lại chỉ quay về sau khi đã có căn cứ bổ sung hoặc xử lý sai lệch có thẩm quyền, không phải tự lặp để bỏ qua lỗi.

```mermaid
flowchart TD
    A["Chốt quyết định chuyển và chương trình áp dụng cho khóa"] --> B["Chụp mốc kết quả nguồn và phiên bản chính sách"]
    B --> C["Đối chiếu ánh xạ và quyết định áp dụng đích"]
    C --> D{"Đủ căn cứ và không xung đột phân bổ?"}
    D -->|Không| E["Tách dòng chờ hoặc trình xử lý sai lệch"]
    E -->|Có căn cứ mới| B
    D -->|Có| F["Lập gói dòng được duyệt với mã ổn định"]
    F --> G["Ghi nghiệp vụ công nhận và kiểm soát ghi lặp"]
    G --> H["Đối soát từng dòng và tổng theo nhóm"]
    H --> I{"Khớp quyết định và căn cứ còn hiệu lực?"}
    I -->|Không| E
    I -->|Có| J["Xác nhận phạm vi nghiệm thu"]
    J --> K["Cập nhật tiến độ và điều kiện học tiếp được phép"]
```

### Bước 1. Chốt căn cứ chuyển chương trình

Xác nhận quyết định chuyển đã có hiệu lực hoặc xác định rõ điều kiện còn thiếu. Ghi đúng chương trình B, phiên bản, khóa tuyển sinh liên quan và cơ sở tiếp nhận.

Nếu quyết định chuyển chưa có hiệu lực, có thể lập bản dự kiến để tư vấn học tập nhưng phải tách khỏi kết quả chính thức. Bản dự kiến không được cấp quyền đăng ký dựa trên điều kiện đã hoàn thành.

### Bước 2. Chụp mốc dữ liệu nguồn

Lập tập kết quả và quyết định công nhận được xét tại một mốc xác định. Ghi nhận các điểm chưa chốt, hồ sơ khiếu nại đang mở, quyết định thu hồi hoặc điều chỉnh đã biết.

Nếu một kết quả thay đổi sau mốc này, phải có quy trình đánh giá ảnh hưởng, không mặc định bản chụp vẫn đúng mãi.

### Bước 3. Đối chiếu và trình quyết định áp dụng cho B

Phân loại từng dòng, lập ánh xạ vào yêu cầu B, kiểm tra trùng, điều kiện còn thiếu, điểm và giới hạn công nhận. Các dòng cần thẩm định lại phải được xử lý theo đúng thẩm quyền.

Kết quả của bước này là quyết định hoặc căn cứ hợp lệ để áp dụng cho B, không chỉ là một bảng tính của chuyên viên.

### Bước 4. Chuẩn bị gói ghi nhận

Gói ghi nhận gồm các dòng đã được duyệt, liên kết căn cứ, số tín chỉ, cách tính điểm, yêu cầu đích, thời điểm hiệu lực và phiên bản quy tắc. Mỗi dòng có mã nhận diện ổn định.

Dòng bị từ chối, đang chờ hoặc có điều kiện chưa đạt phải nằm ngoài phần được tính hoàn thành. Vẫn lưu chúng trong hồ sơ để giải thích kết quả xử lý.

### Bước 5. Ghi vào sổ kết quả học vụ

Ghi nhận bằng loại nghiệp vụ công nhận hoặc kế thừa phù hợp. Không tạo lớp học phần, lần đăng ký hay lần thi giả.

Nếu nhập lại cùng một gói do lỗi kết nối, hệ thống phải nhận ra gói đã được xử lý và không cộng thêm tín chỉ. Có thể dùng khóa nghiệp vụ gồm hồ sơ chuyển, quyết định đích và mã dòng, nhưng vẫn cần kiểm tra trùng nguồn giữa các hồ sơ khác nhau.

### Bước 6. Đối soát sau ghi

Người kiểm tra đối chiếu từng dòng quyết định với sổ kết quả và báo cáo tiến độ chương trình B:

- Đúng người học và đúng phiên bản chương trình.
- Không thiếu dòng, không thừa dòng và không ghi hai lần.
- Đúng học phần hoặc yêu cầu, số tín chỉ và hình thức tiếp nhận.
- Đúng điểm, ký hiệu, cách tính điểm trung bình.
- Đúng trạng thái đáp ứng điều kiện học tiếp.
- Đúng tổng tín chỉ ở từng khối và toàn chương trình.
- Truy nguyên được mọi dòng đến căn cứ có hiệu lực.

Không nghiệm thu chỉ bằng việc so tổng tín chỉ. Hai hồ sơ cùng tổng mười hai tín chỉ vẫn có thể sai hoàn toàn về các học phần bắt buộc đã hoàn thành.

### Bước 7. Xác nhận nghiệm thu và công bố kết quả

Biên bản hoặc xác nhận nghiệm thu nêu rõ phạm vi dòng đã đạt, dòng còn chờ, sai lệch đã xử lý và thời điểm dữ liệu có thể được dùng.

Nếu chính sách cho phép nghiệm thu từng phần, phải xác định tập dòng độc lập được chấp thuận. Không ghi “hoàn tất toàn bộ hồ sơ” khi còn dòng bắt buộc chưa xử lý.

Sau nghiệm thu, cập nhật các đầu ra học vụ liên quan: tiến độ chương trình, điều kiện đăng ký, cảnh báo còn thiếu và dữ liệu xét tốt nghiệp. Tư vấn học tập phải dựa vào trạng thái đã được xác nhận, không lấy bản đề xuất ban đầu.

## 8. Trạng thái hồ sơ và trạng thái từng dòng

Một hồ sơ chuyển chương trình có thể chứa nhiều loại kết quả. Vì vậy, không dùng một trạng thái duy nhất để che mọi tình trạng.

| Trạng thái dòng | Ý nghĩa | Được tính hoàn thành tại B? |
|---|---|---|
| Đề xuất | Mới được đưa vào danh sách xem xét | Không |
| Chờ bổ sung | Thiếu bằng chứng hoặc điều kiện | Không |
| Chờ phê duyệt | Đủ hồ sơ nhưng chưa có quyết định hợp lệ | Không |
| Đã duyệt, chưa ghi | Có căn cứ để ghi nhận | Chưa được coi là đã nghiệm thu |
| Đã ghi, chờ nghiệm thu | Đã có bút toán nhưng chưa kiểm tra xong | Không phát hành như kết quả đã nghiệm thu |
| Đã nghiệm thu | Khớp quyết định và được xác nhận sử dụng | Có, trong phạm vi được duyệt |
| Không áp dụng | Không được dùng cho B | Không |
| Bị thay thế hoặc thu hồi | Có quyết định làm thay đổi hiệu lực | Theo kết quả xử lý thay thế, không tiếp tục cộng bản cũ |

Đây là mô hình trạng thái minh họa. Một hệ thống có thể gộp ghi và nghiệm thu thành một giao dịch có kiểm soát, nhưng vẫn phải bảo đảm các kết quả chưa được xác nhận không bị sử dụng như kết quả chính thức.

Ở cấp hồ sơ, “nghiệm thu một phần” chỉ nên được dùng khi các dòng đã nghiệm thu không phụ thuộc vào dòng còn chờ. Nếu nhiều kết quả nguồn tạo thành một ánh xạ nhóm, không tách nhóm để nghiệm thu một phần học phần đích trái với quyết định.

## 9. Điều kiện chấp nhận và phân công trách nhiệm

### 9.1. Bộ điều kiện nghiệm thu tối thiểu

Một dòng chỉ đạt khi đồng thời thỏa mãn:

1. Danh tính và phạm vi chương trình chính xác.
2. Bằng chứng nguồn hợp lệ, không bị thu hồi hoặc thay thế trái với dữ liệu đang dùng.
3. Quyết định áp dụng cho B có hiệu lực và đúng thẩm quyền.
4. Ánh xạ đích thuộc đúng phiên bản chương trình.
5. Khối lượng, phân bổ, điểm và cách tính điểm trung bình đúng quyết định.
6. Không có trùng lặp hoặc vượt giới hạn chưa được xử lý.
7. Điều kiện kèm theo đã được đáp ứng nếu dòng yêu cầu phải hoàn tất điều kiện.
8. Dữ liệu sau ghi truy nguyên và đối soát được.
9. Các đầu ra học vụ sử dụng đúng trạng thái đã xác nhận.

Ngoài kiểm tra từng dòng, cần kiểm tra tổng theo khối kiến thức, nhóm chính sách và toàn bộ hồ sơ. Kiểm tra từng dòng đạt chưa bảo đảm tổng không vượt một giới hạn chung.

### 9.2. Vai trò nghiệp vụ

- **Đơn vị quản lý chương trình B:** đánh giá kết quả đáp ứng yêu cầu học thuật nào.
- **Người hoặc hội đồng có thẩm quyền:** phê duyệt áp dụng, ngoại lệ và điều kiện bổ sung.
- **Bộ phận học vụ:** ghi nhận đúng quyết định, quản lý hồ sơ chuyển và sổ kết quả.
- **Người kiểm tra nghiệm thu:** đối chiếu độc lập theo quy trình của cơ sở, xác nhận sai lệch đã được xử lý.
- **Cố vấn học tập:** giải thích phần còn thiếu và hỗ trợ kế hoạch học tiếp từ kết quả chính thức.
- **Sinh viên:** bổ sung chứng từ và phản hồi sai lệch theo kênh quy định, không tự sửa kết quả học vụ.

Người ghi nhận dữ liệu không được tự đổi ánh xạ học thuật khi thấy “khó nhập”. Nếu hệ thống không biểu diễn được quyết định hợp lệ, đó là sai lệch cần xử lý, không phải lý do thay nội dung quyết định.

## 10. Sản phẩm mẫu: chuyển từ chương trình A sang B

### 10.1. Dữ kiện và chính sách giả định

Cơ sở GD-01 tiếp nhận sinh viên SV-083 vào chương trình B phiên bản 2026. Quyết định chuyển có hiệu lực từ kỳ 2026-2. Chương trình A trước đó là phiên bản 2024.

Quyết định chuyển xếp SV-083 vào nhóm khóa áp dụng B-K2026 và xác nhận dùng B/2026. Không suy phiên bản chương trình chỉ từ năm nhập dữ liệu. Trong gói mẫu, đặt mã minh họa cho quyết định chuyển là QD-CH-083, quyết định áp dụng đích là QD-B-083; QD-B-083 duyệt đúng bốn dòng KQ-01, KQ-02, KQ-03, KQ-05 nêu dưới đây, có hiệu lực từ kỳ 2026-2 và không phê duyệt KQ-04.

Bộ quy tắc GD-01/CT-2026.1 được quyết định chuyển viện dẫn quy định cho tình huống này:

- Kết quả công nhận cũ chỉ được sử dụng cho B sau khi có xác nhận áp dụng đích.
- Nhóm kết quả từ cơ sở ngoài được dùng tối đa chín tín chỉ trong phạm vi hồ sơ đang xét.
- Công nhận được biểu diễn bằng ký hiệu CN, không tính vào điểm trung bình.
- Không được dùng cùng một phần kết quả nguồn cho hai yêu cầu.
- Những dòng đã nghiệm thu độc lập có thể sử dụng trước; dòng còn chờ không được coi là hoàn thành.

Cả năm kết quả dưới đây đều thuộc nhóm từ cơ sở ngoài. Các số tín chỉ công nhận tại B đã được thẩm định, không cần người học tự suy đoán tỷ lệ chuyển đổi.

| Nguồn | Tín chỉ nguồn | Công nhận cũ tại A | Quyết định hoặc tình trạng áp dụng tại B |
|---|---:|---|---|
| KQ-01 | 3 | Nhập môn lập trình A, 3 tín chỉ | Duyệt Lập trình nền tảng B, 3 tín chỉ |
| KQ-02 | 4 | Toán cho A, 4 tín chỉ | Duyệt Toán ứng dụng B, 3 tín chỉ; phần chênh không được phân bổ thêm |
| KQ-03 | 2 | Kỹ năng học tập A, 2 tín chỉ | Không tương đương học phần bắt buộc; duyệt 2 tín chỉ nhóm tự chọn E |
| KQ-04 | 3 | Cơ sở dữ liệu A, 3 tín chỉ | Chờ xác nhận chuẩn đầu ra thực hành; chưa được duyệt |
| KQ-05 | 1 | Chuyên đề A, 1 tín chỉ | Duyệt 1 tín chỉ nhóm tự chọn E |

Giả sử các căn cứ nguồn của KQ-01, KQ-02, KQ-03 và KQ-05 còn hợp lệ, không có dòng sử dụng trùng nào khác, và chương trình B còn đủ chỗ trong nhóm tự chọn E.

### 10.2. Gói nghiệm thu đúng

Gói độc lập có thể tiếp nhận gồm:

- Lập trình nền tảng B: 3 tín chỉ từ KQ-01.
- Toán ứng dụng B: 3 tín chỉ từ KQ-02.
- Nhóm tự chọn E: 2 tín chỉ từ KQ-03 và 1 tín chỉ từ KQ-05.

Tổng được tính sau nghiệm thu là:

> 3 + 3 + 2 + 1 = 9 tín chỉ.

KQ-04 chưa đóng góp tín chỉ cho B. Tổng tín chỉ nguồn của bốn dòng được dùng là mười, nhưng tổng được công nhận và phân bổ tại B là chín. Đây không phải thất thoát dữ liệu: một tín chỉ chênh của KQ-02 không được quyết định cho phép sử dụng.

Cả chín tín chỉ mang ký hiệu CN và không làm thay đổi tử số hoặc mẫu số của phép tính điểm trung bình theo bộ quy tắc giả định. Việc chúng đáp ứng điều kiện tiên quyết nào phải được xác định theo quy định riêng của chương trình B.

### 10.3. Những sai lệch cần chặn

| Sai lệch | Vì sao không đạt nghiệm thu |
|---|---|
| Ghi KQ-02 thành 4 tín chỉ tại B | Sai khối lượng đích đã được duyệt |
| Đưa KQ-03 vào học phần bắt buộc Kỹ năng B | Quyết định chỉ cho phép dùng trong nhóm E |
| Đánh dấu KQ-04 hoàn thành vì đã đạt ở A | B chưa xác nhận chuẩn đầu ra thực hành |
| Tạo một lần đăng ký tại B cho mỗi dòng CN | Làm sai lịch sử học và đánh giá |
| Nhập điểm số cũ rồi tính vào điểm trung bình | Trái cách biểu diễn và tính điểm của chính sách áp dụng |
| Ghi lại gói để “chắc đã lưu” rồi có thêm 9 tín chỉ | Không chống ghi trùng khi xử lý lại |

Nếu sau đó KQ-04 được duyệt ba tín chỉ, tổng dự kiến sẽ thành mười hai, vượt giới hạn chín của tình huống. Không được nghiệm thu thêm ngay. Cần xác định một phương án sử dụng được phép hoặc một ngoại lệ hợp lệ; không được tự loại một kết quả đã nghiệm thu mà không có quy trình điều chỉnh.

### 10.4. Biên bản và bảng kết quả đầu ra hoàn chỉnh

**Biên bản NT-083-B-01, phiên bản 1:** cơ sở GD-01; sinh viên SV-083; hồ sơ HS-083-B; chương trình A/2024 → B/2026; khóa áp dụng B-K2026; kỳ hiệu lực 2026-2; căn cứ QD-CH-083, QD-B-083 và GD-01/CT-2026.1. Bộ phận học vụ lập gói G-083-B-01; người kiểm tra độc lập xác nhận sau khi đối chiếu bản nguồn và bút toán sau ghi. Các mã trong biên bản là dữ liệu minh họa, không phải văn bản của một cơ sở có thật.

| Dòng gói | Nguồn | Yêu cầu tại B/2026 | Tín chỉ nguồn | Tín chỉ đích / phân bổ | Ký hiệu / điểm trung bình | Kết quả nghiệm thu |
|---|---|---|---:|---:|---|---|
| L01 | KQ-01 | Lập trình nền tảng B | 3 | 3 / 3 | CN / không tính | Đạt, liên kết dòng duyệt tương ứng của QD-B-083 |
| L02 | KQ-02 | Toán ứng dụng B | 4 | 3 / 3 | CN / không tính | Đạt; 1 tín chỉ chênh không sử dụng |
| L03 | KQ-03 | Nhóm tự chọn E | 2 | 2 / 2 | CN / không tính | Đạt; không đánh dấu học phần bắt buộc Kỹ năng B |
| L04 | KQ-05 | Nhóm tự chọn E | 1 | 1 / 1 | CN / không tính | Đạt trong dung lượng còn thiếu của E |

**Kết luận:** nghiệm thu phần độc lập gồm L01–L04 với 9 tín chỉ, trong đó 6 tín chỉ cho hai học phần bắt buộc và 3 tín chỉ cho E; giới hạn nhóm ngoài là 9/9. KQ-04 nằm trong danh sách theo dõi, chưa có bút toán hoàn thành, chưa được cấp thêm tín chỉ. Hồ sơ tổng thể là **nghiệm thu một phần**, không phải hoàn tất toàn bộ. Từng bút toán lưu khóa hồ sơ–quyết định–dòng và tham chiếu nguồn; biên bản giữ bản trước/sau ghi, người ghi, người xác nhận và thời điểm thực tế của thao tác.

**Bốn lựa chọn thiết kế cần giải thích được:**

1. Tách tín chỉ nguồn, tín chỉ đích và phân bổ để chứng minh vì sao 10 tín chỉ nguồn chỉ đóng góp 9 tín chỉ, không sửa bảng điểm nguồn cho khớp tổng.
2. Tách trạng thái dòng với trạng thái hồ sơ để bốn dòng độc lập được dùng theo chính sách nhưng KQ-04 không bị công bố nhầm là đã hoàn thành.
3. Lưu liên kết quyết định và nguồn cho mỗi dòng để kiểm tra trùng bằng chứng giữa các gói; mã gói chống nhập lặp nhưng không tự phát hiện hai quyết định dùng lại cùng nguồn.
4. Đối soát cả tiến độ theo khối lẫn sổ kết quả để không chấp nhận một tổng đúng nhưng học phần bắt buộc sai; mọi điều chỉnh sau nghiệm thu có phiên bản và lý do riêng.

**Điều kiện chấp nhận mẫu:**

| Mã | Given – When – Then |
|---|---|
| AC01 | Có đủ căn cứ hợp lệ của L01–L04 và đúng B/2026 — khi nghiệm thu gói — thì sổ kết quả có đúng bốn dòng nêu trên, tổng 9 và không đổi điểm trung bình. |
| AC02 | G-083-B-01 đã ghi thành công — khi gửi lại cùng gói — thì trả kết quả đã xử lý, không tăng số dòng hiệu lực hoặc tổng tín chỉ. |
| AC03 | KQ-04 chưa có quyết định đích — khi công bố tiến độ — thì KQ-04 vẫn chờ, không đáp ứng học phần Cơ sở dữ liệu B. |
| AC04 | KQ-04 được đề nghị thêm 3 tín chỉ sau đó — khi kiểm tra tổng — thì giữ đề nghị ở nhánh xử lý vượt giới hạn 12 > 9, không tự thu hồi L01–L04 để nhường chỗ. |
| AC05 | Căn cứ nguồn đổi phiên bản sau khi lập gói — khi xác nhận — thì dừng các dòng phụ thuộc để đối soát lại, không nghiệm thu trên bản chụp đã lỗi thời. |

### 10.5. Kiểm tra đầu ra học vụ, không cấp nhầm quyền đăng ký

Để kiểm thử riêng luồng học tiếp, giả định GD-01/CT-2026.1 quy định ký hiệu CN đã nghiệm thu của Lập trình nền tảng B đáp ứng tiên quyết của học phần Lập trình nâng cao B trong B/2026. Khi L01 đạt, hệ thống chỉ xác nhận **đạt tiên quyết**, chưa tạo một lần đăng ký học.

- Nếu lớp học phần nâng cao trong kỳ 2026-2 trùng lịch một lớp sinh viên đang học, kết quả CN không miễn kiểm tra trùng lịch.
- Nếu hai người cùng tranh suất cuối, việc giữ suất phải kiểm soát tại giao dịch đăng ký của lớp; nghiệm thu CN không đặt trước suất. Theo quy tắc đăng ký minh họa của GD-01, người không giữ được suất chỉ vào danh sách chờ khi đã chọn tham gia, không được hiển thị là đăng ký thành công.
- Nếu kết quả nguồn liên quan đang phúc khảo, ghi rõ trạng thái và xử lý theo chính sách GD-01 trước khi dùng bản thay đổi; không chọn tùy ý điểm cao hơn để duy trì tiên quyết.
- Nếu sinh viên học lại hoặc cải thiện sau đó, kết quả học thực tế và CN vẫn tách riêng; quy tắc lựa chọn kết quả quyết định phần được tính, không cộng hai lần tín chỉ.

Các kiểm tra này dùng đúng chương trình áp dụng cho khóa B-K2026. Không áp dụng điều kiện tiên quyết của phiên bản khác hoặc suy rằng “đủ tín chỉ” đồng nghĩa đủ mọi điều kiện mở lớp, học tiếp và tốt nghiệp.

## 11. Thay đổi sau nghiệm thu và xử lý sai lệch

### 11.1. Điểm nguồn hoặc quyết định công nhận cũ bị điều chỉnh

Ví dụ, cơ sở nguồn thu hồi kết quả KQ-01 sau nghiệm thu. Không xóa âm thầm dòng CN ở B. Cần:

1. Tiếp nhận và xác minh căn cứ thay đổi.
2. Tìm các dòng áp dụng cho B phụ thuộc vào kết quả đó.
3. Đánh giá ảnh hưởng đến tín chỉ, điều kiện đăng ký, tiến độ và xét tốt nghiệp.
4. Ban hành quyết định xử lý trong phạm vi thẩm quyền.
5. Ghi bút toán điều chỉnh hoặc thay thế, giữ liên kết với bản cũ.
6. Đối soát lại các đầu ra bị ảnh hưởng.

Nếu thay đổi làm ảnh hưởng kết quả đã cấp hoặc quyền học tiếp đã sử dụng, phải chuyển xử lý theo quy trình của cơ sở. Hệ thống không tự kết luận về hiệu lực văn bằng chỉ từ một phép tính lại tín chỉ.

### 11.2. Sinh viên học lại hoặc học cải thiện tại B

Có thể xuất hiện đồng thời một kết quả CN và một kết quả học thực tế cho cùng học phần. Cần dùng chính sách để xác định kết quả nào được tính tín chỉ, kết quả nào tính điểm trung bình và bản ghi nào chỉ giữ để tra cứu.

Không ghi đè nguồn CN bằng điểm mới. Hai kết quả có nguồn gốc khác nhau và phải được giữ riêng, kèm quan hệ lựa chọn hoặc thay thế có hiệu lực.

### 11.3. Dữ liệu thay đổi trong lúc đang nghiệm thu

Nếu sau khi lập gói, một quyết định nguồn bị thu hồi hoặc phiên bản chương trình đích thay đổi, phép đối soát phải phát hiện gói không còn dựa trên cùng bộ căn cứ.

Có thể kiểm soát bằng số phiên bản hồ sơ và mốc cập nhật của các căn cứ. Khi có thay đổi liên quan, đưa dòng về trạng thái cần kiểm tra thay vì tiếp tục xác nhận trên bản dữ liệu cũ. Chỉ kiểm tra “hồ sơ vẫn còn tồn tại” là chưa đủ.

### 11.4. Phân biệt lỗi ghi nhận và thay đổi quyết định

- **Lỗi ghi nhận:** quyết định duyệt ba tín chỉ nhưng hệ thống ghi bốn. Sửa dữ liệu cho khớp quyết định theo quy trình sửa sai.
- **Thay đổi học thuật:** sau thẩm định, chỉ hai tín chỉ được phép dùng thay cho ba. Cần quyết định điều chỉnh có thẩm quyền trước khi đổi kết quả chính thức.

Phân biệt này giúp không dùng chức năng sửa dữ liệu để thực hiện một quyết định học thuật chưa được phê duyệt.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Sao chép mọi dòng CN từ A sang B vì cùng cơ sở | Nhầm lịch sử công nhận với phạm vi áp dụng; B có thể khác chuẩn đầu ra và khóa chương trình | Sai: đổi mã A thành B. Đúng: giữ quyết định A, đối chiếu B theo khóa và bổ sung căn cứ áp dụng đích cho từng dòng. |
| Thấy tổng 9 tín chỉ khớp rồi ký nghiệm thu | Kiểm tra tổng che mất sai học phần bắt buộc hoặc sai nhóm tự chọn | Đối chiếu từng dòng theo nguồn, quyết định, đích, tín chỉ và điểm rồi mới cộng tổng từng khối; không bù sai dòng bằng dòng khác. |
| Đưa tín chỉ chênh của KQ-02 sang E | Nhầm tín chỉ nguồn với quyền phân bổ tại B; làm tăng tích lũy trái quyết định | Giữ 4 tín chỉ nguồn, ghi 3 tín chỉ đích và 1 tín chỉ không sử dụng; chỉ phân bổ thêm sau quyết định mới hợp lệ. |
| Gửi lại gói hoặc dùng mã gói mới làm tăng tín chỉ | Chỉ kiểm tra thao tác nhập mà bỏ qua nguồn bằng chứng | Dùng khóa dòng ổn định để chống ghi lặp, đồng thời kiểm tra phần nguồn đã sử dụng trong toàn phạm vi xét của B. |
| Nhập điểm CN là 0 rồi đưa vào điểm trung bình | Dùng trường điểm số để thay ký hiệu; làm giảm sai điểm trung bình | Theo GD-01/CT-2026.1, hiển thị CN và loại tín chỉ CN khỏi cả tử số, mẫu số; giữ điểm nguồn riêng để tra cứu. |
| Tạo lớp, lần đăng ký và lần thi giả để nhập CN | Ép nghiệp vụ công nhận vào mô hình học thi thông thường; sai thống kê giảng dạy và học lại | Ghi loại nghiệp vụ công nhận với liên kết bằng chứng; chỉ có đăng ký/lần thi đích khi sinh viên thật sự tham gia quy trình đó. |
| Phúc khảo hoặc thu hồi làm hệ thống sửa đè CN cũ | Không có chuỗi phiên bản; mất căn cứ giải thích tiến độ và quyền học tiếp trước đây | Lưu bản cũ, xác minh căn cứ, lập xử lý có thẩm quyền, ghi điều chỉnh có liên kết rồi đối soát lại đầu ra bị ảnh hưởng. |

## Bài thực hành

Bốn bài độc lập dưới đây dùng các cơ sở và bộ quy tắc giả định riêng. Không cộng dồn dữ kiện hoặc giới hạn giữa các bài.

### Bài 1. Nghiệm thu theo dòng, không chỉ theo tổng

Tại cơ sở GD-02, sinh viên SV-219 chuyển sang chương trình Q phiên bản 2027. Giả định bộ quy tắc GD-02/CN-2027.2 đã được xác nhận là bộ quy tắc áp dụng cho hồ sơ:

- Tất cả kết quả được duyệt dưới đây dùng ký hiệu CN và không tính vào điểm trung bình.
- Giới hạn cho nhóm kết quả đang xét là tám tín chỉ.
- Nhóm tự chọn T còn thiếu hai tín chỉ.
- Một phần kết quả nguồn chỉ được sử dụng một lần.
- Có thể nghiệm thu các dòng độc lập đã hoàn tất căn cứ; không cộng các dòng chỉ là đề xuất.

Hồ sơ có các dữ kiện:

| Dòng | Dữ kiện |
|---|---|
| D1 | Kết quả N-11 được duyệt cho học phần Q101, 3 tín chỉ |
| D2 | Kết quả N-12 được duyệt cho học phần Q102, 3 tín chỉ |
| D3 | Kết quả N-13 được duyệt cho nhóm T, 2 tín chỉ |
| D4 | Một đề xuất khác dùng lại toàn bộ N-11 cho nhóm T, 3 tín chỉ; chưa được duyệt |
| D5 | Kết quả N-14 đang chờ minh chứng thực hành; chưa có quyết định đích |

Sau lần nhập đầu, hệ thống hiển thị:

- Q101: CN, 3 tín chỉ, nguồn N-11.
- Q102: CN, 2 tín chỉ, nguồn N-12.
- Nhóm T: CN, 3 tín chỉ, nguồn N-11 theo đề xuất D4.
- Chưa có dòng từ N-13 hoặc N-14.
- Tổng tín chỉ đã ghi là tám.

Hãy xác định:

1. Có được nghiệm thu chỉ vì tổng bằng giới hạn tám tín chỉ không?
2. Những dòng nào sai, thiếu hoặc chưa đủ điều kiện?
3. Bộ kết quả đúng sau xử lý có bao nhiêu tín chỉ, đáp ứng yêu cầu nào?
4. Nếu nhập lại toàn bộ gói đúng, hệ thống cần kiểm soát gì?
5. Hồ sơ cần giữ những căn cứ nào để người kiểm tra khác có thể làm lại phép đối soát?

### Bài 2. Ánh xạ nhóm còn một kết quả đang phúc khảo

Cơ sở GD-03 chuyển SV-312 từ khóa P-K2025 sang chương trình R/2027 theo quyết định xác định khóa áp dụng R-K2027. Chính sách GD-03/CT-2027.1 cho phép dùng hai kết quả nguồn S-LT (3 tín chỉ lý thuyết) và S-TH (1 tín chỉ thực hành) **cùng nhau** để công nhận R201 (4 tín chỉ), ký hiệu CN, không tính điểm trung bình. Không được công nhận riêng từng phần R201. Quyết định đích có điều kiện: phải có cả hai kết quả chốt hợp lệ. S-LT đã chốt đạt; S-TH còn đang phúc khảo, chưa có kết quả chốt hợp lệ. Các căn cứ khác đủ và không có trùng nguồn.

Yêu cầu đầu ra: lập một dòng đối soát R201 với trạng thái, tín chỉ được tính, điều kiện còn thiếu; nêu hành động khi S-TH được chốt đạt và khi S-TH được chốt không đạt. Xác định có cần tạo lần thi giả tại R hay không.

### Bài 3. Hai gói dùng chung nguồn và một lần gửi lại

Tại GD-04, SV-410 thuộc chương trình U/2026 của khóa U-K2026; bộ quy tắc GD-04/CN-2026.2 cấm dùng một phần nguồn hai lần trong phạm vi U. Hai gói đã có quyết định đích nhưng chưa ghi: G-A dùng toàn bộ nguồn X-31 (3 tín chỉ) cho U101; G-B cũng dùng toàn bộ X-31 cho nhóm tự chọn F (3 tín chỉ). Cả hai yêu cầu đến cùng lúc; không có căn cứ ưu tiên giữa hai quyết định. Sau đó G-A còn được gửi lại do phía gửi không nhận được phản hồi. Giới hạn tổng đủ chỗ nhưng không hợp thức hóa việc dùng trùng. Các nguồn khác không liên quan.

Yêu cầu đầu ra: lập quy tắc chấp nhận cho tình huống đồng thời và gửi lại; chỉ rõ việc nào phải trình người có thẩm quyền, dấu vết cần lưu và số tín chỉ tối đa có thể đóng góp từ X-31 khi có phương án phân bổ hợp lệ. Không tự chọn quyết định theo thứ tự đến để giải quyết mâu thuẫn học thuật.

### Bài 4. Thu hồi nguồn, học lại và đối soát tác động

Tại GD-05, SV-505 áp dụng V/2026 của khóa V-K2026 và chính sách GD-05/CT-2026.3. Ban đầu có hai dòng đã nghiệm thu: nguồn Z-51 → V101 (3 tín chỉ CN) và Z-52 → nhóm E (2 tín chỉ CN); CN không tính điểm trung bình. Sau đó cơ sở nguồn xác nhận thu hồi Z-51. Người có thẩm quyền tại GD-05 ban hành quyết định ngừng sử dụng dòng CN của V101, giữ lịch sử và đối soát ảnh hưởng. SV-505 đã học lại thực tế V101 tại một lớp của kỳ 2026-2, có lần đăng ký và kết quả chốt 8/10 còn hiệu lực. Chính sách cho phép dùng kết quả học thực tế này thay phần đáp ứng V101, tính 3 tín chỉ và tính điểm trung bình, không cộng lặp CN. V101 là tiên quyết của V201; nhóm E không thay đổi; không có học phần khác tính vào điểm trung bình trong phạm vi bài.

Yêu cầu đầu ra: lập bảng trước/sau gồm nguồn sử dụng, trạng thái lịch sử, tổng tín chỉ hoàn thành và điểm trung bình; liệt kê ba đầu ra cần đối soát lại. Giải thích có tự hủy lần đăng ký V201 hoặc tự kết luận mất hiệu lực văn bằng từ sự kiện thu hồi hay không.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự giải</summary>

#### Bài 1. Năm ý đối soát

**Câu 1:** Không. Tổng đúng không chứng minh từng dòng đúng. Hệ thống đã ghi sai khối lượng Q102, dùng trùng N-11 và sử dụng một đề xuất chưa được duyệt.

**Câu 2:**

- D1 đã ghi đúng nếu các căn cứ khác đều hợp lệ.
- D2 phải được sửa từ hai lên ba tín chỉ theo quyết định đã duyệt.
- D3 còn thiếu, cần ghi đúng hai tín chỉ vào T.
- D4 không được ghi chính thức; dòng từ N-11 trong T phải được xử lý sửa sai, không xóa mất dấu vết.
- D5 chưa đủ điều kiện, tiếp tục chờ; không đưa vào tổng hoàn thành.

**Câu 3:** Kết quả đúng là Q101 ba tín chỉ, Q102 ba tín chỉ và T hai tín chỉ, tổng tám. Nhóm T được đáp ứng đủ hai tín chỉ từ N-13. Không có điểm CN nào được tính vào điểm trung bình theo giả định đã cho.

**Câu 4:** Nhận diện gói và dòng đã xử lý để không ghi lại; đồng thời kiểm tra sử dụng nguồn N-11 ở mọi dòng liên quan trong phạm vi xét. Chống lặp theo mã gói không thay thế được kiểm tra trùng nguồn.

**Câu 5:** Cần giữ quyết định chuyển, phiên bản chương trình Q, bộ quy tắc áp dụng, kết quả nguồn, quyết định đích của D1–D3, trạng thái đề xuất D4, phần thiếu của D5, bản ghi trước và sau sửa, lý do điều chỉnh, người thực hiện và người nghiệm thu.

#### Bài 2. Chờ đủ nhóm, không cấp một phần học phần

| Đích | Căn cứ hiện có | Trạng thái | Tín chỉ được tính | Điều kiện còn thiếu |
|---|---|---|---:|---|
| R201 / R/2027 | S-LT đạt; S-TH chưa chốt hợp lệ; quyết định đích có điều kiện | Chờ hoàn tất điều kiện nhóm | 0 | Kết quả chốt hợp lệ của S-TH và xác nhận điều kiện quyết định đã đủ |

Nếu S-TH chốt đạt, cập nhật phiên bản nguồn, xác nhận đủ hai thành phần, kiểm tra lại hiệu lực/trùng/giới hạn, ghi và nghiệm thu R201 4 tín chỉ CN. Nếu S-TH chốt không đạt, giữ R201 chưa hoàn thành, 0 tín chỉ; việc bổ sung hoặc thẩm định phương án khác phải theo GD-03. Không tạo lần thi tại R vì lần phúc khảo và đánh giá thực tế thuộc nguồn, không chứng minh đã tham gia lớp đích. Không ghi 3/4 tín chỉ R201 vì chính sách cấm nghiệm thu tách nhóm.

#### Bài 3. Chặn xung đột nguồn, tách với chống gửi lặp

- Khi phát hiện G-A và G-B dùng chung toàn bộ X-31, tách phần xung đột để xử lý, không công bố cả hai là hoàn thành. Không lấy tổng còn chỗ hoặc người gửi đến trước làm căn cứ chọn ánh xạ.
- Trình thẩm quyền làm rõ quyết định nào được áp dụng hoặc ban hành phương án phân bổ/thay thế hợp lệ; mọi phương án phải giữ tổng phần sử dụng từ X-31 không vượt 3 tín chỉ và không dùng cùng phần hai lần.
- Trước khi xác nhận, kiểm tra và ghi nhận việc sử dụng phần nguồn trong một bước được kiểm soát chung theo sinh viên–U/2026–X-31; hai người xử lý không thể cùng xác nhận trên hai bản “chưa sử dụng” riêng rẽ. Nếu một dòng đã ghi trước khi phát hiện mâu thuẫn, giữ dấu vết và đưa vào quy trình sửa sai, không âm thầm xóa.
- Gửi lại G-A cùng khóa gói/dòng phải trả cùng kết quả đã ghi hoặc trạng thái đang chờ xử lý, không thêm bút toán. Một mã gói mới vẫn phải qua kiểm tra phần nguồn đã sử dụng.
- Giữ cả hai yêu cầu, hai quyết định, thời điểm tiếp nhận, liên kết X-31, trạng thái xử lý xung đột, phương án được duyệt và bút toán trước/sau. Tối đa đóng góp 3 tín chỉ từ nguồn này khi phương án hợp lệ đã được nghiệm thu, không phải 6.

#### Bài 4. Thay phần được tính, giữ nguyên nguồn gốc lịch sử

| Mốc | V101 | Nhóm E | Tổng tín chỉ hoàn thành | Điểm trung bình trong phạm vi bài |
|---|---|---|---:|---|
| Trước thay đổi | CN 3 tín chỉ từ Z-51 đang được sử dụng | CN 2 tín chỉ từ Z-52 | 5 | Không có mẫu số tính điểm từ hai dòng CN; không ghi thành điểm 0 |
| Sau quyết định và đối soát | CN từ Z-51 ngừng sử dụng, giữ lịch sử; kết quả học thực tế 8/10 được chọn, 3 tín chỉ | Vẫn dùng Z-52, 2 tín chỉ CN | 5 | (8 × 3) / 3 = 8/10 |

Không cộng 3 tín chỉ CN cũ với 3 tín chỉ học thực tế vì cùng đáp ứng V101; không sửa Z-51 thành điểm 8. Ba đầu ra phải kiểm tra lại là: (1) tiến độ và tín chỉ theo khối, (2) tiên quyết/quyền đăng ký V201 dựa trên kết quả thực tế đang được sử dụng, (3) điểm trung bình và dữ liệu xét tốt nghiệp. Giữ liên kết quyết định thu hồi, quyết định xử lý đích, lần đăng ký/lần thi thật và bút toán điều chỉnh. Không tự hủy đăng ký V201 hoặc kết luận hiệu lực văn bằng: tác động phải được đánh giá theo phạm vi quyết định và quy trình GD-05, trong khi V101 hiện có một kết quả thay thế hợp lệ.

</details>

## 13. Dấu hiệu một hồ sơ chưa thể nghiệm thu

Các biểu hiện sau đòi hỏi dừng phần liên quan để xác minh:

- Không xác định được phiên bản chương trình đích hoặc cơ sở chịu trách nhiệm.
- Quyết định công nhận chỉ ghi tên học phần, không đủ để phân biệt các phiên bản có nội dung khác nhau.
- Tín chỉ được cộng nhưng không truy được về quyết định và bằng chứng nguồn.
- Một dòng có trạng thái “đã duyệt” nhưng người duyệt không thuộc thẩm quyền áp dụng.
- Điểm số hiển thị không có quy tắc quy đổi hoặc cách tính điểm trung bình.
- Kết quả nguồn bị sửa sau khi lập gói mà chưa đánh giá lại ảnh hưởng.
- Phần còn chờ bị gộp vào tổng tín chỉ hoàn thành.
- Tổng đúng nhưng phân bổ sai học phần bắt buộc và nhóm tự chọn.
- Hệ thống tạo lịch sử học, lớp học phần hoặc lần thi không có thật.

Nghiệm thu đạt khi có thể chứng minh **đúng căn cứ, đúng phạm vi, đúng cách sử dụng và đúng dữ liệu sau ghi**. Kết quả cuối cùng không chỉ là một con số tín chỉ, mà là một hồ sơ học vụ có thể giải thích và sử dụng nhất quán cho hành trình học tập của sinh viên trong chương trình mới.

## Câu hỏi tự kiểm tra

1. Vì sao quyết định công nhận hợp lệ cho A vẫn chưa đủ để dùng kết quả trong B?
2. Tín chỉ nguồn, tín chỉ được công nhận và tín chỉ được tính khác nhau ở điểm nào?
3. Chống ghi lặp theo mã gói có ngăn được mọi trường hợp tính trùng nguồn không? Vì sao?
4. Vì sao CN không tính điểm trung bình vẫn có thể đáp ứng tiên quyết, nhưng không bảo đảm đăng ký được lớp học phần?
5. Khi nào được nghiệm thu một phần hồ sơ, và vì sao không được tách tùy tiện ánh xạ nhiều nguồn vào một học phần?
6. Nếu nguồn đổi sau khi chụp mốc dữ liệu nhưng trước lúc ký nghiệm thu, kiểm tra “quyết định còn tồn tại” có đủ không?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra 1–6</summary>

1. Phạm vi chương trình, khóa áp dụng, chuẩn đầu ra và chính sách của B có thể khác A. Phải có căn cứ cho phép dùng trong đúng B/phiên bản; giữ quyết định A không đồng nghĩa được đổi phạm vi của nó.
2. Tín chỉ nguồn là khối lượng trên bằng chứng gốc; tín chỉ công nhận là khối lượng đích được duyệt; tín chỉ được tính là phần được phân bổ sau kiểm tra điều kiện và giới hạn. Chúng khác nhau có căn cứ, không phải lấy số nguồn cộng thẳng vào tiến độ B.
3. Không. Hai gói hoặc hai quyết định khác nhau có thể cùng dùng một kết quả gốc. Phải kiểm tra phần nguồn trong phạm vi chương trình xét cùng với khóa gói/dòng để chặn cả lặp thao tác lẫn trùng nghiệp vụ.
4. Điểm trung bình và tiên quyết là hai cách sử dụng kết quả riêng, do chính sách chương trình quy định. Sau khi đạt tiên quyết vẫn phải kiểm tra kỳ mở lớp, trùng lịch và chỗ còn lại; danh sách chờ không phải lần đăng ký thành công.
5. Khi chính sách cho phép và các dòng được xác nhận độc lập với phần còn chờ. Ánh xạ nhóm cần đủ mọi thành phần bắt buộc; tách nhóm khi chưa đủ căn cứ có thể ghi sai hoàn thành toàn học phần.
6. Không. Phải kiểm tra phiên bản, hiệu lực và nội dung nguồn cùng quyết định/phạm vi đang dùng; một bản ghi vẫn tồn tại nhưng bị thu hồi hoặc thay thế không còn là căn cứ cũ. Tạm dừng dòng phụ thuộc và đối soát lại trước khi xác nhận.

</details>

## Checklist nghiệm thu

- [ ] Đối chiếu đúng sinh viên, cơ sở tiếp nhận, quyết định chuyển, khóa áp dụng và phiên bản chương trình đích.
- [ ] Ghi rõ bộ chính sách có hiệu lực cho hồ sơ, mốc áp dụng và thẩm quyền, không mặc định dùng bản mới nhất.
- [ ] Truy được mỗi dòng đến nguồn chốt hợp lệ, công nhận cũ và căn cứ áp dụng đích; phát hiện nguồn đang phúc khảo/thu hồi/thay thế.
- [ ] So khớp từng yêu cầu đích với quyết định, tách tín chỉ nguồn, tín chỉ công nhận và tín chỉ phân bổ.
- [ ] Kiểm tra phần nguồn sử dụng trên toàn phạm vi xét, kể cả nhiều gói đồng thời và dòng học lại/học cải thiện.
- [ ] Kiểm thử gửi lại gói không sinh thêm dòng hiệu lực hay cộng thêm tín chỉ.
- [ ] Xác nhận đủ thành phần của ánh xạ nhóm; dòng có điều kiện chưa đạt không được công bố hoàn thành.
- [ ] Tính lại tổng theo khối, nhóm giới hạn và chương trình với đúng mẫu số, không chỉ so tổng cuối.
- [ ] Kiểm chứng ký hiệu/điểm và quy tắc điểm trung bình, không tạo điểm 0 hoặc lần đăng ký/lần thi giả cho CN.
- [ ] Kiểm tra quyền tiên quyết theo chương trình đúng khóa, tách với trùng lịch, giữ suất và danh sách chờ của đăng ký lớp.
- [ ] Lưu dấu vết trước/sau ghi, người thực hiện/xác nhận, phiên bản và quyết định điều chỉnh; dừng dòng bị thay đổi căn cứ trước khi ký.
- [ ] Xác nhận tiến độ, quyền học tiếp và dữ liệu xét tốt nghiệp cùng dùng phạm vi đã nghiệm thu; biên bản nêu rõ phần còn chờ.

## Tài liệu tham khảo

Các nguồn dưới đây giúp tra cứu nguyên tắc và khung quy định; không thay thế quy chế của cơ sở và phiên bản chính sách được viện dẫn trong hồ sơ. Ví dụ GD-01 đến GD-05 trong bài không phải quy định quốc gia.

1. **Bộ Giáo dục và Đào tạo – Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học.** Tra cứu phần công nhận kết quả học tập, chuyển đổi tín chỉ và chuyển chương trình; khi áp dụng phải kiểm tra văn bản sửa đổi/thay thế và quy chế cơ sở có hiệu lực. Cổng chính thức: [Bộ Giáo dục và Đào tạo](https://moet.gov.vn/).
2. **European Commission – ECTS Users’ Guide (2015).** Tra cứu cách mô tả kết quả học tập, tích lũy/chuyển tín chỉ, công nhận và hồ sơ kết quả; dùng để đối chiếu cách biểu diễn, không suy rằng một tín chỉ nguồn luôn đổi một-một sang tín chỉ đích. Cổng chính thức: [European Education Area](https://education.ec.europa.eu/).
3. **UNESCO – Global Convention on the Recognition of Qualifications concerning Higher Education (2019).** Tra cứu khung công nhận trình độ và quá trình học, nguyên tắc đánh giá minh bạch và cơ quan có thẩm quyền; không tự suy một quyết định cho A có hiệu lực với mọi chương trình B. Cổng chính thức: [UNESCO](https://www.unesco.org/).
