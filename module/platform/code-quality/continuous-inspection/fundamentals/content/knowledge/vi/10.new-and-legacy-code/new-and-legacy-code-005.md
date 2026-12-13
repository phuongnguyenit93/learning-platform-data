# Sửa mã cũ có thể đưa phần sửa vào phạm vi mã mới

Trong module **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, nhóm tích hợp đánh giá chất lượng mã vào commit, pull request (PR) và CI bằng rule, quality profile, quality gate cùng các chỉ số coverage, duplication và complexity. Một tình huống thường gặp là developer sửa một lỗi đã tồn tại lâu trong codebase. Dù logic đó được viết từ trước, các dòng vừa chỉnh sửa có thể được hệ thống xem là **New Code** trong lần phân tích mới.

Điều này không có nghĩa toàn bộ tệp cũ tự động trở thành mã mới. Phạm vi được xác định theo cách nền tảng nhận diện thay đổi và baseline đã cấu hình. Nhiều công cụ dựa trên thông tin quản lý phiên bản (SCM), diff hoặc mốc tham chiếu để nhận biết dòng được thêm hay sửa. Một số công cụ có thể dùng phiên bản phát hành hoặc khoảng thời gian để xác định New Code. Vì vậy, cần hiểu chính sách của công cụ trước khi diễn giải kết quả.

Bài học này giải thích mối quan hệ giữa sửa mã cũ và New Code, cách thay đổi phạm vi ảnh hưởng đến issue và metric, cách giữ baseline đáng tin cậy, và cách xử lý PR sửa nợ kỹ thuật mà vẫn kiểm soát được chất lượng.

## 1. New Code và Legacy Code là hai phạm vi có quan hệ với nhau

### 1.1. Legacy Code là gì?

Legacy Code là phần mã đã tồn tại trong codebase trước thay đổi hiện tại. Mã cũ có thể đang hoạt động ổn định, có test đầy đủ hoặc mang theo nợ kỹ thuật như:

- Issue đã tồn tại từ nhiều lần phân tích trước.
- Hàm có complexity cao.
- Đoạn mã bị duplication.
- Coverage thấp hoặc thiếu test cho một số nhánh.
- Cấu trúc khó đọc, phụ thuộc chặt hoặc khó thay đổi.
- Quy ước cũ khác với tiêu chuẩn hiện tại.

"Mã cũ" không đồng nghĩa với mã kém chất lượng. Một module được viết từ lâu nhưng có thiết kế rõ ràng và test tốt vẫn có thể là phần mã đáng tin cậy. Tương tự, mã mới không mặc nhiên tốt chỉ vì vừa được tạo.

### 1.2. New Code là gì?

New Code là phần mã được công cụ hoặc nhóm xác định là mới theo một mốc tham chiếu (baseline). Tùy nền tảng và cấu hình, phạm vi này có thể dựa trên:

- Dòng mã được thêm hoặc sửa so với nhánh tham chiếu.
- Thay đổi trong một PR hoặc branch.
- Một commit hoặc phiên bản phát hành đã chọn làm mốc.
- Mã được tạo trong một khoảng thời gian cấu hình.
- Quy tắc xác định mã mới riêng của nền tảng.

New Code không nhất thiết chỉ là dòng được thêm. Khi developer chỉnh sửa một dòng cũ, dòng sau chỉnh sửa có thể được tính vào phạm vi New Code nếu công cụ nhận diện đó là thay đổi. Đây là lý do một PR sửa mã cũ vẫn có thể chịu các điều kiện quality gate dành cho New Code.

### 1.3. Quan hệ giữa hai phạm vi

Có thể hình dung:

- **Legacy Code:** mã tồn tại trước baseline.
- **Changed Code:** phần mã bị tác động trong thay đổi hiện tại.
- **New Code:** phần mà chính sách hoặc công cụ xác định là mới so với baseline.
- **Overall Code:** toàn bộ phạm vi mã được phân tích.

