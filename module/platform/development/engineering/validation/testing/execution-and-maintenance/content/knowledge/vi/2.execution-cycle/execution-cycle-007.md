# Quản lý thay đổi phạm vi khi yêu cầu hoặc bản build thay đổi

Phạm vi kiểm thử thường được xác định trước khi bắt đầu một đợt chạy, nhưng trong thực tế yêu cầu có thể được điều chỉnh, lỗi cần sửa gấp, bản build được tạo lại hoặc cấu hình triển khai thay đổi. Khi đó, danh sách test case ban đầu có thể không còn bao phủ đúng rủi ro của phiên bản đang được kiểm tra. Nếu tiếp tục chạy theo kế hoạch cũ mà không đánh giá tác động, nhóm có thể bỏ sót chức năng vừa thay đổi, chạy nhiều kiểm thử không còn phù hợp hoặc báo cáo kết quả của một build như thể chúng thuộc về build khác.

**Quản lý thay đổi phạm vi kiểm thử** là quá trình ghi nhận thay đổi, phân tích ảnh hưởng, quyết định phần kiểm thử cần thêm, bỏ, thay thế hoặc chạy lại, rồi cập nhật kế hoạch và bằng chứng. Mục tiêu là giữ cho phạm vi đã duyệt, phiên bản sản phẩm, test run và kết luận chất lượng luôn liên kết rõ ràng.

## 1. Phạm vi kiểm thử và đường cơ sở

Phạm vi kiểm thử mô tả những gì một đợt kiểm thử sẽ xác minh trong một ngữ cảnh phát hành hoặc thay đổi cụ thể. Nó cần nêu rõ cả phần nằm trong phạm vi và phần nằm ngoài phạm vi, để mọi người hiểu giới hạn của kết luận.

Một đường cơ sở phạm vi (test scope baseline) thường ghi nhận:

- **Mục tiêu và tiêu chí chấp nhận:** yêu cầu, rủi ro hoặc mục tiêu phát hành cần được xác minh.
- **Phạm vi chức năng:** module, luồng nghiệp vụ, API, nền tảng hoặc tích hợp được kiểm tra; các phần loại trừ và lý do.
- **Test case và test suite:** danh sách case được chọn, suite sử dụng, phiên bản hoặc nhãn của tập kiểm thử.
- **Loại và mức kiểm thử:** smoke, kiểm thử chức năng, tích hợp, hồi quy, hiệu năng, bảo mật hoặc kiểm thử chuyên biệt khi phù hợp.
- **Ngữ cảnh thực thi:** build/commit, môi trường, cấu hình, thiết bị, trình duyệt, dịch vụ phụ thuộc và dữ liệu kiểm thử.
- **Tiêu chí vào/ra và gate:** điều kiện bắt đầu, điều kiện hoàn tất, ngưỡng chấp nhận và người có thẩm quyền quyết định ngoại lệ.
- **Ràng buộc:** thời gian, nhân lực, môi trường, dữ liệu, giấy phép hoặc phụ thuộc có thể giới hạn việc kiểm thử.

Đường cơ sở không có nghĩa là danh sách cố định không được thay đổi. Nó là mốc tham chiếu để nhóm biết điều gì đã được thống nhất, thay đổi nào đã được chấp thuận và vì sao kết luận cuối cùng khác với kế hoạch ban đầu. Mỗi lần điều chỉnh nên có phiên bản hoặc lịch sử thay đổi để có thể truy lại quyết định.

Phân biệt ba khái niệm sau giúp tránh báo cáo sai:

| Khái niệm | Ý nghĩa |
|---|---|
| Phạm vi kiểm thử | Nội dung và rủi ro mà đợt kiểm thử dự kiến bao phủ. |
| Test suite | Tập hợp test case được tổ chức theo mục đích; có thể là một phần của phạm vi. |
| Test run | Một lần thực thi suite hoặc tập case trên build, môi trường và cấu hình cụ thể. |

Thay đổi suite không tự động chứng minh rằng phần kiểm thử đã được chạy. Tương tự, một run thành công trên build cũ không tự động chứng minh build mới đã đạt.

