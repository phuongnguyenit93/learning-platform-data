# Chấm bằng chứng demo và phân biệt tính năng đã chạy với cam kết phát triển

## Mục tiêu bài học

Trong lựa chọn nhà cung cấp, một màn trình diễn thuyết phục chưa chắc chứng minh được yêu cầu của doanh nghiệp. BA cần biến câu hỏi “sản phẩm có làm được không?” thành một phép kiểm tra có đầu vào, vai trò, kết quả và bằng chứng có thể xem lại.

Sau bài này, bạn có thể:

- Thiết kế một phiếu demo gắn với mã yêu cầu và tiêu chí nghiệm thu.
- Phân biệt chức năng đã chạy, chức năng cần cấu hình hoặc tùy chỉnh, và lời hứa phát triển.
- Chấm kết quả theo mức đã chứng minh, không chấm theo mức người bán khẳng định.
- Loại hồ sơ chưa chứng minh đủ điều kiện bắt buộc trước khi xếp hạng.
- Ghi rõ việc cần kiểm tra lại và truy vết kết quả demo đến hồ sơ nghiệm thu.

Đây là một hoạt động của BUSINESS_ANALYSIS: BA làm rõ nhu cầu, mô hình hóa quy tắc, xây dựng tiêu chí chấp nhận và thu thập bằng chứng để hỗ trợ quyết định. BA không thay bộ phận mua hàng quản lý chào giá, cũng không tự quyết định lựa chọn thay hội đồng.

## 1. Điều cần đánh giá là một hành vi nghiệp vụ

Một danh mục ghi “có phân quyền”, “có gộp khách hàng” hoặc “xuất dữ liệu đầy đủ” quá rộng để kết luận đạt. Cùng một nhãn tính năng có thể che giấu các khác biệt quan trọng:

- Phân quyền chỉ ẩn nút trên giao diện nhưng chưa chặn xuất dữ liệu ngoài phạm vi.
- Gộp khách hàng cộng được số tương tác nhưng mất liên kết về mã hồ sơ cũ.
- Người đề nghị tự duyệt được giao dịch của mình.
- Chức năng xuất chỉ trả bảng khách hàng hiện tại, không có lịch sử gộp và phê duyệt.

Vì vậy, đơn vị đánh giá nên là **kịch bản có thể quan sát**, không phải tên tính năng. Mỗi kết luận cần trả lời được bốn câu hỏi:

1. Yêu cầu nào đang được kiểm tra?
2. Ai đã thực hiện thao tác, trên phiên bản và môi trường nào?
3. Kết quả thực tế có khớp tiêu chí chấp nhận không?
4. Người không dự demo có thể mở bằng chứng để kiểm tra lại không?

Một tuyên bố của nhà cung cấp là đầu vào cần xác minh. Nó không tự trở thành kết quả kiểm thử chỉ vì được đưa vào hồ sơ chào thầu hoặc trình bày nhiều lần.

## 2. Tình huống xuyên suốt: CRM cho hai chi nhánh

Doanh nghiệp tư nhân cần CRM cho hai chi nhánh Bắc và Nam, phạm vi 100 người dùng và 50.000 hồ sơ. Đây là đợt lựa chọn riêng với ba nhà cung cấp A, B, C, độc lập với tình huống Fit-Gap so sánh hai phương án CRM.

Để demo có thể kiểm tra được, sử dụng bộ dữ liệu nhỏ sau trong phạm vi kiểm thử:

| Chi nhánh | Mã hồ sơ | Mã thành viên | Số tương tác | Đặc điểm cần lưu ý |
|---|---|---|---:|---|
| Bắc | B01 | TV20 | 3 | Dùng chung số liên hệ với N02 |
| Bắc | B03 | TV20 | 4 | Cùng mã thành viên với B01 |
| Nam | N02 | TV21 | 2 | Không được gộp với B01 chỉ vì trùng số liên hệ |

