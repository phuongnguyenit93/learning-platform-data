# Mã nguồn tin cậy và mã nguồn chưa được thẩm định

Trong pipeline CI/CD, mã nguồn quyết định những lệnh nào được thực thi, dependency nào được tải, artifact nào được tạo và đôi khi cả secret hoặc quyền nào được sử dụng. Vì vậy, việc phân biệt mã nguồn đã được thẩm định với mã nguồn chưa được thẩm định là một ranh giới tin cậy cốt lõi. Nếu pipeline chạy mã chưa tin cậy trong cùng ngữ cảnh với credential hoặc quyền phát hành, người gửi mã có thể biến hệ thống build thành đường truy cập vào repository, registry hoặc môi trường sản xuất.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, niềm tin đối với mã nguồn phải được xác định theo nguồn gốc, revision, quy trình review, sự kiện kích hoạt và quyền mà job được cấp. Một repository riêng tư, một branch có tên main hay một pull request đã được tạo trong tổ chức không tự động làm cho mọi nội dung bên trong trở nên an toàn. Niềm tin chỉ được nâng lên khi có bằng chứng và kiểm soát phù hợp với hành động sắp thực hiện.

## 1. Mã nguồn tin cậy có nghĩa là gì?

Mã nguồn tin cậy là mã đã đáp ứng các điều kiện kiểm soát cần thiết để được sử dụng trong một ngữ cảnh cụ thể. Các điều kiện thường bao gồm:

- Xác định được repository, tác giả hoặc danh tính hệ thống đã tạo thay đổi.
- Xác định được revision bất biến, chẳng hạn commit SHA, thay vì chỉ dựa vào tên branch hoặc tag có thể thay đổi.
- Thay đổi đã qua quy trình review và phê duyệt phù hợp với mức độ nhạy cảm.
- Workflow, script build và cấu hình có khả năng thực thi đã được kiểm tra.
- Các kiểm tra bắt buộc đã chạy và kết quả được gắn với đúng commit.
- Quyền sử dụng mã trong bước tiếp theo đã được giới hạn theo chính sách.

Mã nguồn chưa được thẩm định là mã chưa có đủ bằng chứng để nhận những quyền tương ứng. Ví dụ gồm pull request từ fork, commit mới chưa review, script được tải từ URL, nội dung do người dùng nhập, artifact không rõ nguồn gốc hoặc dependency chưa được phê duyệt.

Không nên xem hai nhóm này như nhãn cố định gắn vĩnh viễn vào một repository. Cùng một commit có thể được phép chạy trong job kiểm thử cô lập nhưng chưa đủ điều kiện để chạy trong job phát hành có quyền ghi registry. Một thay đổi đã được review cũng có thể mất tính tin cậy nếu dependency hoặc action được tải về sau đó không được kiểm soát.

**Niềm tin luôn gắn với mục đích sử dụng và quyền được cấp.** Câu hỏi đúng không chỉ là “mã này có đáng tin không?”, mà còn là “bằng chứng nào cho phép mã này chạy trong môi trường nào, với quyền gì và trong bao lâu?”.

## 2. Những nguồn mã có mức độ tin cậy khác nhau

| Nguồn đầu vào | Rủi ro cần xem xét | Cách xử lý cơ bản |
|---|---|---|
| Commit trên branch phát hành được bảo vệ | Quyền bypass, tài khoản bị chiếm, thay đổi workflow chưa được review | Xác minh branch policy, review, commit SHA và trạng thái kiểm tra |
| Pull request từ branch nội bộ | Contributor có thể đưa script hoặc dependency độc hại; quyền nội bộ không đồng nghĩa đã được review | Chạy kiểm thử với quyền đọc tối thiểu, runner cô lập và không cấp secret phát hành |
| Pull request từ fork bên ngoài | Người gửi kiểm soát mã và có thể thay workflow, script build hoặc test | Coi là không tin cậy; không cấp secret hoặc token ghi; giới hạn network và quyền runner |
| Workflow hoặc action bên thứ ba | Mã thực thi có thể thay đổi, bị chiếm quyền hoặc có hành vi ngoài dự kiến | Pin revision, rà soát mã, giới hạn danh sách được phép và cập nhật có kiểm soát |
| Script hoặc package tải lúc build | URL, registry hoặc phiên bản có thể bị chiếm hoặc thay thế | Dùng nguồn được phê duyệt, lock phiên bản, kiểm tra checksum/chữ ký |
| Artifact được tạo ở pipeline khác | Có thể bị thay thế hoặc không gắn với commit và builder xác định | Xác minh digest, chữ ký, provenance và danh tính workflow tạo artifact |
| Dữ liệu do người dùng cung cấp | Có thể chứa chuỗi điều khiển, đường dẫn, biểu thức hoặc nội dung gây injection | Xem là dữ liệu; kiểm tra định dạng và không biến trực tiếp thành lệnh hoặc mã thực thi |

