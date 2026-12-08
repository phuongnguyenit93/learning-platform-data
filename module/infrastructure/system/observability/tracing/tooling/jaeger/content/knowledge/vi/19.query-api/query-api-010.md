# Tạo công cụ điều tra tự động chỉ đọc bằng API có hợp đồng ổn định

## Mục tiêu và bối cảnh

Khi nhận một trace ID từ log, cảnh báo hoặc ticket sự cố, người vận hành thường phải mở Jaeger UI, chọn đúng môi trường, nhập ID, đọc các span rồi chép kết quả sang báo cáo. Quy trình thủ công này dễ sai khi có nhiều cluster, tốn thời gian và khó chuẩn hóa giữa các ca trực.

Có thể xây dựng một công cụ điều tra tự động chỉ đọc để truy xuất trace bằng API được tài liệu hóa, xác minh cấu trúc dữ liệu, tóm tắt các span quan trọng và trả về kết quả có thể đưa vào ticket hoặc runbook. Công cụ nên có hợp đồng đầu vào/đầu ra rõ ràng, giới hạn phạm vi truy cập và không thực hiện thao tác ingest, xóa, thay đổi sampling hay cấu hình Jaeger.

Với Jaeger v2, nên dùng Query API v3 cho tích hợp mới. Endpoint truy xuất một trace theo ID là `GET /api/v3/traces/{trace-id}`; response sử dụng OTLP JSON. Các endpoint HTTP nội bộ mà Jaeger UI gọi, chẳng hạn những route legacy dưới `/api/traces`, không phải hợp đồng tích hợp ổn định và có thể thay đổi theo phiên bản. Công cụ tự động nên dựa vào API được công bố và schema OTLP thay vì phân tích HTML hoặc bắt chước request nội bộ của UI.

Bài học này thuộc chương **API truy vấn** của module `OBSERVABILITY_TRACING_TOOLING_JAEGER`. Mục tiêu là thiết kế và triển khai một công cụ truy vấn trace an toàn, chỉ đọc, có kiểm tra dữ liệu, timeout, giới hạn response, xác thực và xử lý lỗi; đồng thời lưu bằng chứng điều tra mà không làm lộ payload nhạy cảm.

## Nguyên tắc thiết kế công cụ chỉ đọc

Một công cụ điều tra đáng tin cậy cần giữ các nguyên tắc sau:

1. **Chỉ gọi API đọc:** dùng HTTP `GET` đến Query API v3; không gọi ingest endpoint, sampling API, admin endpoint hoặc storage write API.
2. **Dùng hợp đồng công khai:** cố định API version và schema được hỗ trợ; không phụ thuộc endpoint nội bộ của UI.
3. **Chọn môi trường có kiểm soát:** người dùng chọn `dev`, `test` hoặc `production`; URL được lấy từ cấu hình tin cậy, không nhận URL tùy ý từ input.
4. **Xác thực và mã hóa:** dùng HTTPS, token được cấp qua secret manager và quyền query tối thiểu.
5. **Kiểm tra đầu vào:** xác minh trace ID có định dạng hợp lệ trước khi gửi request.
6. **Giới hạn tài nguyên:** timeout kết nối/đọc, giới hạn kích thước response và giới hạn số span đưa vào báo cáo.
7. **Fail closed:** nếu schema không đúng hoặc trace ID trong response không khớp, dừng và báo lỗi thay vì tự đoán format.
8. **Giảm dữ liệu nhạy cảm:** chỉ xuất các trường cần thiết; không in toàn bộ attributes, events hoặc exception payload vào log mặc định.
9. **Có thể kiểm toán:** ghi nhận môi trường, trace ID, thời điểm truy vấn, API version và kết quả, nhưng không ghi token.