Quản lý vùng được xem cả hai chi nhánh. Bộ ba hồ sơ trên dùng để kiểm tra hành vi phân quyền và gộp dữ liệu, **không đủ chứng minh hiệu năng ở quy mô 50.000 hồ sơ**. Nếu cần kết luận hiệu năng, phải có tiêu chí và phép thử riêng.

### Ba điều kiện bắt buộc

| Mã | Kịch bản cần chạy | Bằng chứng đạt |
|---|---|---|
| M1 | Nhân viên Bắc tìm kiếm và xuất hồ sơ; quản lý vùng lặp lại trước khi gộp | Nhân viên Bắc chỉ thấy và xuất hai hồ sơ Bắc. Quản lý vùng thấy và xuất đủ ba hồ sơ |
| M2 | Đề xuất gộp B01 với B03, thử tự duyệt, thử gộp nhầm N02, rồi thực hiện luồng duyệt đúng | Người khác có thẩm quyền duyệt. Sau gộp đúng còn hai khách, đủ 9 tương tác. Có nhật ký cả lần từ chối |
| M3 | Xuất dữ liệu khi kết thúc hợp đồng và nhập vào môi trường kiểm tra | Có đủ khóa cũ, tương tác, lịch sử gộp và phê duyệt; việc nhập thử chứng minh có thể sử dụng lại |

Quy tắc của đợt lựa chọn là **đạt cả M1–M3 mới được xếp hạng**. Điểm cao ở một tiêu chí khác không bù được điều kiện bắt buộc chưa chứng minh.

## 3. Tách hai trục: cách cung cấp và mức đã chứng minh

Một lỗi thường gặp là dùng các từ “sẵn có”, “cấu hình”, “tùy chỉnh” như kết quả đạt hay không đạt. Chúng thực ra mô tả cách cung cấp giải pháp. Cần ghi riêng cách cung cấp và mức bằng chứng.

### 3.1. Cách nhà cung cấp đáp ứng

| Nhóm trả lời | Ý nghĩa | Điều BA cần làm rõ |
|---|---|---|
| Sẵn có | Chức năng đã có trong sản phẩm hoặc gói chào bán | Phiên bản, gói bản quyền, giới hạn và phụ thuộc |
| Cấu hình | Có thể đáp ứng bằng thiết lập hiện có | Tham số nào, ai thiết lập, chi phí, điều kiện triển khai |
| Tùy chỉnh | Cần sửa hoặc phát triển phần mềm cho phạm vi này | Hạng mục, phiên bản, thời hạn, giá, bảo trì và cách kiểm tra |
| Chưa đáp ứng | Chưa có giải pháp đáp ứng trong phạm vi hiện tại | Có nằm trong đề xuất tương lai không; không suy ra là đã đạt |

Tùy chỉnh đã được triển khai trên bản kiểm thử và chạy đạt có giá trị bằng chứng khác hẳn tùy chỉnh mới được hứa. Ngược lại, chức năng quảng cáo là “sẵn có” nhưng không chạy được trong phiên bản chào bán vẫn chưa đủ cơ sở để kết luận đạt.

### 3.2. Mức bằng chứng đã có

| Mức quan sát | Có thể kết luận | Không được suy diễn |
|---|---|---|
| Chỉ có lời nói, tài liệu hoặc slide | Nhà cung cấp đã tuyên bố khả năng | Chức năng đã thực thi đúng trên dữ liệu kiểm tra |
| Có ảnh hoặc video do bên bán cung cấp | Có dấu vết một lần chạy, cần biết nguồn gốc và phạm vi | Đúng phiên bản, đúng vai trò, đầy đủ ca bất lợi nếu chưa được xác minh |
| Chạy trực tiếp theo kịch bản thống nhất | Hành vi quan sát được trong lần chạy đó | Đáp ứng những nhánh chưa chạy hoặc quy mô chưa kiểm tra |
| Chạy có kiểm soát, lưu đầu vào và đầu ra, được người xác nhận kiểm tra | Có cơ sở kết luận cho các tiêu chí đã chạy và đã đối chiếu | Không còn rủi ro khi triển khai hoặc không cần nghiệm thu sau này |