Changed Code và New Code thường giao nhau nhưng không phải lúc nào cũng giống hệt nhau. Ví dụ, một công cụ có thể coi dòng được sửa là New Code, trong khi một công cụ khác tập trung vào dòng được thêm. Mốc tham chiếu theo thời gian cũng có thể khiến mã được tạo gần đây trở thành New Code dù PR hiện tại không sửa dòng đó.

~~~mermaid
flowchart TD
    A["Codebase trước thay đổi"] --> B["Legacy Code"]
    B --> C["Developer sửa một phần mã cũ"]
    C --> D["SCM / baseline xác định phần thay đổi"]
    D --> E["New Code theo cấu hình công cụ"]
    B --> F["Phần mã cũ không thay đổi"]
    E --> G["Đánh giá issue và metric của thay đổi"]
    F --> H["Theo dõi issue và metric tổng thể"]
    G --> I["Quality Gate / PR"]
    H --> J["Dashboard và backlog nợ kỹ thuật"]
~~~

Điểm cần nhớ là phạm vi được đánh giá phụ thuộc vào định nghĩa New Code và cách công cụ nhận diện thay đổi. Không nên giả định mọi dòng trong tệp đã sửa đều trở thành New Code.

## 2. Vì sao sửa một dòng cũ có thể làm thay đổi kết quả New Code?

Khi developer sửa mã, hệ thống quản lý phiên bản ghi nhận diff giữa revision hiện tại và revision tham chiếu. Công cụ phân tích có thể dùng diff cùng metadata SCM để xác định dòng mới hoặc dòng thay đổi.

Ví dụ, một hàm tính phí đã tồn tại nhiều năm có dòng xử lý làm tròn chưa đúng. Developer sửa biểu thức ở một dòng và bổ sung kiểm tra giá trị biên. Dòng đã sửa và các dòng mới thêm có thể được đưa vào New Code. Những phần khác của hàm không bị thay đổi thường vẫn thuộc phạm vi mã hiện hữu, tùy cách công cụ xác định.

Điều này có ý nghĩa với quality gate:

- Rule có thể đánh giá các dòng mới hoặc thay đổi.
- Coverage của New Code có thể yêu cầu test cho phần logic vừa sửa.
- Complexity hoặc duplication có thể được tính lại theo phạm vi công cụ hỗ trợ.
- Issue cũ được sửa có thể chuyển sang Resolved sau phân tích mới.
- Một issue mới phát sinh trong phần sửa có thể khiến gate thất bại.

Việc sửa mã cũ vì thế tạo ra trách nhiệm chất lượng cho phần thay đổi hiện tại. Nhóm không nên cho rằng một PR sửa lỗi cũ được miễn kiểm tra chỉ vì chức năng đã tồn tại lâu.

### 2.1. Không phải toàn bộ tệp tự động trở thành New Code

Giả sử **refund-service.ts** có 500 dòng và PR chỉ thay đổi 8 dòng. Nếu công cụ dùng SCM diff để xác định New Code, phạm vi mới thường tập trung vào các dòng được thêm hoặc sửa và phần liên quan theo quy tắc của công cụ.

Một số thao tác có thể khiến phạm vi thay đổi lớn hơn dự kiến:

- Formatter viết lại toàn bộ tệp.
- Đổi kiểu xuống dòng hoặc encoding khiến diff nhận diện nhiều dòng thay đổi.
- Refactor diện rộng thay đổi cấu trúc của nhiều dòng.
- Di chuyển hoặc đổi tên tệp làm công cụ không nhận diện được quan hệ với tệp cũ.
- Checkout thiếu lịch sử SCM khiến công cụ không xác định được baseline hoặc blame.

Nếu một thay đổi nhỏ làm gần như toàn bộ tệp xuất hiện trong diff, hãy kiểm tra cách tạo diff, cấu hình formatter và lịch sử SCM trước khi diễn giải metric.