Read-only là thuộc tính của toàn bộ luồng. Chỉ dùng `GET` là cần thiết nhưng chưa đủ nếu công cụ có quyền admin, nhận URL tùy ý hoặc tự động theo redirect đến host khác. Hãy giới hạn cả endpoint, danh tính và phạm vi dữ liệu mà công cụ có thể đọc.

## Chọn API có hợp đồng ổn định

### Query API v3

Với một trace ID đã biết, công cụ có thể gọi:

```http
GET /api/v3/traces/4bf92f3577b34da6a3ce929d0e0e4736 HTTP/1.1
Host: jaeger-query.example.internal
Accept: application/json
Authorization: Bearer <token>
```

Trong Jaeger v2, Query API v3 trả dữ liệu trace theo OTLP JSON. Dữ liệu thường có cấu trúc:

```text
resourceSpans[]
  resource.attributes[]
  scopeSpans[]
    scope
    spans[]
      traceId
      spanId
      parentSpanId
      name
      kind
      startTimeUnixNano
      endTimeUnixNano
      attributes[]
      events[]
      links[]
      status
```

OTLP JSON là JSON mapping của Protocol Buffers. Các trường bytes như `traceId`, `spanId` và `parentSpanId` được biểu diễn bằng Base64; các trường timestamp 64-bit thường được biểu diễn thành chuỗi thập phân. Không giả định trace ID trong response luôn là chuỗi hexadecimal giống trên UI.

### Vì sao không dùng endpoint nội bộ của UI?

UI có thể gọi các endpoint phục vụ riêng cho giao diện, bao gồm route legacy hoặc API chưa cam kết tương thích giữa các bản phát hành. Nếu công cụ tự động phụ thuộc vào chúng:

- Một lần nâng Jaeger có thể làm công cụ hỏng dù chức năng truy vấn trace vẫn hoạt động.
- Response có thể được tối ưu cho UI thay vì là schema dữ liệu ổn định.
- Công cụ có thể vô tình phụ thuộc vào query parameter hoặc field không được tài liệu hóa.
- Khó xác định trách nhiệm tương thích và thời điểm API bị thay đổi.

Chọn API v3 được tài liệu hóa, ghi rõ phiên bản Jaeger đã xác nhận và kiểm thử contract trước khi nâng cấp. Nếu một phiên bản triển khai không hỗ trợ endpoint cần dùng, hãy xác minh compatibility matrix và nâng cấp hoặc chọn client tương thích; không âm thầm fallback sang endpoint nội bộ.

## Hợp đồng đầu vào và đầu ra

Một công cụ nhỏ có thể nhận:

| Trường | Bắt buộc | Quy tắc |
|---|---|---|
| `environment` | Có | Chỉ nhận một giá trị trong danh sách môi trường được cấu hình, ví dụ `dev`, `test`, `production`. |
| `trace_id` | Có | Trace ID 128-bit gồm 32 ký tự hexadecimal; không nhận nguyên `traceparent` hoặc span ID. |
| `requester` | Theo chính sách audit | Định danh người hoặc job gọi công cụ, không phải thông tin bí mật. |

Kết quả nên là một JSON summary ổn định, ví dụ:

```json
{
  "api_version": "jaeger-query-v3",
  "environment": "production",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "queried_at": "2026-12-08T10:15:30Z",
  "span_count": 12,
  "services": ["api-gateway", "checkout-service", "payment-service"],
  "error_span_count": 1,
  "slowest_spans": [
    {
      "service": "payment-service",
      "operation": "POST /authorize",
      "duration_ms": 842.4,
      "status": "STATUS_CODE_ERROR"
    }
  ]
}
```

Đây là summary do công cụ tạo ra, không phải response nguyên bản của Jaeger. Giữ ranh giới rõ giữa raw API response và báo cáo đã rút gọn. Nếu cần lưu raw trace để điều tra sâu, phải dùng kho evidence có quyền truy cập và retention phù hợp; không đưa toàn bộ raw payload vào log mặc định.

## Luồng hoạt động

