# Phân biệt test case, test suite, test run, test result và defect

Trong vận hành kiểm thử, năm thuật ngữ **test case**, **test suite**, **test run**, **test result** và **defect** thường xuất hiện cùng nhau. Chúng liên kết với nhau trong một đợt kiểm thử nhưng đại diện cho những đối tượng khác nhau. Nếu dùng lẫn lộn, nhóm dễ lập kế hoạch sai, ghi nhận kết quả thiếu ngữ cảnh, tạo defect không đủ bằng chứng hoặc không thể tái lập một lần chạy trong CI/CD.

Có thể nhớ nhanh bằng năm câu hỏi:

- **Test case:** Cần kiểm tra điều gì và kết quả mong đợi là gì?
- **Test suite:** Những test case nào được gom lại cho một mục đích kiểm thử?
- **Test run:** Bộ kiểm thử hoặc tập test case đó đã được chạy trong điều kiện cụ thể nào?
- **Test result:** Một test case cho kết quả gì trong lần chạy đó?
- **Defect:** Sai lệch nào đã được ghi nhận để điều tra, sửa và xác minh?

## 1. Test case — ca kiểm thử

**Test case** mô tả một điều kiện hoặc hành vi có thể kiểm chứng. Nó xác định mục tiêu kiểm thử, điều kiện ban đầu, dữ liệu đầu vào, các bước thực hiện và kết quả mong đợi. Test case trả lời câu hỏi *cần kiểm tra điều gì*; bản thân nó chưa chứng minh rằng phần mềm đã được chạy hay đã đạt yêu cầu.

Một test case có chất lượng thường có:

- **ID và tên:** định danh ổn định, diễn đạt ngắn gọn hành vi cần kiểm tra.
- **Mục tiêu hoặc yêu cầu liên quan:** cho biết vì sao cần kiểm thử và hỗ trợ truy vết phạm vi.
- **Preconditions:** trạng thái hệ thống, tài khoản, quyền hoặc dữ liệu phải có trước khi chạy.
- **Test data:** dữ liệu đầu vào cần thiết, kèm cách tạo hoặc khôi phục dữ liệu nếu có.
- **Steps:** thao tác hoặc lời gọi cần thực hiện theo thứ tự.
- **Expected result:** kết quả quan sát được, đủ cụ thể để người hoặc công cụ tự động xác định đạt hay không đạt.
- **Thông tin quản lý:** mức ưu tiên, loại kiểm thử, trạng thái duy trì và phiên bản nếu quy trình cần theo dõi.

Ví dụ, `TC-LOGIN-007` kiểm tra đăng nhập bằng mật khẩu sai: người dùng đang hoạt động, nhập đúng tên tài khoản nhưng mật khẩu không đúng, sau đó gửi biểu mẫu đăng nhập. Kết quả mong đợi là hệ thống từ chối đăng nhập và hiển thị thông báo lỗi theo yêu cầu; phiên đăng nhập không được tạo.

Test case nên có mục tiêu rõ ràng và kết quả mong đợi có thể quan sát. Nếu một case kiểm tra quá nhiều hành vi không liên quan, khi thất bại sẽ khó xác định phần nào có vấn đề. Ngược lại, chia một hành vi đơn giản thành quá nhiều case nhỏ cũng làm tăng chi phí bảo trì. Hãy chọn mức chi tiết phù hợp với rủi ro và khả năng chẩn đoán lỗi.

## 2. Test suite — bộ kiểm thử

**Test suite** là tập hợp các test case được tổ chức theo một mục đích hoặc phạm vi. Suite giúp nhóm chọn đúng tập kiểm thử cho một hoạt động như smoke test, kiểm thử hồi quy, kiểm thử một tính năng hoặc xác nhận một yêu cầu phát hành.

Ví dụ, suite `AUTH-REGRESSION` có thể gồm các case về đăng nhập thành công, mật khẩu sai, khóa tài khoản, đăng xuất, hết hạn phiên và đặt lại mật khẩu. Suite có thể được tổ chức bằng thư mục, nhãn, truy vấn hoặc cấu hình trong công cụ quản lý kiểm thử.

Khi thiết kế suite, cần làm rõ:

- **Mục đích:** suite dùng cho smoke test, regression hay một phạm vi chức năng cụ thể?
- **Phạm vi:** case nào được đưa vào, case nào nằm ngoài phạm vi?
- **Điều kiện chạy:** môi trường, dịch vụ phụ thuộc, dữ liệu hoặc quyền truy cập nào cần sẵn sàng?
- **Tiêu chí hoàn tất:** cần chạy toàn bộ case hay chỉ tập con theo nhãn, và điều kiện nào được xem là đủ để kết thúc?
- **Cách duy trì:** ai chịu trách nhiệm cập nhật suite khi yêu cầu, tính năng hoặc cấu trúc test thay đổi?

Một test case có thể thuộc nhiều suite. Chẳng hạn, case đăng nhập thành công có thể nằm trong cả suite smoke và suite hồi quy. Việc thêm case vào suite chỉ thay đổi cách tổ chức và lựa chọn kiểm thử; nó không tạo ra kết quả chạy mới.

## 3. Test run — lần chạy kiểm thử

**Test run** là một phiên thực thi cụ thể của một suite hoặc một tập test case đã chọn. Run gắn việc thực thi với một ngữ cảnh có thể truy vết, vì cùng một test case có thể cho kết quả khác nhau giữa các bản build, môi trường hoặc cấu hình.

Thông tin quan trọng của một run thường gồm:

- ID của run và thời điểm bắt đầu, kết thúc.
- Suite hoặc danh sách test case được chọn, cùng phiên bản hoặc cấu hình lựa chọn.
- Bản build, commit hoặc phiên bản ứng dụng được kiểm thử.
- Môi trường, cấu hình, trình duyệt, thiết bị và dịch vụ phụ thuộc có liên quan.
- Phiên bản dữ liệu kiểm thử hoặc cách chuẩn bị dữ liệu; không ghi bí mật như mật khẩu hay token vào log.
- Người thực hiện hoặc pipeline/job đã khởi chạy run.

Ví dụ, `RUN-2026-12-11-RC1-04` là lần chạy suite `AUTH-REGRESSION` trên bản phát hành ứng viên `rc1` tại môi trường staging. Nếu suite được chạy lại sau khi sửa lỗi, lần chạy sau phải có run ID riêng. Nhờ vậy, nhóm có thể so sánh kết quả trước và sau thay đổi mà không làm mất lịch sử.

Một pipeline CI có thể tạo test run tự động mỗi khi có pull request, build nightly hoặc bản phát hành mới. Một run cũng có thể chỉ chạy một phần suite, chẳng hạn các case smoke để phản hồi nhanh. Vì vậy, tên suite không đủ để xác định một lần thực thi; cần có run ID và ngữ cảnh chạy.

## 4. Test result — kết quả kiểm thử

**Test result** ghi nhận kết quả của một test case trong một test run cụ thể. Nó trả lời câu hỏi *case này đã cho kết quả gì trong lần chạy này*. Một test case không có một kết quả duy nhất cho mọi thời điểm: nó có thể pass trên build này và fail trên build khác.

Các trạng thái thường gặp gồm:

| Trạng thái | Ý nghĩa vận hành |
|---|---|
| `Passed` | Kết quả thực tế đáp ứng kết quả mong đợi. |
| `Failed` | Kết quả thực tế không đáp ứng kết quả mong đợi hoặc có assertion thất bại. |
| `Blocked` | Không thể thực hiện hoặc kết luận vì thiếu điều kiện, dữ liệu hay dịch vụ phụ thuộc. |
| `Skipped` | Case được chủ động bỏ qua theo quy tắc hoặc quyết định đã ghi nhận. |
| `Not run` | Case thuộc phạm vi dự kiến nhưng chưa được thực thi. |
| `Inconclusive` | Có thực thi nhưng bằng chứng chưa đủ để kết luận đạt hay không đạt. |

Tên và quy tắc chuyển trạng thái có thể khác nhau giữa các công cụ. Nhóm cần thống nhất định nghĩa để báo cáo không diễn giải sai. Ví dụ, `Blocked` không nên bị tính như `Passed`; `Skipped` cũng cần lý do và người hoặc quy tắc quyết định.

Một result hữu ích cần giữ lại ít nhất:

- ID test case, ID test run và lần thử (nếu hệ thống có retry/attempt).
- Trạng thái, thời điểm thực thi và người hoặc agent thực hiện.
- Kết quả thực tế đối chiếu với expected result.
- Log, ảnh chụp, báo cáo, trace hoặc request/response cần thiết để tái hiện vấn đề.
- Thông tin bản build và môi trường, hoặc liên kết tới metadata của run chứa các thông tin đó.

**Failed không đồng nghĩa chắc chắn có defect trong sản phẩm.** Assertion có thể thất bại vì lỗi sản phẩm, nhưng cũng có thể do dữ liệu sai, môi trường không sẵn sàng, cấu hình không đúng, script tự động lỗi hoặc test không ổn định. Result ghi nhận điều đã quan sát; bước phân tích và phân loại mới xác định nguyên nhân.

## 5. Defect — lỗi được ghi nhận

**Defect** là bản ghi theo dõi một sai lệch trong sản phẩm hoặc artefact liên quan so với yêu cầu, thiết kế hay hành vi được chấp nhận. Trong quy trình kiểm thử, defect thường được tạo sau khi phân tích một kết quả bất thường và xác định rằng cần điều tra hoặc sửa lỗi. Tùy quy trình, bản ghi mới có thể ở trạng thái nghi ngờ/chờ phân loại trước khi được xác nhận.

Một defect đủ hữu ích để xử lý thường có:

- **ID, tiêu đề và mô tả:** tóm tắt chính xác hành vi sai lệch.
- **Điều kiện và bước tái hiện:** dữ liệu, tài khoản, thao tác hoặc request cần thiết.
- **Expected và actual:** hệ thống đáng lẽ phải làm gì và thực tế đã làm gì.
- **Mức độ ảnh hưởng (severity) và độ ưu tiên xử lý (priority):** phân biệt mức tác động kỹ thuật/người dùng với thứ tự công việc.
- **Phạm vi bị ảnh hưởng:** build, phiên bản, môi trường, nền tảng hoặc chức năng.
- **Bằng chứng:** liên kết tới test result, test run, log, ảnh, trace hoặc báo cáo liên quan.
- **Người phụ trách và trạng thái:** hỗ trợ theo dõi từ lúc tiếp nhận đến khi xác minh bản sửa.

Defect có vòng đời riêng, ví dụ: mới tạo, đang phân loại, đã xác nhận, đang sửa, chờ kiểm thử lại, đã đóng hoặc mở lại. Tên trạng thái cụ thể tùy công cụ và quy trình. Khi bản sửa được đưa vào build mới, tester cần chạy lại case liên quan trong một run mới. Nếu kết quả đạt và bằng chứng đáp ứng tiêu chí đóng, defect mới được đóng theo quy trình.

Không nên tạo một defect sản phẩm cho mọi lần `Failed`. Nếu nguyên nhân là môi trường hoặc dịch vụ kiểm thử, hãy ghi nhận sự cố môi trường; nếu lỗi nằm trong test script, hãy tạo công việc sửa automation; nếu dữ liệu không hợp lệ, hãy sửa bước chuẩn bị dữ liệu. Nếu chưa rõ nguyên nhân, giữ kết quả ở trạng thái cần phân tích và ghi lại bằng chứng. Việc phân loại đúng giúp báo cáo chất lượng phản ánh tình trạng sản phẩm thay vì trộn lẫn lỗi sản phẩm với vấn đề vận hành.

## 6. Quan hệ giữa năm đối tượng

Các đối tượng thường nối với nhau theo luồng sau:

```mermaid
flowchart LR
    REQ[Requirement / tiêu chí chấp nhận] --> TC[Test case]
    TC -->|được gom vào| TS[Test suite]
    TS -->|được chọn để thực thi| RUN[Test run]
    RUN -->|ghi nhận theo từng case| RES[Test result]
    RES -->|phân tích và xác nhận sai lệch| DEF[Defect]
    DEF -->|bản sửa được kiểm tra lại trong| RUN2[Test run tiếp theo]
```

Luồng này thể hiện quan hệ phổ biến, không phải lúc nào cũng là quan hệ một-một:

- Một yêu cầu có thể được kiểm tra bởi nhiều test case; một case cũng có thể hỗ trợ xác minh nhiều yêu cầu liên quan.
- Một test case có thể nằm trong nhiều suite.
- Một suite có thể được chạy nhiều lần; mỗi run có thể chọn toàn bộ suite hoặc một tập con.
- Mỗi lần thực thi tạo result gắn với case và run. Nếu có retry, cần phân biệt lần thử để không làm mất dấu lần thất bại ban đầu.
- Một defect có thể liên kết tới nhiều result nếu nhiều lần chạy cùng tái hiện một lỗi. Một result cũng có thể dẫn tới nhiều defect nếu phát hiện nhiều sai lệch độc lập.
- Không phải result nào cũng dẫn đến defect; result `Passed` thường không cần defect, còn result `Failed` cần được phân tích trước khi quyết định tạo defect.

Bảng sau giúp xác định đúng đối tượng khi trao đổi hoặc ghi nhận trong công cụ:

| Đối tượng | Đơn vị được quản lý | Câu hỏi chính | Ví dụ định danh |
|---|---|---|---|
| Test case | Đặc tả một hành vi cần kiểm chứng | Cần kiểm tra gì? | `TC-LOGIN-007` |
| Test suite | Nhóm các test case | Chạy tập nào và vì sao? | `AUTH-REGRESSION` |
| Test run | Một lần thực thi trong ngữ cảnh cụ thể | Đã chạy ở đâu, trên build nào, khi nào? | `RUN-2026-12-11-RC1-04` |
| Test result | Kết quả của một case trong một run/attempt | Case đã cho kết quả gì? | `TC-LOGIN-007` trong `RUN-...`: `Failed` |
| Defect | Bản ghi sai lệch cần điều tra hoặc sửa | Cần sửa vấn đề nào? | `DEF-2381` |

## 7. Ví dụ xuyên suốt: kiểm thử đăng nhập

Giả sử yêu cầu sản phẩm quy định rằng người dùng đang hoạt động nhập sai mật khẩu phải bị từ chối đăng nhập và nhận thông báo phù hợp.

1. **Tạo test case:** `TC-LOGIN-007` mô tả điều kiện tài khoản đang hoạt động, dữ liệu mật khẩu sai, thao tác gửi biểu mẫu và expected result là không tạo phiên đăng nhập, đồng thời hiển thị thông báo theo yêu cầu.
2. **Tổ chức test suite:** đưa case này vào `AUTH-REGRESSION` cùng các case về đăng nhập thành công, đăng xuất, hết hạn phiên và đặt lại mật khẩu.
3. **Tạo test run:** pipeline phát hành chạy suite trên build `rc1` tại staging và tạo `RUN-2026-12-11-RC1-04`. Metadata của run ghi lại commit, cấu hình, môi trường và phiên bản dữ liệu kiểm thử.
4. **Ghi test result:** khi chạy `TC-LOGIN-007`, hệ thống trả mã lỗi máy chủ thay vì thông báo dự kiến. Result của case trong run này được ghi là `Failed`, kèm log và thời điểm xảy ra.
5. **Phân tích và tạo defect:** tester xác minh dữ liệu và môi trường hợp lệ, tái hiện được sai lệch trên cùng build, rồi tạo `DEF-2381`. Defect liên kết với result và run, ghi rõ expected, actual, bước tái hiện và bằng chứng.
6. **Kiểm tra bản sửa:** sau khi có build mới, pipeline tạo run mới. Tester chạy lại case và các case hồi quy liên quan. Result mới là `Passed` nếu hành vi đã đúng; defect được đóng khi đáp ứng tiêu chí xác minh.

Trong ví dụ này, `TC-LOGIN-007` vẫn là cùng một test case qua các lần chạy. `AUTH-REGRESSION` vẫn là suite được duy trì. Mỗi lần thực thi có run riêng, mỗi lần thực thi case có result riêng, còn `DEF-2381` là hồ sơ theo dõi sai lệch và bản sửa. Nhờ tách riêng các đối tượng, nhóm có thể trả lời chính xác lỗi xuất hiện ở build nào, trong môi trường nào, được phát hiện bởi case nào và đã được xác minh lại ra sao.