### 2.2. Dòng bị xóa có ý nghĩa khác dòng được thêm hoặc sửa

Xóa mã cũ có thể làm issue hoặc duplication biến mất khỏi kết quả, nhưng dòng đã xóa không phải là một dòng mã mới cần đo coverage. Một số metric có thể thay đổi vì mẫu số và phạm vi mã đã giảm.

Ví dụ, developer xóa một nhánh xử lý lỗi không còn được dùng. Complexity có thể giảm do số nhánh ít đi. Coverage có thể thay đổi vì số dòng có thể thực thi đã giảm. Cần đọc metric mới cùng diff để hiểu thay đổi đến từ việc xóa mã hay bổ sung test.

## 3. Baseline quyết định điều gì được coi là mã mới

Baseline là mốc dùng để so sánh và xác định phạm vi New Code. Cấu hình baseline không nhất quán có thể khiến cùng một thay đổi tạo ra các kết quả khác nhau.

### 3.1. Các cách xác định baseline thường gặp

| Cách xác định | Ý nghĩa | Điểm cần lưu ý |
|---|---|---|
| So sánh với nhánh đích | Xác định phần thay đổi của PR so với target branch | Cần truyền đúng source/target branch và có đủ lịch sử SCM |
| So sánh với phiên bản phát hành | Xem mã thay đổi kể từ một release | Phải cập nhật release baseline theo quy ước |
| So sánh với commit cụ thể | Dùng một revision làm mốc cố định | Cần quản lý commit mốc và cập nhật có chủ đích |
| Theo khoảng thời gian | Xem mã được tạo hoặc thay đổi trong thời gian cấu hình | Kết quả có thể thay đổi theo thời gian dù PR không đổi |
| Cơ chế tự động của nền tảng | Nền tảng tự xác định mốc theo cấu hình dự án | Cần hiểu quy tắc và xác nhận khi đổi main branch hoặc lịch sử |

Không có một cách duy nhất phù hợp cho mọi dự án. Nhóm cần chọn cách phù hợp với mô hình phát hành, workflow Git và mục tiêu của quality gate.

### 3.2. Baseline sai làm sai lệch phạm vi

Một số tình huống thường gặp:

- Hệ thống phân tích coi **master** là nhánh chính trong khi repository đã chuyển sang **main**.
- PR so sánh với nhánh đích không đúng.
- Pipeline checkout shallow clone và thiếu merge base.
- Branch analysis không nhận được thông tin SCM cần thiết.
- Release baseline chưa được cập nhật sau khi phát hành.
- Cấu hình New Code thay đổi giữa các lần phân tích mà không ghi nhận.

Khi baseline sai, issue mới có thể bị nhận diện thành issue cũ hoặc ngược lại. Coverage New Code và các metric liên quan cũng có thể thay đổi bất thường.

### 3.3. Giữ baseline ổn định và có dấu vết

Khi thay đổi baseline, cần ghi nhận:

- Mốc cũ và mốc mới.
- Lý do thay đổi.
- Project và branch bị ảnh hưởng.
- Thời điểm hiệu lực.
- Người phê duyệt.
- Cách thay đổi ảnh hưởng đến issue và metric lịch sử.

Không nên thay baseline chỉ để làm gate Passed. Nếu thay đổi là cần thiết vì dự án phát hành phiên bản mới hoặc đổi nhánh chính, hãy ghi rõ để người đọc hiểu sự thay đổi trong báo cáo.

## 4. Issue cũ được xử lý như thế nào khi chỉnh sửa mã?

Khi một PR sửa phần mã đang có issue, kết quả phân tích có thể thay đổi theo nhiều cách.

### 4.1. Issue được khắc phục

Nếu thay đổi loại bỏ nguyên nhân của issue, lần phân tích mới có thể nhận diện issue đã được giải quyết. Công cụ có thể chuyển issue sang Resolved hoặc trạng thái tương đương.