```mermaid
flowchart TD
    I[Input: environment + trace ID] --> V[Validate input]
    V --> C[Resolve trusted Jaeger URL and credentials]
    C --> R[GET Query API v3]
    R --> H[Check HTTP status, content type and size]
    H --> J[Parse OTLP JSON]
    J --> S[Validate trace/span IDs and schema]
    S --> A[Build redacted summary]
    A --> O[Print JSON result]
    H --> E[Structured error]
    J --> E
    S --> E
```

Các bước có chủ đích:

1. Kiểm tra input trước khi truy cập mạng.
2. Ánh xạ environment sang URL đã được quản trị; không ghép host từ input người dùng.
3. Lấy token từ biến môi trường được inject hoặc secret manager.
4. Gửi đúng một request `GET` đến endpoint trace-by-ID.
5. Không tự theo redirect; từ chối response không phải JSON hoặc vượt giới hạn dung lượng.
6. Parse OTLP JSON và xác minh trace ID của từng span.
7. Tạo summary chỉ gồm trường đã cho phép.
8. Trả lỗi có mã và ngữ cảnh đủ để vận hành, không tiết lộ token hoặc payload nhạy cảm.

## Ví dụ công cụ Python chỉ đọc

Ví dụ dưới đây dùng `requests`. Công cụ chỉ thực hiện `GET` đến Query API v3, không ghi file và chỉ in summary ra stdout. Cài dependency trong môi trường công cụ bằng quy trình package management của tổ chức:

```bash
python -m pip install requests
```

Định nghĩa URL cho từng môi trường bằng cấu hình triển khai, ví dụ `JAEGER_QUERY_URL_DEV`, `JAEGER_QUERY_URL_TEST` và `JAEGER_QUERY_URL_PRODUCTION`. Danh sách hostname được phép nằm trong `JAEGER_ALLOWED_HOSTS`. Token tương ứng được inject qua `JAEGER_BEARER_TOKEN_DEV`, `JAEGER_BEARER_TOKEN_TEST` hoặc `JAEGER_BEARER_TOKEN_PRODUCTION`.