## 2. Những thay đổi có thể làm phạm vi mất hiệu lực

Thay đổi phạm vi có thể bắt nguồn từ yêu cầu, sản phẩm, bản build hoặc điều kiện vận hành. Cần nhận diện đúng nguồn thay đổi vì mỗi loại tạo ra tác động khác nhau.

| Nguồn thay đổi | Ví dụ | Tác động kiểm thử cần xem xét |
|---|---|---|
| Yêu cầu mới hoặc sửa đổi | Thêm quy tắc tính phí, đổi điều kiện khóa tài khoản, thay đổi tiêu chí chấp nhận. | Cập nhật yêu cầu liên quan, expected result, test case, dữ liệu và coverage. |
| Yêu cầu bị loại bỏ hoặc hoãn | Một tính năng được chuyển sang bản phát hành sau. | Xác định case nào không còn thuộc gate hiện tại; giữ lịch sử và ghi rõ phần chưa kiểm thử. |
| Sửa defect | Bản sửa chạm vào logic dùng chung hoặc luồng liên quan. | Retest defect và chọn regression theo phạm vi ảnh hưởng, kể cả các luồng phụ thuộc. |
| Thay đổi mã nguồn hoặc dependency | Refactor, nâng phiên bản thư viện, đổi API nội bộ. | Phân tích diff, dependency, tương thích và rủi ro hồi quy. |
| Tạo lại hoặc thay build | Build mới chứa commit bổ sung, cherry-pick, rollback hoặc artefact được đóng gói lại. | Xác định chính xác nội dung build và quyết định kết quả run trước còn dùng được ở mức nào. |
| Thay đổi cấu hình triển khai | Feature flag, biến môi trường, schema, quyền, endpoint hoặc cấu hình dịch vụ. | Kiểm tra cấu hình hiệu lực, môi trường, dữ liệu và các luồng chịu ảnh hưởng. |
| Môi trường hoặc dịch vụ phụ thuộc thay đổi | Nâng phiên bản database, thay sandbox thanh toán, gián đoạn dịch vụ. | Phân biệt thay đổi sản phẩm với thay đổi môi trường; đánh giá khả năng tái lập và điều kiện chạy. |

Không phải mọi thay đổi đều đòi hỏi chạy lại toàn bộ suite. Tuy nhiên, mọi thay đổi có khả năng ảnh hưởng tới kết luận kiểm thử cần được đánh giá và ghi nhận. Thay đổi nhỏ ở giao diện có thể tác động tới accessibility hoặc automation selector; thay đổi một thư viện dùng chung có thể ảnh hưởng nhiều module dù diff trực tiếp ngắn.

## 3. Quy trình tiếp nhận và đánh giá thay đổi

Nên dùng một quy trình nhất quán cho thay đổi phát sinh trước hoặc trong khi thực thi. Quy trình này giúp quyết định dựa trên tác động và rủi ro, đồng thời bảo đảm người phụ trách biết phạm vi mới.

### Bước 1: Ghi nhận thay đổi

Ghi lại nội dung thay đổi ngay khi nhận được thông tin, không dựa vào trao đổi miệng hoặc tên build chung chung. Bản ghi tối thiểu nên có:

- Mã thay đổi, thời điểm ghi nhận và người đề xuất.
- Nguồn thay đổi: yêu cầu, defect, commit, build, cấu hình hay môi trường.
- Mô tả trước và sau thay đổi; liên kết tới yêu cầu, issue, pull request hoặc pipeline liên quan.
- Lý do, mức khẩn cấp và phiên bản phát hành chịu ảnh hưởng.
- Thời điểm thay đổi có hiệu lực và trạng thái phê duyệt.

Nếu yêu cầu thay đổi chưa rõ, cần ghi lại điểm chưa xác định và người có trách nhiệm làm rõ. Không tự suy diễn expected result mới từ nội dung commit hoặc mô tả ngắn của defect.

### Bước 2: Xác định đường cơ sở đang áp dụng