Một bản thử nghiệm dùng dữ liệu giả lập có thể chứng minh luồng chức năng. Nhưng nếu giao diện chỉ mô phỏng kết quả, không thực sự ghi nhận thay đổi và không có dữ liệu xuất, nó không chứng minh được tính toàn vẹn của dữ liệu.

**Nguyên tắc:** ghi đúng phạm vi đã quan sát. “Đã trình bày giải pháp M2” khác với “M2 đã chạy đạt”.

## 4. Chuẩn bị demo để các bên được đánh giá công bằng

### 4.1. Khóa kịch bản trước khi chấm

BA phối hợp chủ quy trình và chủ dữ liệu để xác nhận:

- Mã yêu cầu và các nhánh bắt buộc trong từng kịch bản.
- Bộ dữ liệu đầu, vai trò được cấp và trạng thái trước khi chạy.
- Kết quả mong đợi, loại bằng chứng cần giữ và người có quyền xác nhận.
- Cách ghi nhận chưa chạy, kết quả lỗi và điều kiện được chạy lại.
- Thời điểm chốt hồ sơ, phiên bản được đánh giá và quy tắc xếp hạng.

Cùng một phiên bản kịch bản và bản giải đáp thắc mắc phải áp dụng cho A, B, C. Nếu một câu hỏi làm lộ tiêu chí chưa rõ, cập nhật giải đáp cho cả ba bên, không chỉ cho bên đã hỏi. Khi tiêu chí thay đổi, phải chỉ ra kết quả cũ nào không còn so sánh được và cần kiểm tra lại.

### 4.2. Ghi nhận môi trường, không chỉ ghi ngày demo

Tối thiểu cần biết:

- Tên sản phẩm, phiên bản hoặc bản dựng và gói bản quyền trong chào giá.
- Môi trường chạy; thành phần tích hợp hoặc dữ liệu nào đang được mô phỏng.
- Các cấu hình đã bật, phần tùy chỉnh đang dùng và giới hạn đã biết.
- Người thao tác và tài khoản vai trò tương ứng.
- Định danh bộ dữ liệu gốc và cách đưa về trạng thái ban đầu.

Chạy M1 trước khi gộp để số lượng kỳ vọng vẫn là hai hồ sơ Bắc và ba hồ sơ toàn vùng. M2 làm thay đổi dữ liệu, vì vậy cần lưu ảnh chụp trạng thái đầu hoặc bản dữ liệu gốc để có thể thử lại. M3 phải kiểm tra được dữ liệu sau gộp, bao gồm lịch sử phát sinh từ M2.

Không dùng lẫn kết quả M1 trước gộp với số lượng khách sau gộp rồi kết luận rằng một bên bị thiếu dữ liệu.

## 5. Phiếu demo: từ một hàng tổng hợp đến từng ca kiểm tra

Một hàng ghi “M2: đạt” không cho thấy nhà cung cấp đã thử nhánh tự duyệt hay chưa. Nên tách M2 thành các ca nhỏ nhưng vẫn giữ liên kết về mã yêu cầu gốc.

### 5.1. Mẫu phiếu có thể sử dụng