Ví dụ: một hàm cũ bắt ngoại lệ rồi bỏ qua. PR bổ sung ghi nhận lỗi và trả trạng thái phù hợp. Scanner phân tích commit mới, không còn phát hiện rule tương ứng. Issue cũ được đánh dấu đã xử lý theo vòng đời của nền tảng.

### 4.2. Issue cũ vẫn tồn tại

Nếu PR chỉ thay đổi một phần khác của hàm mà không khắc phục vị trí gây issue, cảnh báo cũ có thể tiếp tục tồn tại. Việc sửa một tệp không đồng nghĩa tất cả issue trong tệp đã được xử lý.

Không nên đóng issue chỉ vì file đã xuất hiện trong PR. Cần kiểm tra đúng vị trí, rule và bằng chứng ở revision mới.

### 4.3. Issue cũ bị di chuyển

Refactor có thể di chuyển logic sang hàm hoặc tệp khác. Công cụ có thể nhận diện issue tương ứng ở vị trí mới, hoặc coi đó là phát hiện mới nếu không theo dõi được fingerprint hay lịch sử SCM.

Khi di chuyển mã:

- Kiểm tra issue cũ và phát hiện mới có cùng nguyên nhân không.
- Xác nhận công cụ có nhận diện rename/move không.
- Giữ liên kết ticket hoặc issue gốc.
- Chạy phân tích trên revision mới.
- Không đóng issue cũ cho đến khi xác nhận vấn đề đã được xử lý hoặc chuyển vị trí có chủ đích.

### 4.4. Issue mới xuất hiện trong phần sửa

Một PR sửa issue cũ có thể vô tình đưa vào một vấn đề mới, ví dụ thêm điều kiện phức tạp, bỏ qua một trường hợp lỗi hoặc tạo duplication. Vì các dòng thay đổi có thể thuộc New Code, quality gate có thể phát hiện vấn đề này ngay trong PR.

Đó là phản hồi có ích: việc sửa nợ kỹ thuật vẫn cần đáp ứng tiêu chuẩn chất lượng hiện tại.

## 5. Metric có thể thay đổi khi sửa mã cũ

Không chỉ issue, các metric cũng có thể thay đổi khi developer chỉnh sửa mã hiện hữu. Cần phân biệt metric trên New Code với metric toàn bộ codebase.

### 5.1. Coverage

Nếu sửa dòng logic cũ, công cụ có thể xem dòng sau sửa là New Code. Khi đó, coverage New Code phản ánh test đã chạy qua phần thay đổi này hay chưa.

Ví dụ, developer sửa điều kiện tính số tiền hoàn nhưng chỉ chạy test cho trường hợp thông thường. Test có thể chưa bao phủ nhánh số tiền bằng 0 hoặc số tiền đã hoàn một phần. Coverage New Code có thể giảm hoặc không đạt ngưỡng dù coverage tổng thể của dự án vẫn cao.

Cách xử lý:

1. Xác định chính xác dòng thay đổi và nhánh liên quan.
2. Bổ sung test cho hành vi trước và sau sửa.
3. Kiểm tra assertion xác minh kết quả nghiệp vụ.
4. Tạo coverage report từ đúng commit.
5. Xác nhận scanner nhập report và tính New Code coverage theo baseline hiện tại.

Coverage không chứng minh test đầy đủ, nên vẫn cần xem các trường hợp biên và lỗi phụ thuộc.

### 5.2. Duplication

Khi sửa một đoạn mã cũ, developer có thể sao chép logic từ nơi khác hoặc đưa phần xử lý chung vào nhiều nhánh. Duplication của New Code có thể tăng dù toàn bộ codebase chỉ thay đổi một phần nhỏ.

Ngược lại, nếu PR gom các đoạn lặp có cùng ý nghĩa vào một hàm dùng chung, duplication tổng thể có thể giảm. Cần kiểm tra abstraction có phù hợp về trách nhiệm và vòng đời thay đổi hay không.

