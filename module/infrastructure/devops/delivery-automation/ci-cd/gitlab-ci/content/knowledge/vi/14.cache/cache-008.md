# Làm mất hiệu lực cache khi dữ liệu cũ gây kết quả sai

Cache giúp pipeline GitLab CI/CD chạy nhanh hơn bằng cách tái sử dụng dữ liệu từ những lần chạy trước, chẳng hạn package đã tải, dependency hoặc dữ liệu biên dịch trung gian. Tuy nhiên, cache có thể trở nên lỗi thời hoặc không còn phù hợp với môi trường hiện tại. Khi job tiếp tục sử dụng dữ liệu cũ, kết quả build/test có thể sai, lỗi khó tái hiện hoặc pipeline hoạt động khác nhau giữa máy local và runner.

Bài học thuộc chương **Cache** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. Module hướng dẫn thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng cần biết quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn. Bài học này tập trung vào nhận diện dữ liệu cache cũ và làm mất hiệu lực cache đúng phạm vi để job tạo lại dữ liệu cần thiết.

## Mục tiêu

Sau bài học, bạn có thể:

- Nhận biết dấu hiệu cache cũ làm thay đổi kết quả build hoặc test.
- Phân biệt cache với artifact và dữ liệu đầu ra bắt buộc phải chính xác.
- Thiết kế cache key dựa trên file khóa dependency và môi trường thực thi.
- Làm mất hiệu lực cache bằng cách đổi key, đổi version prefix hoặc xóa cache theo project.
- Dùng fallback key và cache policy có chủ đích.
- Điều tra khác biệt giữa cache local và distributed cache của runner.
- Giữ cache trong ranh giới tin cậy phù hợp, tránh dữ liệu cũ hoặc không tin cậy ảnh hưởng job phát hành.

## 1. Cache hoạt động như thế nào?

Cache là dữ liệu được GitLab Runner lưu lại để job khác hoặc lần chạy sau có thể tái sử dụng. Trong cấu hình job, `cache:paths` chỉ định file/thư mục cần lưu; `cache:key` xác định nhóm cache nào được khôi phục.

Vòng đời đơn giản của cache:

1. Runner nhận job và khôi phục cache có key phù hợp nếu cache tồn tại.
2. Job chạy `before_script` và `script`, sử dụng hoặc cập nhật dữ liệu trong workspace.
3. Theo `cache:policy`, runner có thể tải cache mới lên sau job.
4. Job khác có cùng key có thể khôi phục dữ liệu đó nếu cache còn sẵn và runner có quyền truy cập.

Ví dụ cache thư mục npm:

```yaml
test_app:
  image: node:22-alpine
  cache:
    key: "npm-$CI_COMMIT_REF_SLUG"
    paths:
      - .npm/
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
```

Ở đây, `.npm/` chứa dữ liệu cache package của npm. Nếu job chạy lại trên cùng ref và runner có cache tương ứng, npm có thể dùng lại package đã tải thay vì lấy toàn bộ từ mạng.

Cache là cơ chế tối ưu hiệu năng theo kiểu best effort. Job phải chạy đúng ngay cả khi cache không tồn tại, bị xóa hoặc không thể khôi phục. Không dùng cache làm nguồn duy nhất cho một file đầu ra bắt buộc phải có hoặc một gói phát hành cần được lưu giữ chính xác.

## 2. Cache cũ có thể gây kết quả sai như thế nào?

Cache không tự hiểu ý nghĩa của nội dung trong thư mục được lưu. Nếu key không phản ánh các đầu vào ảnh hưởng đến dữ liệu, job có thể khôi phục nội dung đã tạo từ cấu hình hoặc môi trường cũ.

Một số tình huống thường gặp:

| Thay đổi | Cache cũ có thể gây ra |
| --- | --- |
| `package-lock.json` thay đổi nhưng key chỉ dựa trên tên branch | Package cache hoặc dữ liệu dependency không còn phù hợp với lockfile mới |
| Nâng cấp Node.js, Python, Java hoặc compiler nhưng key không đổi | Module native, bytecode hoặc output biên dịch được tạo bởi runtime/compiler cũ |
| Thay đổi hệ điều hành, kiến trúc CPU hoặc image nền | Cache chứa binary không tương thích với môi trường mới |
| Thay đổi biến cấu hình build hoặc feature flag | Output trung gian phản ánh cấu hình cũ |
| Cache được tạo bởi job không tin cậy | Job tin cậy có thể khôi phục dữ liệu bị sửa hoặc bị đầu độc |
| Nhiều job cùng ghi một cache key | Job có thể ghi đè cache của nhau, tạo nội dung không nhất quán |

Ví dụ: project đổi từ Node.js 20 lên Node.js 22 nhưng vẫn dùng cache `node-modules-main`. Một số package có native binding được cài hoặc biên dịch theo runtime/ABI trước đó. Job sau khôi phục cache cũ và có thể lỗi khi import module hoặc chạy test. Xóa cache một lần có thể khắc phục tạm thời, nhưng nếu key không bao gồm runtime version thì cache cũ có thể xuất hiện lại.

## 3. Nhận diện vấn đề thực sự đến từ cache

Không phải mọi lỗi không ổn định đều do cache. Trước khi xóa cache, hãy so sánh lần chạy lỗi với lần chạy sạch và kiểm tra các đầu vào của job.

Các dấu hiệu đáng chú ý:

- Job thất bại sau khi khôi phục cache nhưng thành công khi chạy không có cache.
- Lỗi biến mất sau khi đổi cache key hoặc xóa cache, rồi xuất hiện lại khi cache được tạo mới.
- Log cho thấy dependency hoặc file trung gian đến từ phiên bản cũ.
- Hai runner chạy cùng commit nhưng kết quả khác nhau do cache local hoặc môi trường khác nhau.
- Cache archive chứa file không còn được tạo bởi quy trình build hiện tại.

Quy trình kiểm tra:

1. Ghi nhận commit, branch, runner, image/runtime version và cache key của job lỗi.
2. Kiểm tra log khôi phục cache để biết runner có tải được cache hay không.
3. Chạy thử job với key mới hoặc tạm bỏ `cache` để tạo một lần chạy sạch.
4. So sánh kết quả, dependency tree và file đầu ra giữa lần chạy sạch và lần chạy có cache.
5. Nếu lần chạy sạch đúng, sửa key hoặc phạm vi cache để tránh tái sử dụng dữ liệu không phù hợp.
6. Nếu lỗi vẫn còn, tiếp tục điều tra mã nguồn, dependency, runner và môi trường thực thi.

Đừng xóa toàn bộ cache ngay khi thấy một test thất bại. Hãy xác định key và đường dẫn cache liên quan trước để tránh làm chậm những job không bị ảnh hưởng.

## 4. Tạo cache key phản ánh đầu vào

Cache key quyết định dữ liệu nào được khôi phục. Một key quá chung có thể khiến job dùng cache cũ sau khi dependency hoặc môi trường thay đổi.

### Dùng `cache:key:files`

GitLab hỗ trợ tạo key dựa trên nội dung của các file được chỉ định bằng `cache:key:files`. Khi nội dung file thay đổi, key được tính lại và job dùng một cache namespace khác.

Ví dụ với npm:

```yaml
test_app:
  image: node:22-alpine
  cache:
    key:
      prefix: "npm-node22-v1"
      files:
        - package-lock.json
    paths:
      - .npm/
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
```

Key kết hợp prefix `npm-node22-v1` với dấu vân tay nội dung của `package-lock.json`. Khi lockfile đổi, cache key cũng đổi. Khi nâng Node.js hoặc muốn bỏ cache namespace cũ, hãy cập nhật prefix, ví dụ `npm-node24-v1`.

Có thể dùng nhiều file đầu vào khi chúng cùng quyết định nội dung cache. Chẳng hạn cache Python có thể dựa trên file khóa dependency và file cấu hình runtime của project:

```yaml
python_tests:
  image: python:3.12
  cache:
    key:
      prefix: "pip-py312-v2"
      files:
        - requirements.lock
        - pyproject.toml
    paths:
      - .cache/pip/
  script:
    - pip install --cache-dir .cache/pip -r requirements.lock
    - pytest
```

Ví dụ giả định project dùng `requirements.lock` làm file khóa dependency và `pyproject.toml` có cấu hình ảnh hưởng tới môi trường. Chỉ đưa những file thực sự quyết định nội dung cache vào key. Nếu dependency được khóa ở file khác, hãy dùng file khóa thực tế của project.

### Kết hợp runtime hoặc môi trường vào prefix

File khóa dependency không nhất thiết phản ánh mọi yếu tố ảnh hưởng đến cache. Nếu cache chứa binary, module native hoặc output phụ thuộc runtime, hãy đưa runtime/OS/architecture vào prefix hoặc key:

```yaml
cache:
  key:
    prefix: "native-linux-amd64-node22-v3"
    files:
      - package-lock.json
  paths:
    - .npm/
```

Khi thay image nền, kiến trúc hoặc compiler, cập nhật prefix để tránh khôi phục dữ liệu được tạo trong môi trường không tương thích. Tên prefix nên phản ánh các yếu tố ảnh hưởng thực sự, không cần thêm mọi biến của pipeline vào key.

## 5. Làm mất hiệu lực cache bằng cách đổi key

Đổi key là cách có chủ đích để ngừng sử dụng cache namespace cũ. Đây thường là biện pháp rõ ràng và có thể kiểm soát tốt hơn việc xóa toàn bộ cache.

Ví dụ key cũ:

```yaml
cache:
  key: "frontend-deps-v1-$CI_COMMIT_REF_SLUG"
  paths:
    - frontend/.npm/
```

Sau khi phát hiện cache cũ không còn phù hợp, tăng version prefix:

```yaml
cache:
  key: "frontend-deps-v2-$CI_COMMIT_REF_SLUG"
  paths:
    - frontend/.npm/
```

Các job dùng key mới sẽ không khôi phục cache dưới key cũ. Cache cũ có thể vẫn tồn tại trong storage cho đến khi chính sách dọn dẹp xử lý, nhưng pipeline không còn tham chiếu tới namespace đó.

Đổi key theo version phù hợp khi:

- Cấu trúc dữ liệu cache thay đổi.
- Thay runtime, compiler hoặc base image.
- Cache cũ bị hỏng hoặc chứa nội dung không còn hợp lệ.
- Cần tách cache giữa hai loại workload hoặc trust boundary.

Không tăng version prefix sau mỗi commit nếu không cần thiết. Việc đó làm mất khả năng tái sử dụng cache và tạo nhiều namespace không cần thiết. Chỉ đổi key khi một đầu vào có ý nghĩa đối với tính hợp lệ của cache thay đổi.

## 6. Xóa cache theo project khi cần

Khi cache bị hỏng hoặc cần loại bỏ ngay namespace đang được dùng, maintainer có thể dùng thao tác xóa cache của project trong giao diện GitLab. Tên và vị trí nút có thể khác theo phiên bản giao diện, thường nằm trong khu vực pipeline hoặc CI/CD settings.

Thao tác Clear runner caches của GitLab làm thay đổi chỉ số cache được dùng cho các lần chạy tiếp theo, khiến job dùng namespace cache mới. Cache object cũ trong local/distributed storage có thể còn tồn tại đến khi runner hoặc hệ thống lưu trữ dọn dẹp; mục tiêu của thao tác là làm cho pipeline không tiếp tục tham chiếu cache cũ.

Trước khi xóa cache:

1. Xác định project và cache key bị ảnh hưởng.
2. Thông báo cho nhóm nếu việc xóa cache có thể làm nhiều pipeline chạy chậm hơn trong một thời gian.
3. Thực hiện thao tác ở project đúng phạm vi.
4. Chạy lại job và xác nhận cache mới được tạo.
5. Nếu nguyên nhân là key thiết kế sai, sửa key để lỗi không tái diễn.