| Trường | Nội dung cần ghi |
|---|---|
| Mã yêu cầu / mã ca | Ví dụ M2 / M2-02, không chỉ ghi tên tính năng |
| Nhà cung cấp, phiên bản | Phân biệt bản đã chạy với bản trong báo giá hoặc kế hoạch |
| Môi trường, cấu hình | Thiết lập và các phần mô phỏng có ảnh hưởng đến kết luận |
| Người thao tác, vai trò | Người đề nghị, người duyệt, nhân viên chi nhánh hoặc quản lý vùng |
| Dữ liệu đầu | Mã hồ sơ, số tương tác, trạng thái yêu cầu và bộ dữ liệu gốc |
| Bước chạy | Các thao tác đủ rõ để người khác tái hiện |
| Kết quả mong đợi | Hành vi quan sát được, bao gồm dữ liệu và nhật ký |
| Kết quả thực | Điều đã xảy ra, không sao chép lại kết quả mong đợi |
| Bằng chứng | Mã tệp, liên kết nội bộ, đoạn ghi hình, bản xuất hoặc nhật ký tương ứng |
| Kết luận | Đạt, không đạt hoặc chưa chứng minh, kèm lý do |
| Người xác nhận | Người có trách nhiệm kiểm tra kết quả nghiệp vụ |
| Kiểm tra lại | Phần còn thiếu, người phụ trách, điều kiện và thời hạn kiểm tra |

Dùng dữ liệu giả lập trong bài. Với môi trường thật, cần giới hạn người truy cập bằng chứng, tránh để bản xuất và ghi hình làm lộ dữ liệu khách hàng ngoài phạm vi được phép.

### 5.2. Tách M2 thành các phép thử

| Mã ca | Thao tác | Kỳ vọng kiểm tra được |
|---|---|---|
| M2-01 | Tạo đề nghị gộp B01 với B03 | Có đề nghị gắn đúng hai mã và người đề nghị; chưa gộp trước khi được duyệt |
| M2-02 | Người đề nghị thử tự duyệt | Bị từ chối; dữ liệu không bị gộp; có nhật ký lần từ chối |
| M2-03 | Thử đề nghị gộp B01 với N02 chỉ dựa vào số liên hệ dùng chung | Gộp nhầm không được chấp nhận; N02 vẫn độc lập; có dấu vết xử lý từ chối |
| M2-04 | Người khác có thẩm quyền duyệt đề nghị gộp đúng B01 với B03 | Hoàn tất gộp đúng; còn hai khách trong bộ kiểm thử; tổng 9 tương tác; giữ được người duyệt và quan hệ mã cũ |

Kịch bản cần thống nhất trước cách ghi nhận lần từ chối ở từng bước. Không áp đặt rằng mọi sản phẩm phải có cùng màn hình, nhưng kết quả kiểm soát và bằng chứng phải tương đương. Nếu việc ngăn gộp nhầm phụ thuộc quy trình duyệt thay vì chặn tự động, phải chạy đúng quy trình đó, không để nhà cung cấp chỉ nói “người dùng sẽ tự biết”.

Sau gộp đúng, hai khách gồm khách hợp nhất từ B01/B03 và N02. Khách hợp nhất có 7 tương tác; N02 có 2; tổng vẫn là 9. Tổng 9 một mình chưa đủ chứng minh đạt: cả ba hồ sơ chưa gộp cũng có tổng 9. Phải kiểm tra đồng thời số khách, phân bổ tương tác, khóa cũ và lịch sử phê duyệt.

### 5.3. Bằng chứng nào phù hợp với từng ca?

- **M1:** kết quả tìm kiếm và tệp xuất của từng vai trò, đối chiếu các mã hồ sơ. Chỉ chụp màn hình kết quả tìm kiếm chưa chứng minh việc xuất dữ liệu cũng bị giới hạn đúng.
- **M2:** trạng thái trước/sau, bản ghi đề nghị và duyệt, nhật ký từ chối, kết quả truy vấn hoặc xuất dữ liệu để đếm khách và tương tác. Không chỉ lưu màn hình thông báo “thành công”.
- **M3:** tệp bàn giao, danh mục dữ liệu, đối chiếu khóa và quan hệ, kết quả nhập thử, biên bản của chủ dữ liệu. Có tệp tải xuống không đồng nghĩa tệp đó đầy đủ và sử dụng lại được.

Demo không cần ép nhà cung cấp cung cấp mã nguồn. Bằng chứng cần đủ để kết luận về yêu cầu trong phạm vi lựa chọn; quyền kiểm tra sâu hơn phải được thỏa thuận riêng.