Xác nhận nhóm đang thực thi theo phạm vi nào, build nào và phiên bản test suite nào. Thu thập các run đã tạo, case đã chạy, kết quả, defect đang mở và các phần còn blocked hoặc chưa chạy. Việc này giúp phân biệt phần đã hoàn thành trên build trước với phần cần xác minh trên build mới.

Nếu không thể xác định build hoặc cấu hình đang chạy, tạm dừng việc đưa ra kết luận về phạm vi bị ảnh hưởng cho đến khi thông tin được làm rõ. Kết quả thiếu ngữ cảnh không nên được gán cho phiên bản phát hành.

### Bước 3: Phân tích ảnh hưởng

Đánh giá thay đổi trên nhiều chiều, không chỉ dựa vào số file hoặc dòng mã đã sửa:

1. **Yêu cầu và tiêu chí chấp nhận:** yêu cầu nào thêm, sửa, bỏ hoặc đổi mức ưu tiên? Tiêu chí nào cần cập nhật?
2. **Thành phần và luồng nghiệp vụ:** module, API, dữ liệu, giao diện, tích hợp hoặc luồng người dùng nào trực tiếp hay gián tiếp chịu ảnh hưởng?
3. **Phụ thuộc:** thành phần nào gọi, dùng chung hoặc nhận dữ liệu từ phần thay đổi? Có tương thích ngược không?
4. **Test coverage:** case hiện có nào bao phủ hành vi bị ảnh hưởng, case nào cần sửa, thêm hoặc loại khỏi phạm vi?
5. **Môi trường và dữ liệu:** có cần migration, seed data, tài khoản, quyền, feature flag hoặc dịch vụ giả lập mới không?
6. **Kết quả đã có:** result nào thuộc build hoặc cấu hình cũ và không thể dùng làm bằng chứng cho build mới?
7. **Rủi ro còn lại:** nếu không kiểm thử một phần, xác suất và mức độ tác động của lỗi là gì?

Hãy truy vết theo chuỗi yêu cầu → thành phần → test case → test run → test result → defect. Chuỗi này cho biết thay đổi nào đã được bao phủ và còn thiếu bằng chứng ở đâu. Nếu repository có sơ đồ phụ thuộc hoặc lịch sử defect, dùng chúng để mở rộng phạm vi phân tích.

### Bước 4: Đề xuất điều chỉnh phạm vi

Từ kết quả phân tích, phân loại từng phần thành:

- **Thêm:** yêu cầu mới, luồng mới hoặc rủi ro chưa có case bao phủ.
- **Sửa:** expected result, precondition, dữ liệu, bước chạy hoặc automation không còn đúng.
- **Giữ:** nội dung không bị ảnh hưởng và vẫn có thể chạy trong điều kiện hiện tại.
- **Chạy lại:** case đã chạy nhưng bằng chứng thuộc build/cấu hình cũ hoặc có lý do cần xác minh lại.
- **Bỏ khỏi phạm vi hiện tại:** yêu cầu đã hoãn, tính năng không còn nằm trong bản phát hành hoặc case không còn hợp lệ; phải ghi lý do và ảnh hưởng tới coverage.
- **Hoãn hoặc chấp nhận rủi ro:** chưa thể kiểm thử do hạn chế thực tế; cần người có thẩm quyền chấp thuận, ghi rõ rủi ro và kế hoạch xử lý.

Không xóa lịch sử test result hoặc defect chỉ vì case bị bỏ khỏi phạm vi mới. Lịch sử là bằng chứng của lần chạy trước và có thể cần cho điều tra hoặc kiểm toán.

### Bước 5: Duyệt và cập nhật kế hoạch

Người chịu trách nhiệm kiểm thử phối hợp với chủ sở hữu yêu cầu, kỹ sư phát triển và người quyết định phát hành để xác nhận phạm vi điều chỉnh. Mức phê duyệt tùy quy trình tổ chức, nhưng cần chỉ rõ ai chấp thuận thay đổi có ảnh hưởng tới gate hoặc rủi ro phát hành.