Xóa cache là biện pháp khôi phục. Nếu key vẫn không phản ánh dependency hoặc runtime, cache lỗi có thể được tạo lại và gây vấn đề lần nữa.

## 7. Fallback key có thể đưa cache cũ trở lại

GitLab hỗ trợ `fallback_keys` để job thử khôi phục cache từ key dự phòng khi key chính không có cache. Cơ chế này hữu ích khi muốn dùng cache chung làm điểm khởi đầu, nhưng cũng có thể khiến job khôi phục dữ liệu cũ hơn dự kiến.

Ví dụ:

```yaml
frontend_tests:
  cache:
    key: "frontend-$CI_COMMIT_REF_SLUG"
    fallback_keys:
      - "frontend-$CI_DEFAULT_BRANCH"
      - "frontend-common"
    paths:
      - frontend/.npm/
  script:
    - npm ci --prefix frontend --cache frontend/.npm --prefer-offline
    - npm test --prefix frontend
```

Nếu cache riêng cho branch chưa tồn tại, runner có thể thử cache của default branch rồi đến cache chung. Điều này có thể tăng tốc cài đặt, nhưng chỉ an toàn khi nội dung cache có thể được xác thực và tái sử dụng với dependency hiện tại.

Nếu fallback cache chứa output biên dịch hoặc thư viện nhị phân phụ thuộc branch/runtime, việc dùng cache dự phòng có thể đưa dữ liệu không phù hợp vào job. Trong trường hợp cần tính đúng đắn nghiêm ngặt, hãy bỏ fallback hoặc chỉ dùng fallback cho package download cache có cơ chế kiểm tra tính toàn vẹn.

Sau khi thay đổi key chính, hãy rà soát cả `fallback_keys`. Nếu fallback vẫn trỏ tới namespace cũ, job có thể tiếp tục khôi phục dữ liệu mà bạn định loại bỏ.

## 8. Chọn `cache:policy` để kiểm soát job ghi cache

`cache:policy` xác định job chỉ tải cache, chỉ tải lên hay làm cả hai:

| Policy | Hành vi | Khi nên dùng |
| --- | --- | --- |
| `pull-push` | Tải cache trước job và upload cache sau job; đây là mặc định | Một job vừa sử dụng vừa cập nhật cache |
| `pull` | Chỉ tải cache, không upload thay đổi | Nhiều job đọc cùng cache và muốn tránh ghi đè lẫn nhau |
| `push` | Không tải cache trước job, chỉ upload sau job | Một job chuyên tạo/làm mới cache |

Ví dụ tách job warm cache và job kiểm thử chỉ đọc cache:

```yaml
stages:
  - prepare
  - test

warm_npm_cache:
  stage: prepare
  image: node:22-alpine
  cache:
    key:
      prefix: "npm-node22-v2"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: push
  script:
    - npm ci --cache .npm --prefer-offline

unit_tests:
  stage: test
  image: node:22-alpine
  cache:
    key:
      prefix: "npm-node22-v2"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
```

Job `warm_npm_cache` tạo và upload cache. `unit_tests` khôi phục cache nhưng không upload lại, tránh nhiều job cùng ghi một key. Job test vẫn chạy `npm ci`, nên tính đúng đắn của dependency không phụ thuộc vào việc cache có sẵn.

Nếu nhiều job dùng `pull-push` với cùng key và chạy song song, job hoàn tất sau có thể ghi đè cache do job khác tạo trước đó. Hãy dùng một job ghi cache, các job còn lại chỉ đọc, hoặc tách key nếu nội dung cache khác nhau.

## 9. Không cache dữ liệu cần bàn giao như artifact

Cache và artifact có mục đích khác nhau. Khi dữ liệu cũ có thể làm kết quả sai, việc đưa nhầm đầu ra build vào cache thường khiến chẩn đoán khó hơn.