Một thay đổi đến từ đồng nghiệp hoặc contributor nội bộ vẫn cần review. Tài khoản hợp lệ có thể bị chiếm, nhánh có thể chứa mã thử nghiệm và workflow có thể bị chỉnh sửa ngoài ý muốn. Ngược lại, mã từ contributor bên ngoài có thể trở thành đầu vào được chấp nhận sau khi qua quy trình review và kiểm tra; tuy nhiên, việc chấp nhận mã không có nghĩa mọi job tiếp theo được tự động cấp quyền phát hành.

## 3. Phân loại niềm tin theo từng giai đoạn

Một mô hình đơn giản có thể chia pipeline thành các mức sau:

1. **Chưa thẩm định:** dữ liệu hoặc mã vừa nhận từ pull request, fork, upload, URL hoặc nguồn bên ngoài. Chưa có quyền truy cập secret hay hệ thống nội bộ.
2. **Được phép kiểm thử:** mã đã được xác định revision và được chạy trong runner cô lập với quyền đọc tối thiểu. Job có thể thực thi test và build nhưng không có credential phát hành.
3. **Đã qua review và security gate:** thay đổi đáp ứng yêu cầu review, kiểm thử và policy. Kết quả được gắn với commit cụ thể.
4. **Được phép tạo bản phát hành:** workflow phát hành đã được bảo vệ, đầu vào và builder được phê duyệt, quyền ghi artifact được cấp cho đúng job.
5. **Được phép triển khai:** artifact đã được xác minh digest, chữ ký, provenance và policy; danh tính triển khai được phép tác động đến environment đích.

~~~mermaid
flowchart TD
    A["Mã mới / pull request / dữ liệu ngoài"] --> B["Chưa thẩm định"]
    B --> C["Kiểm thử cô lập<br/>Quyền đọc tối thiểu"]
    C --> D{"Review và security gate đạt?"}
    D -->|Không| E["Từ chối hoặc yêu cầu sửa"]
    D -->|Có| F["Commit đã được chấp nhận"]
    F --> G["Build trong workflow được bảo vệ"]
    G --> H["Artifact + digest + provenance"]
    H --> I{"Xác minh nguồn gốc và policy?"}
    I -->|Không| J["Chặn phát hành"]
    I -->|Có| K["Deploy bằng danh tính riêng"]
~~~

Các mức này không phải một chứng nhận tuyệt đối. Chúng là cách mô tả những quyền một nguồn mã được phép sử dụng tại mỗi bước. Chẳng hạn, “được phép kiểm thử” không đồng nghĩa “được phép truy cập production”, và “đã review” không thay thế xác minh artifact sau khi build.

## 4. Pull request là ranh giới tin cậy quan trọng

Pull request đề xuất thay đổi vào repository. Nội dung của pull request có thể gồm mã ứng dụng, test, script build, Dockerfile, file cấu hình, workflow CI và dependency manifest. Bất kỳ phần nào có thể được thực thi hoặc làm thay đổi quyền của pipeline đều cần được xem xét.

Với pull request từ fork, người gửi có thể kiểm soát toàn bộ nội dung branch của họ. Nếu workflow checkout mã đó rồi chạy các lệnh như cài package, make, script test hoặc Docker build, các bước này có thể thực thi mã do người gửi kiểm soát. Mã độc không cần khai thác lỗ hổng của runner nếu job đã được cấp secret, token ghi hoặc đường mạng nội bộ mà nó có thể truy cập.

Do đó, workflow kiểm thử pull request nên:

- Chỉ cấp quyền cần thiết, thường là contents: read hoặc quyền đọc tương đương.
- Không truyền secret phát hành, khóa ký, credential cloud hay token ghi vào job.
- Dùng runner dùng một lần hoặc runner được cô lập, không chứa dữ liệu từ job trước.
- Giới hạn quyền hệ điều hành, network và quyền truy cập dịch vụ nội bộ.
- Không dùng chung job kiểm thử mã chưa thẩm định với job publish hoặc deploy.
- Gắn kết quả kiểm tra với commit SHA được kiểm tra để tránh nhầm kết quả giữa các revision.