## 6. Cách chấm: điều kiện bắt buộc trước, điểm so sánh sau

### 6.1. Ba trạng thái cần phân biệt

| Trạng thái | Cách dùng | Ví dụ |
|---|---|---|
| Đạt | Tất cả tiêu chí của ca đã được chạy và có bằng chứng phù hợp | Người đề nghị bị chặn tự duyệt, không đổi dữ liệu và có nhật ký |
| Không đạt | Đã chạy, nhưng có kết quả trái tiêu chí | Người đề nghị tự duyệt thành công |
| Chưa chứng minh | Chưa chạy đủ hoặc thiếu bằng chứng để kết luận | Chỉ xem slide mô tả phân tách người đề nghị và người duyệt |

“Chưa chứng minh” không khẳng định rằng sản phẩm chắc chắn không làm được. Nó khẳng định rằng **hồ sơ hiện tại chưa đủ điều kiện để được coi là đạt**. Trong đợt mua này, cả không đạt và chưa chứng minh đều không vượt qua cổng bắt buộc.

Một kết quả đạt một phần không được đổi thành “đạt” cho cả M2. Nếu M2-01 và M2-04 đã chạy, nhưng M2-02 chưa chạy, ghi đúng hai ca đã có bằng chứng và ca còn thiếu. Không dùng dấu tích chung che đi nhánh kiểm soát chưa thử.

### 6.2. Logic xét điều kiện

```text
Cho từng nhà cung cấp:
    Với mỗi mã M1, M2, M3:
        Chỉ kết luận ĐẠT khi mọi ca bắt buộc của mã đó có bằng chứng đạt.
    Nếu có mã không đạt hoặc chưa chứng minh:
        Không đưa hồ sơ vào tập xếp hạng ở vòng hiện tại.
    Nếu cả ba mã đạt:
        Dùng các tiêu chí và trọng số đã công bố để so sánh.
```

Không gán M2 một số điểm thấp rồi cho nhà cung cấp dùng điểm giá để bù, vì điều đó thay đổi bản chất của điều kiện bắt buộc. Cũng không gán điểm giá cho nhà cung cấp chưa hợp lệ để làm giảm điểm giá của các bên đã đạt.

### 6.3. Chấm chất lượng có bằng chứng

Sau cổng bắt buộc, các khác biệt về chất lượng có thể được chấm theo thang đã thống nhất, chẳng hạn số bước vận hành, mức dễ kiểm tra nhật ký hoặc mức hỗ trợ được chứng minh. Với mỗi tiêu chí điểm, cần có:

1. Mô tả các mức điểm đủ rõ để người chấm hiểu giống nhau.
2. Mã bằng chứng hỗ trợ mức đã chọn.
3. Lý do trừ hoặc cộng điểm theo thang, không theo cảm tình với người trình diễn.
4. Cách xử lý khi các thành viên hội đồng chấm khác nhau.

Không tự sáng tạo thang điểm sau khi thấy kết quả để ưu ái một bên. Trong tình huống này, điểm kỹ thuật và hỗ trợ trên 100 là dữ kiện đã cho; bài học không suy ngược ra một thang chấm chi tiết từ các tổng điểm đó.

Hội đồng đã công bố trọng số kỹ thuật, hỗ trợ, giá là 50%, 20%, 30%. Kịch bản 60%, 20%, 20% chỉ là phân tích độ nhạy, không phải lý do để thay bộ tiêu chí quyết định sau demo.

## 7. Xử lý một lời hứa phát triển mà không biến nó thành điểm đạt

Giả sử nhà cung cấp B chỉ đưa slide về M2. Trên slide có sơ đồ người đề nghị và người duyệt tách biệt, nhưng không thao tác trực tiếp trên B01, B03, N02.

Biên bản nên ghi:

> B đã trình bày phương án xử lý M2 bằng slide. Chưa quan sát được việc từ chối tự duyệt, từ chối gộp nhầm, kết quả hai khách với tổng 9 tương tác và nhật ký liên quan trên phiên bản được đánh giá. Kết luận M2: chưa chứng minh; chưa đủ điều kiện xếp hạng ở vòng hiện tại.

Không nên ghi “M2 đạt có điều kiện” nếu quy tắc của đợt này chỉ cho phép bên đạt cả ba mã vào xếp hạng. Cụm từ đó dễ bị đọc thành đã vượt cổng.

### 7.1. Nhật ký cam kết phải độc lập với phiếu kết quả

| Nội dung | Cách ghi phù hợp |
|---|---|
| Phần đã chứng minh | B đã trình bày thiết kế trên slide; chưa có lần chạy M2 được xác nhận |
| Phần cam kết | Chức năng hoặc thay đổi B đề xuất phát triển, không ghi như kết quả đã đạt |
| Phạm vi bàn giao | Các ca M2-01 đến M2-04, dữ liệu kiểm thử, phiên bản và điều kiện môi trường |
| Trách nhiệm, mốc kiểm tra | Người chịu trách nhiệm của bên bán và bên mua; mốc do quy trình lựa chọn cho phép |
| Chi phí và phụ thuộc | Có nằm trong chào giá không, cần thành phần nào, ảnh hưởng triển khai hoặc bảo trì ra sao |
| Điều kiện xác nhận | Chạy lại đủ ca, giữ bằng chứng, được người có thẩm quyền xác nhận |

Không tự bịa ngày hoàn thành hoặc điều khoản phạt thay cho nhà cung cấp và bộ phận mua hàng. Khi chưa có thỏa thuận, ghi “chưa xác nhận”, không để ô trống bị hiểu là không có rủi ro.

### 7.2. Chạy lại cần có kiểm soát phiên bản

Nếu quy trình cho phép B bổ sung bằng chứng trước khi chốt, lưu kết quả cũ và tạo lần đánh giá mới. Lần mới cần chỉ rõ:

- Bản dựng hoặc cấu hình đã thay đổi gì.
- Các ca nào phải chạy lại, gồm cả ca liên quan có thể bị ảnh hưởng.
- Bằng chứng thay thế hay bổ sung cho kết quả nào.
- Người xác nhận và thời điểm hiệu lực của kết luận mới.

Chỉ cập nhật trạng thái khi có kết quả kiểm tra thực tế. Một email “đã sửa xong” vẫn là thông báo của nhà cung cấp, chưa phải bằng chứng rằng các ca đã đạt. Nếu quy trình không cho phép bổ sung ở vòng hiện tại, không tự mở ngoại lệ riêng cho B.

## 8. Từ bằng chứng lựa chọn đến tiêu chí nghiệm thu

Demo hỗ trợ quyết định lựa chọn. Nghiệm thu xác nhận giải pháp bàn giao trong điều kiện triển khai đã thỏa thuận. Hai hoạt động cần dùng cùng mã yêu cầu để không mất dấu phạm vi, nhưng không phải cùng một lần xác nhận.

Một chuỗi truy vết cho M2 có thể là:

```text
M2 trong RFP
  → M2-02: từ chối tự duyệt
  → kết quả và bằng chứng demo
  → yêu cầu bàn giao trong hợp đồng/phụ lục được duyệt
  → ca nghiệm thu trên bản triển khai
  → biên bản nghiệm thu có người xác nhận
```

Nếu đổi phiên bản hoặc cách phân quyền khi triển khai, không chỉ viện dẫn kết quả demo cũ. Cần xác định các ca kiểm soát bị ảnh hưởng và kiểm tra lại trước khi nghiệm thu.

Với M3, doanh nghiệp có thể ghi nhận một cam kết giả lập: **trả đủ dữ liệu trong hai ngày làm việc kể từ khi xác nhận yêu cầu xuất**. Đây là cam kết dịch vụ có thể đo, không phải bằng chứng đã thực hiện. Để nghiệm thu hoặc đánh giá sau thay đổi, cần giữ:

- Thời điểm xác nhận yêu cầu xuất.
- Thời điểm bàn giao dữ liệu và phạm vi đã bàn giao.
- Biên bản nhập thử, đối chiếu dữ liệu của chủ dữ liệu.
- Quy ước lịch làm việc để tính đúng hai ngày làm việc.

Không chỉ kiểm tra bàn giao đúng hạn rồi bỏ qua tính đầy đủ. Một tệp đến sớm nhưng thiếu lịch sử phê duyệt vẫn không đáp ứng M3. Ngược lại, nhập đủ dữ liệu không tự chứng minh đã bàn giao trong thời hạn cam kết.

## 9. Bài thực hành: chốt phiếu demo, không chốt theo lời hứa

### 9.1. Đề bài

Dùng bộ dữ liệu và ba yêu cầu M1–M3 ở mục 2. Ba nhà cung cấp độc lập có kết quả hồ sơ như sau:

| Bên | Kết quả bắt buộc tại thời điểm chốt vòng hiện tại | Kỹ thuật / 100 | Hỗ trợ / 100 |
|---|---|---:|---:|
| A | Đạt cả M1, M2, M3 | 90 | 80 |
| B | M2 mới có cam kết; trong lần trình diễn M2 chỉ đưa slide | 98 | 90 |
| C | Đạt cả M1, M2, M3 | 80 | 85 |

Các tổng điểm kỹ thuật và hỗ trợ đã cho không thay thế bằng chứng bắt buộc. Đề bài không cung cấp chi tiết kết quả M1/M3 của B; không tự khẳng định hai mã đó đạt hoặc không đạt. Chỉ riêng M2 chưa chứng minh đã đủ để xác định điều kiện xếp hạng của B ở vòng này.

Thực hiện bốn việc:

1. Lập bốn dòng phiếu cho M2-01 đến M2-04 của B. Ghi rõ kết quả quan sát, phần chưa chứng minh, loại bằng chứng cần thu và người cần xác nhận theo vai trò.
2. Lập bảng xét điều kiện cho A, B, C. Không cộng điểm hay dùng điểm hỗ trợ để bù M2.
3. Viết một đoạn khuyến nghị xử lý B ở vòng hiện tại và một danh sách điều kiện để xem xét lại nếu quy trình cho phép. Không tự hứa thay hội đồng rằng B chắc chắn được vào vòng sau.
4. Truy vết M2-02 đến một ca nghiệm thu và một mục bằng chứng phải giữ. Với M3, nêu cách kiểm tra cả thời hạn hai ngày làm việc lẫn độ đầy đủ dữ liệu.

Sản phẩm nộp: phiếu demo, bảng xét điều kiện, nhật ký cam kết/kiểm tra lại và đoạn khuyến nghị. Bài này tập trung vào chất lượng bằng chứng; không yêu cầu soạn lại toàn bộ RFI, RFP, RFQ hay tính lại bảng chi phí.

### 9.2. Tự đối chiếu

**Kết quả với B:** cả bốn ca M2 hiện chưa có bằng chứng thực thi được xác nhận. Không ghi “không xảy ra lỗi” vì chưa chạy cũng không tạo ra cơ hội quan sát lỗi. Có thể ghi “đã xem slide mô tả”, nhưng phải tách nó khỏi cột kết quả thực thi.

| Ca | Kết luận vòng hiện tại | Bằng chứng cần bổ sung khi được phép kiểm tra lại |
|---|---|---|
| M2-01 | Chưa chứng minh | Đề nghị gộp đúng mã, danh tính người đề nghị, trạng thái chờ duyệt và dữ liệu chưa bị gộp |
| M2-02 | Chưa chứng minh | Lần thử tự duyệt bị từ chối; trạng thái dữ liệu không đổi và nhật ký từ chối |
| M2-03 | Chưa chứng minh | Lần thử gộp nhầm bị từ chối; N02 còn độc lập và có dấu vết xử lý |
| M2-04 | Chưa chứng minh | Người khác có thẩm quyền duyệt; hai khách, 7 và 2 tương tác; tổng 9; liên kết mã cũ và lịch sử duyệt |