| Dữ liệu | Cơ chế phù hợp | Lý do |
| --- | --- | --- |
| Package đã tải từ npm/pip/Maven | Cache | Có thể tải lại, dùng để tăng tốc |
| `dist/` cần chuyển từ build sang deploy | Artifact | Đầu ra thuộc một pipeline/commit cụ thể |
| Gói release cần tải xuống hoặc lưu theo vòng đời phát hành | Artifact hoặc package/container registry | Cần định danh và truy xuất rõ ràng |
| Báo cáo JUnit/Cobertura/Code Quality | `artifacts:reports` và có thể thêm `paths` | GitLab cần phân tích report và có thể lưu file gốc |
| File tạm hoặc output compiler không thể tái tạo an toàn | Xem xét artifact hoặc tạo lại | Không nên dựa vào cache có thể mất hoặc lỗi thời |

Ví dụ: không nên cache `dist/` rồi coi đó là bản build chắc chắn đúng. Nếu job deploy cần đúng output từ commit đã kiểm thử, hãy upload `dist/` thành artifact và khai báo `needs` để nhận artifact từ job build. Cache có thể được dùng riêng cho package manager hoặc compiler cache để tăng tốc quá trình tạo output.

## 10. Cache và ranh giới tin cậy

Cache có thể được chia sẻ giữa các job có cùng key và runner storage. Nếu job từ mã không tin cậy có thể ghi cache mà job phát hành tin cậy khôi phục, cache có thể trở thành kênh đầu độc dữ liệu.

Các nguyên tắc:

- Không chia sẻ cache giữa workload không tin cậy và workload có quyền production nếu nội dung cache có thể ảnh hưởng việc thực thi.
- Dùng key/prefix riêng cho protected và unprotected workload khi cần tách trust boundary.
- GitLab mặc định phân tách cache của protected và non-protected refs theo chính sách cache. Không bật `cache:unprotect: true` nếu chưa đánh giá rủi ro chia sẻ cache giữa hai nhóm.
- Không cache secrets, home directory hoặc credential helper.
- Với dữ liệu có thể thực thi như binary/module native, chỉ nhận cache từ nguồn tin cậy và ràng buộc key với runtime/toolchain.
- Xem cache là dữ liệu không đáng tin cậy cho đến khi được xác thực hoặc tái tạo.

Ví dụ tách cache theo nhóm ref và runtime:

```yaml
cache:
  key:
    prefix: "trusted-node22-v3"
    files:
      - package-lock.json
  paths:
    - .npm/
  policy: pull-push
```

Không dùng chung prefix `trusted` với job chạy mã chưa được duyệt. Bản thân tên key không phải cơ chế phân quyền; cần kết hợp runner scope, protected refs, thiết lập cache của GitLab và quyền project.

## 11. Cache local và distributed cache

Runner có thể lưu cache ở local storage của máy runner hoặc sử dụng distributed cache được cấu hình ở backend như object storage. Điều này ảnh hưởng việc job có khôi phục được cache khi được điều phối sang runner khác hay không.

- **Local cache:** dữ liệu nằm trên máy runner. Job chạy trên runner khác có thể không nhìn thấy cache nếu không có cơ chế chia sẻ.
- **Distributed cache:** runner upload/download cache từ backend dùng chung. Nhiều runner có thể truy cập cùng cache key theo cấu hình.

Nếu một job thành công trên runner A nhưng job khác trên runner B không tìm thấy cache, điều đó chưa chắc là cache key sai. Có thể hai runner không chia sẻ storage hoặc cấu hình distributed cache khác nhau. Hãy kiểm tra log restore/upload và cấu hình runner trước khi đổi key.

Khi xóa cache, cần hiểu cache nằm ở đâu. Thao tác của GitLab có thể làm mất hiệu lực key cho pipeline tiếp theo nhưng không nhất thiết xóa vật lý ngay mọi object trong local hoặc remote storage. Việc thu hồi dung lượng có thể phụ thuộc chính sách dọn dẹp của runner/backend.

## 12. Quy trình làm mới cache an toàn

Khi xác định cache cũ là nguyên nhân, có thể thực hiện theo quy trình:

1. **Khoanh vùng:** xác định project, job, cache key, paths và runner/backend đang sử dụng.
2. **Xác nhận:** chạy một lần không dùng cache hoặc với key mới để so sánh kết quả.
3. **Xác định đầu vào:** liệt kê lockfile, runtime, compiler, image và cấu hình ảnh hưởng nội dung cache.
4. **Sửa key:** dùng `cache:key:files` cho file khóa dependency và prefix/version cho runtime hoặc thay đổi cấu trúc cache.
5. **Rà fallback:** bảo đảm `fallback_keys` không kéo lại namespace đã lỗi thời.
6. **Kiểm soát ghi:** chọn `pull`, `push` hoặc `pull-push` để tránh nhiều job ghi đè cache chung.
7. **Xóa cache nếu cần:** dùng thao tác clear cache của project khi cache hiện tại cần bị vô hiệu hóa ngay.
8. **Kiểm chứng:** chạy pipeline, kiểm tra log restore/upload, xác nhận cache mới được tạo và kết quả đúng.
9. **Theo dõi:** quan sát một số pipeline tiếp theo để bảo đảm lỗi không tái diễn.

Không thay key, xóa cache và thay runner cùng lúc nếu không cần thiết. Thực hiện từng thay đổi giúp xác định yếu tố đã khắc phục vấn đề.

## 13. Tình huống thường gặp

| Triệu chứng | Nguyên nhân có thể có | Hướng xử lý |
| --- | --- | --- |
| Build lỗi sau khi nâng runtime | Cache chứa module/binary từ runtime cũ | Thêm runtime version vào prefix và làm mới cache |
| Dependency không khớp lockfile | Key không dựa trên lockfile hoặc cache chứa thư mục cài đặt cũ | Dùng `key:files` theo lockfile; cài dependency theo chế độ reproducible như `npm ci` |
| Job sạch chạy đúng nhưng job có cache thất bại | Cache archive cũ hoặc bị hỏng | Tạo key mới, kiểm tra cache path và upload cache sạch |
| Job trên runner khác không thấy cache | Cache local, không có distributed cache hoặc backend không dùng chung | Kiểm tra runner và cấu hình cache backend |
| Cache cũ vẫn được khôi phục sau khi đổi key | `fallback_keys` còn trỏ tới key cũ | Rà soát và sửa fallback keys |
| Nhiều job ghi cache tạo kết quả không ổn định | Cùng key nhưng nội dung cập nhật khác nhau | Dùng một job `push`, job khác `pull`, hoặc tách key |
| Xóa cache nhưng lỗi xuất hiện lại | Key vẫn không phản ánh đầu vào hoặc job lại ghi cache sai | Sửa thiết kế key/policy, không chỉ xóa cache |
| Cache từ branch không tin cậy ảnh hưởng job phát hành | Chia sẻ cache vượt trust boundary | Tách key/pool, giữ phân tách protected cache và kiểm tra quyền runner |

## Checklist hoàn thành

- [ ] Giải thích được cache key quyết định dữ liệu nào được khôi phục.
- [ ] Nhận diện được cache cũ do lockfile, runtime, compiler hoặc môi trường thay đổi.
- [ ] Biết dùng `cache:key:files` và prefix để key phản ánh đầu vào.
- [ ] Biết làm mất hiệu lực cache bằng version key hoặc thao tác clear cache của project.
- [ ] Rà soát `fallback_keys` để tránh khôi phục cache lỗi thời.
- [ ] Chọn `pull`, `push` và `pull-push` theo vai trò job.
- [ ] Phân biệt cache với artifact và không dùng cache làm đầu ra phát hành bắt buộc.
- [ ] Kiểm tra cache local/distributed và ranh giới protected/unprotected.
- [ ] Xác nhận kết quả bằng một lần chạy sạch và các pipeline tiếp theo.

Khi thiết kế key theo đúng đầu vào và biết làm mất hiệu lực namespace cũ, bạn có thể tận dụng cache để tăng tốc mà vẫn giữ kết quả build/test có thể tái lập và đáng tin cậy.