Không nên dựa vào tên người gửi, tên branch hoặc việc pull request đã được mở trong tổ chức để cấp quyền. Quyền phải dựa trên policy của repository và loại sự kiện.

### 4.1. Thận trọng với pull_request_target

Trong GitHub Actions, pull_request_target chạy workflow theo ngữ cảnh của branch mặc định của repository đích. Sự kiện này có thể được dùng cho thao tác quản lý pull request cần quyền của repository đích, chẳng hạn gắn nhãn hoặc bình luận. Tuy nhiên, workflow có thể có quyền và secret của repository đích.

Rủi ro xuất hiện khi workflow đặc quyền này checkout hoặc thực thi mã từ head của pull request. Nếu mã chưa thẩm định được chạy trong job có token hoặc secret của repository đích, người gửi pull request có thể tìm cách lấy các thông tin đó hoặc sử dụng quyền của job.

Nguyên tắc an toàn:

- Không checkout và chạy script, test, action hoặc binary từ pull request trong workflow pull_request_target có quyền cao.
- Nếu chỉ cần quản lý metadata của pull request, thao tác trên dữ liệu sự kiện đã được kiểm tra và không thực thi mã của contributor.
- Nếu cần kiểm thử nội dung pull request, dùng workflow pull_request với quyền tối thiểu và runner cô lập.
- Rà soát cả action được gọi gián tiếp và các script mà workflow gọi; một bước có vẻ chỉ đọc dữ liệu vẫn có thể thực thi mã.

Tên sự kiện không tự quyết định mức độ an toàn. Điều quan trọng là revision workflow nào được thực thi, mã nào được checkout, quyền nào được cấp và liệu mã chưa tin cậy có thể chạy trong job đó hay không.

## 5. Bảo vệ workflow và các tệp điều khiển quá trình build

Workflow, script build, Dockerfile, Makefile, pipeline template, file cấu hình runner và manifest triển khai có thể thay đổi hành vi hoặc quyền của pipeline. Vì vậy, chúng cần được bảo vệ như mã hạ tầng có đặc quyền.

Các kiểm soát nên áp dụng:

**Branch protection và review.** Bắt buộc review trước khi merge vào branch phát hành. Thay đổi workflow, script build, cấu hình secret, quyền token và deployment manifest nên có reviewer hiểu tác động bảo mật. Giới hạn người được bypass quy tắc và lưu lại lý do khi có ngoại lệ.

**CODEOWNERS hoặc cơ chế phê duyệt tương đương.** Chỉ định chủ sở hữu cho thư mục workflow và cấu hình nhạy cảm. Cấu hình này giúp yêu cầu review đúng chuyên môn; nó không thay thế branch protection hoặc kiểm tra quyền bypass.

**Kiểm tra thay đổi quyền.** Review các thay đổi về permissions, trigger, environment, runner label, action, secret reference, OIDC subject và network. Một thay đổi nhỏ trong YAML có thể làm job nhận thêm quyền hoặc chạy trong sự kiện khác.

**Pin action và workflow tái sử dụng.** Action bên thứ ba nên được pin bằng commit SHA đầy đủ đã rà soát. Workflow tái sử dụng cần được tham chiếu đến revision xác định và có quyền đầu vào rõ ràng. Việc pin giúp xác định chính xác nội dung thực thi nhưng không loại bỏ nhu cầu cập nhật bảo mật.

**Bảo vệ nguồn cấu hình ngoài repository.** Nếu pipeline tải script hoặc template từ repository khác, cần xác minh revision, danh tính chủ sở hữu và quyền thay đổi. Không coi một URL nhánh chính hoặc tag có thể di chuyển là định danh bất biến.

## 6. Xử lý dữ liệu sự kiện như dữ liệu chưa tin cậy

Ngay cả khi workflow được bảo vệ, dữ liệu sự kiện vẫn có thể do người gửi pull request kiểm soát. Ví dụ gồm tiêu đề pull request, tên branch, tên file, commit message, nội dung issue và giá trị trong trường mô tả. Nếu chèn trực tiếp các giá trị này vào câu lệnh shell hoặc mã được đánh giá, chúng có thể trở thành đường injection.

Ví dụ không an toàn:

~~~yaml
steps:
  - name: Print pull request title
    run: echo "${{ github.event.pull_request.title }}"
~~~

Biểu thức được thay thế trước khi shell chạy. Nếu tiêu đề chứa ký tự điều khiển shell, nội dung có thể làm thay đổi câu lệnh được thực thi.