```python
#!/usr/bin/env python3
import argparse
import base64
import json
import os
import re
import sys
from datetime import datetime, timezone
from urllib.parse import urlparse

import requests

API_VERSION = "jaeger-query-v3"
MAX_RESPONSE_BYTES = 10 * 1024 * 1024
TRACE_ID_RE = re.compile(r"^[0-9a-fA-F]{32}$")


class InvestigationError(Exception):
    pass


def resolve_environment(environment):
    suffix = environment.upper()
    base_url = os.environ.get(f"JAEGER_QUERY_URL_{suffix}", "").rstrip("/")
    if not base_url:
        raise InvestigationError("JAEGER_QUERY_URL is not configured for environment")

    parsed = urlparse(base_url)
    if parsed.scheme not in ("https", "http") or not parsed.hostname:
        raise InvestigationError("Configured Jaeger URL is invalid")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise InvestigationError("Jaeger URL must not contain credentials or query parameters")

    allowed_hosts = {
        host.strip().lower()
        for host in os.environ.get("JAEGER_ALLOWED_HOSTS", "").split(",")
        if host.strip()
    }
    hostname = parsed.hostname.lower()
    local_http = parsed.scheme == "http" and hostname in ("localhost", "127.0.0.1", "::1")
    if hostname not in allowed_hosts and not local_http:
        raise InvestigationError("Configured Jaeger host is not in JAEGER_ALLOWED_HOSTS")
    if parsed.scheme != "https" and not local_http:
        raise InvestigationError("HTTPS is required outside local development")

    token = os.environ.get(f"JAEGER_BEARER_TOKEN_{suffix}", "")
    ca_bundle = os.environ.get("JAEGER_CA_BUNDLE") or True
    return base_url, token, ca_bundle


def validate_trace_id(trace_id):
    if not TRACE_ID_RE.fullmatch(trace_id):
        raise InvestigationError("trace_id must contain exactly 32 hexadecimal characters")
    if int(trace_id, 16) == 0:
        raise InvestigationError("trace_id must not be all zero")
    return trace_id.lower()


def decode_otlp_id(value, expected_bytes, field_name):
    if not value:
        return ""
    try:
        raw = base64.b64decode(value, validate=True)
    except Exception as exc:
        raise InvestigationError(f"Invalid Base64 in {field_name}") from exc
    if len(raw) != expected_bytes:
        raise InvestigationError(f"Unexpected byte length in {field_name}")
    return raw.hex()


def get_string_attribute(attributes, key):
    for item in attributes or []:
        if item.get("key") != key:
            continue
        value = item.get("value") or {}
        if "stringValue" in value:
            return value["stringValue"]
    return "unknown"


def fetch_trace(base_url, token, ca_bundle, trace_id):
    url = f"{base_url}/api/v3/traces/{trace_id}"
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    try:
        with requests.get(
            url,
            headers=headers,
            timeout=(3.0, 10.0),
            allow_redirects=False,
            verify=ca_bundle,
            stream=True,
        ) as response:
            if 300 <= response.status_code < 400:
                raise InvestigationError("Jaeger Query API returned a redirect; refusing to follow it")
            if response.status_code == 404:
                raise InvestigationError("Trace not found in the selected Jaeger environment")
            if response.status_code in (401, 403):
                raise InvestigationError("Jaeger Query API authorization failed")
            if response.status_code == 429:
                raise InvestigationError("Jaeger Query API rate limit reached")
            if response.status_code >= 500:
                raise InvestigationError(f"Jaeger Query API server error: HTTP {response.status_code}")
            if response.status_code != 200:
                raise InvestigationError(f"Unexpected Query API status: HTTP {response.status_code}")

            content_type = response.headers.get("Content-Type", "").lower()
            if "application/json" not in content_type and "+json" not in content_type:
                raise InvestigationError("Query API response is not JSON")

            declared_size = response.headers.get("Content-Length")
            if declared_size and int(declared_size) > MAX_RESPONSE_BYTES:
                raise InvestigationError("Trace response exceeds configured size limit")

            body = bytearray()
            for chunk in response.iter_content(chunk_size=65536):
                body.extend(chunk)
                if len(body) > MAX_RESPONSE_BYTES:
                    raise InvestigationError("Trace response exceeds configured size limit")

    except requests.Timeout as exc:
        raise InvestigationError("Query API timed out") from exc
    except requests.RequestException as exc:
        raise InvestigationError("Could not connect to Jaeger Query API") from exc

    try:
        return json.loads(body)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise InvestigationError("Query API returned invalid JSON") from exc


def summarize_trace(payload, requested_trace_id):
    resource_spans = payload.get("resourceSpans")
    if not isinstance(resource_spans, list) or not resource_spans:
        raise InvestigationError("OTLP JSON response has no resourceSpans")

    spans_out = []
    services = set()
    error_count = 0

    for resource_group in resource_spans:
        resource = resource_group.get("resource") or {}
        service_name = get_string_attribute(resource.get("attributes"), "service.name")
        services.add(service_name)

        for scope_group in resource_group.get("scopeSpans") or []:
            spans = scope_group.get("spans") or []
            for span in spans:
                actual_trace_id = decode_otlp_id(span.get("traceId"), 16, "traceId")
                if actual_trace_id != requested_trace_id:
                    raise InvestigationError("Response contains a span for a different trace ID")

                span_id = decode_otlp_id(span.get("spanId"), 8, "spanId")
                parent_id = decode_otlp_id(span.get("parentSpanId"), 8, "parentSpanId")
                try:
                    start_ns = int(span["startTimeUnixNano"])
                    end_ns = int(span["endTimeUnixNano"])
                except (KeyError, TypeError, ValueError) as exc:
                    raise InvestigationError("Span has invalid start/end timestamp") from exc
                if end_ns < start_ns:
                    raise InvestigationError("Span end timestamp precedes start timestamp")

                status = (span.get("status") or {}).get("code", "STATUS_CODE_UNSET")
                if status == "STATUS_CODE_ERROR":
                    error_count += 1

                spans_out.append({
                    "service": service_name,
                    "operation": span.get("name", "unknown"),
                    "span_id": span_id,
                    "parent_span_id": parent_id or None,
                    "kind": span.get("kind", "SPAN_KIND_UNSPECIFIED"),
                    "duration_ms": round((end_ns - start_ns) / 1_000_000, 3),
                    "status": status,
                })

    if not spans_out:
        raise InvestigationError("OTLP JSON response contains no spans")

    spans_out.sort(key=lambda item: item["duration_ms"], reverse=True)
    return {
        "api_version": API_VERSION,
        "trace_id": requested_trace_id,
        "queried_at": datetime.now(timezone.utc).isoformat(),
        "span_count": len(spans_out),
        "services": sorted(services),
        "error_span_count": error_count,
        "slowest_spans": spans_out[:10],
    }


def main():
    parser = argparse.ArgumentParser(description="Read-only Jaeger trace investigator")
    parser.add_argument("--environment", required=True, choices=("dev", "test", "production"))
    parser.add_argument("--trace-id", required=True)
    args = parser.parse_args()

    try:
        trace_id = validate_trace_id(args.trace_id)
        base_url, token, ca_bundle = resolve_environment(args.environment)
        payload = fetch_trace(base_url, token, ca_bundle, trace_id)
        result = summarize_trace(payload, trace_id)
        result["environment"] = args.environment
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except InvestigationError as exc:
        print(json.dumps({"error": str(exc), "environment": args.environment}, ensure_ascii=False), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Ví dụ gọi công cụ:

```bash
python jaeger_investigate.py \
  --environment production \
  --trace-id 4bf92f3577b34da6a3ce929d0e0e4736