## 8. Áp dụng trong vận hành và CI/CD

Để kết quả kiểm thử có thể tái lập và truy vết, nhóm nên duy trì quy trình nhất quán:

1. **Chuẩn bị case và suite:** liên kết case với yêu cầu, làm rõ expected result, dữ liệu và điều kiện tiên quyết; rà soát suite theo mục tiêu của từng giai đoạn.
2. **Chuẩn bị run:** xác định build/commit, môi trường, cấu hình, dữ liệu, dịch vụ phụ thuộc và tập case sẽ chạy. Ghi nhận các phiên bản cần thiết để tái lập.
3. **Thực thi và ghi result:** cập nhật trạng thái theo từng case; lưu log và bằng chứng ngay khi có sự kiện. Với test tự động, giữ liên kết giữa pipeline job, run ID và báo cáo kết quả.
4. **Phân tích thất bại:** kiểm tra bước tái hiện, expected/actual, dữ liệu, môi trường và script. Phân loại lỗi sản phẩm, lỗi môi trường, lỗi dữ liệu, lỗi automation hoặc kết quả không ổn định.
5. **Theo dõi defect và kiểm thử lại:** liên kết defect với result gốc; khi có bản sửa, tạo run mới để retest và chạy regression phù hợp. Giữ lại lịch sử trước và sau sửa.
6. **Bảo trì suite:** loại bỏ case lỗi thời sau khi có căn cứ, cập nhật case khi yêu cầu đổi, theo dõi case flaky và chỉ quarantine theo quy tắc có người phụ trách cùng thời hạn xem xét.

Trong CI/CD, smoke suite có thể chạy ở pull request để phát hiện lỗi sớm, regression suite chạy theo lịch hoặc trước phát hành, còn tập kiểm thử chuyên sâu chạy khi phạm vi thay đổi yêu cầu. Mỗi job nên tạo run có thể nhận diện được bằng pipeline ID, commit và môi trường. Báo cáo tổng hợp cần giữ được trạng thái từng case; chỉ nhìn tỷ lệ pass của toàn run sẽ che khuất case bị bỏ qua, bị chặn hoặc thất bại.

Khi xử lý test flaky, hãy giữ riêng kết quả của lần chạy đầu và các lần retry. Một case fail rồi pass khi chạy lại vẫn cần được điều tra; không nên ghi đè lần fail thành pass mà không lưu dấu. Nếu tạm đưa case ra khỏi gate, cần có lý do, người chịu trách nhiệm và kế hoạch xem xét để suite không âm thầm mất phạm vi kiểm thử.

## 9. Những nhầm lẫn cần tránh

- **Gọi test suite là test run:** suite là tập case được tổ chức; run là một lần thực thi cụ thể. Một suite có thể có nhiều run.
- **Coi test case là bằng chứng đã kiểm thử:** case chỉ mô tả cách kiểm tra và kết quả mong đợi. Bằng chứng thực thi nằm trong result và metadata của run.
- **Cho rằng một case chỉ có một result:** result luôn gắn với ngữ cảnh thực thi; cùng case có thể pass ở run này và fail ở run khác.
- **Tạo defect tự động cho mọi trạng thái fail:** cần phân tích nguyên nhân để phân biệt lỗi sản phẩm với vấn đề dữ liệu, môi trường hoặc automation.
- **Đóng defect chỉ vì một lần chạy pass:** cần xác định đúng bản sửa, chạy lại case liên quan và thực hiện regression theo rủi ro.
- **Không lưu ngữ cảnh hoặc bằng chứng:** thiếu build, môi trường, dữ liệu và log khiến kết quả khó tái lập, defect khó xử lý và báo cáo khó kiểm chứng.

Trước khi kết thúc một đợt kiểm thử, hãy kiểm tra rằng mỗi result đều truy ngược được về test case và test run; mỗi defect phát sinh từ kiểm thử đều có liên kết tới bằng chứng phù hợp; và run lưu đủ thông tin về build, môi trường, cấu hình cùng dữ liệu cần thiết. Khi các liên kết này được duy trì, nhóm có thể theo dõi phạm vi đã kiểm tra, hiểu đúng trạng thái chất lượng và xác minh tác động của mỗi thay đổi qua các lần chạy.