Sau khi được duyệt, cập nhật baseline hoặc change log, test suite, test case, lịch chạy, môi trường, dữ liệu và tiêu chí hoàn tất. Thông báo thay đổi cho người thực thi và người đọc báo cáo. Nếu thay đổi làm tăng phạm vi nhưng thời gian không đổi, phải đánh giá lại nguồn lực hoặc mức rủi ro; không âm thầm giảm chất lượng bằng cách bỏ case mà không ghi nhận.

### Bước 6: Thực thi và lưu bằng chứng

Tạo test run mới khi build hoặc cấu hình mục tiêu đã thay đổi theo cách ảnh hưởng tới kết quả. Ghi rõ phạm vi case được chạy, case bị bỏ qua, điều kiện blocked và liên kết tới change ID. Sau khi thực thi, cập nhật result, phân tích thất bại, tạo hoặc liên kết defect và báo cáo phần coverage còn thiếu.

```mermaid
flowchart TD
    A[Nhận thay đổi yêu cầu, build hoặc môi trường] --> B[Ghi change ID và xác định baseline]
    B --> C[Phân tích yêu cầu, thành phần, phụ thuộc và coverage]
    C --> D{Có ảnh hưởng tới phạm vi hoặc kết luận?}
    D -->|Không| E[Ghi nhận đánh giá và lý do giữ phạm vi]
    D -->|Có| F[Đề xuất thêm, sửa, giữ, chạy lại, bỏ hoặc hoãn]
    F --> G[Phê duyệt và cập nhật baseline / kế hoạch]
    G --> H[Tạo run theo build và cấu hình mục tiêu]
    H --> I[Thu thập result, bằng chứng và defect]
    E --> J[Cập nhật báo cáo và lịch sử quyết định]
    I --> J
```

## 4. Quản lý phạm vi khi yêu cầu thay đổi

Khi yêu cầu thay đổi, điều quan trọng là xác định ý nghĩa mới của hành vi cần kiểm chứng. Một test case được viết theo yêu cầu cũ có thể vẫn chạy thành công về mặt kỹ thuật nhưng expected result đã lỗi thời. Vì vậy, không nên coi việc case pass là bằng chứng yêu cầu mới đã được đáp ứng.

Thực hiện các việc sau:

1. Xác định phiên bản yêu cầu và tiêu chí chấp nhận trước/sau thay đổi.
2. Cập nhật liên kết truy vết để biết case nào kiểm tra tiêu chí mới.
3. Sửa case hiện có nếu cùng một hành vi nhưng expected result hoặc điều kiện thay đổi.
4. Tạo case mới cho nhánh nghiệp vụ, điều kiện biên, quyền hoặc hành vi chưa được bao phủ.
5. Xem lại test data, fixture, mock, contract và dữ liệu kiểm thử đã lưu.
6. Xác định case nào trở nên không còn áp dụng; đánh dấu trạng thái phù hợp và giữ lịch sử.
7. Chạy lại case bị ảnh hưởng cùng regression cần thiết trên phiên bản mục tiêu.

Ví dụ, yêu cầu ban đầu miễn phí vận chuyển cho đơn hàng từ 500.000 đồng. Yêu cầu mới hạ ngưỡng xuống 400.000 đồng. Case kiểm tra đơn 500.000 đồng vẫn có thể pass theo cả hai quy tắc, nên không đủ để phân biệt yêu cầu cũ và mới. Cần bổ sung các giá trị phân biệt như 399.999, 400.000 và 400.001 đồng, đồng thời kiểm tra cách tính phí, hiển thị tổng tiền và dữ liệu đơn hàng. Nếu ngưỡng mới áp dụng theo khu vực hoặc loại khách hàng, cần bổ sung các tổ hợp tương ứng.

Khi yêu cầu bị hoãn hoặc loại bỏ, xác nhận phần nào thực sự không còn trong release. Một yêu cầu có thể bị hoãn nhưng vẫn là phụ thuộc của luồng khác; không nên loại toàn bộ test case liên quan nếu chúng còn xác minh hành vi đang được phát hành.

## 5. Quản lý phạm vi khi bản build thay đổi