Một cách an toàn hơn là đưa giá trị vào biến môi trường rồi xử lý như dữ liệu, đồng thời kiểm tra định dạng trước khi sử dụng:

~~~yaml
steps:
  - name: Validate pull request title
    env:
      PR_TITLE: ${{ github.event.pull_request.title }}
    run: |
      printf '%s\n' "$PR_TITLE"
      ./ci/validate-title.sh "$PR_TITLE"
~~~

Ví dụ trên giảm nguy cơ chèn trực tiếp biểu thức vào cú pháp shell. Script vẫn phải xử lý input an toàn: không dùng eval, không ghép input vào câu lệnh mới, không coi chuỗi là đường dẫn an toàn và không chuyển tiếp input sang công cụ có cách diễn giải riêng mà chưa kiểm tra. Với dữ liệu có cấu trúc, ưu tiên parser phù hợp và schema validation.

Các biện pháp hữu ích:

- Kiểm tra độ dài, kiểu, ký tự và tập giá trị được phép.
- Truyền đối số dưới dạng tham số riêng, tránh tạo một chuỗi lệnh từ dữ liệu.
- Dùng API hoặc thư viện có cấu trúc thay cho shell khi có thể.
- Không dùng tên branch hoặc tên file do contributor cung cấp làm đường dẫn đặc quyền nếu chưa chuẩn hóa và kiểm tra.
- Tránh ghi toàn bộ payload hoặc dữ liệu nhạy cảm ra log.

## 7. Tách job kiểm thử khỏi job phát hành

Một thiết kế thường dùng là để workflow pull request chỉ kiểm tra mã với quyền đọc, còn workflow phát hành chạy sau khi thay đổi đã được merge vào branch được bảo vệ. Hai luồng có thể dùng cùng công cụ kiểm thử, nhưng không nên chia sẻ credential và quyền.

Ví dụ minh họa dưới đây sử dụng cú pháp GitHub Actions. Hãy thay placeholder của action bằng commit SHA đầy đủ đã được rà soát và điều chỉnh script, runner cùng environment theo repository thực tế.

~~~yaml
name: pull-request-checks

on:
  pull_request:

permissions:
  contents: read

jobs:
  test-untrusted-change:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout proposed revision
        uses: actions/checkout@<reviewed-full-commit-SHA>
        with:
          persist-credentials: false
      - name: Run tests without release credentials
        run: ./ci/test.sh
~~~

Workflow kiểm thử này vẫn chạy mã của pull request, vì vậy runner phải được xem là môi trường thực thi mã chưa tin cậy. Không đưa secret vào job, không gắn runner vào mạng nội bộ có quyền rộng và không lưu cache chứa dữ liệu nhạy cảm dùng chung với job phát hành.

Luồng phát hành nên được kích hoạt theo chính sách sau khi merge vào branch được bảo vệ. Job phát hành phải xác minh commit, chạy lại các kiểm tra bắt buộc hoặc xác minh kết quả gắn với đúng commit, tạo artifact và provenance bằng builder được tin cậy. Quyền ghi registry và quyền triển khai chỉ cấp cho job tương ứng. Nếu hai workflow trao đổi artifact, workflow phát hành cần kiểm tra digest và nguồn gốc của artifact thay vì tin vào tên file hoặc tên run.

Không nên dùng một điều kiện đơn giản như “pull request đã được merge” làm bằng chứng duy nhất. Cần xác minh branch đích, revision thực tế, trạng thái kiểm tra, review bắt buộc và workflow đã tạo artifact.

## 8. Nâng mức độ tin cậy bằng bằng chứng

Quy trình review là một phần của bằng chứng, nhưng không đủ để chứng minh artifact được triển khai chính là kết quả của commit đã duyệt. Giữa source và deploy còn có builder, dependency, action, script, môi trường build và kho artifact.

Để tạo chuỗi bằng chứng:

1. Xác định repository và commit SHA đã được chấp nhận.
2. Ghi nhận revision của workflow và action được thực thi.
3. Xác định danh tính builder và các đầu vào quan trọng của build.
4. Tạo digest cho artifact và gắn provenance với digest đó.
5. Lưu kết quả kiểm thử, security gate và phê duyệt theo commit hoặc digest.
6. Trước khi triển khai, xác minh chữ ký, danh tính builder, source revision, workflow và policy.