Không nên gộp các đoạn mã chỉ vì chúng giống cú pháp. Nếu hai đoạn có ý nghĩa nghiệp vụ khác nhau và sẽ thay đổi độc lập, trừu tượng hóa có thể tạo coupling không cần thiết.

### 5.3. Complexity

Sửa một hàm cũ có thể làm complexity tăng hoặc giảm:

- Thêm nhiều nhánh xử lý ngoại lệ có thể làm complexity tăng.
- Tách các trách nhiệm rõ ràng có thể giảm complexity của hàm chính.
- Xóa nhánh không còn cần thiết có thể làm complexity giảm.
- Chuyển logic sang hàm khác có thể làm chỉ số phân bổ lại giữa các hàm.

Cần xem loại complexity mà công cụ đo, ví dụ cyclomatic hoặc cognitive complexity. Không nên chỉ nhìn tổng số của tệp mà bỏ qua hàm mới được tạo và luồng gọi giữa các thành phần.

### 5.4. Issue count và chất lượng tổng thể

Một PR sửa nhiều issue cũ có thể làm tổng issue giảm, trong khi số dòng New Code tăng. Một PR khác chỉ sửa một dòng nhưng tạo thêm issue mới. Vì vậy, hãy xem đồng thời:

- Issue mới trên New Code.
- Issue được xử lý hoặc đóng.
- Issue còn tồn tại trên overall code.
- Coverage, duplication và complexity.
- Phạm vi thay đổi và tác động nghiệp vụ.

Không nên coi số lượng issue giảm là bằng chứng duy nhất cho chất lượng được cải thiện. Cần xác nhận test, hành vi và metric liên quan.

## 6. Ví dụ: sửa hàm tính hoàn tiền đã tồn tại lâu

Giả sử **refund-service.ts** có hàm tính số tiền được hoàn từ nhiều năm trước. Một issue cũ chỉ ra hàm không xử lý đúng trường hợp số tiền đã hoàn trước đó.

PR hiện tại sửa điều kiện và bổ sung test.

### Trước khi sửa

~~~typescript
function refundableAmount(paid: number, refunded: number): number {
  if (refunded > paid) {
    return 0;
  }
  return paid - refunded;
}
~~~

Giả sử logic cũ chưa xử lý trường hợp giá trị âm hoặc dữ liệu không hợp lệ. Rule hoặc test hiện tại phát hiện rủi ro này.

### Sau khi sửa

~~~typescript
function refundableAmount(paid: number, refunded: number): number {
  if (!Number.isFinite(paid) || !Number.isFinite(refunded)) {
    throw new Error("Invalid refund amount");
  }

  if (paid < 0 || refunded < 0 || refunded > paid) {
    return 0;
  }

  return paid - refunded;
}
~~~

Đây là ví dụ minh họa đơn giản; xử lý thực tế còn phụ thuộc quy tắc tiền tệ, kiểu dữ liệu và hợp đồng nghiệp vụ của hệ thống.

### Cách hệ thống có thể đánh giá

| Thành phần | Trước PR | Sau PR |
|---|---|---|
| Legacy issue | Issue về dữ liệu không hợp lệ đang mở | Có thể được Resolved nếu phân tích xác nhận đã sửa |
| New Code | Chưa có phần thay đổi | Các dòng thêm/sửa có thể thuộc New Code |
| Coverage | Test cũ chỉ kiểm tra trường hợp thường | Cần test cho dữ liệu không hợp lệ và giá trị biên |
| Complexity | Hàm đơn giản nhưng thiếu xử lý | Có thể tăng do thêm nhánh; cần đánh giá cấu trúc |
| Quality gate | Không áp dụng cho PR chưa có | Đánh giá các điều kiện New Code theo baseline |

Một bộ test có thể kiểm tra:

~~~typescript
describe("refundableAmount", () => {
  it("returns the remaining refundable amount", () => {
    expect(refundableAmount(100, 30)).toBe(70);
  });

  it("returns zero when the previous refund exceeds payment", () => {
    expect(refundableAmount(100, 120)).toBe(0);
  });

  it("rejects non-finite values", () => {
    expect(() => refundableAmount(Number.NaN, 0)).toThrow();
  });
});
~~~

Sau khi CI chạy, nhóm cần xác nhận:

- Scanner phân tích đúng commit của PR.
- Baseline so sánh đúng với nhánh đích.
- Issue cũ đã chuyển trạng thái dựa trên kết quả phân tích mới.
- Coverage report thuộc đúng revision.
- New Code coverage đạt điều kiện theo chính sách.
- Complexity và duplication không tạo vấn đề mới.
- Test xác minh đúng hành vi mong đợi.

Nếu quality gate Failed vì coverage New Code thấp, đó có thể là tín hiệu phần sửa chưa có đủ test. Không nên đổi baseline hoặc loại trừ hàm chỉ để PR đạt gate.

## 7. Cách sửa mã cũ mà vẫn kiểm soát phạm vi thay đổi

Khi chạm vào mã cũ, nhóm thường muốn cải thiện thêm các vấn đề gần kề. Tuy nhiên, mở rộng phạm vi quá nhiều có thể làm PR khó review và tăng rủi ro hồi quy.

Một cách làm có kiểm soát:

1. Xác định issue hoặc hành vi cần sửa.
2. Đọc các test hiện có và bổ sung test tái hiện vấn đề.
3. Thực hiện thay đổi tối thiểu để khắc phục nguyên nhân.
4. Xem các cảnh báo khác nằm trực tiếp trong phần mã đã sửa.
5. Chỉ refactor thêm khi giúp sửa an toàn hoặc làm rõ trách nhiệm.
6. Tạo ticket riêng cho nợ kỹ thuật ngoài phạm vi.
7. Chạy test và phân tích lại trên revision mới.

Cách tiếp cận này không cấm cải thiện mã cũ. Nó giúp nhóm ưu tiên những thay đổi liên quan trực tiếp, giữ diff dễ hiểu và có bằng chứng cho từng hành động.

### 7.1. Áp dụng nguyên tắc cải thiện khi chạm tới mã

Khi sửa một phần mã cũ, có thể xử lý thêm issue nhỏ nếu:

- Nằm trong cùng vùng thay đổi.
- Có thể sửa an toàn.
- Có test bảo vệ hành vi.
- Không làm PR phình to hoặc thay đổi trách nhiệm ngoài mục tiêu.
- Có thể xác minh bằng phân tích và review.

Nếu một issue cũ nằm ở khu vực khác hoặc cần refactor lớn, hãy ghi nhận và lên kế hoạch riêng. Không nên mở rộng PR đến mức khó xác định thay đổi nào gây ra kết quả test hoặc metric.

### 7.2. Hạn chế diff nhiễu

Các thay đổi định dạng toàn tệp hoặc di chuyển nhiều dòng không liên quan có thể làm công cụ nhận diện quá nhiều New Code. Hãy:

- Chạy formatter theo cấu hình thống nhất trước khi bắt đầu hoặc tách commit format riêng khi phù hợp.
- Tránh đổi line ending hoặc encoding ngoài ý muốn.
- Tách refactor diện rộng khỏi sửa lỗi nghiệp vụ nếu điều đó giúp review rõ hơn.
- Kiểm tra diff và thống kê dòng thêm, sửa, xóa.
- Xác nhận SCM nhận diện rename/move đúng.

Nếu công cụ phân tích dùng blame hoặc diff để nhận diện New Code, lịch sử SCM đầy đủ giúp giữ phạm vi chính xác hơn.

## 8. Khi nào sửa mã cũ làm thay đổi New Code ngoài dự kiến?