Build là artefact cụ thể được triển khai và kiểm thử. Một mã phiên bản hiển thị giống nhau chưa đủ chứng minh hai artefact giống nhau. Để kết quả có thể truy vết, run cần nhận diện được build bằng thông tin bất biến hoặc có thể đối chiếu, chẳng hạn build ID, commit SHA, digest artefact, tag pipeline và cấu hình triển khai.

Khi nhận build mới, xác minh:

- Build ID, commit hoặc danh sách thay đổi so với build trước.
- Pull request, defect fix, cherry-pick, rollback và dependency được đưa vào.
- Artefact đã triển khai có đúng với artefact được pipeline tạo hay không.
- Cấu hình, feature flag, migration và biến môi trường có thay đổi không.
- Dịch vụ phụ thuộc, schema và dữ liệu có tương thích với build mới không.
- Build mới có thay thế hoàn toàn build cũ hay chỉ là một môi trường thử nghiệm khác?

Sau đó, chọn phạm vi chạy theo tác động:

| Tình huống | Hướng xử lý kiểm thử |
|---|---|
| Build mới chỉ sửa một lỗi cô lập, phụ thuộc ít và có bằng chứng rõ | Retest case tái hiện defect, chạy case lân cận và regression theo rủi ro. |
| Build thay đổi thành phần dùng chung hoặc API | Kiểm thử thành phần thay đổi, contract/integration và các luồng tiêu thụ phụ thuộc. |
| Build thay đổi schema hoặc migration | Kiểm tra nâng cấp, dữ liệu hiện có, dữ liệu mới, rollback nếu nằm trong yêu cầu vận hành và luồng đọc/ghi liên quan. |
| Build chứa nhiều thay đổi hoặc không có diff đáng tin cậy | Tăng phạm vi regression; cân nhắc chạy lại suite rộng hoặc toàn bộ gate cần thiết. |
| Build chỉ được đóng gói lại nhưng nội dung được chứng minh không đổi | Ghi bằng chứng xác minh artefact và đánh giá xem có cần smoke/deployment check trên môi trường mới. |
| Build được rollback về phiên bản trước | Xác minh artefact thực tế, cấu hình và dữ liệu sau rollback; không giả định trạng thái dữ liệu tự quay về. |

Kết quả của build trước vẫn có giá trị lịch sử cho build đó. Chỉ có thể tái sử dụng bằng chứng giữa hai build khi nhóm chứng minh được phần liên quan không đổi, môi trường và cấu hình tương đương, dữ liệu vẫn hợp lệ, và quy trình cho phép tái sử dụng. Nếu không đáp ứng các điều kiện này, hãy chạy lại phần kiểm thử cần thiết. Không đổi nhãn build trên một run cũ để làm cho báo cáo trông như đã kiểm thử build mới.

Nếu build thay đổi trong lúc run đang diễn ra, ghi nhận thời điểm và phạm vi bị ảnh hưởng. Dừng run nếu artefact hoặc cấu hình không còn nhất quán; nếu có thể tiếp tục phần độc lập, cần tách rõ run và build tương ứng. Không trộn result từ hai build vào cùng một kết luận mà không phân biệt nguồn.

## 6. Chọn regression theo rủi ro

Khi phạm vi thay đổi, chạy toàn bộ test suite có thể tốn thời gian và tài nguyên. Chọn regression theo rủi ro giúp tập trung vào những hành vi có khả năng bị ảnh hưởng và có hậu quả đáng kể nếu lỗi lọt ra ngoài.

Một cách chọn thực tế là kết hợp các nhóm sau:

- **Direct impact:** test case bao phủ trực tiếp mã, yêu cầu, API, cấu hình hoặc dữ liệu đã thay đổi.
- **Dependency impact:** case kiểm tra thành phần gọi đến hoặc phụ thuộc vào phần thay đổi.
- **Critical user journey:** luồng nghiệp vụ quan trọng có thể đi qua thành phần bị ảnh hưởng, kể cả khi mã của luồng không đổi.
- **Boundary and negative cases:** giá trị biên, dữ liệu không hợp lệ, quyền truy cập, lỗi mạng, timeout và xử lý thất bại liên quan.
- **Smoke/sanity:** kiểm tra nhanh ứng dụng triển khai được và các chức năng cốt lõi hoạt động trước khi chạy sâu hơn.
- **Broader regression:** mở rộng sang suite hoặc toàn bộ gate khi thay đổi rộng, phụ thuộc khó xác định, lịch sử lỗi cao hoặc không có đủ bằng chứng để thu hẹp.