**Commit SHA** định danh nội dung của revision trong hệ thống quản lý mã. **Artifact digest** định danh nội dung artifact đã tạo. Hai định danh này liên kết source với binary nhưng không thay thế nhau. Provenance cung cấp thông tin về quá trình chuyển đổi từ source sang artifact; chữ ký hoặc attestation cho phép xác minh bằng chứng được tạo bởi danh tính được chấp nhận.

Nếu một commit đã review nhưng artifact được tạo bởi runner không rõ nguồn gốc, artifact vẫn chưa đủ điều kiện triển khai. Tương tự, artifact có chữ ký hợp lệ vẫn cần xác minh signer có được phép ký cho repository, branch, workflow và môi trường đó hay không.

## 9. Các tình huống dễ làm sai ranh giới tin cậy

**Chạy test với secret để test gọi dịch vụ thật.** Script test từ pull request có thể đọc secret và gửi ra ngoài. Dùng mock hoặc dịch vụ thử nghiệm với credential ngắn hạn, phạm vi hẹp; nếu bắt buộc gọi hệ thống thật, tách quy trình phê duyệt và không chạy mã chưa thẩm định.

**Dùng self-hosted runner chung cho mọi branch.** Một pull request độc hại có thể để lại file, process hoặc credential để job sau sử dụng. Tách runner theo mức tin cậy và ưu tiên runner dùng một lần.

**Checkout branch theo tên thay vì commit đã xác định.** Branch có thể thay đổi giữa thời điểm review và build. Ghi nhận commit SHA thực tế, kiểm tra điều kiện branch và liên kết kết quả với SHA đó.

**Tải script từ URL không pin phiên bản.** Nội dung ở URL có thể thay đổi mà không có thay đổi trong repository. Pin revision hoặc digest, xác minh nguồn và lưu lại phiên bản đã sử dụng.

**Tin vào artifact chỉ vì workflow khác đã tải lên.** Artifact có thể được thay thế hoặc đến từ workflow không được phép. Xác minh digest, provenance và danh tính workflow tạo artifact.

**Dùng workflow đặc quyền để xử lý pull request.** Workflow có quyền repository đích có thể bị lạm dụng nếu thực thi mã từ pull request. Giữ tác vụ quản lý metadata tách khỏi tác vụ checkout và chạy mã contributor.

**Dùng output hoặc cache giữa job như dữ liệu đáng tin.** Output, cache và artifact có thể bị ảnh hưởng bởi mã ở job trước. Xác định producer, consumer, quyền ghi và quy tắc xác minh; không truyền secret qua cache hoặc artifact thông thường.

## 10. Checklist đánh giá nguồn mã trước khi chạy

- [ ] Đã xác định nguồn, repository và commit SHA của mã sẽ được thực thi.
- [ ] Đã phân loại sự kiện kích hoạt và mức độ tin cậy của contributor.
- [ ] Pull request từ fork hoặc nguồn ngoài được coi là mã chưa thẩm định.
- [ ] Workflow, script build và cấu hình có đặc quyền được bảo vệ bằng review phù hợp.
- [ ] Job chạy mã chưa thẩm định chỉ có quyền tối thiểu và không nhận secret phát hành.
- [ ] Runner được cô lập, không chứa dữ liệu hoặc credential tồn dư từ job khác.
- [ ] Action, workflow tái sử dụng và script tải ngoài được pin và xác minh nguồn.
- [ ] Dữ liệu sự kiện được xử lý như dữ liệu; không ghép trực tiếp vào lệnh shell hoặc biểu thức thực thi.
- [ ] Kết quả kiểm thử và security gate gắn với đúng commit.
- [ ] Artifact được liên kết với digest, builder và provenance trước khi chuyển sang bước phát hành.
- [ ] Job phát hành và deploy có danh tính, quyền và điều kiện kích hoạt riêng.
- [ ] Có log để truy vết nguồn mã, workflow, người phê duyệt và lần triển khai.

## Kết luận

Ranh giới giữa mã nguồn tin cậy và mã nguồn chưa được thẩm định quyết định mã nào được phép chạy ở đâu và với quyền gì. Pipeline cần nhận diện rõ nguồn đầu vào, revision, sự kiện kích hoạt và trạng thái review; cô lập việc kiểm thử mã chưa tin cậy; bảo vệ workflow có đặc quyền; xử lý dữ liệu sự kiện an toàn; và chỉ nâng quyền phát hành sau khi có bằng chứng kiểm tra phù hợp. Khi commit, builder, artifact digest và provenance được liên kết, nhóm có thể giải thích và kiểm chứng vì sao một thay đổi được phép đi từ pull request đến môi trường sản xuất.