```

Ví dụ biến môi trường:

```bash
JAEGER_QUERY_URL_PRODUCTION=https://jaeger-query.prod.internal
JAEGER_ALLOWED_HOSTS=jaeger-query.prod.internal,jaeger-query.test.internal
JAEGER_BEARER_TOKEN_PRODUCTION=<inject-from-secret-manager>
JAEGER_CA_BUNDLE=/etc/ssl/certs/internal-ca.pem
```

Các biến secret cần được inject qua môi trường chạy hoặc secret manager; không ghi token thật vào shell history, source code, command line argument hoặc repository. Với production, yêu cầu HTTPS và certificate validation. Chỉ cho phép host đã đăng ký; không cho người dùng nhập `--base-url` tùy ý vì có thể biến công cụ thành SSRF proxy.

## Giải thích các lớp kiểm tra trong công cụ

### Xác thực Trace ID

Ví dụ giới hạn công cụ ở trace ID 128-bit gồm 32 ký tự hexadecimal. Điều này phù hợp với trace context OpenTelemetry phổ biến. Trace ID toàn số 0 không hợp lệ. Không nhận:

- Span ID 16 ký tự.
- Toàn bộ header `traceparent`.
- Request ID nghiệp vụ chưa được xác nhận là trace ID.
- Chuỗi chứa dấu gạch nối, `0x`, khoảng trắng hoặc tiền tố tùy biến.

Nếu hệ thống còn dữ liệu Jaeger legacy 64-bit, cần xác định rõ contract của phiên bản/backend đó và bổ sung chế độ tương thích có kiểm thử riêng. Không tự cắt hoặc thêm số 0 để biến ID không hợp lệ thành hợp lệ.

### Giới hạn response

Một trace có thể rất lớn nếu chứa hàng nghìn span hoặc attributes/events lớn. Công cụ cần giới hạn response để tránh tiêu thụ hết RAM. Ví dụ trên giới hạn 10 MiB; giá trị thực tế nên dựa trên trace size P99 và giới hạn query service. Nếu trace vượt giới hạn, trả lỗi có thể xử lý được và hướng người vận hành mở Jaeger UI hoặc dùng quy trình export được phê duyệt.

Không âm thầm cắt JSON ở giữa payload. Một response bị cắt không còn là OTLP JSON hợp lệ và có thể làm mất quan hệ span. Nếu cần hỗ trợ trace rất lớn, dùng API/pagination được tài liệu hóa khi phiên bản hỗ trợ hoặc tăng giới hạn có kiểm soát.

### Kiểm tra schema và ID trong response

OTLP JSON biểu diễn các trường `bytes` bằng Base64. Công cụ giải mã:

- `traceId`: 16 byte.
- `spanId`: 8 byte.
- `parentSpanId`: 8 byte khi có giá trị.

Sau khi giải mã, công cụ so sánh trace ID của từng span với ID được yêu cầu. Nếu có span không khớp, dừng xử lý và báo lỗi schema/dữ liệu. Không ghép các span khác trace vào cùng một báo cáo.

Timestamp `startTimeUnixNano` và `endTimeUnixNano` là số nguyên 64-bit biểu diễn dưới dạng chuỗi trong JSON mapping. Dùng kiểu integer có độ chính xác tùy ý khi parse; không chuyển sang floating point trước khi tính duration. Kiểm tra end không nhỏ hơn start để phát hiện dữ liệu không hợp lệ.

### Summary và redaction

Báo cáo mặc định chỉ gồm service, operation, span ID, parent span ID, kind, duration và status. Không xuất toàn bộ attributes vì chúng có thể chứa:

- URL hoặc query parameter có token.
- User ID, email hoặc dữ liệu cá nhân.
- SQL statement và thông tin schema.
- Exception message có thể chứa payload.
- HTTP header hoặc message body.

Nếu điều tra cần một attribute cụ thể, hãy thêm allowlist theo tên trường và redaction rule được phê duyệt. Không có chế độ “dump tất cả” trong đường chạy production mặc định.

## Xử lý HTTP status và lỗi vận hành

| HTTP status | Ý nghĩa thường gặp | Hành động của công cụ |
|---|---|---|
| `200` | Query thành công | Parse OTLP JSON, kiểm tra trace ID và tạo summary. |
| `400` | Trace ID hoặc request path không hợp lệ | Kiểm tra đầu vào và contract API; không tự sửa ID. |
| `401` | Thiếu hoặc sai authentication | Kiểm tra token injection, issuer, expiry và proxy auth. |
| `403` | Đã xác thực nhưng không có quyền đọc | Kiểm tra role/authorization cho môi trường và tenant. |
| `404` | Trace không tìm thấy trong backend được query | Kiểm tra environment, trace ID, sampling, retention và storage. |
| `429` | Rate limit hoặc query concurrency vượt giới hạn | Backoff ở tầng điều phối; không retry liên tục. |
| `3xx` | Endpoint chuyển hướng | Công cụ từ chối redirect để tránh chuyển token sang host khác. |
| `5xx` | Query service hoặc backend gặp lỗi | Kiểm tra Jaeger Query, storage health và thử lại theo chính sách. |
| Timeout | Kết nối hoặc truy vấn quá thời gian | Kiểm tra network, backend latency và trace size. |

`404` không chứng minh trace chưa từng tồn tại. Trace có thể không được sampling, exporter có thể thất bại, dữ liệu đã hết retention hoặc công cụ đang truy vấn nhầm môi trường. Công cụ nên giữ thông báo trung lập và cung cấp checklist để điều tra, không tự kết luận nguyên nhân.

## Xác thực, phân quyền và an toàn mạng

Query API nên được đặt sau lớp authentication/authorization phù hợp với môi trường. Công cụ sử dụng danh tính chuyên biệt chỉ có quyền đọc trace trong phạm vi cần thiết.

- Dùng bearer token hoặc cơ chế xác thực được gateway của tổ chức hỗ trợ.
- Token được inject từ secret manager; không ghi vào URL hoặc log.
- Dùng TLS và xác minh CA; không đặt `verify=False` trong production.
- Không tự theo redirect; endpoint phải là host đã allowlist.
- Giới hạn egress từ máy chạy công cụ đến Jaeger Query host/port đã định.
- Tách token dev/test/production và không tái sử dụng credential admin.
- Dùng RBAC/tenant authorization ở query gateway và storage.
- Không mở Query API trực tiếp ra Internet chỉ để công cụ truy vấn thuận tiện.

Một trace ID không phải credential. Tuy nhiên, người có quyền query trace có thể xem dữ liệu vận hành nhạy cảm. Hãy quản lý quyền đọc Jaeger tương đương quyền đọc log production.

## Kiểm soát tải và tránh gây ảnh hưởng đến Jaeger

Công cụ điều tra tự động có thể tạo thêm tải nếu được gọi hàng loạt từ alert hoặc job định kỳ. Để tránh làm query backend quá tải:

1. Chỉ query theo trace ID khi đã có ID cụ thể.
2. Giới hạn concurrency và số request mỗi người dùng/tenant.
3. Đặt connect/read timeout rõ ràng.
4. Giới hạn response bytes và số span trong summary.
5. Không retry vô hạn; với 429/5xx, dùng backoff có giới hạn ở lớp orchestration.
6. Cache kết quả trong thời gian ngắn nếu cùng một trace được nhiều người yêu cầu, có lưu ý retention và quyền truy cập.
7. Không chạy quét toàn bộ trace storage bằng API trace-by-ID.
8. Theo dõi query latency, error rate và request rate do công cụ tạo.

Nếu cần tìm trace theo service, operation hoặc time range, dùng API search được tài liệu hóa của phiên bản đang triển khai và áp dụng giới hạn thời gian/kết quả. Không tự dựng truy vấn backend trực tiếp vào Elasticsearch/OpenSearch để tránh bỏ qua contract và authorization của Jaeger.

## Kiểm thử contract và nâng cấp Jaeger

Một API được tài liệu hóa vẫn cần contract test ở môi trường staging. Mục tiêu là phát hiện thay đổi schema hoặc behavior trước khi triển khai công cụ sang production.

Bộ kiểm thử nên bao gồm:

- Trace hợp lệ có một span.
- Trace nhiều service, nhiều span và parent-child.
- Trace có span lỗi và status message.
- Trace có events và links.
- Trace có resource attributes và instrumentation scope.
- Trace ID không hợp lệ hoặc toàn số 0.
- Trace không tồn tại (404).
- Token thiếu/hết hạn (401) và token không đủ quyền (403).
- Response vượt giới hạn bytes.
- Response không phải OTLP JSON hoặc thiếu `resourceSpans`.
- Span có Base64 ID sai độ dài hoặc không khớp trace ID yêu cầu.
- Query timeout, 429 và 5xx.

Khi nâng Jaeger:

1. Đọc release notes và API documentation của phiên bản đích.
2. Xác nhận Query API v3 endpoint và response schema được hỗ trợ.
3. Chạy contract test trên staging với fixture trace đã biết.
4. So sánh summary trước/sau nâng cấp, đặc biệt IDs, timestamps, kind và status.
5. Kiểm tra authentication, TLS, rate limits và latency.
6. Chỉ chuyển công cụ sang production sau khi contract test đạt.

Không xem việc Jaeger UI hoạt động là bằng chứng công cụ tích hợp API vẫn tương thích. UI có thể dùng endpoint khác với API mà công cụ sử dụng.

## Vận hành và audit

Mỗi lần điều tra nên tạo một bản ghi audit tối thiểu:

| Trường audit | Mục đích |
|---|---|
| `queried_at` | Thời điểm công cụ gọi API. |
| `requester` hoặc job identity | Ai/tiến trình nào thực hiện truy vấn. |
| `environment` | Phân biệt dev, test và production. |
| `trace_id` | Định danh dữ liệu được đọc. |
| `api_version` | Hợp đồng API được sử dụng. |
| `result` | Success, not found, forbidden, timeout hoặc schema error. |
| `duration_ms` | Theo dõi thời gian truy vấn. |

Không ghi bearer token, cookie, response body nguyên bản hoặc attributes nhạy cảm vào audit log. Nếu chính sách yêu cầu lưu raw evidence, lưu riêng trong hệ thống có kiểm soát truy cập, mã hóa và retention; summary mặc định vẫn chỉ chứa trường allowlist.

## Checklist triển khai công cụ

- [ ] Chỉ dùng Query API v3 được tài liệu hóa, không phụ thuộc endpoint nội bộ của UI.
- [ ] URL được chọn từ cấu hình môi trường tin cậy, không nhận host tùy ý.
- [ ] Chỉ gửi HTTP `GET` đến `/api/v3/traces/{trace-id}`.
- [ ] Trace ID được validate trước khi gọi API.
- [ ] HTTPS/TLS và CA verification được bật ngoài local development.
- [ ] Token được inject từ secret manager và không xuất hiện trong log.
- [ ] Redirect bị từ chối; host được allowlist.
- [ ] Có connect/read timeout và giới hạn response size.
- [ ] Content-Type và OTLP JSON schema được xác minh.
- [ ] Base64 trace/span IDs được giải mã và đối chiếu.
- [ ] Timestamp được parse chính xác và duration được kiểm tra.
- [ ] Summary chỉ xuất trường allowlist; attributes nhạy cảm được redact.
- [ ] Có xử lý 400, 401, 403, 404, 429, 5xx và timeout.
- [ ] Có concurrency/rate limit để không gây quá tải Query service.
- [ ] Có contract test trước khi nâng Jaeger.
- [ ] Audit ghi môi trường, trace ID, requester, API version và kết quả nhưng không ghi secret.

## Ghi nhớ

Một công cụ điều tra tự động chỉ đọc nên dùng hợp đồng Query API v3 được công bố, chẳng hạn `GET /api/v3/traces/{trace-id}`, và parse response theo OTLP JSON. Không phụ thuộc các endpoint nội bộ của Jaeger UI. Công cụ cần validate trace ID, giới hạn timeout/response, kiểm tra Base64 IDs và timestamps, chỉ xuất summary đã allowlist, đồng thời xử lý status/error rõ ràng.

Read-only phải được bảo vệ ở nhiều lớp: chỉ gọi GET, URL lấy từ allowlist, không theo redirect, HTTPS, token query-only, quyền theo environment/tenant và egress giới hạn. `404` không tự chứng minh trace chưa từng tồn tại; cần xem sampling, ingest, retention và môi trường. Contract test trên staging là điều kiện cần trước khi nâng Jaeger hoặc thay đổi công cụ.

## Tài liệu tham khảo

- [Jaeger v2.23 – APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/): Query API v3, endpoint truy vấn trace và các API được tài liệu hóa.
- [Jaeger v2.23 – Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/): Jaeger Query/UI và cách truy xuất trace.
- [OpenTelemetry Protocol – OTLP JSON](https://opentelemetry.io/docs/specs/otlp/): JSON mapping, bytes/Base64 và Export/trace data schema.
- [OpenTelemetry Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/): TraceId, SpanId, SpanContext, span kind, events và links.
- [OpenTelemetry – Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/): định danh trace và truyền context giữa các service.
- [Requests – Advanced Usage](https://requests.readthedocs.io/en/latest/user/advanced/): TLS verification, timeout, streaming response và session behavior.