Khi ưu tiên, cân nhắc mức độ ảnh hưởng, xác suất lỗi, độ phức tạp thay đổi, độ bao phủ hiện có, lịch sử defect, khả năng phát hiện lỗi và chi phí thực thi. Có thể dùng ma trận đơn giản:

| Mức rủi ro | Dấu hiệu | Phạm vi gợi ý |
|---|---|---|
| Cao | Thay đổi logic cốt lõi, dữ liệu quan trọng, xác thực/ủy quyền, thanh toán, dependency rộng hoặc ảnh hưởng nhiều khách hàng. | Retest trực tiếp, kiểm thử tích hợp và luồng quan trọng, regression rộng; bổ sung kiểm thử chuyên sâu theo rủi ro. |
| Trung bình | Thay đổi giới hạn trong một module nhưng có một số phụ thuộc hoặc nhánh nghiệp vụ. | Retest trực tiếp, case biên, phụ thuộc gần và smoke/regression liên quan. |
| Thấp | Thay đổi cô lập, tác động rõ, không ảnh hưởng contract hoặc dữ liệu dùng chung và có bằng chứng hỗ trợ. | Kiểm thử mục tiêu, smoke phù hợp và kiểm tra phần bị ảnh hưởng đã xác định. |

Mức rủi ro chỉ là đầu vào cho quyết định, không thay thế tiêu chí phát hành. Nếu thời gian không cho phép chạy đủ kiểm thử cần thiết, báo cáo phải nêu phần chưa chạy, lý do, rủi ro còn lại và người chấp thuận. Không diễn giải “đã chạy các case được chọn” thành “đã kiểm thử toàn bộ phạm vi”.

## 7. Điều chỉnh phạm vi trong khi thực thi

Thay đổi xuất hiện sau khi run bắt đầu cần được xử lý nhanh nhưng vẫn giữ tính nhất quán của bằng chứng.

- **Nếu case chưa chạy:** cập nhật hoặc thay case trước khi thực thi; bảo đảm người chạy dùng đúng phiên bản mới.
- **Nếu case đang chạy:** đánh giá liệu thay đổi có làm mất hiệu lực precondition, dữ liệu hoặc expected result. Nếu có, dừng hoặc đánh dấu run bị ảnh hưởng và chạy lại theo baseline mới.
- **Nếu case đã pass trên build cũ:** giữ result cũ; quyết định có cần chạy lại trên build mới dựa trên impact analysis.
- **Nếu case đã fail:** giữ log và result ban đầu; xác định lỗi có còn tái hiện trên build mới và liên kết các lần chạy với cùng defect khi phù hợp.
- **Nếu môi trường bị thay đổi:** ghi lại cấu hình trước/sau, xác định run nào bị ảnh hưởng và không gộp kết quả từ hai điều kiện không tương đương.
- **Nếu không thể hoàn tất:** ghi rõ case blocked, skipped hoặc not run theo định nghĩa của nhóm; nêu nguyên nhân và tác động tới gate.

Một run có thể kết thúc với một phần case chưa chạy. Báo cáo cần phân biệt result đã có với phần chưa thực thi. Khi baseline thay đổi đáng kể, tạo run mới cho phạm vi mới giúp lịch sử dễ hiểu và tránh việc result cũ bị ghi đè.

## 8. Ghi change log và duy trì khả năng truy vết

Mỗi lần thay đổi phạm vi nên có bản ghi ngắn, đủ để người khác hiểu điều gì đã đổi và quyết định được đưa ra dựa trên bằng chứng nào. Có thể dùng mẫu sau trong issue, test management tool hoặc hồ sơ release:

```yaml
change_id: SCOPE-024
recorded_at: "2026-12-11T09:00:00+07:00"
source: requirement-change
related_items:
  - REQ-SHIPPING-012
  - PR-481
baseline_before: scope-v1.2
baseline_after: scope-v1.3
build_before: build-rc1-104
build_target: build-rc1-109
impact:
  components:
    - checkout
    - pricing
  test_cases:
    - TC-SHIP-014
    - TC-SHIP-018
decision:
  add: [TC-SHIP-021]
  update: [TC-SHIP-014]
  rerun: [TC-SHIP-014, TC-SHIP-018]
  defer: []
approval: "QA lead and release owner"
residual_risk: "None identified after planned regression"
```

Đây là ví dụ cấu trúc, không phải schema bắt buộc. Hãy dùng định danh, trạng thái và định dạng thời gian phù hợp với công cụ của tổ chức. Không đưa token, mật khẩu, dữ liệu cá nhân thật hoặc bí mật triển khai vào change log.

Để bảo đảm truy vết, duy trì liên kết hai chiều khi công cụ hỗ trợ:

- Change record liên kết tới yêu cầu, issue, pull request, commit và build.
- Yêu cầu liên kết tới test case xác minh tiêu chí chấp nhận.
- Test run ghi build, cấu hình, môi trường, suite/baseline và change ID.
- Test result liên kết tới test case, run, attempt và bằng chứng.
- Defect liên kết tới result gốc, build tái hiện và run xác minh bản sửa.
- Báo cáo phát hành nêu baseline, các thay đổi được chấp thuận và rủi ro còn lại.

Với test tự động trong CI/CD, lưu pipeline run ID, commit SHA, artefact digest, cấu hình triển khai và báo cáo máy có thể đọc. Nếu pipeline retry job, giữ từng attempt hoặc ít nhất ghi rõ quy tắc tổng hợp; không chỉ giữ kết quả cuối cùng nếu nó che mất lần thất bại ban đầu.

## 9. Vai trò và quyết định

Quyền quyết định có thể khác nhau giữa các tổ chức, nhưng cần làm rõ trách nhiệm để thay đổi không bị bỏ sót:

| Vai trò | Trách nhiệm thường gặp |
|---|---|
| Product owner / người sở hữu yêu cầu | Làm rõ ý nghĩa thay đổi, tiêu chí chấp nhận và mức ưu tiên nghiệp vụ. |
| Developer / technical owner | Giải thích phạm vi mã, phụ thuộc, migration, cấu hình và rủi ro kỹ thuật của build. |
| QA / test lead | Phân tích coverage, đề xuất case và regression, cập nhật baseline, đánh giá bằng chứng và báo cáo rủi ro. |
| Người quản lý release | Xác nhận build mục tiêu, lịch phát hành, gate và quyết định chấp nhận rủi ro theo thẩm quyền. |
| Tester / automation owner | Cập nhật case, dữ liệu, script, thực thi run và lưu result/bằng chứng. |

Một thay đổi làm giảm phạm vi gate hoặc hoãn kiểm thử rủi ro cao cần có quyết định rõ ràng từ người có thẩm quyền. QA có trách nhiệm mô tả hậu quả kiểm thử và bằng chứng còn thiếu; việc chấp nhận rủi ro phát hành phải theo cơ chế quản trị của tổ chức.

## 10. Ví dụ xuyên suốt: yêu cầu và build thay đổi trong đợt regression

Giả sử nhóm đang kiểm thử build `rc1-104`. Baseline `scope-v1.2` bao gồm suite checkout regression và các case thanh toán, tính phí vận chuyển. Trong khi run đang diễn ra, product owner thay đổi ngưỡng miễn phí vận chuyển từ 500.000 xuống 400.000 đồng; đồng thời build mới `rc1-109` chứa bản sửa lỗi tính tổng tiền.