### 8.1. Reformat toàn bộ tệp

Một thao tác định dạng có thể tạo diff lớn dù logic không thay đổi. Nếu hệ thống nhận diện mọi dòng thay đổi là New Code, coverage hoặc issue trên phạm vi này có thể thay đổi mạnh.

Cách xử lý là tách commit format khỏi commit logic khi phù hợp, giữ formatter thống nhất và xem lại diff trước khi gửi PR.

### 8.2. Đổi tên hoặc di chuyển tệp

Một số công cụ quản lý phiên bản nhận diện rename và giữ được lịch sử blame. Một số công cụ phân tích có thể không theo dõi được quan hệ này trong mọi trường hợp. Khi đó, phần mã di chuyển có thể bị xem là mới.

Kiểm tra SCM metadata, cấu hình scanner và cách nền tảng xử lý file move. Không nên tự giả định issue cũ sẽ luôn được giữ nguyên định danh sau khi đổi tệp.

### 8.3. Thiếu lịch sử Git

Shallow clone hoặc checkout thiếu commit tham chiếu có thể làm công cụ không xác định đúng diff, blame hoặc merge base. Kết quả là nhiều dòng cũ có thể bị đánh dấu là mới hoặc New Code không được tính.

Nếu phạm vi New Code bất thường, kiểm tra fetch depth, target branch, merge base và metadata revision trước khi sửa rule hoặc gate.

### 8.4. Thay đổi baseline hoặc main branch

Đổi main branch, release baseline hoặc định nghĩa New Code có thể khiến nhiều issue cũ được xem lại trong phạm vi mới. Đây là thay đổi cấu hình, không nhất thiết là thay đổi chất lượng mã.

Ghi nhận mốc cũ, mốc mới và thời điểm hiệu lực để phân biệt biến động do cấu hình với biến động do code.

## 9. Quality Gate nên kiểm soát mã mới và quản lý nợ kỹ thuật cũ ra sao?

Một chính sách phổ biến là yêu cầu phần New Code đáp ứng tiêu chí chất lượng, đồng thời theo dõi overall code để lập kế hoạch cải thiện.

Ví dụ, gate cho PR có thể yêu cầu:

- Không tạo issue mới thuộc mức nghiêm trọng đã quy định.
- Coverage của New Code đạt ngưỡng đã thống nhất.
- Duplication của New Code không vượt giới hạn.
- Không có vulnerability mới chưa xử lý.
- Dữ liệu phân tích và coverage phải hợp lệ.

Trong khi đó, dashboard overall code theo dõi:

- Tổng số issue cũ còn mở.
- Coverage của toàn bộ dự án.
- Xu hướng duplication và complexity.
- Issue aging và khu vực có nợ kỹ thuật cao.
- Kế hoạch giảm nợ kỹ thuật theo module.

### 9.1. Không dùng New Code gate để bỏ quên mã cũ

Gate tập trung vào thay đổi mới giúp tránh buộc mỗi PR giải quyết toàn bộ nợ kỹ thuật. Tuy nhiên, nếu nhóm không có backlog và lộ trình cho issue cũ, chất lượng tổng thể có thể không cải thiện.

Có thể duy trì hai luồng công việc:

- **PR quality:** kiểm soát vấn đề do thay đổi hiện tại đưa vào hoặc làm lộ rõ.
- **Legacy improvement:** xử lý issue cũ theo rủi ro, tần suất thay đổi, tác động và chi phí bảo trì.

Khi một PR sửa issue cũ, phần thay đổi có thể chịu New Code gate. Điều này tạo động lực để sửa nợ kỹ thuật theo tiêu chuẩn hiện tại, đồng thời vẫn cho phép theo dõi issue cũ chưa được chạm tới.

### 9.2. Không nới gate để hợp thức hóa phần sửa

Nếu một PR sửa mã cũ nhưng New Code gate không đạt, hãy xem điều kiện cụ thể:

- Coverage thấp vì chưa có test cho dòng vừa sửa?
- Complexity tăng do thêm nhiều nhánh?
- Duplication tăng vì sao chép logic?
- Có issue mới xuất hiện trong phần thay đổi?
- Dữ liệu coverage thiếu hoặc baseline sai?

Sửa nguyên nhân tương ứng và chạy lại phân tích. Chỉ điều chỉnh gate khi chính sách không còn phù hợp và có quyết định được ghi nhận, không phải để che một kết quả thất bại riêng lẻ.

## 10. Quy trình thực tế cho PR sửa mã cũ

Trước khi bắt đầu:

1. Xác định issue cũ, hành vi sai hoặc metric cần cải thiện.
2. Ghi nhận project, branch, commit và analysis hiện tại.
3. Kiểm tra baseline và phạm vi New Code.
4. Xác định test cần có để bảo vệ hành vi.

Trong khi thực hiện:

1. Tạo test tái hiện vấn đề nếu phù hợp.
2. Sửa nguyên nhân gốc.
3. Giữ diff tập trung và tránh thay đổi định dạng không liên quan.
4. Xem xét issue khác nằm trực tiếp trong phần mã đã sửa.
5. Ghi lại quyết định nếu chưa xử lý một cảnh báo liên quan.

Sau khi thực hiện:

1. Chạy test trên revision mới.
2. Tạo coverage report từ đúng revision.
3. Chạy scanner với đúng project và PR metadata.
4. Xác nhận analysis hoàn tất và New Code được tính đúng.
5. Kiểm tra issue cũ, issue mới, coverage, duplication và complexity.
6. Đọc điều kiện quality gate và xử lý nguyên nhân thất bại.
7. Cập nhật ticket với liên kết PR và bằng chứng mới.

## 11. Checklist khi sửa mã cũ

Trước khi merge một PR có thay đổi legacy code, hãy kiểm tra:

- [ ] Đã xác định issue cũ hoặc hành vi cần sửa.
- [ ] Đã xác nhận đúng project, branch, target branch và commit SHA.
- [ ] Đã hiểu cách nền tảng định nghĩa New Code và baseline.
- [ ] Diff phản ánh đúng phần mã thay đổi, không bị nhiễu bởi format hoặc line ending.
- [ ] Issue cũ được kiểm tra lại trên revision mới.
- [ ] Issue chưa sửa vẫn được giữ theo dõi và có lý do nếu hoãn.
- [ ] Các dòng được thêm hoặc sửa có test phù hợp.
- [ ] Coverage report thuộc đúng commit và scope.
- [ ] Duplication và complexity được đọc trong ngữ cảnh thay đổi.
- [ ] Không có issue mới nghiêm trọng do phần sửa đưa vào.
- [ ] Rename/move và lịch sử SCM được nhận diện đúng nếu có.
- [ ] Quality gate được đánh giá bằng dữ liệu hợp lệ.
- [ ] Nợ kỹ thuật ngoài phạm vi được ghi nhận thành công việc riêng.

## Kết luận

Sửa mã cũ có thể đưa các dòng được thêm hoặc chỉnh sửa vào phạm vi New Code, tùy cách công cụ xác định baseline và thay đổi SCM. Điều đó giúp phần sửa nợ kỹ thuật chịu cùng tiêu chuẩn kiểm soát như mã mới: issue được xem xét lại, coverage cần có test phù hợp và metric có thể thay đổi theo diff. Nhóm cần hiểu rõ baseline, giữ lịch sử SCM đầy đủ, tránh diff nhiễu, xác minh trạng thái issue trên revision mới và quản lý phần nợ kỹ thuật chưa chạm tới bằng backlog riêng. Khi phân biệt rõ New Code với overall code, nhóm có thể cải thiện mã cũ từng bước mà vẫn giữ quality gate có ý nghĩa và kết quả phân tích có thể truy vết.