**Cổng điều kiện:** A và C thuộc tập hợp lệ theo dữ kiện đề bài. B không được xếp hạng ở vòng hiện tại dù điểm kỹ thuật 98 và hỗ trợ 90 cao. Không cần suy đoán M1/M3 của B để đi đến kết luận này.

**Khuyến nghị mẫu:** “Chỉ chuyển A và C sang bước so sánh trên tập hồ sơ hợp lệ. B chưa chứng minh M2 nên không được xếp hạng ở vòng hiện tại. Lưu riêng cam kết của B; nếu quy trình cho phép bổ sung trước thời điểm chốt, yêu cầu chạy lại M2 trên dữ liệu thống nhất, xác nhận phiên bản, lưu đầy đủ bằng chứng và cập nhật kết luận bằng một lần đánh giá mới.”

**Truy vết nghiệm thu:** mã M2-02 trong hồ sơ lựa chọn đi đến ca kiểm thử người đề nghị tự duyệt trên bản triển khai. Tiêu chí chấp nhận gồm từ chối thao tác, không thay đổi dữ liệu và có nhật ký người thực hiện/kết quả. Biên bản nghiệm thu cần dẫn đến chính bằng chứng của lần chạy đó, không chỉ dẫn đến slide demo ban đầu.

**M3:** đo khoảng từ xác nhận yêu cầu đến bàn giao theo lịch ngày làm việc đã thống nhất, đồng thời dùng biên bản nhập thử để xác nhận đủ khóa cũ, tương tác, lịch sử gộp và phê duyệt. Chưa có các mốc và biên bản thực tế thì chỉ mới có cách đo, chưa thể kết luận dịch vụ đạt.

## 10. Những lỗi cần tránh

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Ghi “có tính năng” thay cho kết quả chạy | Không biết đã chứng minh nhánh nào | Dùng mã ca, dữ liệu đầu và kết quả thực |
| Chỉ thử luồng gộp thành công | Bỏ sót tự duyệt và gộp sai người | Bổ sung các ca từ chối và kiểm tra dữ liệu không đổi |
| Dùng tổng 9 tương tác làm bằng chứng duy nhất | Không phát hiện chưa gộp hoặc phân bổ sai | Kiểm tra hai khách, phân bổ 7/2 và dấu vết khóa cũ |
| Coi slide hoặc lộ trình phát triển là đạt | Cho hồ sơ chưa đủ điều kiện vào xếp hạng | Tách nhật ký cam kết khỏi kết quả đã chứng minh |
| Thấy điểm B cao nên cho bù M2 | Vi phạm điều kiện bắt buộc đã công bố | Xét cổng trước khi tính điểm so sánh |
| Đổi trọng số sau khi thấy bên mình thích thua | Làm mất tính công bằng của quyết định | Giữ bộ đã công bố; ghi phân tích độ nhạy riêng |
| Ghi đè kết quả cũ sau lần sửa | Mất lịch sử đánh giá | Lưu lần cũ và tạo lần kiểm tra mới có phiên bản |
| Coi demo đạt là nghiệm thu luôn | Bỏ qua khác biệt của bản triển khai | Giữ truy vết và kiểm tra lại các ca trên bản bàn giao |

## Kết luận

Chấm demo là chấm một kết luận có bằng chứng: đúng yêu cầu, đúng dữ liệu, đúng vai trò và đúng phiên bản. “Có thể làm”, “sẽ phát triển” và “đã chạy đạt” phải nằm ở những ô khác nhau. BA giúp hội đồng ra quyết định đáng tin cậy bằng cách giữ ranh giới đó, áp dụng cổng bắt buộc trước xếp hạng và giữ đường truy vết từ demo đến nghiệm thu.