1. **Ghi nhận:** QA tạo `SCOPE-024`, liên kết yêu cầu mới, pull request sửa tính giá và hai build trước/sau. Baseline hiện tại cùng các run đã hoàn thành được giữ lại.
2. **Phân tích yêu cầu:** case kiểm tra ngưỡng 500.000 được xem lại vì expected result cũ không còn đúng. QA thêm case cho 399.999, 400.000 và 400.001 đồng, kiểm tra cả tổng tiền và phí vận chuyển.
3. **Phân tích build:** developer xác nhận build mới thay đổi module pricing và checkout. Nhóm xác định thêm các luồng dùng chung giá trị đơn hàng và thanh toán có thể bị ảnh hưởng.
4. **Quyết định phạm vi:** cập nhật case cũ, thêm case mới, retest defect tính tổng tiền, chạy regression checkout và các luồng thanh toán liên quan. Các case không bị ảnh hưởng chỉ được giữ nguyên nếu impact analysis và điều kiện môi trường hỗ trợ kết luận đó.
5. **Duyệt và chuẩn bị:** QA lead cùng release owner chấp thuận baseline `scope-v1.3`; dữ liệu đơn hàng được tạo lại theo các ngưỡng mới. Pipeline triển khai đúng artefact `rc1-109` và ghi digest.
6. **Thực thi:** tạo run mới gắn với `rc1-109`, `scope-v1.3` và `SCOPE-024`. Kết quả của `rc1-104` vẫn được giữ như lịch sử; result mới ghi nhận riêng cho build mục tiêu.
7. **Báo cáo:** nếu các case mục tiêu pass, defect được xác minh và regression hoàn tất, báo cáo nêu rõ build đã kiểm thử. Nếu một luồng phụ thuộc chưa chạy vì sandbox thanh toán unavailable, báo cáo đánh dấu phần đó blocked và ghi rủi ro còn lại.

Ví dụ này cho thấy thay đổi yêu cầu và thay đổi build có thể xảy ra cùng lúc. Nhóm cần đánh giá cả expected result mới lẫn nội dung thực tế của artefact để kết luận về đúng phiên bản phát hành.

## 11. Những sai lầm thường gặp

- **Tiếp tục chạy theo baseline cũ mà không đánh giá:** test case có thể kiểm tra expected result đã lỗi thời hoặc bỏ qua chức năng vừa thay đổi.
- **Coi mọi build cùng số phiên bản là giống nhau:** artefact có thể khác commit, dependency hoặc cấu hình; run phải nhận diện build cụ thể.
- **Ghi đè result cũ bằng kết quả của build mới:** làm mất lịch sử và không thể so sánh trước/sau thay đổi.
- **Chạy lại toàn bộ suite theo phản xạ:** tốn thời gian và tài nguyên; cần impact analysis để chọn phạm vi phù hợp, đồng thời mở rộng khi rủi ro không thể khoanh vùng.
- **Chỉ chạy case trực tiếp:** bỏ qua dependency và luồng nghiệp vụ liên quan có thể khiến lỗi hồi quy lọt qua.
- **Bỏ case mà không ghi lý do:** báo cáo tạo cảm giác coverage đầy đủ trong khi thực tế có phần bị loại hoặc hoãn.
- **Dùng retry để che lần fail:** mất tín hiệu flaky hoặc lỗi không ổn định; phải lưu attempt và phân tích nguyên nhân.
- **Không thông báo baseline mới:** người thực thi và người đọc báo cáo có thể dùng nhầm case, build hoặc tiêu chí chấp nhận.
- **Chấp nhận rủi ro không có chủ sở hữu:** phần chưa kiểm thử không có người quyết định hoặc kế hoạch xử lý tiếp theo.

Trước khi kết thúc đợt kiểm thử, hãy đối chiếu baseline cuối cùng với build thực tế, danh sách test case đã chạy, các result và defect liên quan. Báo cáo cần nêu phần đã kiểm tra, phần chưa kiểm tra, thay đổi được chấp thuận, các run tương ứng và rủi ro còn lại. Khi mọi thay đổi đều có lý do, người quyết định và bằng chứng truy vết, nhóm có thể giải thích chính xác kết luận chất lượng ngay cả khi yêu cầu hoặc build thay đổi giữa chừng.
